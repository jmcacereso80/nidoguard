"""Pase de visita: la persona comparte un enlace que solo puede abrir quien lo recibe, una vez.

- Crear un pase nuevo anula el anterior. El enlace trae un token al azar; en la base solo queda su hash.
- Abrirlo (POST, nunca GET, para que la vista previa de WhatsApp no lo gaste) entrega una clave que el navegador guarda.
  Con esa clave se puede recargar; sin ella, el enlace ya no sirve para nadie mas.
- No muestra direccion, telefono ni nombre de la persona: solo lo que el tecnico necesita para empezar.
"""
import base64
import hashlib
import io
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import AssetEvent, EquipmentAsset, ServiceAppointment, ServiceRequest, VisitPass

GRACIA_H = 12  # el pase sirve hasta 12 h despues de que termina la ventana de la visita


def _h(x: str) -> str:
    return hashlib.sha256(x.encode()).hexdigest()


def _utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def _qr(url: str) -> str:
    import qrcode
    img = qrcode.make(url, box_size=8, border=2)
    buf = io.BytesIO(); img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def create(db: Session, ap: ServiceAppointment, now: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    if ap.status != "confirmada" or ap.provider_kind != "tecnico" or ap.location_type != "domicilio":
        raise HTTPException(409, "El pase de visita es para una visita a domicilio ya confirmada.")
    if ap.started_at:
        raise HTTPException(409, "El técnico ya inició esta visita.")
    for old in db.scalars(select(VisitPass).where(VisitPass.appointment_id == ap.id, VisitPass.revoked_at.is_(None))):
        old.revoked_at = now  # un solo enlace vigente por visita
    fin = ap.ends_at or ap.starts_at or now
    token = secrets.token_urlsafe(24)
    p = VisitPass(appointment_id=ap.id, token_hash=_h(token), expires_at=_utc(fin) + timedelta(hours=GRACIA_H))
    db.add(p); db.commit()
    url = f"{get_settings().app_url.rstrip('/')}/v/{token}"
    return {"url": url, "qr": _qr(url), "expires_at": p.expires_at.isoformat()}


def state(db: Session, ap: ServiceAppointment) -> str | None:
    """Para la persona: sin_abrir | abierto | iniciada, o None si no hay un pase vigente."""
    if ap.started_at:
        return "iniciada"
    p = db.scalar(select(VisitPass).where(VisitPass.appointment_id == ap.id, VisitPass.revoked_at.is_(None)).order_by(VisitPass.created_at.desc()))
    if p is None:
        return None
    return "abierto" if p.claimed_at else "sin_abrir"


def _get(db: Session, token: str, now: datetime) -> tuple[VisitPass, ServiceAppointment]:
    p = db.scalar(select(VisitPass).where(VisitPass.token_hash == _h(token)))
    ap = db.get(ServiceAppointment, p.appointment_id) if p else None
    if p is None or p.revoked_at or _utc(p.expires_at) < now or ap is None or ap.status != "confirmada":
        raise HTTPException(410, "Este enlace ya no sirve. Pide uno nuevo a quien te lo mandó.")
    return p, ap


def claim(db: Session, token: str, now: datetime | None = None) -> str:
    """Primera apertura: entrega la clave. Despues de eso, el enlace solo funciona con esa clave."""
    now = now or datetime.now(timezone.utc)
    p, _ = _get(db, token, now)
    if p.claimed_at:
        raise HTTPException(409, "Este enlace ya fue abierto. Pide uno nuevo a quien te lo mandó.")
    key = secrets.token_urlsafe(24)
    p.claim_hash, p.claimed_at = _h(key), now
    db.commit()
    return key


def _authorized(db: Session, token: str, key: str, now: datetime) -> tuple[VisitPass, ServiceAppointment]:
    p, ap = _get(db, token, now)
    if not p.claim_hash or not secrets.compare_digest(p.claim_hash, _h(key or "")):
        raise HTTPException(403, "Este enlace ya fue abierto en otro teléfono.")
    return p, ap


def view(db: Session, token: str, key: str, now: datetime | None = None) -> dict:
    p, ap = _authorized(db, token, key, now or datetime.now(timezone.utc))
    req = db.get(ServiceRequest, ap.request_id)
    a = db.get(EquipmentAsset, req.asset_id) if req.asset_id else None
    previas = []
    if a:
        for e in db.scalars(select(AssetEvent).where(AssetEvent.asset_id == a.id, AssetEvent.type == "servicio_realizado").order_by(AssetEvent.created_at.desc()).limit(3)):
            previas.append({"servicio": (e.payload or {}).get("servicio"), "fecha": e.created_at.date().isoformat()})
    return {"equipo": req.equipment_label or (a.name if a else "Equipo"), "marca": a.brand if a else None, "modelo": a.model if a else None,
            "falla": req.symptom, "trabajo": req.scope_text, "acceso": ap.access_notes,
            "starts_at": ap.starts_at.isoformat() if ap.starts_at else None, "ends_at": ap.ends_at.isoformat() if ap.ends_at else None,
            "iniciada": ap.started_at.isoformat() if ap.started_at else None, "servicios_previos": previas}


def _when_tapped(p: VisitPass, tapped: datetime | None, now: datetime) -> tuple[datetime, bool]:
    """Sin senal el tecnico toca "Iniciar" y el telefono avisa despues: cuenta la hora del toque. Nunca en el futuro ni antes de que abriera el pase."""
    if tapped is None:
        return now, False
    t = _utc(tapped)
    if t > now:
        return now, False
    if p.claimed_at and t < _utc(p.claimed_at):
        return now, False
    return t, (now - t) > timedelta(minutes=2)


def start(db: Session, token: str, key: str, now: datetime | None = None, tapped_at: datetime | None = None) -> dict:
    now = now or datetime.now(timezone.utc)
    p, ap = _authorized(db, token, key, now)
    if not ap.started_at:
        when, offline = _when_tapped(p, tapped_at, now)
        ap.started_at = p.started_at = when
        req = db.get(ServiceRequest, ap.request_id)
        if req.asset_id:
            payload = {"solicitud": str(req.id)}
            if offline:
                payload["sin_conexion"] = True  # el telefono aviso despues: se anota que la hora es la del toque
            db.add(AssetEvent(asset_id=req.asset_id, organization_id=req.organization_id, type="visita_iniciada", payload=payload))
        db.commit()
    return view(db, token, key, now)


def manual_start(db: Session, ap: ServiceAppointment, now: datetime | None = None) -> None:
    """La persona avisa que el tecnico ya llego (sin senal, o sin abrir el pase). Se anota como inicio manual."""
    now = now or datetime.now(timezone.utc)
    if ap.status != "confirmada" or ap.provider_kind != "tecnico" or ap.location_type != "domicilio":
        raise HTTPException(409, "Solo una visita a domicilio confirmada se puede iniciar.")
    if ap.started_at:
        raise HTTPException(409, "Esta visita ya se inició.")
    ap.started_at = now
    p = db.scalar(select(VisitPass).where(VisitPass.appointment_id == ap.id, VisitPass.revoked_at.is_(None)).order_by(VisitPass.created_at.desc()))
    if p:
        p.started_at = now
    req = db.get(ServiceRequest, ap.request_id)
    if req.asset_id:
        db.add(AssetEvent(asset_id=req.asset_id, organization_id=req.organization_id, type="visita_iniciada", payload={"solicitud": str(req.id), "manual": True}))
    db.commit()
