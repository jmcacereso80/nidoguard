"""Evento de calendario (.ics) que va adjunto al correo de visita o cita confirmada. Se arma al enviar, desde la cita: la direccion es la
de la propia persona y solo viaja en el archivo hacia ella; el cuerpo del correo nunca la lleva."""
from sqlalchemy.orm import Session

from ..models import Property, ServiceAppointment, ServiceQuote, ServiceRequest
from ..routers.calendar import build_ics
from .email_sender import Attachment


def event_for(db: Session, ap: ServiceAppointment) -> dict:
    req = db.get(ServiceRequest, ap.request_id)
    equipo = req.equipment_label or "tu equipo"
    fab = ap.provider_kind == "fabricante"
    if fab:
        lugar = ", ".join(x for x in (ap.center_name, ap.center_address) if x) or None
    else:
        prop = db.get(Property, req.property_id) if req.property_id else None
        lugar = prop.address if prop else None
    L = [f"Servicio: {req.scope_text}"] if req.scope_text else []
    if ap.visit_person and not fab:
        L.append(f"Irá: {ap.visit_person}")
    if ap.folio:
        L.append(f"Folio: {ap.folio}")
    if ap.bring:
        L.append("Lleva: " + ", ".join(ap.bring))
    if ap.access_notes and not fab:
        L.append(f"Acceso: {ap.access_notes}")
    q = db.get(ServiceQuote, ap.quote_id) if ap.quote_id else None
    if q and q.price_min is not None and not fab:
        precio = f"${q.price_min:,.0f}" if q.price_max in (None, q.price_min) else f"${q.price_min:,.0f} a ${q.price_max:,.0f}"
        L.append(f"Precio acordado por teléfono: {precio} MXN. Puede cambiar cuando revise el equipo. El servicio se paga directo al técnico.")
    end = ap.ends_at or ap.starts_at
    return {"title": f"{'Cita con el fabricante' if fab else 'Visita del técnico'}: {equipo}", "start": ap.starts_at.isoformat(), "end": end.isoformat(),
            "location": lugar, "details": "\n".join(L)}


def attachment(db: Session, ap: ServiceAppointment) -> Attachment:
    return Attachment("nidoguard-visita.ics", build_ics(event_for(db, ap)).encode("utf-8"), "text/calendar")
