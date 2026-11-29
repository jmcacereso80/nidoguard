"""Cuando se escribe a la persona. Cada funcion decide UN momento y lo registra en la cola con una clave que evita repetirlo
(el mismo flujo puede pasar varias veces por el mismo estado). Nada aqui envia: eso lo hace `emails.flush` (en `tick`).

Ola 1 (servicio): solicitud recibida, cotizaciones listas, sin cotizaciones, visita confirmada, otra hora propuesta, visita rechazada,
  cita con el fabricante, recordatorio, despues de la visita, garantia con la tienda.
Ola 2 (cuenta y equipos): bienvenida, kit activado, equipos por confirmar, garantia por vencer, resumen semanal de cuidados.
Ola 3 (comercial e interno): plantillas listas para etiquetas, plan y comprobantes (cuando existan las compras); resumen diario y tope de gasto para Juan.
Privacidad: el contexto solo lleva ids y datos cortos. Nunca direccion exacta, telefono de un tecnico ni su nombre completo."""
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (AssetStatus, CareTask, EmailOutbox, EquipmentAsset, ManufacturerServiceLine, Property, ServiceAppointment, ServiceCall,
                      ServiceQuote, ServiceRequest, User, Warranty)
from . import call_policy, emails, service_contacts

MX = ZoneInfo("America/Mexico_City")
RADIO_MAX = 25


def _equipo(db: Session, req: ServiceRequest) -> str:
    if req.equipment_label:
        return req.equipment_label
    a = db.get(EquipmentAsset, req.asset_id) if req.asset_id else None
    return a.name if a else "tu equipo"


def _to_request_owner(db: Session, template: str, key: str, req: ServiceRequest, **ctx):
    return emails.queue(db, template, key, user_id=req.created_by, context={"rid": str(req.id), "equipo": _equipo(db, req), **ctx})


# ------------------------------------------------------------------ ola 1: servicio
def request_started(db: Session, req: ServiceRequest) -> None:
    zona = ", ".join(x for x in (req.zone_colony, req.zone_city) if x) if req.route == "tecnico" else ""
    _to_request_owner(db, "solicitud_recibida", f"solicitud:{req.id}", req, ruta=req.route, zona=zona)


def store_warranty(db: Session, req: ServiceRequest, asset: EquipmentAsset) -> None:
    c = service_contacts.read(asset)
    _to_request_owner(db, "garantia_tienda", f"garantia_tienda:{req.id}", req, tienda=c.get("store_name"), telefono=c.get("store_phone"), hasta=c.get("store_until"))


def sync(db: Session, req: ServiceRequest) -> None:
    """Mira el estado de la solicitud y de sus citas y registra lo que toque. Es idempotente: se puede llamar en cada paso del flujo."""
    if not emails.enabled():
        return
    if req.status == "lista":
        n = db.scalar(select(func.count()).select_from(ServiceQuote).where(ServiceQuote.request_id == req.id, ServiceQuote.declined.is_(False))) or 0
        if n:
            _to_request_owner(db, "cotizaciones_listas", f"cotizaciones:{req.id}:{req.radius_km}", req, n=n, target=req.target_quotes)
    elif req.status == "sin_respuesta" and req.route == "tecnico":
        hubo = db.scalar(select(func.count()).select_from(ServiceQuote).where(ServiceQuote.request_id == req.id)) or 0
        if not hubo:  # si todas las cotizaciones se descartaron, ya se avisó con "el técnico no pudo ir"
            _to_request_owner(db, "sin_cotizaciones", f"sin_cot:{req.id}:{req.radius_km}", req, puede_ampliar=(req.radius_km or 0) < RADIO_MAX)
    elif req.status == "sin_cita" and not emails._exists(db, f"garantia_tienda:{req.id}"):
        _to_request_owner(db, "fabricante_sin_cita", f"fab_sin_cita:{req.id}", req)
    for ap in db.scalars(select(ServiceAppointment).where(ServiceAppointment.request_id == req.id)):
        appointment(db, req, ap)


def appointment(db: Session, req: ServiceRequest, ap: ServiceAppointment) -> None:
    if ap.status == "confirmada" and ap.starts_at and not ap.registered_by_user:
        if ap.provider_kind == "fabricante":
            _to_request_owner(db, "cita_fabricante", f"cita_fab:{ap.id}", req, ap_id=str(ap.id), starts_at=ap.starts_at.isoformat(), ends_at=(ap.ends_at or ap.starts_at).isoformat(),
                              centro=ap.center_name, direccion=ap.center_address, folio=ap.folio, llevar=list(ap.bring or []))
        else:
            prop = db.get(Property, req.property_id) if req.property_id else None
            _to_request_owner(db, "visita_confirmada", f"visita:{ap.id}:{ap.starts_at.isoformat()}", req, ap_id=str(ap.id), starts_at=ap.starts_at.isoformat(),
                              ends_at=(ap.ends_at or ap.starts_at).isoformat(), quien=ap.visit_person, colonia=(prop.colony if prop else None))
    elif ap.status == "por_reprogramar" and ap.proposed_slot:
        _to_request_owner(db, "visita_reprogramar", f"reprog:{ap.id}:{ap.proposal_round}", req, propuesta=ap.proposed_slot)


def appointment_declined(db: Session, req: ServiceRequest, ap: ServiceAppointment) -> None:
    """El técnico no pudo o no quiso ir (o no contestó la confirmación). Lo llama `_decline` con la solicitud ya actualizada."""
    quedan = db.scalar(select(func.count()).select_from(ServiceQuote).where(ServiceQuote.request_id == req.id, ServiceQuote.declined.is_(False))) or 0
    _to_request_owner(db, "visita_rechazada", f"rechazada:{ap.id}", req, quedan=quedan)


# ------------------------------------------------------------------ ola 2: cuenta
def welcome(db: Session, user: User) -> None:
    emails.queue(db, "bienvenida", f"bienvenida:{user.id}", user_id=user.id)


def kit_claimed(db: Session, user: User, kit, n_tags: int) -> None:
    emails.queue(db, "kit_activado", f"kit:{kit.id}", user_id=user.id, context={"n_tags": n_tags})


# ------------------------------------------------------------------ revisiones periodicas (las corre tick)
def scan_reminders(db: Session, now: datetime) -> int:
    """Recordatorio de la visita: desde 24 h antes. Si la visita se confirmó con menos de 12 h de anticipación, ya basta con el correo de confirmación."""
    n = 0
    for ap in db.scalars(select(ServiceAppointment).where(ServiceAppointment.status == "confirmada", ServiceAppointment.starts_at.is_not(None),
                                                          ServiceAppointment.starts_at > now + timedelta(minutes=30), ServiceAppointment.starts_at <= now + timedelta(hours=24))):
        if ap.address_shared_at and ap.starts_at - ap.address_shared_at < timedelta(hours=12):
            continue
        req = db.get(ServiceRequest, ap.request_id)
        if _to_request_owner(db, "recordatorio_visita", f"recordatorio:{ap.id}:{ap.starts_at.isoformat()}", req, starts_at=ap.starts_at.isoformat(),
                             ends_at=(ap.ends_at or ap.starts_at).isoformat(), quien=ap.visit_person):
            n += 1
    return n


def scan_post_visit(db: Session, now: datetime) -> int:
    """Dos horas después de que terminó la visita (hasta 3 días): ¿cómo te fue?"""
    n = 0
    for ap in db.scalars(select(ServiceAppointment).where(ServiceAppointment.status == "confirmada", ServiceAppointment.ends_at.is_not(None),
                                                          ServiceAppointment.ends_at <= now - timedelta(hours=2), ServiceAppointment.ends_at >= now - timedelta(days=3))):
        req = db.get(ServiceRequest, ap.request_id)
        if _to_request_owner(db, "post_visita", f"postvisita:{ap.id}", req):
            n += 1
    return n


def scan_to_confirm(db: Session, now: datetime) -> int:
    """Equipos por confirmar: un correo por hogar a los 3 días y otro a los 10, no uno por equipo."""
    n = 0
    rows = db.execute(select(EquipmentAsset.organization_id, func.count(), func.min(EquipmentAsset.created_at)).where(
        EquipmentAsset.status == AssetStatus.por_confirmar).group_by(EquipmentAsset.organization_id)).all()
    for org_id, count, oldest in rows:
        edad = now - oldest
        for dias in (10, 3):
            if edad >= timedelta(days=dias):
                n += emails.queue_org(db, "por_confirmar", f"por_confirmar:{org_id}:{dias}", org_id, {"n": count, "dias": dias})
                break  # si ya pasaron 10 días, solo el de 10: no se manda además el de 3
    return n


def scan_warranties(db: Session, today: date) -> int:
    """Garantía por vencer: una vez a 30 días y otra a 7 (la de 7 solo si todavía no ha vencido)."""
    n = 0
    for w, a in db.execute(select(Warranty, EquipmentAsset).join(EquipmentAsset, EquipmentAsset.id == Warranty.asset_id).where(
            Warranty.ends_on >= today, Warranty.ends_on <= today + timedelta(days=30))):
        dias = (w.ends_on - today).days
        marca = 7 if dias <= 7 else 30
        n += emails.queue_org(db, "garantia_por_vencer", f"garantia:{w.id}:{w.ends_on.isoformat()}:{marca}", a.organization_id,
                              {"asset_id": str(a.id), "equipo": a.name, "ends_on": w.ends_on.isoformat(), "dias": dias, "proveedor": w.provider})
    return n


def scan_care_digest(db: Session, now: datetime) -> int:
    """Lunes desde las 9:00: lo que toca en los próximos 7 días, un solo correo por hogar. Sin cuidados pendientes no se manda nada."""
    t = now.astimezone(MX)
    if t.weekday() != 0 or t.hour < 9:
        return 0
    hoy = t.date()
    week = t.isocalendar()
    n = 0
    por_org: dict = {}
    for task, a in db.execute(select(CareTask, EquipmentAsset).join(EquipmentAsset, EquipmentAsset.id == CareTask.asset_id).where(
            CareTask.status == "confirmada", CareTask.next_due <= hoy + timedelta(days=7)).order_by(CareTask.next_due)):
        por_org.setdefault(a.organization_id, []).append((task, a))
    for org_id, items in por_org.items():
        atrasadas = sum(1 for t_, _ in items if t_.next_due < hoy)
        ctx = {"total": len(items), "atrasadas": atrasadas,
               "items": [{"equipo": a.name, "titulo": t_.title, "vence": t_.next_due.isoformat(), "tecnico": t_.needs_technician} for t_, a in items[:8]]}
        n += emails.queue_org(db, "resumen_cuidado", f"cuidado:{org_id}:{week.year}-{week.week:02d}", org_id, ctx)
    return n


# ------------------------------------------------------------------ interno (para Juan)
def scan_admin(db: Session, now: datetime) -> int:
    s = get_settings()
    if not s.admin_email:
        return 0
    t = now.astimezone(MX)
    n = 0
    day0 = t.replace(hour=0, minute=0, second=0, microsecond=0)
    gastado = call_policy.spent(db, since=day0)
    if gastado >= s.max_cost_per_day_usd and emails.queue(db, "tope_gasto", f"tope_gasto:{t.date()}", to_email=s.admin_email,
                                                           context={"gastado": round(gastado, 2), "tope": s.max_cost_per_day_usd}):
        n += 1
    if t.hour >= 8:
        desde = now - timedelta(hours=24)
        cuenta = lambda q: db.scalar(q) or 0
        llamadas = cuenta(select(func.count()).select_from(ServiceCall).where(ServiceCall.created_at >= desde))
        sin_resp = cuenta(select(func.count()).select_from(ServiceCall).where(ServiceCall.created_at >= desde, ServiceCall.status.in_(("sin_respuesta", "error"))))
        solicitudes = cuenta(select(func.count()).select_from(ServiceRequest).where(ServiceRequest.started_at >= desde))
        sin_cot = cuenta(select(func.count()).select_from(ServiceRequest).where(ServiceRequest.started_at >= desde, ServiceRequest.status == "sin_respuesta"))
        cotiz = cuenta(select(func.count()).select_from(ServiceQuote).where(ServiceQuote.created_at >= desde))
        costo = call_policy.spent(db, since=desde)
        lineas = cuenta(select(func.count()).select_from(ManufacturerServiceLine).where(ManufacturerServiceLine.status == "por_verificar"))
        fallidos = cuenta(select(func.count()).select_from(EmailOutbox).where(EmailOutbox.created_at >= desde, EmailOutbox.status == "fallido"))
        avisos = []
        if lineas:
            avisos.append(f"{lineas} línea{'s' if lineas != 1 else ''} de fabricante por verificar")
        if sin_cot:
            avisos.append(f"{sin_cot} solicitud{'es' if sin_cot != 1 else ''} sin ninguna cotización")
        if fallidos:
            avisos.append(f"{fallidos} correo{'s' if fallidos != 1 else ''} no se pudo{'ieron' if fallidos != 1 else ''} enviar")
        filas = [("Solicitudes nuevas", solicitudes), ("Cotizaciones recibidas", cotiz), ("Llamadas", llamadas), ("Sin respuesta o con error", sin_resp),
                 ("Costo de llamadas", f"US${costo:.2f}")]
        if emails.queue(db, "resumen_diario", f"resumen:{t.date()}", to_email=s.admin_email, context={"dia": t.date().isoformat(), "filas": filas, "avisos": avisos}):
            n += 1
    return n


def scan(db: Session, now: datetime) -> dict:
    """Todas las revisiones periódicas. Con los correos apagados no hace nada."""
    if not emails.enabled():
        return {}
    hoy = now.astimezone(MX).date()
    out = {"recordatorios": scan_reminders(db, now), "post_visita": scan_post_visit(db, now), "por_confirmar": scan_to_confirm(db, now),
           "garantias": scan_warranties(db, hoy), "cuidados": scan_care_digest(db, now), "internos": scan_admin(db, now)}
    db.commit()
    return out
