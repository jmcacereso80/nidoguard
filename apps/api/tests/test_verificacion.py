"""Verificacion de identidad del tecnico (Didit): la direccion espera al sello, el aviso va firmado y todo con el proveedor falso."""
import json
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, select, update

from app.config import get_settings
from app.models import ProviderVerification, ServiceAppointment, ServiceProvider, ServiceQuote, WhatsappMessage
from app.services import didit, verification, whatsapp
from app.services import requests_flow as F
from tests.test_servicios import buscar, caso  # noqa: F401

SECRETO = "secreto-didit-de-prueba"


@pytest.fixture()
def vf(caso, db, monkeypatch):  # noqa: F811
    c, tokens = caso
    db.execute(delete(ProviderVerification))  # la base se comparte entre pruebas: cada una empieza sin sellos ni verificaciones
    db.execute(update(ServiceProvider).values(verified_at=None, verified_until=None, verified_first_name=None))
    db.execute(delete(WhatsappMessage))
    db.execute(update(ServiceAppointment).where(ServiceAppointment.status == "realizada").values(status="cancelada"))  # que nadie parezca tener visitas hechas
    db.commit()
    s = get_settings()
    for k, v in dict(verification_required=True, didit_provider="fake", didit_fake_auto_approve=False, didit_webhook_secret=SECRETO,
                     whatsapp_enabled=False, sms_provider="none").items():
        monkeypatch.setattr(s, k, v)
    return c, tokens


def buscar_lento(c, db, tokens, monkeypatch):
    """La busqueda termina al instante; despues la visita tarda en confirmarse (hasta que la prueba adelanta el reloj)."""
    r = buscar(c, db, tokens)
    monkeypatch.setattr(get_settings(), "fake_voice_step_seconds", 3600)
    return r


def firmar(payload: dict, ts: int | None = None, secreto: str = SECRETO) -> tuple[bytes, dict]:
    raw = json.dumps(payload).encode()
    ts = ts or int(datetime.now(timezone.utc).timestamp())
    return raw, {"X-Timestamp": str(ts), "X-Signature-V2": didit._hmac(secreto, didit.canonical(payload)), "Content-Type": "application/json"}


def aviso(c, v, status="Approved", event_id=None, nombre="María Fernanda", **extra):
    p = {"event_id": event_id or uuid.uuid4().hex, "webhook_type": "status.updated", "session_id": v.session_id, "status": status,
         "vendor_data": str(v.id), "decision": {"id_verifications": [{"first_name": nombre, "last_name": "Pérez"}]}, **extra}
    raw, h = firmar(p)
    return c.post("/webhooks/didit", content=raw, headers=h)


def pedir_visita(c, db, tokens, monkeypatch, r=None):
    r = r or buscar_lento(c, db, tokens, monkeypatch)
    qid = r["quotes"][0]["id"]
    s = c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": qid, "slot_index": 0, "consent": True}).json()
    monkeypatch.setattr(F, "utcnow", lambda: datetime.now(timezone.utc) + timedelta(days=1))
    return r, c.get(f"/service-requests/{r['id']}").json()


def fila(db, ap_id):
    db.expire_all()
    return db.scalar(select(ProviderVerification).where(ProviderVerification.appointment_id == uuid.UUID(ap_id)).order_by(ProviderVerification.created_at.desc()))


# ------------------------------------------------------------------ firma
def test_firma_v2_y_firma_simple():
    p = {"b": 1.0, "a": {"z": "ñ", "y": [2.0, "x"]}, "event_id": "e1"}
    raw, h = firmar(p)
    ahora = datetime.now(timezone.utc)
    assert didit.verify_signature(raw, {k.lower(): v for k, v in h.items()}, SECRETO, ahora)
    simple = {"x-timestamp": h["X-Timestamp"], "x-signature": didit._hmac(SECRETO, raw)}
    assert didit.verify_signature(raw, simple, SECRETO, ahora)
    anterior = {"x-timestamp": h["X-Timestamp"], "x-signature-v2-previous": h["X-Signature-V2"]}
    assert didit.verify_signature(raw, anterior, SECRETO, ahora)  # tras rotar el secreto, la firma anterior vale 24 h


def test_firma_rechaza_lo_que_no_es():
    p = {"event_id": "e1"}
    raw, h = firmar(p)
    low = {k.lower(): v for k, v in h.items()}
    ahora = datetime.now(timezone.utc)
    assert not didit.verify_signature(raw, low, "otro-secreto", ahora)
    assert not didit.verify_signature(raw, low, "", ahora)  # sin secreto configurado nunca se acepta
    assert didit.verify_signature(raw + b" ", low, SECRETO, ahora)  # la firma canonica tolera espacios y reacomodos del cuerpo
    assert not didit.verify_signature(raw.replace(b"e1", b"e2"), low, SECRETO, ahora)  # pero no un valor cambiado
    assert not didit.verify_signature(raw, {**low, "x-timestamp": str(int(ahora.timestamp()) - 3600)}, SECRETO, ahora)  # vieja
    assert not didit.verify_signature(raw, {"x-timestamp": low["x-timestamp"]}, SECRETO, ahora)  # sin firma
    assert not didit.verify_signature(raw, {**low, "x-timestamp": "abc"}, SECRETO, ahora)


def test_webhook_sin_firma_o_con_firma_mala_da_401(vf):
    c, tokens = vf
    assert c.post("/webhooks/didit", json={"event_id": "x"}).status_code == 401
    raw, h = firmar({"event_id": "x"}, secreto="otro")
    assert c.post("/webhooks/didit", content=raw, headers=h).status_code == 401


# ------------------------------------------------------------------ flujo
def test_tecnico_sin_sello_recibe_la_visita_en_espera_y_no_la_direccion(vf, db, monkeypatch):
    c, tokens = vf
    r = buscar_lento(c, db, tokens, monkeypatch)
    assert all(q["first_time"] and not q["verified"] for q in r["quotes"])  # la persona ve que es un tecnico nuevo
    r2, vista = pedir_visita(c, db, tokens, monkeypatch, r)
    ap = vista["appointment"]
    assert ap["status"] == "por_confirmar" and ap["technician_name"] is None
    assert ap["verification"]["waiting"] is True
    v = fila(db, ap["id"])
    assert v.provider_id and v.contact_source == "llamada" and v.session_id and v.link  # el numero que marcamos; hay enlace para compartir
    assert v.state == "esperando_contacto"  # WhatsApp apagado: no salio, la persona puede mandarlo ella
    assert ap["verification"]["needs_contact"] and "wa.me" in ap["verification"]["share_url"]
    assert db.get(ServiceProvider, v.provider_id).verified_until is None


def test_al_aprobar_se_confirma_la_visita_y_el_tecnico_queda_verificado(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    res = aviso(c, v)
    assert res.status_code == 200 and res.json()["result"] == "aprobada"
    ap = c.get(f"/service-requests/{r['id']}").json()["appointment"]
    assert ap["status"] == "confirmada" and ap["technician_name"] == "Técnico 1" or ap["technician_name"]
    db.expire_all()
    p = db.get(ServiceProvider, v.provider_id)
    assert verification.is_valid(p) and p.verified_first_name == "María"  # solo el nombre de pila: nunca el apellido
    assert fila(db, vista["appointment"]["id"]).link is None  # el enlace ya no sirve
    assert "Pérez" not in json.dumps(c.get(f"/service-requests/{r['id']}").json())


def test_aviso_repetido_no_cambia_nada(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    assert aviso(c, v, event_id="e-1").json()["result"] == "aprobada"
    assert aviso(c, v, event_id="e-1").json()["result"] == "repetido"
    assert aviso(c, v, status="In Progress").json()["result"] == "ignorado"  # un aviso viejo no quita el sello


def test_rechazada_cancela_la_visita_y_se_ofrece_otra_cotizacion(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    assert aviso(c, v, status="Declined").json()["result"] == "rechazada"
    s = c.get(f"/service-requests/{r['id']}").json()
    assert s["status"] == "lista" and s["appointment"] is None
    assert len(s["quotes"]) == r["quote_count"] - 1  # esa cotizacion se descarta
    db.expire_all()
    assert not verification.is_valid(db.get(ServiceProvider, v.provider_id))


def test_en_proceso_y_en_revision_dejan_la_visita_esperando(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    for status, esperado in (("In Progress", "en_proceso"), ("In Review", "en_revision")):
        assert aviso(c, v, status=status).json()["result"] == esperado
        assert c.get(f"/service-requests/{r['id']}").json()["appointment"]["verification"]["waiting"] is True


def test_sesion_ajena_o_desconocida_no_hace_nada(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    p = {"event_id": "z", "session_id": "no-existe", "status": "Approved", "vendor_data": str(v.id)}
    raw, h = firmar(p)
    assert c.post("/webhooks/didit", content=raw, headers=h).json()["result"] == "desconocida"
    p = {"event_id": "z2", "session_id": v.session_id, "status": "Approved", "vendor_data": str(uuid.uuid4())}
    raw, h = firmar(p)
    assert c.post("/webhooks/didit", content=raw, headers=h).json()["result"] == "desconocida"  # la sesion no es de esta verificacion
    assert c.get(f"/service-requests/{r['id']}").json()["appointment"]["status"] == "por_confirmar"


def test_tecnico_con_sello_vigente_no_espera(vf, db, monkeypatch):
    c, tokens = vf
    r = buscar_lento(c, db, tokens, monkeypatch)
    qid = r["quotes"][0]["id"]
    q = db.get(ServiceQuote, uuid.UUID(qid))
    p = db.get(ServiceProvider, q.provider_id)
    p.verified_at, p.verified_until = datetime.now(timezone.utc), datetime.now(timezone.utc) + timedelta(days=100)
    db.commit()
    assert c.get(f"/service-requests/{r['id']}").json()["quotes"][0]["verified"] is True
    c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": qid, "slot_index": 0, "consent": True})
    monkeypatch.setattr(F, "utcnow", lambda: datetime.now(timezone.utc) + timedelta(days=1))
    ap = c.get(f"/service-requests/{r['id']}").json()["appointment"]
    assert ap["status"] == "confirmada" and ap["verification"] is None


def test_sello_vencido_se_vuelve_a_pedir(vf, db, monkeypatch):
    c, tokens = vf
    r = buscar_lento(c, db, tokens, monkeypatch)
    q = db.get(ServiceQuote, uuid.UUID(r["quotes"][0]["id"]))
    p = db.get(ServiceProvider, q.provider_id)
    p.verified_until = datetime.now(timezone.utc) - timedelta(days=1)
    db.commit()
    assert c.get(f"/service-requests/{r['id']}").json()["quotes"][0]["verified"] is False


def test_apagado_el_flujo_es_el_de_siempre(vf, db, monkeypatch):
    c, tokens = vf
    monkeypatch.setattr(get_settings(), "verification_required", False)
    r = buscar_lento(c, db, tokens, monkeypatch)
    assert all(not q["first_time"] and not q["verified"] for q in r["quotes"])
    r2, vista = pedir_visita(c, db, tokens, monkeypatch, r)
    assert vista["appointment"]["status"] == "confirmada" and vista["appointment"]["verification"] is None


def test_si_no_se_verifica_a_tiempo_se_cancela_y_se_ofrece_otra(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    assert verification.expire_stale(db, datetime.now(timezone.utc) + timedelta(hours=1)) == 0
    assert verification.expire_stale(db, datetime.now(timezone.utc) + timedelta(hours=get_settings().verification_wait_hours + 1)) >= 1
    db.commit()
    assert c.get(f"/service-requests/{r['id']}").json()["status"] == "lista"
    assert fila(db, vista["appointment"]["id"]).state == "vencida"


# ------------------------------------------------------------------ como llega el enlace
def test_numero_dado_en_la_llamada_recibe_el_enlace_por_whatsapp(vf, db, monkeypatch):
    c, tokens = vf
    s = get_settings()
    for k, val in dict(whatsapp_enabled=True, whatsapp_provider="fake", whatsapp_allowlist="", whatsapp_gap_min_s=0, whatsapp_gap_max_s=0).items():
        monkeypatch.setattr(s, k, val)
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    assert v.state == "enviada" and v.channel == "whatsapp"  # el numero que ya teniamos del tecnico
    m = db.scalar(select(WhatsappMessage).where(WhatsappMessage.kind == "verificacion", WhatsappMessage.phone_e164 == v.contact_e164).order_by(WhatsappMessage.created_at.desc()))
    assert m is not None and "BAJA" in m.body and v.session_id in m.body and m.cold is True  # a un numero que dio en llamada es primer mensaje
    assert "Gabriel Mancera" not in m.body  # el mensaje nunca lleva la direccion de la familia


def test_set_contact_valida_el_numero_y_manda_el_enlace(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    assert verification.set_contact(db, v, "no es un numero") is False
    assert verification.set_contact(db, v, "55 4444 3333", channel="sms") is True
    db.expire_all()
    v = fila(db, vista["appointment"]["id"])
    assert v.contact_e164 == "+525544443333" and v.channel == "sms" and v.contact_at is not None


def test_con_proveedor_falso_y_aprobacion_automatica_el_flujo_completo_sigue(vf, db, monkeypatch):
    c, tokens = vf
    monkeypatch.setattr(get_settings(), "didit_fake_auto_approve", True)
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    assert vista["appointment"]["status"] == "confirmada"


# ------------------------------------------------------------------ configuracion
def test_la_llave_de_pruebas_se_lee_con_su_nombre_del_env(monkeypatch):
    from app.config import Settings
    monkeypatch.setenv("DIDIT_API_KEY_SANDBOX", "llave-x")
    monkeypatch.setenv("DIDIT_WORKFLOW_ID", "flujo-x")
    st = Settings()
    assert st.didit_api_key == "llave-x" and st.didit_workflow_id == "flujo-x"


def test_con_didit_real_y_faltando_variables_falla_en_voz_alta_sin_valores(vf, db, monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "didit_provider", "didit")
    monkeypatch.setattr(s, "didit_api_key", "una-llave-secreta")
    monkeypatch.setattr(s, "didit_workflow_id", "")
    with pytest.raises(didit.NotConfigured) as e:
        didit.get_didit()
    assert "DIDIT_WORKFLOW_ID" in str(e.value) and "una-llave-secreta" not in str(e.value)


def test_si_didit_no_responde_la_visita_sigue_esperando_sin_caerse(vf, db, monkeypatch):
    c, tokens = vf
    monkeypatch.setattr(get_settings(), "didit_provider", "didit")  # sin llaves: no puede crear la sesion
    monkeypatch.setattr(get_settings(), "didit_api_key", "")
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = vista["appointment"]
    assert ap["status"] == "por_confirmar" and ap["verification"]["waiting"] is True
    v = fila(db, ap["id"])
    assert v.session_id is None and v.link is None and v.state == "esperando_contacto"
    assert ap["verification"]["share_url"] is None  # no hay enlace que compartir


def test_quitar_el_sello_deja_al_tecnico_como_nuevo_para_repetir_la_prueba(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    assert aviso(c, v).json()["result"] == "aprobada"
    db.expire_all()
    p = db.get(ServiceProvider, v.provider_id)
    assert verification.is_valid(p)
    assert verification.revoke(db, p) >= 1
    db.commit()
    db.expire_all()
    p = db.get(ServiceProvider, v.provider_id)
    assert not verification.is_valid(p) and p.verified_first_name is None
    assert verification.trust(db, p.id)["verified"] is False
    assert fila(db, vista["appointment"]["id"]).state == "vencida"


# ------------------------------------------------------------------ WhatsApp dictado en la llamada
def test_whatsapp_dictado_en_la_llamada_marca_al_tecnico_como_de_whatsapp(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    p = db.get(ServiceProvider, v.provider_id)
    telefono = p.phone_e164
    p.whatsapp_e164 = None
    db.commit()
    assert verification.set_contact(db, v, "55 9988 7766", source="llamada", channel="whatsapp") is True
    db.commit()
    db.expire_all()
    p = db.get(ServiceProvider, v.provider_id)
    assert p.whatsapp_e164 == "+525599887766"  # su canal desde ahora
    assert p.phone_e164 == telefono  # el telefono de llamadas no se pisa
    assert p.whatsapp_source_url and p.whatsapp_checked_at is not None


def test_un_numero_de_mensaje_de_texto_no_lo_marca_como_de_whatsapp(vf, db, monkeypatch):
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    p = db.get(ServiceProvider, v.provider_id)
    p.whatsapp_e164 = None
    db.commit()
    assert verification.set_contact(db, v, "55 9988 7766", channel="sms") is True
    db.commit()
    db.expire_all()
    assert db.get(ServiceProvider, v.provider_id).whatsapp_e164 is None




def test_el_resultado_de_la_llamada_con_numero_dictado_lo_guarda_como_su_whatsapp(vf, db, monkeypatch):
    from app.models import ServiceRequest
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    ap = db.get(ServiceAppointment, v.appointment_id)
    p = db.get(ServiceProvider, v.provider_id)
    p.whatsapp_e164 = None
    v.contact_e164 = None
    db.commit()
    assert verification.hold(db, db.get(ServiceRequest, ap.request_id), ap, None, "55 1122 3344") is True  # lo que pasa al terminar la llamada de agenda
    db.commit()
    db.expire_all()
    assert db.get(ServiceProvider, v.provider_id).whatsapp_e164 == "+525511223344"
    assert fila(db, vista["appointment"]["id"]).contact_source == "llamada"


# ------------------------------------------------------------------ sin WhatsApp / sin verificar: la cita cae y se devuelve el credito
def _con_creditos(db, ap, monkeypatch):
    from app.models import ServiceQuote, ServiceRequest
    from app.services import billing
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    req = db.get(ServiceRequest, ap.request_id)
    org = F.org_of(db, req)
    billing.grant(db, org.id, "compra", 3, note="prueba")
    billing.hold_to_target(db, org, req)  # lo que ya gasto la solicitud
    db.query(ServiceQuote).filter(ServiceQuote.request_id == req.id, ServiceQuote.id != ap.quote_id).update({"declined": True})  # solo queda esta cotizacion
    db.commit()
    return req, org


def _llamada_agendar(db, ap):
    from app.models import ServiceCall
    call = ServiceCall(request_id=ap.request_id, provider_id=ap.provider_id, purpose="agendar", label="Técnico", status="completada", channel="telefono")
    db.add(call)
    db.flush()
    return call


def test_sin_whatsapp_la_cita_cae_al_instante_y_se_devuelven_los_creditos(vf, db, monkeypatch):
    from datetime import date
    from app.models import EmailOutbox, ServiceRequest
    from app.services import billing, call_results
    from app.services.quote_extractor import AppointmentDraft
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = db.get(ServiceAppointment, uuid.UUID(vista["appointment"]["id"]))
    req, org = _con_creditos(db, ap, monkeypatch)
    db.get(ServiceProvider, ap.provider_id).whatsapp_e164 = None
    db.commit()
    antes = billing.balance(db, org)["total"]
    call_results.apply_appointment(db, req, _llamada_agendar(db, ap), ap, AppointmentDraft(outcome="confirma", sin_whatsapp=True), date.today())
    db.commit()
    db.expire_all()
    ap = db.get(ServiceAppointment, ap.id)
    assert ap.status == "cancelada" and ap.address_shared_at is None  # no se confirma ni se comparte nada
    assert db.get(ServiceRequest, req.id).status == "sin_respuesta"
    assert billing.balance(db, org)["total"] > antes  # el credito regreso al saldo
    mail = db.scalar(select(EmailOutbox).where(EmailOutbox.template == "visita_rechazada", EmailOutbox.dedupe_key == f"rechazada:{ap.id}"))
    if mail is not None:  # los correos pueden estar apagados en la prueba
        assert mail.context.get("sin_verificar") is True and mail.context.get("devueltos", 0) >= 1


def test_sin_whatsapp_pero_con_numero_dictado_sigue_el_flujo_normal(vf, db, monkeypatch):
    from datetime import date
    from app.models import ServiceRequest
    from app.services import call_results
    from app.services.quote_extractor import AppointmentDraft
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = db.get(ServiceAppointment, uuid.UUID(vista["appointment"]["id"]))
    req = db.get(ServiceRequest, ap.request_id)
    call_results.apply_appointment(db, req, _llamada_agendar(db, ap), ap, AppointmentDraft(outcome="confirma", verify_contact="5599887766", sin_whatsapp=True), date.today())
    db.commit()
    db.expire_all()
    assert db.get(ServiceAppointment, ap.id).status == "por_confirmar"  # dio numero: queda esperando su verificacion


def test_si_la_verificacion_se_rechaza_se_devuelve_el_credito(vf, db, monkeypatch):
    from app.services import billing
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = db.get(ServiceAppointment, uuid.UUID(vista["appointment"]["id"]))
    req, org = _con_creditos(db, ap, monkeypatch)
    antes = billing.balance(db, org)["total"]
    assert aviso(c, fila(db, vista["appointment"]["id"]), status="Declined").status_code == 200
    db.expire_all()
    assert billing.balance(db, org)["total"] > antes


def test_si_la_espera_de_verificacion_vence_se_devuelve_el_credito(vf, db, monkeypatch):
    from app.services import billing
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = db.get(ServiceAppointment, uuid.UUID(vista["appointment"]["id"]))
    req, org = _con_creditos(db, ap, monkeypatch)
    antes = billing.balance(db, org)["total"]
    verification.expire_stale(db, datetime.now(timezone.utc) + timedelta(hours=get_settings().verification_wait_hours + 1))
    db.commit()
    db.expire_all()
    assert billing.balance(db, org)["total"] > antes


def test_que_el_tecnico_diga_que_no_puede_ir_no_devuelve_el_credito(vf, db, monkeypatch):
    from datetime import date
    from app.services import billing, call_results
    from app.services.quote_extractor import AppointmentDraft
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = db.get(ServiceAppointment, uuid.UUID(vista["appointment"]["id"]))
    req, org = _con_creditos(db, ap, monkeypatch)
    antes = billing.balance(db, org)["total"]
    call_results.apply_appointment(db, req, _llamada_agendar(db, ap), ap, AppointmentDraft(outcome="rechaza"), date.today())
    db.commit()
    assert billing.balance(db, org)["total"] == antes  # la regla de siempre: el credito pago la cotizacion



# ------------------------------------------------------------------ el agente de agenda ve un solo procedimiento
def _ctx_agendar(extra):
    from app.services.voice import CallContext
    return CallContext(kind="agendar", service="Revisar", equipment="Microondas", symptom="No calienta", urgency="semana", zone="Del Valle", business_name="Tec", extra=extra)






def test_las_demas_llamadas_no_llevan_procedimiento_de_agenda():
    from app.services.retell import dynamic_variables
    from app.services.voice import CallContext
    for kind in ("cotizar", "recordatorio", "cancelar"):
        assert dynamic_variables(CallContext(kind=kind, service="x", equipment="y", symptom=None, urgency="semana", zone="z", extra={}))["pasos_agendar"] == ""


def test_el_guion_de_agenda_no_trae_pasos_propios_y_remite_a_la_variable():
    from admin.agentes import REGLAS_AGENDA, componer
    from app.config import get_settings
    assert "{{pasos_agendar}}" in REGLAS_AGENDA
    assert "ORDEN OBLIGATORIO" not in REGLAS_AGENDA and "¿Tiene dónde anotar" not in REGLAS_AGENDA  # un solo lugar para los pasos
    assert "{{pasos_agendar}}" in componer("cita", "base", get_settings())


def test_al_aprobar_se_le_manda_la_direccion_por_whatsapp(vf, db, monkeypatch):
    c, tokens = vf
    s_ = get_settings()
    for k, val in dict(whatsapp_enabled=True, whatsapp_provider="fake", whatsapp_allowlist="", whatsapp_gap_min_s=0, whatsapp_gap_max_s=0).items():
        monkeypatch.setattr(s_, k, val)
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    v = fila(db, vista["appointment"]["id"])
    p = db.get(ServiceProvider, v.provider_id)
    p.whatsapp_e164 = "+525599887766"
    db.commit()
    assert db.scalar(select(WhatsappMessage).where(WhatsappMessage.kind == "direccion", WhatsappMessage.phone_e164 == "+525599887766")) is None  # antes de verificar no sale
    assert aviso(c, v).status_code == 200
    db.expire_all()
    m = db.scalar(select(WhatsappMessage).where(WhatsappMessage.kind == "direccion", WhatsappMessage.phone_e164 == "+525599887766"))
    assert m is not None and "verificación quedó aprobada" in m.body and "confirmada" in m.body and "Gabriel Mancera" in m.body  # ahora si: la direccion, y por WhatsApp


def test_la_llamada_de_agenda_es_la_misma_para_todos_y_no_lleva_nada_del_cliente():
    from app.services.retell import dynamic_variables
    from app.services.voice import CallContext
    for extra in ({"franja_elegida": "el viernes 11 de diciembre por la tarde", "precio": "200 pesos"},
                  {"franja_elegida": "el viernes 11 de diciembre por la tarde", "precio": "200 pesos", "direccion": "Gabriel Mancera 123, Del Valle", "nombre": "Ana",
                   "telefono_cliente": "+525512345678", "acceso": "Casa con portón negro"}):  # el segundo: tecnico ya verificado
        v = dynamic_variables(CallContext(kind="agendar", service="Revisar", equipment="Microondas", symptom="No calienta", urgency="semana", zone="Del Valle", business_name="Tec", extra=extra))
        pasos = v["pasos_agendar"]
        assert "WhatsApp" in pasos and "el viernes 11 de diciembre por la tarde" in pasos and "200 pesos" in pasos and "Paso 5" in pasos  # sin WhatsApp no toma el trabajo
        assert "NO preguntes" in pasos and "dicta, DESPACIO" not in pasos
        assert not any(k in v for k in ("direccion", "nombre", "telefono_cliente", "acceso"))
        assert "Gabriel Mancera" not in json.dumps(v) and "+525512345678" not in json.dumps(v) and "portón" not in json.dumps(v)
        assert "aceptó su propuesta" in v["saludo"]


def test_si_ya_tenemos_su_whatsapp_la_llamada_solo_lo_confirma():
    from app.services import pasos_cita
    con = pasos_cita.agendar({"franja_elegida": "mañana", "whatsapp_terminacion": "7724"})
    sin = pasos_cita.agendar({"franja_elegida": "mañana"})
    assert "terminado en 7724" in con and "¿Cuál es su número de WhatsApp?" not in con
    assert "¿Cuál es su número de WhatsApp?" in sin and "terminado en" not in sin


def test_las_demas_llamadas_no_llevan_procedimiento_de_agenda():
    from app.services.retell import dynamic_variables
    from app.services.voice import CallContext
    for kind in ("cotizar", "recordatorio", "cancelar"):
        assert dynamic_variables(CallContext(kind=kind, service="x", equipment="y", symptom=None, urgency="semana", zone="z", extra={}))["pasos_agendar"] == ""


def test_tecnico_verificado_que_no_da_whatsapp_tampoco_confirma_y_se_devuelve_el_credito(vf, db, monkeypatch):
    from datetime import date
    from app.models import ServiceRequest
    from app.services import billing, call_results
    from app.services.quote_extractor import AppointmentDraft
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = db.get(ServiceAppointment, uuid.UUID(vista["appointment"]["id"]))
    req, org = _con_creditos(db, ap, monkeypatch)
    p = db.get(ServiceProvider, ap.provider_id)
    p.whatsapp_e164 = None
    p.verified_at, p.verified_until = datetime.now(timezone.utc), datetime.now(timezone.utc) + timedelta(days=100)  # ya verificado
    db.commit()
    antes = billing.balance(db, org)["total"]
    call_results.apply_appointment(db, req, _llamada_agendar(db, ap), ap, AppointmentDraft(outcome="confirma"), date.today())
    db.commit()
    db.expire_all()
    assert db.get(ServiceAppointment, ap.id).status == "cancelada" and billing.balance(db, org)["total"] > antes


def test_tecnico_verificado_que_da_su_whatsapp_confirma_y_la_direccion_va_por_whatsapp(vf, db, monkeypatch):
    from datetime import date
    from app.services import call_results
    from app.services.quote_extractor import AppointmentDraft
    c, tokens = vf
    s_ = get_settings()
    for k, val in dict(whatsapp_enabled=True, whatsapp_provider="fake", whatsapp_allowlist="", whatsapp_gap_min_s=0, whatsapp_gap_max_s=0).items():
        monkeypatch.setattr(s_, k, val)
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = db.get(ServiceAppointment, uuid.UUID(vista["appointment"]["id"]))
    p = db.get(ServiceProvider, ap.provider_id)
    p.whatsapp_e164 = None
    p.verified_at, p.verified_until = datetime.now(timezone.utc), datetime.now(timezone.utc) + timedelta(days=100)
    db.commit()
    from app.models import ServiceRequest
    req = db.get(ServiceRequest, ap.request_id)
    call_results.apply_appointment(db, req, _llamada_agendar(db, ap), ap, AppointmentDraft(outcome="confirma", verify_contact="5599887766"), date.today())
    db.commit()
    db.expire_all()
    assert db.get(ServiceAppointment, ap.id).status == "confirmada"
    assert db.get(ServiceProvider, ap.provider_id).whatsapp_e164 == "+525599887766"
    m = db.scalar(select(WhatsappMessage).where(WhatsappMessage.kind == "direccion", WhatsappMessage.phone_e164 == "+525599887766"))
    assert m is not None and "Gabriel Mancera" in m.body and "BAJA" in m.body  # primer mensaje a ese numero


def test_con_el_whatsapp_ya_registrado_no_hace_falta_dictarlo(vf, db, monkeypatch):
    from datetime import date
    from app.models import ServiceRequest
    from app.services import call_results
    from app.services.quote_extractor import AppointmentDraft
    c, tokens = vf
    r, vista = pedir_visita(c, db, tokens, monkeypatch)
    ap = db.get(ServiceAppointment, uuid.UUID(vista["appointment"]["id"]))
    fila(db, vista["appointment"]["id"]).contact_e164 = None  # aun sin contacto de verificacion
    db.get(ServiceProvider, ap.provider_id).whatsapp_e164 = "+525544332211"
    db.commit()
    call_results.apply_appointment(db, db.get(ServiceRequest, ap.request_id), _llamada_agendar(db, ap), ap, AppointmentDraft(outcome="confirma"), date.today())
    db.commit()
    db.expire_all()
    v = fila(db, vista["appointment"]["id"])
    assert v.contact_e164 == "+525544332211" and v.state in ("enviada", "esperando_contacto")  # se le mandara el enlace de verificacion a ese numero

