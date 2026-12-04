"""Pase de visita: la persona comparte un enlace que solo puede abrir quien lo recibe, una vez.

- Crear un pase nuevo anula el anterior. El enlace trae un token al azar; en la base solo queda su hash.
- Abrirlo (POST, nunca GET, para que la vista previa de WhatsApp no lo gaste) entrega una clave que el navegador guarda.
  Con esa clave se puede recargar; sin ella, el enlace ya no sirve para nadie mas.
- No muestra direccion, telefono ni nombre de la persona: solo lo que el tecnico necesita para empezar.
- Llegada verificada (cada parte se enciende por separado en la configuracion): antes de iniciar, el tecnico debe estar cerca del domicilio
  (la ubicacion del telefono contra la direccion de la visita) y pasar una selfie con prueba de vida que Didit compara con la de su verificacion.
  Si la persona avisa que el tecnico llego (`manual_start`), esa es la salida cuando no hay senal o la selfie no pasa.
- PIN de la visita: sea por el enlace o por el QR, el tecnico siempre escribe el PIN de 6 digitos que la persona ve en su pantalla
  ("Mostrar PIN de la visita"). Sin PIN no se abre la selfie ni se activa "Iniciar trabajo". Compartirlo con quien no esta ahi es riesgo de la persona.
"""
import base64
import hashlib
import io
import logging
import secrets
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, object_session

from ..config import get_settings
from ..models import AssetEvent, EquipmentAsset, Property, ProviderVerification, ServiceAppointment, ServiceProvider, ServiceRequest, VisitPass
from . import didit
from .providers import distance_km

log = logging.getLogger("nidoguard.visit_pass")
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
    p = VisitPass(appointment_id=ap.id, token_hash=_h(token), expires_at=_utc(fin) + timedelta(hours=GRACIA_H), pin=f"{secrets.randbelow(10**6):06d}")
    db.add(p); db.commit()
    url = f"{get_settings().app_url.rstrip('/')}/v/{token}"
    return {"url": url, "qr": _qr(url), "expires_at": p.expires_at.isoformat(), "pin": p.pin}


def current_pin(db: Session, ap: ServiceAppointment) -> dict:
    """Para la persona: el PIN del pase vigente de esta visita, para dictarselo al tecnico al llegar."""
    p = db.scalar(select(VisitPass).where(VisitPass.appointment_id == ap.id, VisitPass.revoked_at.is_(None)).order_by(VisitPass.created_at.desc()))
    if p is None or not p.pin or ap.started_at:
        raise HTTPException(404, "Esta visita no tiene un PIN vigente. Crea el enlace para el técnico.")
    return {"pin": p.pin}


def state(db: Session, ap: ServiceAppointment) -> str | None:
    """Para la persona: sin_abrir | abierto | iniciada, o None si no hay un pase vigente."""
    if ap.started_at:
        return "iniciada"
    p = db.scalar(select(VisitPass).where(VisitPass.appointment_id == ap.id, VisitPass.revoked_at.is_(None)).order_by(VisitPass.created_at.desc()))
    if p is None:
        return None
    return "abierto" if p.claimed_at else "sin_abrir"


def arrival(db: Session, ap: ServiceAppointment) -> dict | None:
    """Para la persona: si el tecnico confirmo su llegada. None si esta visita no pide esa verificacion."""
    s = get_settings()
    if not (s.visit_proximity_required or _face_applies(ap)):
        return None
    p = db.scalar(select(VisitPass).where(VisitPass.appointment_id == ap.id, VisitPass.revoked_at.is_(None)).order_by(VisitPass.created_at.desc()))
    if p is None:
        return {"cerca": None, "cara": None}
    return {"cerca": bool(p.near_ok) if s.visit_proximity_required else None, "cara": (p.face_state == "aprobada") if _face_applies(ap) else None}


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
    now = now or datetime.now(timezone.utc)
    p, ap = _authorized(db, token, key, now)
    req = db.get(ServiceRequest, ap.request_id)
    a = db.get(EquipmentAsset, req.asset_id) if req.asset_id else None
    previas = []
    if a:
        for e in db.scalars(select(AssetEvent).where(AssetEvent.asset_id == a.id, AssetEvent.type == "servicio_realizado").order_by(AssetEvent.created_at.desc()).limit(3)):
            previas.append({"servicio": (e.payload or {}).get("servicio"), "fecha": e.created_at.date().isoformat()})
    return {"equipo": req.equipment_label or (a.name if a else "Equipo"), "marca": a.brand if a else None, "modelo": a.model if a else None,
            "falla": req.symptom, "trabajo": req.scope_text, "acceso": ap.access_notes,
            "starts_at": ap.starts_at.isoformat() if ap.starts_at else None, "ends_at": ap.ends_at.isoformat() if ap.ends_at else None,
            "iniciada": ap.started_at.isoformat() if ap.started_at else None, "servicios_previos": previas, "llegada": _llegada(p, ap, now or datetime.now(timezone.utc))}


# ------------------------------------------------------------------ llegada verificada
def _face_applies(ap: ServiceAppointment) -> bool:
    """La cara se compara con la de un tecnico de NidoGuard; si la visita es de alguien que la persona trajo, no hay con que comparar."""
    if not (get_settings().visit_face_required and ap.provider_id is not None):
        return False
    db = object_session(ap)
    p = db.get(ServiceProvider, ap.provider_id) if db is not None else None
    return not (p is not None and p.source == "confianza")  # el tecnico de confianza lo trajo la persona: sin selfie


def _near_fresh(p: VisitPass, now: datetime) -> bool:
    return bool(p.near_ok and p.near_checked_at and _utc(p.near_checked_at) > now - timedelta(minutes=get_settings().visit_near_valid_min))


def _llegada(p: VisitPass, ap: ServiceAppointment, now: datetime) -> dict:
    """Lo que falta para iniciar. cerca / cara: no_requerida | pendiente | ok (cara tambien: enviada | rechazada)."""
    s = get_settings()
    cerca = "no_requerida" if not s.visit_proximity_required else ("ok" if _near_fresh(p, now) else "pendiente")
    if not _face_applies(ap):
        cara = "no_requerida"
    else:
        cara = "ok" if p.face_state == "aprobada" else (p.face_state or "pendiente")
    pin = "no_requerido" if not (s.visit_pin_required and p.pin) else ("ok" if p.pin_ok else "pendiente")
    return {"requiere_cerca": cerca != "no_requerida", "requiere_cara": cara != "no_requerida", "requiere_pin": pin != "no_requerido", "cerca": cerca, "cara": cara, "pin": pin,
            "intentos_agotados": bool(p.face_attempts >= s.visit_face_max_attempts and p.face_state != "aprobada"),
            "pin_intentos_agotados": bool(pin == "pendiente" and p.pin_attempts >= s.visit_pin_max_attempts)}


def _falta(p: VisitPass, ap: ServiceAppointment, now: datetime) -> str | None:
    ll = _llegada(p, ap, now)
    if ll["pin"] == "pendiente":
        return "Primero escribe el PIN de la visita. Te lo da quien te contrató."
    if ll["cerca"] in ("pendiente",):
        return "Primero confirma que estás en el domicilio."
    if ll["cara"] not in ("no_requerida", "ok"):
        return "Primero verifica tu identidad con una selfie."
    return None


def _reference_point(db: Session, ap: ServiceAppointment) -> tuple[float, float] | None:
    req = db.get(ServiceRequest, ap.request_id)
    if req is not None and req.lat is not None and req.lng is not None:
        return req.lat, req.lng
    prop = db.get(Property, req.property_id) if req is not None and req.property_id else None
    if prop is not None and prop.lat is not None and prop.lng is not None:
        return prop.lat, prop.lng
    return None


def _reference_verification(db: Session, provider_id) -> ProviderVerification | None:
    """La verificacion con la que se guardo la cara del tecnico: contra esa se compara la selfie de llegada."""
    return db.scalar(select(ProviderVerification).where(ProviderVerification.provider_id == provider_id, ProviderVerification.state == "aprobada",
                                                        ProviderVerification.session_id.is_not(None)).order_by(ProviderVerification.decided_at.desc()))


def _check_near(db: Session, p: VisitPass, ap: ServiceAppointment, lat: float | None, lng: float | None, accuracy: float | None, now: datetime) -> None:
    if _near_fresh(p, now):
        return
    if lat is None or lng is None or not (-90 <= lat <= 90 and -180 <= lng <= 180):
        raise HTTPException(422, "Necesitamos tu ubicación para confirmar que llegaste. Permite la ubicación en tu teléfono e inténtalo de nuevo.")
    ref = _reference_point(db, ap)
    p.near_checked_at = now
    if ref is None:
        p.near_ok, p.near_distance_m = True, None  # la direccion no se pudo ubicar en el mapa: no hay contra que comparar, se anota
        return
    d = distance_km(lat, lng, ref[0], ref[1]) * 1000
    margen = min(max(accuracy or 0, 0), 300)  # un GPS con poca precision (dentro de un edificio) se perdona hasta cierto punto
    p.near_distance_m = round(d)
    p.near_ok = d <= get_settings().visit_max_distance_m + margen
    if not p.near_ok:
        db.commit()
        raise HTTPException(422, "Parece que todavía no estás en el domicilio. Acércate y vuelve a intentarlo.")


def _start_face(db: Session, p: VisitPass, ap: ServiceAppointment, token: str, now: datetime) -> None:
    """Crea (o reutiliza) la sesion de Didit para la selfie de llegada."""
    s = get_settings()
    if p.face_state == "aprobada":
        return
    if p.face_attempts >= s.visit_face_max_attempts:
        raise HTTPException(409, "Ya no quedan intentos de verificación. Pídele a quien te contrató que confirme tu llegada.")
    if p.face_state == "enviada" and p.face_link and p.face_at and _utc(p.face_at) > now - timedelta(minutes=20):
        return  # ya tiene un enlace vigente: no se paga otra sesion
    callback = f"{s.app_url.rstrip('/')}/v/{token}"
    ref = _reference_verification(db, ap.provider_id)
    try:
        client = didit.get_didit()
        if s.didit_provider == "didit":
            falta = didit.missing_auth_config() if ref is not None else didit.missing_config()
            if falta:
                raise didit.NotConfigured("Faltan variables de Didit: " + ", ".join(falta))
        if ref is not None:
            sess, mode = client.create_auth_session(str(ref.id), callback), "auth"
        else:  # nunca se verifico con nosotros: la verificacion completa de hoy sirve como selfie de llegada y deja su cara guardada
            v = ProviderVerification(provider_id=ap.provider_id, appointment_id=ap.id, state="enviada", contact_source="llegada", sent_at=now)
            db.add(v); db.flush()
            sess, mode = client.create_session(str(v.id), callback), "kyc"
            v.session_id, v.link = sess.id, sess.url
    except Exception as e:
        log.error("visita: no se pudo crear la sesion de la selfie (%s)", type(e).__name__ + (f": {e}" if isinstance(e, didit.NotConfigured) else ""))
        raise HTTPException(503, "No pudimos abrir la verificación en este momento. Inténtalo en unos minutos.")
    p.face_session_id, p.face_link, p.face_mode, p.face_state, p.face_at = sess.id, sess.url, mode, "enviada", now
    if s.didit_provider == "fake" and s.didit_fake_auto_approve:  # solo para armar y probar el flujo sin gastar verificaciones
        p.face_state = "aprobada"


def check_pin(db: Session, token: str, key: str, pin: str, now: datetime | None = None) -> dict:
    """El tecnico escribe el PIN que la persona le dicta. Con varios fallos se bloquea: hay que crear un enlace nuevo (y trae otro PIN)."""
    now = now or datetime.now(timezone.utc)
    p, ap = _authorized(db, token, key, now)
    if ap.started_at or p.pin_ok or not p.pin or not get_settings().visit_pin_required:
        return view(db, token, key, now)
    maximo = get_settings().visit_pin_max_attempts
    if p.pin_attempts >= maximo:
        raise HTTPException(429, "Ya no quedan intentos. Pídele a quien te contrató un enlace nuevo.")
    if not secrets.compare_digest(p.pin, "".join(ch for ch in (pin or "") if ch.isdigit())):
        p.pin_attempts += 1
        db.commit()
        quedan = maximo - p.pin_attempts
        raise HTTPException(422, "Ese PIN no es correcto. " + (f"Te quedan {quedan} intentos." if quedan > 1 else "Te queda 1 intento." if quedan == 1 else "Ya no quedan intentos. Pídele a quien te contrató un enlace nuevo."))
    p.pin_ok = True
    db.commit()
    return view(db, token, key, now)


def arrive(db: Session, token: str, key: str, lat: float | None, lng: float | None, accuracy: float | None = None, now: datetime | None = None) -> dict:
    """El tecnico dice que llego: se revisa la cercania y, si hace falta, se le da el enlace de la selfie. Devuelve la visita y, si toca, `verificar_url`."""
    now = now or datetime.now(timezone.utc)
    p, ap = _authorized(db, token, key, now)
    if ap.started_at:
        return view(db, token, key, now)
    if _llegada(p, ap, now)["pin"] == "pendiente":
        raise HTTPException(409, "Primero escribe el PIN de la visita. Te lo da quien te contrató.")
    if get_settings().visit_proximity_required:
        _check_near(db, p, ap, lat, lng, accuracy, now)
    if _face_applies(ap) and p.face_state != "aprobada":
        _start_face(db, p, ap, token, now)
    db.commit()
    out = view(db, token, key, now)
    if _face_applies(ap) and p.face_state == "enviada":
        out["verificar_url"] = p.face_link
    return out


def handle_face_event(db: Session, event: dict) -> str | None:
    """Aviso de Didit de una selfie de llegada con la cara ya guardada (modo auth). None si la sesion no es de un pase."""
    sid = str(event.get("session_id") or "")
    p = db.scalar(select(VisitPass).where(VisitPass.face_session_id == sid, VisitPass.face_mode == "auth")) if sid else None
    if p is None:
        return None
    from .verification import STATUS_MAP
    new = STATUS_MAP.get(str(event.get("status") or ""))
    return _face_result(db, p, new)


def _face_result(db: Session, p: VisitPass, new: str | None) -> str:
    if p.face_state == "aprobada" or new is None:
        return "ignorado"
    now = datetime.now(timezone.utc)
    if new == "aprobada":
        p.face_state, p.face_at = "aprobada", now
    elif new in ("rechazada", "vencida"):
        p.face_state, p.face_link, p.face_at = "rechazada", None, now
        p.face_attempts += 1
    else:
        return "ignorado"  # sigue en proceso
    db.flush()
    return "cara_" + new


def on_kyc_result(db: Session, v: ProviderVerification, new: str) -> None:
    """La verificacion completa que se pidio al llegar (porque no tenia cara guardada) termino: eso cuenta como la selfie de llegada."""
    if v.contact_source != "llegada" or not v.session_id:
        return
    p = db.scalar(select(VisitPass).where(VisitPass.face_session_id == v.session_id, VisitPass.face_mode == "kyc"))
    if p is not None:
        _face_result(db, p, new)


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
        falta = _falta(p, ap, now)
        if falta:
            raise HTTPException(409, falta)
        when, offline = _when_tapped(p, tapped_at, now)
        ap.started_at = p.started_at = when
        req = db.get(ServiceRequest, ap.request_id)
        if req.asset_id:
            payload = {"solicitud": str(req.id)}
            if offline:
                payload["sin_conexion"] = True  # el telefono aviso despues: se anota que la hora es la del toque
            llegada = _llegada(p, ap, now)
            if llegada["requiere_cerca"] or llegada["requiere_cara"] or llegada["requiere_pin"]:
                payload["llegada"] = {"cerca": llegada["cerca"], "cara": llegada["cara"], "pin": llegada["pin"]}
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
