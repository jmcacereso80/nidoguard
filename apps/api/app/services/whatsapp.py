"""WhatsApp con tecnicos, detras de una interfaz: WhatsAppSender. 'fake' no manda nada; 'wasender' usa WasenderAPI (NO es la API oficial de Meta).

Reglas de seguridad (todas aqui, en un solo lugar):
- Solo se escribe a numeros que el propio tecnico publica como WhatsApp en su sitio (lo decide whatsapp_finder).
- Los mensajes se registran en una cola y salen con pausas, un tope diario que sube poco a poco (calentamiento) y solo en horario.
- Un primer mensaje a alguien que nunca nos escribio ("frio") sale uno por paso, y solo si WhatsApp confirma que el numero existe.
- Si el canal falla varias veces seguidas, deja de intentar: el flujo vuelve a las llamadas y se avisa a la persona administradora.
Los endpoints de WasenderAPI de abajo salen de su documentacion publica y NO se han probado contra la cuenta real: el CLI los verifica."""
import logging
import random
import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Protocol
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import ServiceCall, WhatsappMessage
from . import call_policy

log = logging.getLogger("nidoguard.whatsapp")
MX = ZoneInfo("America/Mexico_City")
NEEDS_REPLY = ("cotizar", "aclarar", "agendar")  # despues de estos se espera respuesta
MAX_SEND_ATTEMPTS = 2
MAX_PER_STEP = 5  # mensajes que salen en un paso (un minuto), ademas de las pausas entre ellos
HEALTH_WINDOW = timedelta(minutes=30)
HEALTH_MAX_FAILS = 3


# ------------------------------------------------------------------ proveedores
class RateLimited(Exception):
    """El proveedor pidio esperar (429). No cuenta como intento fallido: se reintenta despues de `wait_s`."""

    def __init__(self, wait_s: int = 30):
        super().__init__(f"limite del proveedor, esperar {wait_s}s")
        self.wait_s = wait_s


class WhatsAppSender(Protocol):
    name: str

    def send(self, to: str, text: str) -> str | None:
        """Manda un texto. Devuelve el id del mensaje si el proveedor lo da. Lanza una excepcion si no salio."""

    def exists(self, to: str) -> bool | None:
        """True/False si WhatsApp dice que el numero existe; None si no se pudo saber."""


class FakeWhatsApp:
    """No manda nada: guarda lo que se habria mandado. Las pruebas lo configuran con MISSING (numeros sin WhatsApp) y FAIL (simula una caida)."""
    name = "fake"
    SENT: list[tuple[str, str]] = []
    MISSING: set[str] = set()
    UNKNOWN: set[str] = set()
    FAIL = False

    def send(self, to, text):
        if FakeWhatsApp.FAIL:
            raise RuntimeError("sesion desconectada")
        FakeWhatsApp.SENT.append((to, text))
        return f"fake-{uuid.uuid4().hex[:12]}"

    def exists(self, to):
        if to in FakeWhatsApp.UNKNOWN:
            return None
        return to not in FakeWhatsApp.MISSING


class WasenderSender:
    name = "wasender"

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {get_settings().wasender_api_key}"}

    def send(self, to, text):
        s = get_settings()
        r = httpx.post(s.wasender_base_url.rstrip("/") + "/api/send-message", json={"to": to, "text": text}, headers=self._headers(), timeout=20)
        if r.status_code == 429:
            try:
                wait = int(r.headers.get("retry-after") or (r.json().get("retry_after") if r.content else 0) or 0)
            except (ValueError, AttributeError):
                wait = 0
            raise RateLimited(min(max(wait, 15), 300))
        r.raise_for_status()
        data = r.json() if r.content else {}
        inner = data.get("data") if isinstance(data, dict) else None
        mid = (inner or {}).get("msgId") if isinstance(inner, dict) else None
        return str(mid) if mid else None

    def exists(self, to):
        s = get_settings()
        try:
            r = httpx.get(s.wasender_base_url.rstrip("/") + "/api/on-whatsapp/" + re.sub(r"\D", "", to), headers=self._headers(), timeout=15)
            r.raise_for_status()
            inner = (r.json() or {}).get("data") or {}
            val = inner.get("exists") if isinstance(inner, dict) else None
            return val if isinstance(val, bool) else None
        except Exception:
            return None


def get_sender() -> WhatsAppSender:
    return WasenderSender() if get_settings().whatsapp_provider == "wasender" else FakeWhatsApp()


def enabled() -> bool:
    s = get_settings()
    return bool(s.whatsapp_enabled and s.whatsapp_provider in ("fake", "wasender"))


def canal_de(numero: str | None) -> str | None:
    """Por donde se le habla a este numero: 'whatsapp' si tiene WhatsApp, 'llamada' si es un telefono normal, None si no se pudo saber.
    Se verifica UNA vez, al guardar el numero; despues el canal queda guardado y ya no se prueba."""
    if not numero or not enabled():
        return None
    v = get_sender().exists(numero)
    return None if v is None else "whatsapp" if v else "llamada"


def allowed(number: str | None) -> tuple[bool, str]:
    s = get_settings()
    if not enabled():
        return False, "whatsapp apagado"
    if not number:
        return False, "sin numero"
    allow = {x.strip() for x in s.whatsapp_allowlist.split(",") if x.strip()}
    if allow and number not in allow:
        return False, "fuera de la lista permitida"
    return True, ""


# ------------------------------------------------------------------ calentamiento, pausas y salud
def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _day_start(now: datetime) -> datetime:
    return now.astimezone(MX).replace(hour=0, minute=0, second=0, microsecond=0)


def started_on(db: Session, now: datetime):
    """Dia en que la linea empezo a mandar mensajes: el primero que salio (o hoy si aun no sale ninguno)."""
    first = db.scalar(select(func.min(WhatsappMessage.sent_at)).where(WhatsappMessage.direction == "sal", WhatsappMessage.status == "enviado"))
    return (first or now).astimezone(MX).date()


def daily_limit(db: Session, now: datetime) -> int:
    """Primeros mensajes a desconocidos permitidos hoy: sube de forma lineal del inicio al tope durante los dias de calentamiento."""
    s = get_settings()
    days = max(0, (now.astimezone(MX).date() - started_on(db, now)).days)
    ramp = max(1, s.whatsapp_ramp_days)
    return int(s.whatsapp_daily_start + (s.whatsapp_daily_max - s.whatsapp_daily_start) * min(days, ramp) / ramp)


def cold_sent_today(db: Session, now: datetime) -> int:
    return db.scalar(select(func.count()).select_from(WhatsappMessage).where(
        WhatsappMessage.direction == "sal", WhatsappMessage.cold.is_(True), WhatsappMessage.status == "enviado", WhatsappMessage.sent_at >= _day_start(now))) or 0


def healthy(db: Session, now: datetime | None = None) -> bool:
    now = now or datetime.now(timezone.utc)
    fails = db.scalar(select(func.count()).select_from(WhatsappMessage).where(
        WhatsappMessage.direction == "sal", WhatsappMessage.status == "fallido", WhatsappMessage.created_at >= now - HEALTH_WINDOW)) or 0
    return fails < HEALTH_MAX_FAILS


# ------------------------------------------------------------------ cola y envio
def queue(db: Session, call: ServiceCall | None, number: str, kind: str, body: str, *, provider_id=None, cold: bool = False,
          delay_s: tuple[int, int] = (8, 25), now: datetime | None = None, ventana: str = "comercial") -> WhatsappMessage:
    """Registra un mensaje para que salga en el siguiente paso, con una pausa al azar (nadie escribe en el mismo segundo)."""
    now = now or datetime.now(timezone.utc)
    # Ritmo global: cada mensaje sale despues del ultimo que ya esta en la cola (nunca dos al mismo tiempo, venga de donde venga).
    tail = db.scalar(select(func.max(WhatsappMessage.not_before)).where(WhatsappMessage.direction == "sal", WhatsappMessage.status == "en_cola"))
    base = max(now, _utc(tail)) if tail else now
    m = WhatsappMessage(direction="sal", phone_e164=number, provider_id=provider_id or (call.provider_id if call else None), call_id=call.id if call else None,
                        kind=kind, body=body, status="en_cola", cold=cold, ventana=ventana, not_before=base + timedelta(seconds=random.randint(*delay_s)))
    db.add(m)
    return m


def _log_line(call: ServiceCall | None, who: str, text: str) -> None:
    if call is not None:
        call.transcript = ((call.transcript or "") + f"\n{who}: {text}").strip()[-60_000:]


def flush(db: Session, sender: WhatsAppSender | None = None, now: datetime | None = None) -> dict:
    """Manda lo que ya toca. Un primer mensaje a desconocidos por paso, con pausa; las respuestas a quien ya escribio salen con su pausa."""
    out = {"enviados": 0, "omitidos": 0, "fallidos": 0, "en_espera": 0}
    if not enabled():
        return out
    now = now or datetime.now(timezone.utc)
    s = get_settings()
    abiertas = [v for v in ("comercial", "comida") if call_policy.in_window(now, v)]
    if not abiertas:
        out["en_espera"] = db.scalar(select(func.count()).select_from(WhatsappMessage).where(WhatsappMessage.direction == "sal", WhatsappMessage.status == "en_cola")) or 0
        return out
    sender = sender or get_sender()
    cold_sent = False
    sent_now = 0
    pending = db.scalars(select(WhatsappMessage).where(WhatsappMessage.direction == "sal", WhatsappMessage.status == "en_cola", WhatsappMessage.ventana.in_(abiertas),
                                                       (WhatsappMessage.not_before.is_(None)) | (WhatsappMessage.not_before <= now))
                         .order_by(WhatsappMessage.created_at).limit(20))
    last_cold = db.scalar(select(func.max(WhatsappMessage.sent_at)).where(WhatsappMessage.direction == "sal", WhatsappMessage.cold.is_(True), WhatsappMessage.status == "enviado"))
    for m in list(pending):
        if sent_now >= MAX_PER_STEP:
            out["en_espera"] += 1
            continue
        ok, why = allowed(m.phone_e164)
        if not ok:
            m.status, m.reason = "omitido", why
            out["omitidos"] += 1
            continue
        if not healthy(db, now):
            out["en_espera"] += 1
            continue
        call = db.get(ServiceCall, m.call_id) if m.call_id else None
        if m.cold:
            gap = random.randint(s.whatsapp_gap_min_s, max(s.whatsapp_gap_min_s, s.whatsapp_gap_max_s))
            if cold_sent or (last_cold and now - _utc(last_cold) < timedelta(seconds=gap)) or cold_sent_today(db, now) >= daily_limit(db, now):
                out["en_espera"] += 1
                continue
            if not m.attempts:  # la verificacion se hace una vez por mensaje
                exists = sender.exists(m.phone_e164)
                if exists is False or (exists is None and s.whatsapp_require_check):
                    m.status, m.reason = "omitido", "el numero no tiene WhatsApp" if exists is False else "no se pudo verificar el numero"
                    out["omitidos"] += 1
                    continue
        try:
            m.external_id = sender.send(m.phone_e164, m.body) or None
        except RateLimited as e:
            m.not_before = now + timedelta(seconds=e.wait_s)
            m.reason = "el proveedor pidio esperar"
            out["en_espera"] += 1
            break  # si el proveedor pide esperar, no se insiste con los demas en este paso
        except Exception as e:
            m.attempts += 1
            m.reason = str(e)[:200]
            log.warning("WhatsApp: no salio un mensaje (%s)", type(e).__name__)
            if m.attempts >= MAX_SEND_ATTEMPTS:
                m.status = "fallido"
                out["fallidos"] += 1
            else:
                m.not_before = now + timedelta(minutes=2)
            continue
        m.status, m.sent_at = "enviado", now
        m.attempts += 1
        out["enviados"] += 1
        sent_now += 1
        if m.cold:
            cold_sent, last_cold = True, now
        if call is not None:
            _log_line(call, "Asistente", m.body)
            if m.kind in NEEDS_REPLY:
                call.reply_by = now + timedelta(minutes=s.whatsapp_reply_wait_min)
    return out


def alert_down(db: Session, now: datetime) -> None:
    """Avisa por correo a quien administra (una vez al dia) cuando el canal se cae."""
    from . import emails
    s = get_settings()
    if s.admin_email and not healthy(db, now):
        emails.queue(db, "whatsapp_caido", f"whatsapp_caido:{now.astimezone(MX).date()}", to_email=s.admin_email,
                     context={"fallos": HEALTH_MAX_FAILS, "minutos": int(HEALTH_WINDOW.total_seconds() // 60)})
