"""Llegada verificada: el tecnico debe estar cerca del domicilio y pasar una selfie (Didit) antes de iniciar el trabajo."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import ProviderVerification, ServiceAppointment, ServiceProvider, ServiceRequest, VisitPass
from app.services import didit, verification, visit_pass as V
from tests.test_etapa_c import Ext, _confirmada_con_pase, limpiar, usar  # noqa: F401
from tests.test_llamadas_reales import Extractor, analizada, cid, estados, evento, real  # noqa: F401
from tests.test_servicios import buscar, caso, con_direccion, equipo, pedir  # noqa: F401


def _pase(c, db, tokens, enviados):
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    token = p["url"].rsplit("/", 1)[1]
    k = c.post(f"/visit-pass/{token}/claim").json()["key"]
    req = db.get(ServiceRequest, uuid.UUID(rid))
    if req.lat is None:  # el domicilio de la prueba ya trae coordenadas; si no, se le pone una
        req.lat, req.lng = 19.4326, -99.1332
        db.commit()
    return rid, ap, token, k, db.get(ServiceRequest, uuid.UUID(rid))


def _llegada(c, token, k, lat, lng, acc=15):
    return c.post(f"/visit-pass/{token}/arrive", json={"key": k, "lat": lat, "lng": lng, "accuracy": acc})


def _firmar_cara(db, sid, status="Approved"):
    return V.handle_face_event(db, {"session_id": sid, "status": status})


def test_apagado_iniciar_es_como_siempre(real, db):
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    assert c.post(f"/visit-pass/{token}/view", json={"key": k}).json()["llegada"]["requiere_cerca"] is False
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).json()["iniciada"]


def test_cerca_del_domicilio_deja_iniciar_y_lejos_no(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_proximity_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).status_code == 409  # sin confirmar ubicacion no inicia
    lejos = _llegada(c, token, k, req.lat + 0.05, req.lng)  # ~5.5 km
    assert lejos.status_code == 422 and "domicilio" in lejos.json()["detail"]
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).status_code == 409
    sin = c.post(f"/visit-pass/{token}/arrive", json={"key": k})  # sin ubicacion
    assert sin.status_code == 422 and "ubicación" in sin.json()["detail"]
    cerca = _llegada(c, token, k, req.lat + 0.001, req.lng)  # ~110 m
    assert cerca.status_code == 200 and cerca.json()["llegada"]["cerca"] == "ok"
    r = c.post(f"/visit-pass/{token}/start", json={"key": k})
    assert r.status_code == 200 and r.json()["iniciada"]
    assert c.get(f"/service-requests/{rid}").json()["appointment"]["arrival"] == {"cerca": True, "cara": None}


def test_poca_precision_del_gps_se_perdona_hasta_un_limite(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_proximity_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    # ~700 m: fuera de 500, pero con un GPS de +-300 m (dentro de un edificio) cuenta
    assert _llegada(c, token, k, req.lat + 0.0063, req.lng, acc=300).status_code == 200


def test_domicilio_sin_ubicar_no_bloquea_pero_queda_anotado(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_proximity_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    req.lat = req.lng = None
    from app.models import Property
    if req.property_id:
        p = db.get(Property, req.property_id); p.lat = p.lng = None
    db.commit()
    assert _llegada(c, token, k, 19.0, -99.0).status_code == 200
    vp = db.scalar(select(VisitPass).where(VisitPass.appointment_id == uuid.UUID(ap["id"])))
    assert vp.near_ok and vp.near_distance_m is None


def test_selfie_con_cara_guardada_se_compara_y_aprobada_deja_iniciar(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_face_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    prov = db.get(ServiceProvider, db.get(ServiceAppointment, uuid.UUID(ap["id"])).provider_id)
    ref = ProviderVerification(provider_id=prov.id, state="aprobada", session_id="kyc-original", decided_at=datetime.now(timezone.utc))
    db.add(ref); db.commit()
    didit.FakeDidit.AUTH_CREATED.clear()
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).status_code == 409  # sin selfie no inicia
    r = _llegada(c, token, k, None, None)
    assert r.status_code == 200, r.text
    assert r.json()["verificar_url"] and r.json()["llegada"]["cara"] == "enviada"
    assert didit.FakeDidit.AUTH_CREATED == [str(ref.id)]  # se compara contra la verificacion original
    assert c.post(f"/visit-pass/{token}/arrive", json={"key": k}).json()["verificar_url"] == r.json()["verificar_url"] and len(didit.FakeDidit.AUTH_CREATED) == 1  # no se paga otra sesion
    vp = db.scalar(select(VisitPass).where(VisitPass.appointment_id == uuid.UUID(ap["id"])))
    assert verification.handle_event(db, {"session_id": vp.face_session_id, "status": "Approved"}) == "cara_aprobada"
    db.commit()
    assert c.post(f"/visit-pass/{token}/view", json={"key": k}).json()["llegada"]["cara"] == "ok"
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).json()["iniciada"]
    assert c.get(f"/service-requests/{rid}").json()["appointment"]["arrival"] == {"cerca": None, "cara": True}


def test_selfie_rechazada_da_tres_intentos_y_luego_solo_la_persona_puede_confirmar(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_face_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    prov_id = db.get(ServiceAppointment, uuid.UUID(ap["id"])).provider_id
    db.add(ProviderVerification(provider_id=prov_id, state="aprobada", session_id="kyc-original", decided_at=datetime.now(timezone.utc))); db.commit()
    for i in range(3):
        r = _llegada(c, token, k, None, None)
        assert r.status_code == 200
        vp = db.scalar(select(VisitPass).where(VisitPass.appointment_id == uuid.UUID(ap["id"])))
        assert verification.handle_event(db, {"session_id": vp.face_session_id, "status": "Declined"}) == "cara_rechazada"
        db.commit()
    assert _llegada(c, token, k, None, None).status_code == 409  # ya no quedan intentos
    assert c.post(f"/visit-pass/{token}/view", json={"key": k}).json()["llegada"]["intentos_agotados"] is True
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).status_code == 409
    assert c.post(f"/appointments/{ap['id']}/start-manual").status_code == 200  # la persona confirma la llegada: es la salida


def test_aviso_viejo_de_rechazo_no_quita_una_selfie_aprobada(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_face_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    prov_id = db.get(ServiceAppointment, uuid.UUID(ap["id"])).provider_id
    db.add(ProviderVerification(provider_id=prov_id, state="aprobada", session_id="kyc-original", decided_at=datetime.now(timezone.utc))); db.commit()
    _llegada(c, token, k, None, None)
    vp = db.scalar(select(VisitPass).where(VisitPass.appointment_id == uuid.UUID(ap["id"])))
    assert verification.handle_event(db, {"session_id": vp.face_session_id, "status": "Approved"}) == "cara_aprobada"
    assert verification.handle_event(db, {"session_id": vp.face_session_id, "status": "Declined"}) == "ignorado"
    db.commit(); db.refresh(vp)
    assert vp.face_state == "aprobada" and vp.face_attempts == 0


def test_sin_cara_guardada_se_hace_la_verificacion_completa_y_cuenta_como_selfie(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_face_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    prov_id = db.get(ServiceAppointment, uuid.UUID(ap["id"])).provider_id
    db.query(ProviderVerification).filter(ProviderVerification.provider_id == prov_id).delete(); db.commit()
    didit.FakeDidit.CREATED.clear()
    r = _llegada(c, token, k, None, None)
    assert r.status_code == 200 and r.json()["verificar_url"]
    vp = db.scalar(select(VisitPass).where(VisitPass.appointment_id == uuid.UUID(ap["id"])))
    assert vp.face_mode == "kyc" and len(didit.FakeDidit.CREATED) == 1
    v = db.scalar(select(ProviderVerification).where(ProviderVerification.session_id == vp.face_session_id))
    assert v is not None and v.contact_source == "llegada"
    assert verification.handle_event(db, {"session_id": vp.face_session_id, "vendor_data": str(v.id), "status": "Approved", "event_id": "e1"}) == "aprobada"
    db.commit(); db.refresh(vp)
    assert vp.face_state == "aprobada"
    assert db.get(ServiceProvider, prov_id).verified_until is not None  # y ya queda su cara guardada para las proximas visitas
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).json()["iniciada"]


def test_visita_de_un_tecnico_que_trajo_la_persona_no_pide_selfie(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_face_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    db.get(ServiceAppointment, uuid.UUID(ap["id"])).provider_id = None
    db.commit()
    assert c.post(f"/visit-pass/{token}/view", json={"key": k}).json()["llegada"]["cara"] == "no_requerida"
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).json()["iniciada"]


def test_la_persona_puede_confirmar_la_llegada_si_no_hay_senal_o_la_selfie_no_pasa(real, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_proximity_required", True)
    monkeypatch.setattr(get_settings(), "visit_face_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    assert c.post(f"/appointments/{ap['id']}/start-manual").status_code == 200
    assert c.get(f"/service-requests/{rid}").json()["appointment"]["started_at"]
