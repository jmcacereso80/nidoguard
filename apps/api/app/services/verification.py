"""Verificacion de identidad del tecnico antes de darle la direccion.

Regla: cuando el tecnico acepta la visita y NO tiene un sello vigente, la direccion no se comparte todavia. Se le manda un enlace
(WhatsApp o mensaje de texto) a un numero que el nos dio o desde el que nos contesto; al aprobar, la visita queda confirmada y se comparte la direccion.
El sello es del tecnico (no de un numero): dura `didit_valid_months` y se renueva. Solo se guarda el resultado y el nombre de pila.
Apagado por defecto (`verification_required`): sin eso el flujo es el de siempre."""
import logging
import urllib.parse
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import ProviderVerification, ServiceAppointment, ServiceProvider, ServiceQuote, ServiceRequest
from . import didit, whatsapp
from .providers import to_e164_mx
from .whatsapp_texts import BAJA, PLATAFORMA

log = logging.getLogger("nidoguard.verification")
PENDING = ("esperando_contacto", "enviada", "en_proceso", "en_revision")
FINAL_STATES = ("aprobada", "rechazada", "vencida")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(t: datetime) -> datetime:
    return t if t.tzinfo else t.replace(tzinfo=timezone.utc)


def enabled() -> bool:
    return bool(get_settings().verification_required)


def is_valid(p: ServiceProvider, now: datetime | None = None) -> bool:
    return bool(p.verified_until and _utc(p.verified_until) > (now or _now()))


def needs(p: ServiceProvider | None, now: datetime | None = None) -> bool:
    if p is not None and p.source == "confianza":
        return False  # lo trajo la persona: no se le verifica la identidad
    return bool(enabled() and p is not None and not is_valid(p, now))


def first_time(db: Session, provider_id) -> bool:
    """Nunca ha hecho una visita terminada por NidoGuard."""
    return db.scalar(select(ServiceAppointment.id).where(ServiceAppointment.provider_id == provider_id, ServiceAppointment.status == "realizada").limit(1)) is None


def for_appointment(db: Session, ap: ServiceAppointment) -> ProviderVerification | None:
    return db.scalar(select(ProviderVerification).where(ProviderVerification.appointment_id == ap.id).order_by(ProviderVerification.created_at.desc()))


def trust(db: Session, provider_id) -> dict:
    """Lo que se le muestra a la persona de cada cotizacion: si el tecnico ya esta verificado o si trabaja por primera vez."""
    if provider_id is None:
        return {"verified": False, "first_time": False, "trusted": False}
    p = db.get(ServiceProvider, provider_id)
    if p is not None and p.source == "confianza":
        return {"verified": False, "first_time": False, "trusted": True, "name": p.name}
    if not enabled():
        return {"verified": False, "first_time": False, "trusted": False}
    ok = bool(p and is_valid(p))
    return {"verified": ok, "first_time": (not ok) and first_time(db, provider_id), "trusted": False}


# ------------------------------------------------------------------ textos
def link_text(url: str) -> str:
    return (f"Hola, soy el asistente de NidoGuard, {PLATAFORMA}. Para confirmar la visita de un cliente necesitamos verificar tu identidad: son 2 minutos, "
            f"con tu INE, pasaporte o licencia de conducir y una selfie, y se hace una sola vez. Entra aquí: {url}\n{BAJA}")


def share_url_for(v: ProviderVerification) -> str | None:
    if not v.link or v.state != "esperando_contacto":
        return None
    msg = ("Hola, soy cliente de NidoGuard. Para confirmar mi visita necesitan verificar tu identidad: son 2 minutos, con tu INE, pasaporte o licencia de conducir y una selfie, "
           f"y se hace una sola vez. Entra aquí: {v.link}")
    return "https://wa.me/?text=" + urllib.parse.quote(msg)


# ------------------------------------------------------------------ pasos
def hold(db: Session, req: ServiceRequest, ap: ServiceAppointment, call=None, contact: str | None = None) -> bool:
    """El tecnico acepto la visita. Devuelve True si la visita queda en espera de su verificacion (no se comparte la direccion)."""
    if ap.provider_kind != "tecnico" or ap.provider_id is None:
        return False
    p = db.get(ServiceProvider, ap.provider_id)
    if not needs(p):
        return False
    v = for_appointment(db, ap)
    if v is None or v.state in FINAL_STATES:
        v = ProviderVerification(provider_id=p.id, appointment_id=ap.id, state="esperando_contacto")
        db.add(v)
    if not v.contact_e164:
        number, source = None, None
        if call is not None and call.channel == "whatsapp":
            number, source = p.whatsapp_e164 or p.phone_e164, "whatsapp"  # ya nos esta contestando por ahi: ese es su numero
        elif contact and to_e164_mx(contact):
            number, source = to_e164_mx(contact), "llamada"
        elif p.whatsapp_e164:
            number, source = p.whatsapp_e164, "whatsapp"  # ya lo teniamos y lo confirmo en la llamada
        if number:
            _set_contact(v, number, source, "whatsapp")
            if source == "llamada":
                _mark_whatsapp(p, number)  # lo dicto en la llamada: desde ahora es tecnico de WhatsApp
    db.flush()
    if v.contact_e164 and v.state == "esperando_contacto":
        send(db, v, p, call)
    return True


def _set_contact(v: ProviderVerification, number: str, source: str, channel: str) -> None:
    v.contact_e164, v.contact_source, v.channel, v.contact_at = number, source, channel, _now()


def _mark_whatsapp(p: ServiceProvider | None, number: str) -> None:
    """El tecnico nos dio su WhatsApp: ese es su canal desde ahora (el telefono de llamadas no se toca). Las llamadas quedan solo de respaldo."""
    if p is None or not number:
        return
    p.whatsapp_e164, p.whatsapp_source_url, p.whatsapp_checked_at = number, "dictado por el tecnico en la llamada", _now()


def set_contact(db: Session, v: ProviderVerification, number: str, source: str = "llamada", channel: str = "whatsapp") -> bool:
    """El tecnico dio un numero (WhatsApp o mensaje de texto) para recibir el enlace. Devuelve False si no es un numero valido."""
    n = to_e164_mx(number)
    if not n or v.state in FINAL_STATES:
        return False
    _set_contact(v, n, source, channel if channel in ("whatsapp", "sms") else "whatsapp")
    if v.channel == "whatsapp" and source != "whatsapp":
        _mark_whatsapp(db.get(ServiceProvider, v.provider_id), n)
    if v.state == "esperando_contacto":
        send(db, v, db.get(ServiceProvider, v.provider_id), None)
    return True


def send(db: Session, v: ProviderVerification, p: ServiceProvider, call=None) -> None:
    """Crea la sesion en Didit (una vez) y manda el enlace. Si no hay forma de mandarlo, queda esperando contacto y la persona puede compartirlo."""
    if not v.session_id:
        try:
            sess = didit.get_didit().create_session(str(v.id))
        except Exception as e:  # sin sesion no hay enlace: la visita sigue esperando y se ve en el registro por que
            log.error("didit: no se pudo crear la sesion (%s)", type(e).__name__ + (f": {e}" if isinstance(e, didit.NotConfigured) else ""))
            return
        v.session_id, v.link = sess.id, sess.url
    sent = False
    if v.channel == "sms" and get_settings().sms_provider == "fake":
        sent = True  # el envio real por mensaje de texto aun no existe: con el proveedor falso solo se simula
    elif whatsapp.enabled():
        ok, _ = whatsapp.allowed(v.contact_e164)
        if ok:
            whatsapp.queue(db, call, v.contact_e164, "verificacion", link_text(v.link), provider_id=p.id, cold=v.contact_source != "whatsapp")
            sent = True
    if sent:
        v.state, v.sent_at = "enviada", _now()
    s = get_settings()
    if s.didit_provider == "fake" and s.didit_fake_auto_approve:  # solo para armar y probar el flujo sin gastar verificaciones
        approve(db, v, "Prueba")


def approve(db: Session, v: ProviderVerification, name: str | None) -> None:
    """Aprobada: el tecnico recibe su sello y se liberan sus visitas en espera (se comparte la direccion)."""
    now = _now()
    p = db.get(ServiceProvider, v.provider_id)
    p.verified_at, p.verified_until = now, now + timedelta(days=30 * get_settings().didit_valid_months)
    p.verified_first_name = name or p.verified_first_name
    v.state, v.decided_at, v.link = "aprobada", now, None
    for other in db.scalars(select(ProviderVerification).where(ProviderVerification.provider_id == p.id, ProviderVerification.state.in_(PENDING))):
        other.state, other.decided_at, other.link = "aprobada", now, None  # una sola verificacion sirve para todas sus visitas en espera
    db.flush()
    for x in db.scalars(select(ProviderVerification).where(ProviderVerification.provider_id == p.id, ProviderVerification.state == "aprobada",
                                                           ProviderVerification.appointment_id.is_not(None))):
        _release(db, x)


def _release(db: Session, v: ProviderVerification) -> None:
    ap = db.get(ServiceAppointment, v.appointment_id) if v.appointment_id else None
    if ap is None or ap.status != "por_confirmar" or ap.starts_at is None:
        return
    ap.status, ap.address_shared_at = "confirmada", _now()
    req = db.get(ServiceRequest, ap.request_id)
    from . import call_results
    call_results.send_address_by_whatsapp(db, req, ap, db.get(ServiceProvider, v.provider_id), "Su verificación quedó aprobada.")  # desde aqui todo sigue por WhatsApp
    from . import email_triggers
    email_triggers.sync(db, req)


def reject(db: Session, v: ProviderVerification) -> None:
    """No pudo verificarse: la visita se cancela y se ofrece la siguiente cotizacion."""
    v.state, v.decided_at, v.link = "rechazada", _now(), None
    ap = db.get(ServiceAppointment, v.appointment_id) if v.appointment_id else None
    if ap is not None and ap.status == "por_confirmar":
        from . import call_results
        call_results._decline(db, db.get(ServiceRequest, ap.request_id), ap, "sin_verificar")


STATUS_MAP = {"Approved": "aprobada", "Declined": "rechazada", "In Review": "en_revision", "In Progress": "en_proceso", "Resubmitted": "en_proceso",
              "Awaiting User": "en_proceso", "Not Started": "enviada", "Abandoned": "enviada", "Expired": "vencida", "Kyc Expired": "vencida"}


def handle_event(db: Session, event: dict) -> str:
    """Un aviso de Didit ya firmado. Devuelve que paso (para el registro): aprobada, rechazada, repetido, desconocida..."""
    sid, vd = str(event.get("session_id") or ""), str(event.get("vendor_data") or "")
    v = db.scalar(select(ProviderVerification).where(ProviderVerification.session_id == sid)) if sid else None
    if v is None:
        from . import visit_pass
        return visit_pass.handle_face_event(db, event) or "desconocida"  # puede ser la selfie de llegada de una visita
    if vd and vd != str(v.id):
        return "desconocida"  # la sesion no es de esta verificacion
    eid = str(event.get("event_id") or "")
    if eid and v.last_event_id == eid:
        return "repetido"
    new = STATUS_MAP.get(str(event.get("status") or ""))
    if new is None:
        return "ignorado"
    if eid:
        v.last_event_id = eid
    if v.state == "aprobada" and new != "vencida":
        return "ignorado"  # un aviso viejo no quita un sello ya dado
    if new == "aprobada":
        approve(db, v, didit.first_name(event.get("decision")))
    elif new == "rechazada":
        reject(db, v)
    elif new == "vencida":
        p = db.get(ServiceProvider, v.provider_id)
        if v.state == "aprobada":
            p.verified_until = _now()  # el documento con el que se verifico vencio: hay que repetirla
        v.state = "vencida"
    else:
        if v.state not in FINAL_STATES:
            v.state = new
    if new in ("aprobada", "rechazada", "vencida"):
        from . import visit_pass
        visit_pass.on_kyc_result(db, v, new)  # si esta verificacion se pidio al llegar a una visita, cuenta como su selfie
    db.flush()
    return new


def revoke(db: Session, p: ServiceProvider) -> int:
    """Quita el sello a un tecnico y deja sus verificaciones en espera como vencidas (para repetir el proceso normal en pruebas).
    No cambia visitas ya confirmadas. Devuelve cuantas verificaciones cerro."""
    p.verified_at = p.verified_until = p.verified_first_name = None
    n = 0
    for v in db.scalars(select(ProviderVerification).where(ProviderVerification.provider_id == p.id, ProviderVerification.state.in_(PENDING + ("aprobada",)))):
        v.state, v.link = "vencida", None
        n += 1
    db.flush()
    return n


def expire_stale(db: Session, now: datetime | None = None) -> int:
    """Si el tecnico no se verifico a tiempo, la visita se cancela y la persona puede elegir otra cotizacion."""
    now = now or _now()
    limit = now - timedelta(hours=get_settings().verification_wait_hours)
    n = 0
    for v in db.scalars(select(ProviderVerification).where(ProviderVerification.state.in_(PENDING), ProviderVerification.created_at < limit)):
        reject(db, v)
        v.state = "vencida"
        n += 1
    return n


def out(db: Session, ap: ServiceAppointment) -> dict | None:
    """Lo que ve la persona de la cita: solo si esta esperando la verificacion del tecnico."""
    if not enabled() or ap.provider_kind != "tecnico":
        return None
    v = for_appointment(db, ap)
    if v is None:
        return None
    return {"state": v.state, "waiting": v.state in PENDING and ap.status == "por_confirmar", "needs_contact": v.state == "esperando_contacto",
            "share_url": share_url_for(v)}
