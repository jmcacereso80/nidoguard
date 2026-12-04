import uuid
from datetime import date

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import SessionLocal, get_db
from ..models import Organization, ServiceAppointment, ServiceQuote, ServiceRequest, User
from ..security import current_org, current_user
from ..services import billing, call_results
from ..services.line_finder import LineFinder, get_line_finder
from ..services.manufacturers import brand_key, lookup_in_background
from ..services import requests_flow as F
from ..services.scope import ScopeWriter, get_scope_writer
from ..services.voice import VoiceCaller, get_voice

router = APIRouter(tags=["servicios"])


class NewRequest(BaseModel):
    asset_id: uuid.UUID | None = None
    equipment_label: str | None = Field(default=None, max_length=200)
    symptom: str | None = Field(default=None, max_length=2000)
    urgency: str | None = None


class ScopeIn(BaseModel):
    scope_text: str | None = Field(default=None, min_length=5, max_length=1000)
    route: str | None = Field(default=None, pattern="^(tecnico|fabricante)$")
    urgency: str | None = Field(default=None, pattern="^(hoy|semana|sin_prisa)$")
    property_id: uuid.UUID | None = None


class StartIn(BaseModel):
    consent: bool = False
    phone: str | None = Field(default=None, max_length=30)  # solo para la ruta del fabricante
    target_quotes: int | None = None  # 1, 3 o 5; si no viene se queda en 5
    max_wait_hours: int | None = Field(default=None, ge=1, le=72)  # horas que la persona espera cotizaciones; si no viene, 24
    trusted_provider_id: uuid.UUID | None = None  # pedir la cotizacion solo a este tecnico de confianza (1 credito)


class ScheduleIn(BaseModel):
    quote_id: uuid.UUID
    slot_index: int = 0
    consent: bool = False
    share_phone: bool = False
    access_notes: str | None = Field(default=None, max_length=300)


class RespondIn(BaseModel):
    accept: bool = False
    slot_index: int | None = Field(default=None, ge=0, le=10)


class RegisterIn(BaseModel):
    date: date
    window: str = Field(pattern="^(manana|tarde)$")
    folio: str | None = Field(default=None, max_length=60)
    center_name: str | None = Field(default=None, max_length=200)
    center_address: str | None = Field(default=None, max_length=300)


class DoneIn(BaseModel):
    final_cost: float | None = Field(default=None, ge=0, le=1_000_000)
    rating: int | None = Field(default=None, ge=1, le=5)
    rating_comment: str | None = Field(default=None, max_length=300)


class RateIn(BaseModel):
    stars: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=300)


def _req(db: Session, org: Organization, request_id: uuid.UUID, advance: bool = True) -> ServiceRequest:
    r = db.scalar(select(ServiceRequest).where(ServiceRequest.id == request_id, ServiceRequest.organization_id == org.id))
    if not r:
        raise HTTPException(404, "No encontramos esa solicitud.")
    if advance:
        F.advance_fake(db, r)
        call_results.settle(db, r, get_voice())
        db.refresh(r)
    return r


def _avanzar_en_segundo_plano(request_id: uuid.UUID, org_id: uuid.UUID) -> None:
    """Corre despues de responder: la lectura no espera a las llamadas ni a los mensajes. Usa su propia sesion."""
    with SessionLocal() as db:
        r = db.scalar(select(ServiceRequest).where(ServiceRequest.id == request_id, ServiceRequest.organization_id == org_id))
        if r is None:
            return
        F.advance_fake(db, r)
        call_results.settle(db, r, get_voice())
        db.commit()


def _buscar_linea(bg: BackgroundTasks, db: Session, r: ServiceRequest, finder: LineFinder) -> None:
    """Si la solicitud va con el fabricante, busca en segundo plano la linea de servicio de la marca (una vez por marca)."""
    if r.route != "fabricante" or not r.asset_id:
        return
    from ..models import EquipmentAsset
    a = db.get(EquipmentAsset, r.asset_id)
    if a and brand_key(a.brand):
        bg.add_task(lookup_in_background, a.brand, finder)


@router.post("/service-requests", status_code=201)
def create(body: NewRequest, bg: BackgroundTasks, user: User = Depends(current_user), org: Organization = Depends(current_org),
           db: Session = Depends(get_db), writer: ScopeWriter = Depends(get_scope_writer), finder: LineFinder = Depends(get_line_finder)):
    r, _ = F.create_request(db, org, user, asset_id=body.asset_id, equipment_label=body.equipment_label,
                            symptom=body.symptom, urgency=body.urgency, writer=writer)
    _buscar_linea(bg, db, r, finder)
    return F.request_out(db, r)


@router.post("/care/{task_id}/quote-request")
def from_task(task_id: uuid.UUID, bg: BackgroundTasks, user: User = Depends(current_user), org: Organization = Depends(current_org),
              db: Session = Depends(get_db), writer: ScopeWriter = Depends(get_scope_writer), finder: LineFinder = Depends(get_line_finder)):
    r, created = F.create_request(db, org, user, care_task_id=task_id, writer=writer)
    _buscar_linea(bg, db, r, finder)
    return F.request_out(db, r)


@router.get("/service-requests")
def list_requests(org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    rows = list(db.scalars(select(ServiceRequest).where(ServiceRequest.organization_id == org.id).order_by(ServiceRequest.created_at.desc())))
    for r in rows:
        if r.status in ("buscando", "agendada"):
            F.advance_fake(db, r)
            call_results.settle(db, r, get_voice())
    return {"requests": [F.request_out(db, r, detail=False) for r in rows]}


@router.get("/service-requests/{request_id}")
def get_request(request_id: uuid.UUID, bg: BackgroundTasks, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    r = _req(db, org, request_id, advance=False)  # responde al instante con lo que hay
    bg.add_task(_avanzar_en_segundo_plano, r.id, org.id)
    return F.request_out(db, r)


@router.post("/service-requests/{request_id}/scope")
def set_scope(request_id: uuid.UUID, body: ScopeIn, bg: BackgroundTasks, org: Organization = Depends(current_org), db: Session = Depends(get_db),
              finder: LineFinder = Depends(get_line_finder)):
    r = _req(db, org, request_id, advance=False)
    if r.status != "borrador":
        raise HTTPException(409, "Esta solicitud ya está en marcha.")
    if body.scope_text:
        r.scope_text = body.scope_text.strip()
    if body.route:
        r.route = body.route
    if body.urgency:
        r.urgency = body.urgency
    if body.property_id:
        F.set_property(db, org, r, body.property_id)
    db.commit()
    _buscar_linea(bg, db, r, finder)
    return F.request_out(db, r)


class LineFeedbackIn(BaseModel):
    worked: bool


@router.post("/service-requests/{request_id}/line-feedback")
def line_feedback(request_id: uuid.UUID, body: LineFeedbackIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """La persona dice si la linea de servicio que le mostramos era la correcta. Sirve para confiar o descartar el numero."""
    from ..models import EquipmentAsset, ManufacturerServiceLine
    r = _req(db, org, request_id, advance=False)
    a = db.get(EquipmentAsset, r.asset_id) if r.asset_id else None
    line = db.scalar(select(ManufacturerServiceLine).where(ManufacturerServiceLine.brand_key == brand_key(a.brand if a else None),
                                                          ManufacturerServiceLine.status.in_(("por_verificar", "verificada")))) if a else None
    if r.route != "fabricante" or line is None:
        raise HTTPException(404, "No hay una línea de servicio para esta solicitud.")
    if r.line_feedback is not None:
        raise HTTPException(409, "Ya nos dijiste cómo te fue con esta línea. Gracias.")
    r.line_feedback = body.worked
    if body.worked:
        line.confirmed_count += 1
    else:
        line.wrong_count += 1
        if line.status == "por_verificar" and line.wrong_count >= 2 and line.wrong_count > line.confirmed_count:
            line.status = "descartada"  # varias personas dijeron que no era: deja de mostrarse hasta que alguien la revise
    db.commit()
    return F.request_out(db, r)


@router.post("/service-requests/{request_id}/ack-safety")
def ack_safety(request_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    r = _req(db, org, request_id, advance=False)
    r.safety_acknowledged = True
    db.commit()
    return F.request_out(db, r)


@router.post("/service-requests/{request_id}/start")
def start(request_id: uuid.UUID, body: StartIn, user: User = Depends(current_user), org: Organization = Depends(current_org),
          db: Session = Depends(get_db), voice: VoiceCaller = Depends(get_voice)):
    r = _req(db, org, request_id, advance=False)
    F.start(db, r, user, org, body.consent, voice, body.phone, body.target_quotes, body.max_wait_hours, body.trusted_provider_id)
    return F.request_out(db, r)


@router.post("/service-requests/{request_id}/expand")
def expand(request_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db),
           voice: VoiceCaller = Depends(get_voice)):
    r = _req(db, org, request_id, advance=False)
    F.expand(db, r, voice)
    return F.request_out(db, r)


@router.post("/service-requests/{request_id}/cancel")
def cancel(request_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db), voice: VoiceCaller = Depends(get_voice)):
    r = _req(db, org, request_id, advance=False)
    if r.status in ("terminada", "cancelada"):
        raise HTTPException(409, "Esta solicitud ya terminó.")
    r.status = "cancelada"
    billing.settle(db, r)  # lo que no se uso vuelve al saldo
    from ..models import ServiceCall
    for c in db.scalars(select(ServiceCall).where(ServiceCall.request_id == r.id, ServiceCall.status == "en_cola")):
        c.status = "cancelada"
    avisar = []
    for ap in db.scalars(select(ServiceAppointment).where(ServiceAppointment.request_id == r.id, ServiceAppointment.status.in_(["por_confirmar", "confirmada"]))):
        if ap.status == "confirmada":
            avisar.append(ap)
        ap.status = "cancelada"
    for ap in avisar:
        call_results.notify_cancellation(db, ap, voice)  # el tecnico ya habia confirmado: se le avisa
    db.commit()
    return F.request_out(db, r)


@router.get("/service-requests/{request_id}/quotes/{quote_id}")
def get_quote(request_id: uuid.UUID, quote_id: uuid.UUID, bg: BackgroundTasks, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    r = _req(db, org, request_id, advance=False)
    bg.add_task(_avanzar_en_segundo_plano, r.id, org.id)
    q = db.scalar(select(ServiceQuote).where(ServiceQuote.id == quote_id, ServiceQuote.request_id == r.id))
    if not q:
        raise HTTPException(404, "No encontramos esa cotización.")
    quotes = list(db.scalars(select(ServiceQuote).where(ServiceQuote.request_id == r.id)))
    return {"quote": F.quote_out(q, F._tags(quotes)[q.id], F.verification.trust(db, q.provider_id)), "scope_text": r.scope_text, "equipment_label": r.equipment_label}


@router.post("/service-requests/{request_id}/schedule")
def schedule(request_id: uuid.UUID, body: ScheduleIn, user: User = Depends(current_user), org: Organization = Depends(current_org),
             db: Session = Depends(get_db)):
    r = _req(db, org, request_id)
    F.schedule(db, r, user, org, body.quote_id, body.slot_index, body.consent, body.share_phone, get_voice(), body.access_notes)
    return F.request_out(db, r)


@router.post("/appointments/{appointment_id}/respond")
def respond_appointment(appointment_id: uuid.UUID, body: RespondIn, org: Organization = Depends(current_org), db: Session = Depends(get_db),
                        voice: VoiceCaller = Depends(get_voice)):
    ap = _appointment(db, org, appointment_id)
    r = db.get(ServiceRequest, ap.request_id)
    F.respond(db, r, ap, body.accept, body.slot_index, voice)
    db.commit()
    return F.request_out(db, r)


@router.post("/appointments/{appointment_id}/visit-pass")
def create_visit_pass(appointment_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """La persona crea el enlace de un solo uso para el tecnico (reemplaza al anterior)."""
    from ..services import visit_pass
    return visit_pass.create(db, _appointment(db, org, appointment_id))


@router.get("/appointments/{appointment_id}/visit-pass/pin")
def visit_pass_pin(appointment_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """La persona ve el PIN de la visita para dictarselo al tecnico cuando llegue."""
    from ..services import visit_pass
    return visit_pass.current_pin(db, _appointment(db, org, appointment_id))


@router.post("/appointments/{appointment_id}/start-manual")
def start_visit_manually(appointment_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """La persona avisa que el tecnico ya llego, por si el tecnico no tiene senal para abrir el pase."""
    from ..services import visit_pass
    ap = _appointment(db, org, appointment_id)
    visit_pass.manual_start(db, ap)
    return F.request_out(db, db.get(ServiceRequest, ap.request_id))


@router.post("/appointments/{appointment_id}/cancel")
def cancel_appointment(appointment_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db), voice: VoiceCaller = Depends(get_voice)):
    ap = _appointment(db, org, appointment_id)
    if ap.status in ("cancelada", "realizada"):
        raise HTTPException(409, "Esta cita ya no se puede cancelar.")
    estaba_confirmada = ap.status == "confirmada"
    ap.status = "cancelada"
    from ..models import ServiceCall
    for c in db.scalars(select(ServiceCall).where(ServiceCall.request_id == ap.request_id, ServiceCall.status == "en_cola",
                                                   ServiceCall.purpose.in_(("agendar", "recordatorio")))):
        c.status = "cancelada"  # que no salga una llamada de confirmacion de una visita que ya se cancelo
    if estaba_confirmada:
        call_results.notify_cancellation(db, ap, voice)  # el tecnico ya habia confirmado: se le avisa
    r = db.get(ServiceRequest, ap.request_id)
    r.status = "lista" if ap.provider_kind == "tecnico" else "sin_cita"
    r.chosen_quote_id = None
    db.commit()
    return F.request_out(db, r)


@router.post("/service-requests/{request_id}/register")
def register_appointment(request_id: uuid.UUID, body: RegisterIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """La persona agendó por su cuenta con el fabricante (p. ej. tras 'agéndala tú') y nos dice cuándo quedó."""
    from datetime import datetime, timedelta
    r = _req(db, org, request_id, advance=False)
    if r.status not in ("sin_cita", "sin_respuesta", "borrador", "lista") or r.route != "fabricante":
        raise HTTPException(409, "No se puede registrar una cita en esta solicitud.")
    hora = 16 if body.window == "tarde" else 10
    start = datetime.combine(body.date, datetime.min.time(), F.TZ).replace(hour=hora)
    db.add(ServiceAppointment(request_id=r.id, provider_kind="fabricante", location_type="centro", center_name=body.center_name,
                              center_address=body.center_address, folio=body.folio, starts_at=start, ends_at=start + timedelta(hours=3),
                              status="confirmada", registered_by_user=True))
    r.status = "agendada"
    db.commit()
    return F.request_out(db, r)


@router.post("/appointments/{appointment_id}/done")
def done(appointment_id: uuid.UUID, body: DoneIn, user: User = Depends(current_user), org: Organization = Depends(current_org),
         db: Session = Depends(get_db)):
    ap = _appointment(db, org, appointment_id)
    if ap.status != "confirmada":
        raise HTTPException(409, "Solo se puede cerrar una cita confirmada.")
    r = db.get(ServiceRequest, ap.request_id)
    F.finish(db, r, ap, user, body.final_cost, body.rating, body.rating_comment)
    return F.request_out(db, r)


@router.post("/appointments/{appointment_id}/rate")
def rate_appointment(appointment_id: uuid.UUID, body: RateIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """Califica la atencion (1 a 5 estrellas) cuando el servicio ya termino. Se puede corregir despues."""
    ap = _appointment(db, org, appointment_id)
    if ap.status != "realizada":
        raise HTTPException(409, "Podrás calificar cuando termine el servicio.")
    F.rate(ap, body.stars, body.comment)
    db.commit()
    return F.request_out(db, db.get(ServiceRequest, ap.request_id))


def _appointment(db: Session, org: Organization, appointment_id: uuid.UUID) -> ServiceAppointment:
    ap = db.scalar(select(ServiceAppointment).join(ServiceRequest, ServiceRequest.id == ServiceAppointment.request_id)
                   .where(ServiceAppointment.id == appointment_id, ServiceRequest.organization_id == org.id))
    if not ap:
        raise HTTPException(404, "No encontramos esa cita.")
    return ap
