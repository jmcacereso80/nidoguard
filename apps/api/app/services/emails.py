"""Cola de correos (patron outbox): los flujos solo REGISTRAN el correo (una vez, por dedupe_key) dentro de su propia transaccion;
`flush` los envia despues (lo corre `tick`, y tambien se intenta al terminar una peticion). Asi un fallo del proveedor nunca rompe un servicio
ni se pierde un aviso, y un reintento del flujo nunca manda dos veces el mismo correo.

Reglas: servicio y cuenta nunca se apagan; recordatorios y comercial llevan baja. EMAILS_ENABLED apagado = no se registra nada.
EMAILS_ALLOWLIST (pruebas) limita a quien se escribe. Nunca se escribe a un correo bloqueado (rebote, queja o baja total)."""
import base64
import hashlib
import hmac
import json
import logging
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import EmailOutbox, EmailPreference, EmailSuppression, Membership, ServiceAppointment, User
from . import email_templates as T
from . import push
from .email_sender import Attachment, EmailSender, OutMessage, get_sender
from .people import given_name

log = logging.getLogger("nidoguard.correos")
MAX_ATTEMPTS = 4


def _now() -> datetime:
    return datetime.now(timezone.utc)


def enabled() -> bool:
    return get_settings().emails_enabled


# ------------------------------------------------------------------ registrar
def _exists(db: Session, key: str) -> bool:
    return db.scalar(select(EmailOutbox.id).where(EmailOutbox.dedupe_key == key)) is not None


def queue(db: Session, template: str, key: str, *, user_id=None, to_email: str | None = None, context: dict | None = None,
          not_before: datetime | None = None) -> EmailOutbox | None:
    """Registra un correo si no existia. No hace commit: lo guarda quien llama junto con su cambio de estado."""
    if not enabled():
        return None
    if template not in T.CATEGORY:
        raise KeyError(template)
    if not T.is_on(template):  # se queda como aviso en la app; no se registra ni se manda
        return None
    if not user_id and not to_email:
        return None
    if _exists(db, key):
        return None
    row = EmailOutbox(dedupe_key=key[:200], template=template, category=T.CATEGORY[template], user_id=user_id, to_email=to_email,
                      context=context or {}, not_before=not_before)
    db.add(row)
    return row


def org_members(db: Session, org_id) -> list:
    return list(db.scalars(select(Membership.user_id).where(Membership.organization_id == org_id)))


def queue_org(db: Session, template: str, key: str, org_id, context: dict | None = None) -> int:
    """Un correo por cada integrante del hogar (casi siempre una sola persona)."""
    n = 0
    for uid in org_members(db, org_id):
        if queue(db, template, f"{key}:{uid}", user_id=uid, context=context):
            n += 1
    return n


# ------------------------------------------------------------------ direccion de correo
def lookup_email(clerk_id: str) -> str | None:
    """El token de sesion de Clerk no trae el correo por defecto: se pide una vez a Clerk y se guarda en el usuario."""
    s = get_settings()
    if not s.clerk_secret_key:
        return None
    r = httpx.get(f"https://api.clerk.com/v1/users/{clerk_id}", headers={"Authorization": f"Bearer {s.clerk_secret_key}"}, timeout=10)
    r.raise_for_status()
    d = r.json()
    primary = d.get("primary_email_address_id")
    emails = d.get("email_addresses") or []
    found = next((e for e in emails if e.get("id") == primary), emails[0] if emails else None)
    return (found or {}).get("email_address")


def address_for(db: Session, user: User) -> str | None:
    if user.email and "@" in user.email:
        return user.email.strip().lower()
    try:
        found = lookup_email(user.clerk_id)
    except Exception as e:  # sin correo guardado y sin poder preguntarle a Clerk: no se envia a esa persona, pero el resto sigue
        log.warning("correo: no se pudo consultar a Clerk (%s)", type(e).__name__)
        return None
    if found:
        user.email = found.strip()
        return user.email.lower()
    return None


# ------------------------------------------------------------------ preferencias y bajas
def prefs(db: Session, user_id) -> EmailPreference:
    p = db.get(EmailPreference, user_id)
    return p or EmailPreference(user_id=user_id, recordatorios=True, comercial=True)


def set_prefs(db: Session, user_id, recordatorios: bool | None = None, comercial: bool | None = None) -> EmailPreference:
    p = db.get(EmailPreference, user_id)
    if p is None:
        p = EmailPreference(user_id=user_id, recordatorios=True, comercial=True)
        db.add(p)
    if recordatorios is not None:
        p.recordatorios = recordatorios
    if comercial is not None:
        p.comercial = comercial
    return p


def suppress(db: Session, email: str, reason: str = "baja") -> None:
    e = email.strip().lower()
    if db.get(EmailSuppression, e) is None:
        db.add(EmailSuppression(email=e, reason=reason))


def _key() -> bytes:
    s = get_settings()
    return (s.email_secret or s.clerk_secret_key or "nidoguard-dev").encode()


def unsubscribe_token(user_id, category: str) -> str:
    body = base64.urlsafe_b64encode(json.dumps({"u": str(user_id), "c": category}).encode()).decode().rstrip("=")
    sig = base64.urlsafe_b64encode(hmac.new(_key(), body.encode(), hashlib.sha256).digest()[:18]).decode().rstrip("=")
    return f"{body}.{sig}"


def read_unsubscribe_token(token: str) -> tuple[str, str] | None:
    try:
        body, sig = token.split(".")
        ok = base64.urlsafe_b64encode(hmac.new(_key(), body.encode(), hashlib.sha256).digest()[:18]).decode().rstrip("=")
        if not hmac.compare_digest(sig, ok):
            return None
        d = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
        return (d["u"], d["c"]) if d["c"] in T.OPTIONAL else None
    except Exception:
        return None


def unsubscribe_url(user_id, category: str) -> str:
    return f"{get_settings().api_url.rstrip('/')}/email/baja/{unsubscribe_token(user_id, category)}"


# ------------------------------------------------------------------ enviar
def _allowed(addr: str) -> bool:
    allow = {x.strip().lower() for x in get_settings().emails_allowlist.split(",") if x.strip()}
    return not allow or addr in allow


def attachments_for(db: Session, row: EmailOutbox) -> list[Attachment]:
    """El evento de calendario se arma al enviar, desde la cita, para no guardar la direccion en la cola."""
    from . import email_ics
    if row.template in ("visita_confirmada", "cita_fabricante") and (row.context or {}).get("ap_id"):
        ap = db.get(ServiceAppointment, (row.context or {})["ap_id"])
        if ap and ap.starts_at:
            return [email_ics.attachment(db, ap)]
    return []


def _skip(row: EmailOutbox, why: str) -> None:
    row.status, row.reason = "omitido", why


def deliver(db: Session, row: EmailOutbox, sender: EmailSender) -> None:
    """Procesa un correo de la cola. Deja el resultado en la fila; el commit lo hace quien llama."""
    if not enabled():
        return
    user = db.get(User, row.user_id) if row.user_id else None
    if user and row.template in push.MESSAGES and push.notify(db, row.template, row.context or {}, user.id) and row.template not in push.KEEP_EMAIL:
        return _skip(row, "ya se avisó por notificación")  # el correo es el respaldo: solo sale si no hubo a quien avisar por push
    if row.to_email:
        addr = row.to_email.strip().lower()
    elif user:
        addr = address_for(db, user)
    else:
        addr = None
    if not addr:
        return _skip(row, "sin correo")
    if db.get(EmailSuppression, addr):
        return _skip(row, "bloqueado")
    if user and row.category in T.OPTIONAL and not getattr(prefs(db, user.id), row.category):
        return _skip(row, "la persona apago estos avisos")
    if not _allowed(addr):
        return _skip(row, "fuera de la lista de pruebas")
    baja = unsubscribe_url(user.id, row.category) if user and row.category in T.OPTIONAL else None
    out = T.render(row.template, row.context or {}, given_name(user), baja)
    headers = {}
    if baja:
        headers = {"List-Unsubscribe": f"<{baja}>", "List-Unsubscribe-Post": "List-Unsubscribe=One-Click"}
    msg = OutMessage(to=addr, subject=out.subject, html=out.html, text=out.text, headers=headers, attachments=attachments_for(db, row))
    sender.send(msg)
    row.status, row.sent_at, row.reason = "enviado", _now(), None


def flush(db: Session, sender: EmailSender | None = None, limit: int = 25, now: datetime | None = None) -> dict:
    """Envia lo pendiente. Un fallo de un correo no detiene a los demas; despues de varios intentos queda como 'fallido'."""
    out = {"enviados": 0, "omitidos": 0, "fallidos": 0, "reintentos": 0}
    if not enabled():
        return out
    sender = sender or get_sender()
    now = now or _now()
    rows = list(db.scalars(select(EmailOutbox).where(EmailOutbox.status == "pendiente", (EmailOutbox.not_before.is_(None)) | (EmailOutbox.not_before <= now))
                           .order_by(EmailOutbox.created_at).limit(limit)))
    for row in rows:
        try:
            deliver(db, row, sender)
        except Exception as e:
            row.attempts += 1
            row.reason = f"{type(e).__name__}: {e}"[:200]
            if row.attempts >= MAX_ATTEMPTS:
                row.status = "fallido"
                out["fallidos"] += 1
                log.error("Correo %s (%s) fallo %s veces: %s", row.id, row.template, row.attempts, row.reason)
            else:
                row.not_before = now + timedelta(minutes=5 * row.attempts)
                out["reintentos"] += 1
        else:
            out["enviados" if row.status == "enviado" else "omitidos"] += 1
        db.commit()
    return out


def flush_quietly(db: Session) -> None:
    """Para despues de una peticion: intenta enviar ya, pero nunca rompe la respuesta. Lo que no salga lo envia `tick`."""
    try:
        flush(db, limit=10)
    except Exception:
        log.exception("No se pudo vaciar la cola de correos")
        db.rollback()
