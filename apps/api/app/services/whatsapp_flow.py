"""La conversacion por WhatsApp con un tecnico que publica su WhatsApp en su sitio: cotizar, agendar, recordar y cancelar.
Cada conversacion es una ServiceCall con channel='whatsapp' (asi cuentan igual para metas, cotizaciones y cierre).
El mensaje del tecnico se lee con el mismo Extractor de las llamadas: la conversacion se guarda como transcripcion.
Si WhatsApp no sale, no contesta a tiempo o dice que no, el flujo vuelve a la llamada. Si pide BAJA, nunca se le vuelve a escribir ni llamar.

Privacidad: el primer mensaje solo dice la zona; la direccion, el nombre de pila y el acceso salen en un segundo mensaje,
cuando el tecnico ya confirmo la visita."""
import logging
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import ServiceAppointment, ServiceCall, ServiceProvider, ServiceRequest, WhatsappMessage
from . import call_results, email_triggers, spoken, whatsapp, whatsapp_texts as texts
from .whatsapp_inbound import Incoming
from .quote_extractor import Extractor
from .voice import CallContext, VoiceCaller

log = logging.getLogger("nidoguard.whatsapp")
MX = ZoneInfo("America/Mexico_City")
OPEN_CALL = ("llamando", "sin_respuesta")  # sin_respuesta: todavia se acepta una respuesta tardia mientras la solicitud siga abierta
MAX_CLARIFICATIONS = 1


def _now() -> datetime:
    from .requests_flow import utcnow
    return utcnow()


def usable() -> bool:
    """WhatsApp solo se usa junto con las llamadas reales: las llamadas son el respaldo."""
    return whatsapp.enabled() and get_settings().voice == "retell"


def pick_channel(db: Session, p: ServiceProvider | None, request_id=None) -> str:
    """'whatsapp' solo si el sitio del tecnico lo publica, el numero esta permitido, el canal esta sano y no fallo ya en esta solicitud."""
    if p is None or not usable() or not p.whatsapp_e164 or p.do_not_call:
        return "telefono"
    if not whatsapp.allowed(p.whatsapp_e164)[0] or not whatsapp.healthy(db):
        return "telefono"
    if request_id is not None and db.scalar(select(ServiceCall.id).where(
            ServiceCall.request_id == request_id, ServiceCall.provider_id == p.id, ServiceCall.channel == "whatsapp",
            ServiceCall.status.in_(("sin_respuesta", "error", "omitida"))).limit(1)):
        return "telefono"  # ya intentamos por WhatsApp en esta solicitud y no funciono
    return "whatsapp"


# ------------------------------------------------------------------ empezar
def start(db: Session, call: ServiceCall, ctx: CallContext) -> bool:
    """Registra el primer mensaje de la conversacion. False si no se puede (entonces se llama)."""
    p = db.get(ServiceProvider, call.provider_id) if call.provider_id else None
    number = p.whatsapp_e164 if p else None
    if not number or p.do_not_call or not whatsapp.allowed(number)[0] or not whatsapp.healthy(db):
        call.status = "sin_respuesta"
        return False
    seed = str(call.id)
    ex = ctx.extra
    if call.purpose == "cotizar":
        kind, body = "cotizar", texts.cotizar(seed, zone=ctx.zone, service=ctx.service, equipment=ctx.equipment, symptom=ctx.symptom, extra=ex)
    elif call.purpose == "agendar":
        kind, body = "agendar", texts.agendar(seed, price=str(ex.get("precio") or ""), when=str(ex.get("franja_elegida") or "en la fecha acordada"))
    elif call.purpose == "recordatorio":
        kind, body = "recordatorio", texts.recordatorio(when=str(ex.get("franja_elegida") or "mañana"))
    elif call.purpose == "cancelar":
        kind, body = "cancelar", texts.cancelar(when=str(ex.get("franja_elegida") or "acordada"))
    else:
        call.status = "sin_respuesta"
        return False
    cold = not db.scalar(select(WhatsappMessage.id).where(WhatsappMessage.direction == "ent", WhatsappMessage.phone_e164 == number).limit(1))
    whatsapp.queue(db, call, number, kind, body, provider_id=p.id, cold=cold, delay_s=(10, 40) if cold else (8, 25))
    call.status = "llamando"
    return True


def fallback(db: Session, call: ServiceCall) -> ServiceCall:
    """La conversacion por WhatsApp no funciono: la misma tarea pasa a llamada (nueva ServiceCall por telefono, sin marcar todavia)."""
    if call.status in ("en_cola", "llamando"):
        call.status = "sin_respuesta"
    call.reply_by = None
    fb = ServiceCall(request_id=call.request_id, provider_id=call.provider_id, purpose=call.purpose, label=call.label, distance_km=call.distance_km,
                     attempt=1, channel="telefono", status="en_cola")
    db.add(fb)
    db.flush()
    return fb


def close_pending(db: Session, req: ServiceRequest, now: datetime | None = None) -> int:
    """Ya se junto la meta de cotizaciones: las conversaciones de WhatsApp que siguen esperando se cierran con cortesia.
    Si el primer mensaje ni siquiera salio, se cancela sin escribir; si ya salio, se manda un cierre amable (una sola vez)."""
    now = now or _now()
    cerradas = 0
    for c in db.scalars(select(ServiceCall).where(ServiceCall.request_id == req.id, ServiceCall.channel == "whatsapp",
                                                   ServiceCall.purpose == "cotizar", ServiceCall.status == "llamando")):
        msgs = list(db.scalars(select(WhatsappMessage).where(WhatsappMessage.call_id == c.id, WhatsappMessage.direction == "sal")))
        enviado = any(m.status == "enviado" for m in msgs)
        for m in msgs:
            if m.status == "en_cola":
                m.status, m.reason = "omitido", "ya se junto la meta"
        c.status, c.reply_by = "cancelada", None
        p = db.get(ServiceProvider, c.provider_id) if c.provider_id else None
        if enviado and p and p.whatsapp_e164 and not p.do_not_call:
            whatsapp.queue(db, c, p.whatsapp_e164, "gracias", texts.cierre(), provider_id=p.id, now=now)
        cerradas += 1
    return cerradas


# ------------------------------------------------------------------ lo que contesta el tecnico
def _count(db: Session, call: ServiceCall, kind: str) -> int:
    return db.scalar(select(func.count()).select_from(WhatsappMessage).where(WhatsappMessage.call_id == call.id, WhatsappMessage.kind == kind, WhatsappMessage.direction == "sal")) or 0


def _reply(db: Session, call: ServiceCall, number: str, kind: str, body: str, provider_id) -> None:
    whatsapp.queue(db, call, number, kind, body, provider_id=provider_id)


def _opt_out(db: Session, provs: list[ServiceProvider], number: str, voice: VoiceCaller, now: datetime) -> str:
    ids = [p.id for p in provs]
    for p in provs:
        p.do_not_call = True
    for m in db.scalars(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == number, WhatsappMessage.direction == "sal", WhatsappMessage.status == "en_cola")):
        m.status, m.reason = "omitido", "pidio BAJA"
    touched = set()
    for c in db.scalars(select(ServiceCall).where(ServiceCall.provider_id.in_(ids), ServiceCall.status.in_(("en_cola", "llamando", "sin_respuesta")))):
        req = db.get(ServiceRequest, c.request_id)
        if c.purpose == "agendar" and req.status == "agendada":
            ap = call_results._open_appointment(db, c)
            if ap:
                call_results._decline(db, req, ap)
        c.status = "rechazo"
        touched.add(req)
    db.add(WhatsappMessage(direction="sal", phone_e164=number, provider_id=ids[0], kind="baja", body=texts.baja_confirmada(), status="en_cola",
                           not_before=now + timedelta(seconds=10)))
    for req in touched:
        call_results.finalize(db, req)
        call_results.dispatch(db, req, voice)
        email_triggers.sync(db, req)
    return "baja"


def handle_inbound(db: Session, inc: Incoming, extractor: Extractor, voice: VoiceCaller, now: datetime | None = None) -> str:
    """Devuelve que se hizo. Es idempotente por id de mensaje. Solo se atiende a numeros de tecnicos con los que hablamos."""
    now = now or _now()
    if inc.id and db.scalar(select(WhatsappMessage.id).where(WhatsappMessage.external_id == inc.id)):
        return "repetido"
    from . import encargos_motor
    r = encargos_motor.handle_whatsapp(db, inc, extractor, now)
    if r:
        return f"encargo_{r}"
    provs = list(db.scalars(select(ServiceProvider).where(ServiceProvider.whatsapp_e164 == inc.number)))
    if not provs:
        return "desconocido"  # no se guarda ni se contesta: no es un tecnico nuestro
    c = db.scalar(select(ServiceCall).where(ServiceCall.provider_id.in_([p.id for p in provs]), ServiceCall.channel == "whatsapp",
                                            ServiceCall.status.in_(OPEN_CALL)).order_by(ServiceCall.created_at.desc()).limit(1))
    db.add(WhatsappMessage(direction="ent", phone_e164=inc.number, provider_id=provs[0].id, call_id=c.id if c else None, kind="entrante",
                           body=inc.text[:2000], status="recibido", external_id=inc.id))
    if texts.is_opt_out(inc.text):
        out = _opt_out(db, provs, inc.number, voice, now)
        db.commit()
        return out
    if c is None:
        db.commit()
        return "sin_conversacion"
    req = db.get(ServiceRequest, c.request_id)
    if req.status not in (("buscando", "lista", "sin_respuesta") if c.purpose == "cotizar" else ("agendada",)):  # una cotizacion tardia tambien se lee
        db.commit()
        return "solicitud_cerrada"
    whatsapp._log_line(c, "Tecnico", inc.text)
    today = now.astimezone(MX).date()
    number, pid = inc.number, c.provider_id
    try:
        if c.purpose == "cotizar":
            result = _read_quote(db, req, c, number, pid, extractor, today)
        elif c.purpose == "agendar":
            result = _read_appointment(db, req, c, number, pid, extractor, today)
        else:
            result = "ignorada"  # recordatorio / cancelar no esperan respuesta
    except Exception:
        log.exception("No se pudo leer la conversacion de WhatsApp %s (%s)", c.id, c.purpose)
        result = "error_de_lectura"
    call_results.finalize(db, req)
    call_results.dispatch(db, req, voice)
    email_triggers.sync(db, req)
    db.commit()
    return result


def _read_quote(db, req, call, number, pid, extractor, today) -> str:
    draft = extractor.quote(call.transcript or "", req.scope_text or "", today)
    if draft.outcome == "sin_precio":
        if _count(db, call, "aclarar") < MAX_CLARIFICATIONS:
            call.status, call.reply_by = "llamando", None
            _reply(db, call, number, "aclarar", texts.aclarar("cotizar"), pid)
        return "aclarando"
    q = call_results.apply_quote(db, req, call, draft, today)
    _reply(db, call, number, "gracias", texts.cotizacion_registrada() if q else texts.sin_cotizacion(), pid)
    return "cotizo" if q else call.status


def _read_appointment(db, req, call, number, pid, extractor, today) -> str:
    ap = call_results._open_appointment(db, call)
    if ap is None:
        call.status = "completada"
        return "sin_cita"
    draft = extractor.appointment(call.transcript or "", today, call_results._slot_text(ap.requested_slot))
    if draft.outcome == "sin_resultado":
        if _count(db, call, "aclarar") < MAX_CLARIFICATIONS:
            call.status, call.reply_by = "llamando", None
            _reply(db, call, number, "aclarar", texts.aclarar("agendar"), pid)
        return "aclarando"
    call_results.apply_appointment(db, req, call, ap, draft, today)
    if ap.status == "confirmada":
        ctx, _ = call_results._ctx(db, req, call)  # la direccion, el nombre de pila y el acceso salen solo ahora que ya confirmo
        x = ctx.extra
        _reply(db, call, number, "direccion", texts.direccion(
            when=spoken.when(ap.starts_at.astimezone(MX)), address=x.get("direccion"), access=x.get("acceso"), name=x.get("nombre"), phone=x.get("telefono_cliente")), pid)
        return "confirmada"
    if ap.status == "por_reprogramar":
        _reply(db, call, number, "gracias", texts.espera_cliente(), pid)
        return "propone_otra"
    _reply(db, call, number, "gracias", texts.visita_no(), pid)
    return "rechaza"


# ------------------------------------------------------------------ cada minuto
def step(db: Session, voice: VoiceCaller, now: datetime | None = None) -> dict:
    """Manda lo que toca y revisa cada conversacion: sin respuesta a tiempo, mensaje que no salio o recordatorio ya entregado."""
    out = {"mensajes": {}, "a_llamada": 0}
    if not whatsapp.enabled():
        return out
    now = now or _now()
    s = get_settings()
    out["mensajes"] = whatsapp.flush(db, now=now)
    whatsapp.alert_down(db, now)
    sano = whatsapp.healthy(db, now)
    reqs: dict = {}
    for c in db.scalars(select(ServiceCall).where(ServiceCall.channel == "whatsapp", ServiceCall.status == "llamando")):
        msgs = list(db.scalars(select(WhatsappMessage).where(WhatsappMessage.call_id == c.id, WhatsappMessage.direction == "sal").order_by(WhatsappMessage.created_at)))
        if not msgs:
            continue
        last = msgs[-1]
        stale = last.status == "en_cola" and (now - last.created_at > timedelta(minutes=s.whatsapp_queue_max_min) or not sano)
        if stale:
            last.status, last.reason = "omitido", "no pudo salir a tiempo"
        if c.purpose in ("recordatorio", "cancelar"):
            if last.status == "enviado":
                c.status = "completada"
                continue
            if last.status not in ("fallido", "omitido"):
                continue
        elif c.reply_by is None:
            if msgs[0].status not in ("fallido", "omitido"):
                continue  # todavia esta en cola
        elif c.reply_by > now:
            continue
        reqs[c.request_id] = True
        sin_aviso = c.reply_by is not None and c.reply_by <= now and (c.purpose == "cotizar")
        if sin_aviso:
            # No contesto a tiempo: se salta y se sigue con el siguiente de la fila. Si la fila se acaba y faltan cotizaciones,
            # se le vuelve a intentar por llamada (ultimo recurso, ver call_results._retries).
            c.status, c.reply_by, c.scheduled_for = "sin_respuesta", None, now
            out["saltados"] = out.get("saltados", 0) + 1
            continue
        fallback(db, c)
        out["a_llamada"] += 1
    for rid in reqs:
        req = db.get(ServiceRequest, rid)
        call_results.dispatch(db, req, voice)
    db.commit()
    return out
