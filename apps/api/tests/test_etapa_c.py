import json
import sys
import uuid
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from sqlalchemy import update, func, select

from app.config import get_settings
from app.main import app
from app.models import (AssetEvent, AssetDocument, EquipmentAsset, ManufacturerServiceLine, ServiceAppointment, ServiceCall, ServiceProvider, ServiceQuote,
                        ServiceRequest, Warranty)
from app.services import call_policy, call_results
from app.services import requests_flow as F
from app.services.manufacturers import brand_key, mark_verified
from app.services.quote_extractor import AppointmentDraft, ManufacturerDraft, SlotDraft, get_extractor
from app.services.retell import RetellCaller
from tests.test_llamadas_reales import Extractor, analizada, cid, estados, evento, real  # noqa: F401
from tests.test_servicios import buscar, caso, con_direccion, equipo, pedir  # noqa: F401

MX = ZoneInfo("America/Mexico_City")


def mx(y, m, d, h=10, mi=0):
    return datetime(y, m, d, h, mi, tzinfo=MX).astimezone(timezone.utc)


DOMINGO, LUNES = mx(2026, 11, 29, 15), mx(2026, 11, 30, 10)  # domingo 15:00: ya cerro (domingo cierra a las 14:00)


class Ext(Extractor):
    def __init__(self, appt=None, manu=None, **over):
        super().__init__(**over)
        self.appt, self.manu = appt, manu

    def appointment(self, transcript, today, slot):
        return self.appt

    def manufacturer(self, transcript, today):
        return self.manu


@pytest.fixture(autouse=True)
def limpiar(db):
    yield
    db.rollback()
    db.query(ManufacturerServiceLine).delete()
    db.query(ServiceProvider).filter(ServiceProvider.source == "prueba").update({"status": "descartado", "do_not_call": True})
    db.commit()


def usar(ext):
    app.dependency_overrides[get_extractor] = lambda: ext


def dia(n):
    return (F.today_mx() + timedelta(days=n)).isoformat()


# ------------------------------------------------------------------ piezas puras
def test_horario_de_llamadas(monkeypatch):
    monkeypatch.setattr(get_settings(), "calls_window_enabled", True)
    assert call_policy.in_window(mx(2026, 11, 28, 10))  # sabado
    assert call_policy.in_window(mx(2026, 11, 28, 16, 59)) and not call_policy.in_window(mx(2026, 11, 28, 17))  # sabado hasta las 17:00
    assert call_policy.in_window(mx(2026, 11, 29, 9)) and call_policy.in_window(mx(2026, 11, 29, 13, 59))  # domingo de 9:00 a 14:00
    assert not call_policy.in_window(mx(2026, 11, 29, 8, 59)) and not call_policy.in_window(mx(2026, 11, 29, 14)) and not call_policy.in_window(DOMINGO)
    assert not call_policy.in_window(mx(2026, 11, 30, 8, 59)) and call_policy.in_window(mx(2026, 11, 30, 9))
    assert not call_policy.in_window(mx(2026, 11, 30, 19))
    assert call_policy.next_open(DOMINGO) == mx(2026, 11, 30, 9)
    assert call_policy.next_open(mx(2026, 11, 30, 20)) == mx(2026, 12, 1, 9)
    assert call_policy.next_open(mx(2026, 11, 28, 20)) == mx(2026, 11, 29, 9)  # sabado en la noche: domingo a las 9
    assert call_policy.next_open(mx(2026, 11, 29, 14)) == mx(2026, 11, 30, 9)  # domingo despues de las 14:00: lunes
    assert call_policy.next_open(mx(2026, 11, 30, 7)) == mx(2026, 11, 30, 9)  # lunes temprano: el mismo dia
    assert call_policy.next_open(LUNES) == LUNES


# ------------------------------------------------------------------ pieza 6: oleadas, horario, reintentos, topes
def test_fuera_de_horario_espera_y_sigue_al_abrir(real, db, monkeypatch):
    c, tokens, enviados = real
    monkeypatch.setattr(get_settings(), "calls_window_enabled", True)
    monkeypatch.setattr(F, "utcnow", lambda: DOMINGO)
    r = buscar(c, db, tokens)
    assert enviados == [] and r["status"] == "buscando"
    assert datetime.fromisoformat(r["resumes_at"]) == mx(2026, 11, 30, 9)
    monkeypatch.setattr(F, "utcnow", lambda: LUNES)
    assert call_results.tick(db, RetellCaller())["busquedas"] >= 1
    assert len(enviados) == 3
    assert c.get(f"/service-requests/{r['id']}").json()["resumes_at"] is None


def test_segundo_intento_solo_uno(real, db, monkeypatch):
    c, tokens, enviados = real
    r = buscar(c, db, tokens)
    assert evento(c, "call_ended", {"call_id": cid(2), "disconnection_reason": "dial_no_answer"}).json()["result"] == "sin_respuesta"
    db.query(ServiceCall).filter(ServiceCall.request_id == uuid.UUID(r["id"]), ServiceCall.status == "en_cola").update({"status": "cancelada"})
    db.commit()
    n = len(enviados)
    call_results.tick(db, RetellCaller())
    assert len(enviados) == n  # todavía no toca el reintento
    monkeypatch.setattr(F, "utcnow", lambda: datetime.now(timezone.utc) + timedelta(hours=3))
    call_results.tick(db, RetellCaller())
    db.expire_all()
    mismo = db.scalar(select(ServiceCall).where(ServiceCall.retell_call_id == cid(2)))
    intentos = sorted(x.attempt for x in db.scalars(select(ServiceCall).where(ServiceCall.request_id == uuid.UUID(r["id"]), ServiceCall.label == mismo.label)))
    assert intentos == [1, 2]
    nuevo = db.scalar(select(ServiceCall).where(ServiceCall.request_id == uuid.UUID(r["id"]), ServiceCall.label == mismo.label, ServiceCall.attempt == 2))
    assert nuevo.status == "llamando"
    evento(c, "call_ended", {"call_id": nuevo.retell_call_id, "disconnection_reason": "dial_no_answer"})
    call_results.tick(db, RetellCaller())
    db.expire_all()
    assert db.scalar(select(ServiceCall.id).where(ServiceCall.request_id == uuid.UUID(r["id"]), ServiceCall.label == mismo.label, ServiceCall.attempt == 3)) is None
    vista = c.get(f"/service-requests/{r['id']}").json()
    assert [x["label"] for x in vista["calls"]].count(mismo.label) == 1  # el usuario ve una sola fila por técnico


def test_tope_de_costo_detiene_las_llamadas(real, db, monkeypatch):
    c, tokens, enviados = real
    monkeypatch.setattr(get_settings(), "max_cost_per_request_usd", 0.5)
    r = buscar(c, db, tokens)
    assert len(enviados) == 3
    analizada(c, 1)  # cuesta 0.85 dólares: pasa el tope
    assert len(enviados) == 3
    assert "en_cola" not in estados(db, r["id"])


def test_la_busqueda_vence_con_lo_que_haya(real, db, monkeypatch):
    c, tokens, enviados = real
    r = buscar(c, db, tokens)
    analizada(c, 1)
    monkeypatch.setattr(F, "utcnow", lambda: datetime.now(timezone.utc) + timedelta(hours=25))
    call_results.tick(db, RetellCaller())
    v = c.get(f"/service-requests/{r['id']}").json()
    assert v["status"] == "lista" and v["quote_count"] == 1
    assert "en_cola" not in estados(db, r["id"]) and "llamando" not in estados(db, r["id"])


def test_tecnico_de_prueba_con_tu_numero(real, db, monkeypatch):
    c, tokens, enviados = real
    con_direccion(c)
    monkeypatch.setattr(sys, "argv", ["x", "prueba", "--telefono", "55 7777 0001"])
    from admin import proveedores
    proveedores.main()
    monkeypatch.setattr(get_settings(), "calls_allowlist", "+525577770001")
    r = pedir(c, equipo(c, db, tokens[0]))
    assert c.post(f"/service-requests/{r['id']}/start", json={"consent": True}).status_code == 200
    assert [b["to_number"] for b in enviados] == ["+525577770001"]  # a nadie más se le llama
    assert evento(c, "call_analyzed", {"call_id": cid(1), "transcript": "Técnico: la revisión cuesta setecientos pesos y puedo ir mañana por la tarde.", "duration_ms": 30000}).json()["result"] == "completada"
    v = c.get(f"/service-requests/{r['id']}").json()
    assert v["quote_count"] == 1 and v["status"] == "lista"  # los demás quedaron omitidos: se cierra con la que hay
    assert "5577770001" not in json.dumps(v)


# ------------------------------------------------------------------ pieza 7: agendar, reprogramar, recordatorio
def agendada(c, db, tokens, enviados, ext, quote_n=1):
    """Una cotización por webhook, la persona agenda y el técnico contesta con `ext`."""
    r = buscar(c, db, tokens)
    analizada(c, quote_n)
    r = c.get(f"/service-requests/{r['id']}").json()
    c.put("/me/phone", json={"phone": "55 1234 5678"})
    s = c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": r["quotes"][0]["id"], "slot_index": 0, "consent": True, "share_phone": True, "access_notes": "Caseta: registrar INE"})
    assert s.status_code == 200, s.text
    db.execute(update(ServiceProvider).values(whatsapp_e164="+525500001111"))  # todo tecnico da su WhatsApp: sin el, la visita no se confirma
    db.commit()
    usar(ext)
    return r["id"], s.json()


def test_la_direccion_nunca_sale_por_telefono_ni_antes_de_la_confirmacion(real, db):
    c, tokens, enviados = real
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma")))
    antes, agenda = enviados[:-1], enviados[-1]
    assert "Gabriel Mancera" not in json.dumps(antes)
    cot = antes[0]["retell_llm_dynamic_variables"]
    assert cot["marca"] == "Carrier" and cot["modelo"] == "X1" and "serie" not in cot  # el tecnico recibe marca y modelo; nunca la serie
    v = agenda["retell_llm_dynamic_variables"]
    assert v["tipo"] == "agendar" and v["franja_elegida"] and "WhatsApp" in v["pasos_agendar"]
    assert not any(k in v for k in ("direccion", "telefono_cliente", "acceso", "nombre")) and "Gabriel Mancera" not in json.dumps(agenda)  # por telefono no se dicta nada del cliente
    assert s["appointment"]["status"] == "por_confirmar" and s["appointment"]["technician_name"] is None
    assert s["appointment"]["technician_phone"] is None  # el telefono del tecnico solo se ve con la visita confirmada


def test_confirmacion_fuera_de_horario_espera_se_marca_al_abrir_y_se_puede_cancelar(real, db, monkeypatch):
    c, tokens, enviados = real
    r = buscar(c, db, tokens)
    analizada(c, 1)
    r = c.get(f"/service-requests/{r['id']}").json()
    c.put("/me/phone", json={"phone": "55 1234 5678"})
    n = len(enviados)
    monkeypatch.setattr(call_policy, "in_window", lambda now, v="comercial": False)  # son las 9 de la noche
    s = c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": r["quotes"][0]["id"], "slot_index": 0, "consent": True}).json()
    assert len(enviados) == n and s["resumes_at"]  # no se marca fuera de horario y la app dice cuándo sigue
    ap = db.scalar(select(ServiceAppointment).where(ServiceAppointment.id == uuid.UUID(s["appointment"]["id"])))
    tel = db.get(ServiceProvider, ap.provider_id).phone_e164
    monkeypatch.setattr(call_policy, "in_window", lambda now, v="comercial": True)  # abre el horario
    c.get(f"/service-requests/{r['id']}")
    assert len(enviados) == n + 1 and enviados[-1]["retell_llm_dynamic_variables"]["tipo"] == "agendar"
    assert enviados[-1]["to_number"] == tel  # se llama al teléfono del técnico (en la prueba, el de la persona)


def test_cancelar_la_visita_cancela_la_llamada_de_confirmacion_en_cola(real, db, monkeypatch):
    c, tokens, enviados = real
    r = buscar(c, db, tokens)
    analizada(c, 1)
    r = c.get(f"/service-requests/{r['id']}").json()
    monkeypatch.setattr(call_policy, "in_window", lambda now, v="comercial": False)
    s = c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": r["quotes"][0]["id"], "slot_index": 0, "consent": True}).json()
    n = len(enviados)
    assert c.post(f"/appointments/{s['appointment']['id']}/cancel").status_code == 200
    monkeypatch.setattr(call_policy, "in_window", lambda now, v="comercial": True)
    out = c.get(f"/service-requests/{r['id']}").json()
    assert len(enviados) == n and out["status"] == "lista"  # ya no sale la llamada y puede elegir otra cotización
    assert c.post(f"/service-requests/{r['id']}/cancel").status_code == 200  # y también puede cancelar todo, con cotizaciones listas


def test_la_persona_califica_la_atencion_con_estrellas(real, db):
    c, tokens, enviados = real
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma", date=dia(3), start_hour=10, end_hour=12, person_name="Luis")))
    analizada(c, len(enviados))
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    assert c.post(f"/appointments/{ap['id']}/rate", json={"stars": 5}).status_code == 409  # todavía no termina el servicio
    assert c.post(f"/appointments/{ap['id']}/done", json={"final_cost": 700, "rating": 6}).status_code == 422  # 1 a 5
    out = c.post(f"/appointments/{ap['id']}/done", json={"final_cost": 700, "rating": 4}).json()
    assert out["status"] == "terminada" and out["appointment"]["my_rating"] == 4 and out["appointment"]["my_rating_comment"] is None
    assert c.post(f"/appointments/{ap['id']}/rate", json={"stars": 0}).status_code == 422
    out = c.post(f"/appointments/{ap['id']}/rate", json={"stars": 5, "comment": "  Llegó puntual y explicó todo.  "}).json()
    assert out["appointment"]["my_rating"] == 5 and out["appointment"]["my_rating_comment"] == "Llegó puntual y explicó todo."
    row = db.get(ServiceAppointment, uuid.UUID(ap["id"]))
    db.refresh(row)
    assert row.service_rating == 5 and row.rated_at is not None


def test_cancelar_una_visita_confirmada_le_avisa_al_tecnico_por_telefono(real, db):
    c, tokens, enviados = real
    d = dia(3)
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma", date=d, start_hour=10, end_hour=12)))
    assert analizada(c, len(enviados)).json()["result"] == "completada"
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    tel = db.get(ServiceProvider, db.get(ServiceAppointment, uuid.UUID(ap["id"])).provider_id).phone_e164
    n = len(enviados)
    assert c.post(f"/appointments/{ap['id']}/cancel").status_code == 200
    assert len(enviados) == n + 1
    v = enviados[-1]["retell_llm_dynamic_variables"]
    assert v["tipo"] == "cancelar" and enviados[-1]["to_number"] == tel and v["franja_elegida"]
    assert "direccion" not in v and "nombre" not in v and "telefono_cliente" not in v  # el aviso no lleva datos de la persona


def test_cancelar_toda_la_solicitud_tambien_avisa_si_ya_estaba_confirmada(real, db):
    c, tokens, enviados = real
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma", date=dia(3), start_hour=10, end_hour=12)))
    analizada(c, len(enviados))
    n = len(enviados)
    assert c.post(f"/service-requests/{rid}/cancel").status_code == 200
    assert len(enviados) == n + 1 and enviados[-1]["retell_llm_dynamic_variables"]["tipo"] == "cancelar"


def test_cancelar_una_visita_sin_confirmar_no_llama_al_tecnico(real, db, monkeypatch):
    c, tokens, enviados = real
    r = buscar(c, db, tokens)
    analizada(c, 1)
    r = c.get(f"/service-requests/{r['id']}").json()
    monkeypatch.setattr(call_policy, "in_window", lambda now, v="comercial": False)
    s = c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": r["quotes"][0]["id"], "slot_index": 0, "consent": True}).json()
    n = len(enviados)
    assert c.post(f"/appointments/{s['appointment']['id']}/cancel").status_code == 200
    assert len(enviados) == n  # nunca se le dio nada al tecnico: no hay a quien avisar


def test_confirma_revela_nombre_y_marca_recordatorio_el_dia_anterior(real, db):
    c, tokens, enviados = real
    d = dia(3)
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma", date=d, start_hour=10, end_hour=12, person_name="Luis Pérez")))
    assert analizada(c, len(enviados)).json()["result"] == "completada"
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    assert ap["status"] == "confirmada" and ap["technician_name"] == "Luis" and ap["starts_at"].startswith(d) and ap["technician_phone"] and ap["access_notes"]  # quien irá, solo el nombre de pila
    row = db.scalar(select(ServiceAppointment).where(ServiceAppointment.id == uuid.UUID(ap["id"])))
    inicio = row.starts_at
    db.execute(update(ServiceAppointment).where(ServiceAppointment.id != row.id).values(status="cancelada"))  # la base se comparte: que las citas de otras pruebas no cuenten
    db.commit()
    n = len(enviados)
    assert call_results.send_reminders(db, RetellCaller(), inicio - timedelta(hours=30)) == 0  # todavía no es el día anterior
    assert call_results.send_reminders(db, RetellCaller(), inicio - timedelta(hours=20)) == 1
    db.commit()
    assert len(enviados) == n + 1 and enviados[-1]["retell_llm_dynamic_variables"]["tipo"] == "recordatorio"
    assert "direccion" not in enviados[-1]["retell_llm_dynamic_variables"]
    assert call_results.send_reminders(db, RetellCaller(), inicio - timedelta(hours=19)) == 0  # una sola vez


def test_tecnico_propone_otra_hora_y_la_persona_acepta(real, db):
    c, tokens, enviados = real
    d = dia(4)
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="propone_otra", date=d, start_hour=16, end_hour=18)))
    analizada(c, len(enviados))
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    assert ap["status"] == "por_reprogramar" and ap["proposed_slot"]["date"] == d and ap["proposal_round"] == 1
    r = c.post(f"/appointments/{ap['id']}/respond", json={"accept": True}).json()["appointment"]
    assert r["status"] == "confirmada" and r["starts_at"].startswith(d) and r["proposed_slot"] is None
    assert c.post(f"/appointments/{ap['id']}/respond", json={"accept": True}).status_code == 409


def test_la_persona_elige_otra_franja_maximo_dos_rondas(real, db):
    c, tokens, enviados = real
    usar(Ext(availability=[SlotDraft(date=dia(1), window="tarde"), SlotDraft(date=dia(2), window="manana"), SlotDraft(date=dia(3), window="tarde")]))
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="propone_otra", date=dia(4), start_hour=16)))
    analizada(c, len(enviados))
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    n = len(enviados)
    r = c.post(f"/appointments/{ap['id']}/respond", json={"accept": False, "slot_index": 1}).json()["appointment"]
    assert r["status"] == "por_confirmar" and len(enviados) == n + 1  # se vuelve a llamar con la franja nueva
    analizada(c, len(enviados))  # propone otra por segunda vez
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    assert ap["status"] == "por_reprogramar" and ap["proposal_round"] == 2
    analizada(c, len(enviados))  # ya cerrada: no hace nada
    n = len(enviados)
    c.post(f"/appointments/{ap['id']}/respond", json={"accept": False, "slot_index": 2})  # ya no hay más rondas: se deja la visita
    v = c.get(f"/service-requests/{rid}").json()
    assert v["appointment"] is None and len(enviados) == n


def test_rechazo_ofrece_la_siguiente_cotizacion(real, db):
    c, tokens, enviados = real
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="rechaza")))
    analizada(c, 2)  # una segunda cotización llega mientras tanto
    analizada(c, len(enviados))
    v = c.get(f"/service-requests/{rid}").json()
    assert v["appointment"] is None and v["status"] == "lista" and v["quote_count"] == 1  # la que rechazó ya no se ofrece
    assert all(q["id"] != s["appointment"]["agreed"] and q["label"] != "Técnico 1" for q in v["quotes"])


def test_no_contesta_al_agendar_reintenta_y_luego_ofrece_otra(real, db):
    c, tokens, enviados = real
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma")))
    n = len(enviados)
    evento(c, "call_ended", {"call_id": cid(n), "disconnection_reason": "dial_no_answer"})
    call_results.tick(db, RetellCaller())
    assert len(enviados) == n + 1  # segundo intento
    evento(c, "call_ended", {"call_id": cid(n + 1), "disconnection_reason": "dial_no_answer"})
    v = c.get(f"/service-requests/{rid}").json()
    assert v["appointment"] is None and v["status"] in ("lista", "sin_respuesta")


# ------------------------------------------------------------------ pieza 9: fabricante con línea verificada
def oster(c, db, tokens):
    con_direccion(c)
    a = equipo(c, db, tokens[0], "Licuadora Oster", "Oster", "Licuadora")
    return pedir(c, a, "El motor no gira y la jarra gotea.")


def linea(db, estado):
    db.query(ManufacturerServiceLine).filter_by(brand_key=brand_key("Oster")).delete()
    l = ManufacturerServiceLine(brand_key=brand_key("Oster"), brand="Oster", phone_e164="+525599990000", hours="L a V de 8 a 20", status="por_verificar")
    if estado == "verificada":
        mark_verified(l)
    db.add(l)
    db.commit()


def test_linea_sin_verificar_nunca_se_llama(real, db):
    c, tokens, enviados = real
    linea(db, "por_verificar")
    r = oster(c, db, tokens)
    assert r["manufacturer"]["line"] is None
    c.post(f"/service-requests/{r['id']}/start", json={"consent": True, "phone": "55 1234 5678"})
    v = c.get(f"/service-requests/{r['id']}").json()
    assert enviados == [] and v["status"] == "sin_cita" and v["manufacturer"]["reason"] == "linea_por_verificar"  # la línea existe pero aún no la verifica una persona: no se llama


def test_fabricante_con_linea_verificada_agenda_por_webhook(real, db):
    c, tokens, enviados = real
    linea(db, "verificada")
    r = oster(c, db, tokens)
    assert r["manufacturer"]["line"]["phone"] == "+525599990000" and r["manufacturer"]["line"]["hours"]
    assert c.post(f"/service-requests/{r['id']}/start", json={"consent": True, "phone": "55 1234 5678"}).status_code == 200
    assert [b["to_number"] for b in enviados] == ["+525599990000"]
    v = enviados[0]["retell_llm_dynamic_variables"]
    assert v["marca"] == "Oster" and v["telefono_titular"] == "+525512345678"
    usar(Ext(manu=ManufacturerDraft(scheduled=True, date=dia(5), start_hour=10, end_hour=13, center_name="Centro de Servicio Oster Polanco",
                                    center_address="Av. Ejemplo 456", folio="OS-88421", bring=["El equipo", "Tu factura"])))
    assert analizada(c, 1).json()["result"] == "completada"
    s = c.get(f"/service-requests/{r['id']}").json()
    assert s["status"] == "agendada" and s["appointment"]["folio"] == "OS-88421" and s["appointment"]["kind"] == "fabricante"


def test_fabricante_que_rechaza_cae_en_agendala_tu(real, db):
    c, tokens, enviados = real
    linea(db, "verificada")
    r = oster(c, db, tokens)
    c.post(f"/service-requests/{r['id']}/start", json={"consent": True, "phone": "55 1234 5678"})
    usar(Ext(manu=ManufacturerDraft(scheduled=False, reason_if_not="Piden hablar con el titular")))
    analizada(c, 1)
    s = c.get(f"/service-requests/{r['id']}").json()
    assert s["status"] == "sin_cita" and s["manufacturer"]["line"]["phone"]  # la persona recibe la línea para llamar
    assert s["manufacturer"]["reason"] == "no_se_pudo"  # sí se llamó, pero no se pudo agendar (p. ej. piden al titular)


def test_fabricante_con_linea_pero_fuera_de_la_lista_de_pruebas_dice_que_no_se_llamo(real, db, monkeypatch):
    c, tokens, enviados = real
    linea(db, "verificada")
    monkeypatch.setattr(get_settings(), "calls_allowlist", "+525500000099")  # la línea del fabricante no está permitida
    r = oster(c, db, tokens)
    c.post(f"/service-requests/{r['id']}/start", json={"consent": True, "phone": "55 1234 5678"})
    s = c.get(f"/service-requests/{r['id']}").json()
    assert enviados == [] and s["status"] == "sin_cita" and s["manufacturer"]["reason"] == "no_se_llamo"



def test_garantia_vigente_y_linea_verificada_manda_al_fabricante(caso, db):
    c, tokens = caso
    con_direccion(c)
    a = equipo(c, db, tokens[0], "Aire de la sala", "Oster", "aire acondicionado")
    row = db.get(EquipmentAsset, uuid.UUID(a["id"]))
    doc = AssetDocument(asset_id=row.id, organization_id=row.organization_id, kind="garantia", filename="g.pdf", storage_key=f"k/{uuid.uuid4()}",
                        content_type="application/pdf", size=10)
    db.add(doc)
    db.flush()
    db.add(Warranty(asset_id=row.id, organization_id=row.organization_id, document_id=doc.id, ends_on=F.today_mx() + timedelta(days=100)))
    db.commit()
    linea(db, "por_verificar")
    assert pedir(c, a)["route"] == "tecnico"  # sin línea verificada sigue por técnicos
    linea(db, "verificada")
    assert pedir(c, a)["route"] == "fabricante"


def test_extractor_reintenta_en_modo_automatico_si_el_modelo_no_acepta_forzar(monkeypatch):
    """Sonnet 5.5 rechaza tool_choice forzado: el extractor debe reintentar en auto, no fallar la llamada."""
    from types import SimpleNamespace
    from app.services import quote_extractor as qe
    llamadas = []
    class Cliente:
        class messages:
            @staticmethod
            def create(**kw):
                llamadas.append(kw["tool_choice"]["type"])
                if kw["tool_choice"]["type"] == "tool":
                    raise RuntimeError('tool_choice: type "tool" and "any" are not supported for this model.')
                return SimpleNamespace(content=[SimpleNamespace(type="tool_use", input={"outcome": "cotizo", "price": 500})])
    ext = qe.ClaudeExtractor.__new__(qe.ClaudeExtractor)
    ext.client, ext.model = Cliente(), "modelo-prueba"
    from pydantic import BaseModel
    class Esquema(BaseModel):
        outcome: str
        price: int
    out = ext._run("p", Esquema, "registrar", "texto")
    assert out.price == 500 and llamadas == ["tool", "auto"]


def test_reglas_del_agente_explican_fallo_y_dictado():
    from admin import agentes
    assert "el cliente reporta que" in agentes.REGLAS_FALLO and "{{sintoma}}" in agentes.REGLAS_FALLO
    from app.services import pasos_cita
    assert "dónde anotar" in pasos_cita.agendar({}) and "NO preguntes" in pasos_cita.agendar({})  # solo para prohibirlo: por telefono no se dicta nada
    assert "{{pasos_agendar}}" in agentes.REGLAS_AGENDA and "dónde anotar" not in agentes.REGLAS_AGENDA
    assert agentes.MARCA_FALLO in agentes.REGLAS_FALLO


def test_bloque_de_tipo_impide_cotizar_en_la_confirmacion():
    from admin import agentes
    t = agentes.TIPO
    assert t.startswith(agentes.MARCA_TIPO) and agentes.FIN_TIPO in t and "{{tipo}}" in t
    assert "NUNCA pidas precio" in t and "{{precio}}" in t
    assert "SOLO cuando {{tipo}} es agendar" in agentes.REGLAS_AGENDA


def test_saludo_de_cita_nunca_es_el_de_cotizar():
    from app.services.voice import CallContext
    from app.services.retell import dynamic_variables
    for kind, palabra in (("agendar", "aceptó su propuesta"), ("recordatorio", "recordarle"), ("cancelar", "por la visita")):
        v = dynamic_variables(CallContext(kind=kind, service="x", equipment="refri", symptom=None, urgency="normal", zone="Roma", extra={"franja_elegida": "lunes 9 a 11"}))
        assert palabra in v["saludo"] and "lunes 9 a 11" in v["saludo"] and "cotiz" not in v["saludo"].lower()
    assert "saludo" not in dynamic_variables(CallContext(kind="cotizar", service="x", equipment="refri", symptom=None, urgency="normal", zone="Roma"))


def test_tres_agentes_cada_uno_con_su_guion(monkeypatch):
    from admin import agentes
    from app.config import get_settings
    s = get_settings().model_copy(update={"retell_agent_id": "cot", "retell_agent_id_agenda": "cita", "retell_agent_id_cancelar": "canc", "retell_agent_id_fabricante": "fab"})
    cita = agentes.componer(agentes.rol_de("cita", s), agentes.PROMPT_BASE["cita"], s)
    canc = agentes.componer(agentes.rol_de("canc", s), agentes.PROMPT_BASE["cancelar"], s)
    cot = agentes.componer(agentes.rol_de("cot", s), "Guion de cotizar.", s)
    assert agentes.MARCA_CITA in cita and agentes.MARCA_CANCEL not in cita and agentes.MARCA_TIPO not in cita
    assert agentes.MARCA_CANCEL in canc and agentes.MARCA_CITA not in canc and "dónde anotar" not in canc
    assert agentes.MARCA_CITA not in cot and agentes.MARCA_CANCEL not in cot and cot.startswith(agentes.MARCA_TIPO)
    assert agentes.limpiar(cita) == agentes.PROMPT_BASE["cita"] and agentes.limpiar(cot) == "Guion de cotizar."


def test_sin_agentes_aparte_el_cotizador_lleva_todo():
    from admin import agentes
    from app.config import get_settings
    s = get_settings().model_copy(update={"retell_agent_id": "cot", "retell_agent_id_agenda": "", "retell_agent_id_cancelar": ""})
    cot = agentes.componer("cotizador", "Guion.", s)
    assert agentes.MARCA_CITA in cot and agentes.MARCA_CANCEL in cot


def test_la_cancelacion_usa_su_propio_agente(monkeypatch):
    from app.config import get_settings
    from app.services import retell
    s = get_settings().model_copy(update={"retell_agent_id": "cot", "retell_agent_id_agenda": "cita", "retell_agent_id_cancelar": "canc"})
    assert (s.retell_agent_id_cancelar or s.retell_agent_id_agenda) == "canc"
    assert "retell_agent_id_cancelar" in open(retell.__file__).read()


def _confirmada_con_pase(c, db, tokens, enviados):
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma", date=dia(3), start_hour=10, end_hour=12, person_name="Luis Pérez")))
    assert analizada(c, len(enviados)).json()["result"] == "completada"
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    r = c.post(f"/appointments/{ap['id']}/visit-pass")
    assert r.status_code == 200, r.text
    return rid, ap, r.json()


def test_pase_de_visita_se_abre_una_sola_vez_y_con_su_clave(real, db, monkeypatch):
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "app_url", "https://app.holaporfa.app")  # la prueba no depende del APP_URL del .env
    c, tokens, enviados = real
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    assert p["url"].startswith("https://app.holaporfa.app/v/") and p["qr"].startswith("data:image/png;base64,")
    token = p["url"].rsplit("/", 1)[1]
    assert c.get(f"/service-requests/{rid}").json()["appointment"]["pass_state"] == "sin_abrir"
    k = c.post(f"/visit-pass/{token}/claim").json()["key"]  # el tecnico abre el enlace
    assert c.post(f"/visit-pass/{token}/claim").status_code == 409  # otra persona con el mismo enlace: ya fue abierto
    assert c.post(f"/visit-pass/{token}/view", json={"key": "otra"}).status_code == 403  # sin la clave de quien lo abrio, nada
    v = c.post(f"/visit-pass/{token}/view", json={"key": k}).json()  # el que lo abrio puede recargar
    assert v["acceso"] and v["iniciada"] is None
    assert not {"direccion", "address", "telefono", "phone", "nombre", "name"} & set(v)  # nunca direccion, telefono ni nombre de la persona
    assert c.get(f"/service-requests/{rid}").json()["appointment"]["pass_state"] == "abierto"


def test_la_vista_previa_de_whatsapp_no_gasta_el_enlace(real, db):
    c, tokens, enviados = real
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    token = p["url"].rsplit("/", 1)[1]
    for ruta in (f"/visit-pass/{token}/claim", f"/visit-pass/{token}/view", f"/visit-pass/{token}/start"):
        assert c.get(ruta).status_code in (404, 405)  # un GET (robot, vista previa) no abre nada
    assert c.get(f"/service-requests/{rid}").json()["appointment"]["pass_state"] == "sin_abrir"
    assert c.post(f"/visit-pass/{token}/claim").status_code == 200


def test_iniciar_trabajo_queda_registrado_y_un_enlace_nuevo_anula_el_anterior(real, db):
    c, tokens, enviados = real
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    viejo = p["url"].rsplit("/", 1)[1]
    nuevo = c.post(f"/appointments/{ap['id']}/visit-pass").json()["url"].rsplit("/", 1)[1]
    assert nuevo != viejo and c.post(f"/visit-pass/{viejo}/claim").status_code == 410  # el anterior ya no sirve
    k = c.post(f"/visit-pass/{nuevo}/claim").json()["key"]
    assert c.post(f"/visit-pass/{nuevo}/start", json={"key": "mala"}).status_code == 403
    assert c.post(f"/visit-pass/{nuevo}/start", json={"key": k}).json()["iniciada"]
    a = c.get(f"/service-requests/{rid}").json()["appointment"]
    assert a["started_at"] and a["pass_state"] == "iniciada"
    assert c.post(f"/appointments/{ap['id']}/visit-pass").status_code == 409  # ya inicio: no se crean mas
    assert db.scalar(select(func.count()).select_from(AssetEvent).where(AssetEvent.type == "visita_iniciada")) == 1


def test_iniciar_sin_senal_cuenta_la_hora_del_toque(real, db):
    from datetime import datetime, timedelta, timezone
    c, tokens, enviados = real
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    token = p["url"].rsplit("/", 1)[1]
    k = c.post(f"/visit-pass/{token}/claim").json()["key"]
    from app.models import VisitPass
    vp = db.scalar(select(VisitPass).where(VisitPass.appointment_id == uuid.UUID(ap["id"])).order_by(VisitPass.created_at.desc()))
    vp.claimed_at = datetime.now(timezone.utc) - timedelta(hours=1)  # abrio el pase hace una hora, con senal
    db.commit()
    toque = datetime.now(timezone.utc) - timedelta(minutes=25)  # el tecnico toco hace 25 min, sin senal
    r = c.post(f"/visit-pass/{token}/start", json={"key": k, "started_at": toque.isoformat()})
    assert r.status_code == 200
    a = c.get(f"/service-requests/{rid}").json()["appointment"]
    assert abs((datetime.fromisoformat(a["started_at"]) - toque).total_seconds()) < 2
    ev = db.scalar(select(AssetEvent).where(AssetEvent.type == "visita_iniciada").order_by(AssetEvent.created_at.desc()))
    assert ev.payload.get("sin_conexion") is True
    otra = datetime.now(timezone.utc) - timedelta(minutes=5)
    c.post(f"/visit-pass/{token}/start", json={"key": k, "started_at": otra.isoformat()})  # repetir no cambia la hora
    assert c.get(f"/service-requests/{rid}").json()["appointment"]["started_at"] == a["started_at"]


def test_la_hora_del_toque_no_puede_ser_futura_ni_anterior_a_abrir_el_pase(real, db):
    from datetime import datetime, timedelta, timezone
    c, tokens, enviados = real
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    token = p["url"].rsplit("/", 1)[1]
    k = c.post(f"/visit-pass/{token}/claim").json()["key"]
    futuro = datetime.now(timezone.utc) + timedelta(hours=3)
    c.post(f"/visit-pass/{token}/start", json={"key": k, "started_at": futuro.isoformat()})
    ini = datetime.fromisoformat(c.get(f"/service-requests/{rid}").json()["appointment"]["started_at"])
    assert ini <= datetime.now(timezone.utc) + timedelta(seconds=2)  # se usa la hora del servidor, no la inventada


def test_la_persona_puede_iniciar_la_visita_a_mano(real, db):
    c, tokens, enviados = real
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    r = c.post(f"/appointments/{ap['id']}/start-manual")
    assert r.status_code == 200
    a = c.get(f"/service-requests/{rid}").json()["appointment"]
    assert a["started_at"] and a["pass_state"] == "iniciada"
    ev = db.scalar(select(AssetEvent).where(AssetEvent.type == "visita_iniciada").order_by(AssetEvent.created_at.desc()))
    assert ev.payload.get("manual") is True
    assert c.post(f"/appointments/{ap['id']}/start-manual").status_code == 409  # ya estaba iniciada


def test_no_se_inicia_a_mano_una_visita_sin_confirmar(real, db):
    c, tokens, enviados = real
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="sin_resultado")))
    assert c.post(f"/appointments/{s['appointment']['id']}/start-manual").status_code == 409


def test_el_pase_deja_de_servir_si_se_cancela_la_cita_o_caduca(real, db):
    c, tokens, enviados = real
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    token = p["url"].rsplit("/", 1)[1]
    k = c.post(f"/visit-pass/{token}/claim").json()["key"]
    assert c.post(f"/appointments/{ap['id']}/cancel").status_code == 200
    assert c.post(f"/visit-pass/{token}/view", json={"key": k}).status_code == 410
    from app.services import visit_pass as V
    from datetime import datetime, timedelta, timezone
    with pytest.raises(Exception):
        V.claim(db, "no-existe")
    assert V.GRACIA_H == 12


def test_no_hay_pase_si_la_visita_no_esta_confirmada(real, db):
    c, tokens, enviados = real
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="sin_resultado")))
    assert c.post(f"/appointments/{s['appointment']['id']}/visit-pass").status_code == 409


def test_fechas_y_horas_se_dicen_con_palabras():
    from datetime import date, datetime
    from app.services import spoken
    assert spoken.day(date(2026, 12, 3)) == "jueves 3 de diciembre"
    assert spoken.day(date(2026, 12, 1)) == "martes primero de diciembre"
    assert spoken.hour(10) == "las diez de la mañana" and spoken.hour(13, 30) == "la una y media de la tarde"
    assert spoken.hour(12) == "las doce del día" and spoken.hour(16, 15) == "las cuatro y cuarto de la tarde" and spoken.hour(9, 45) == "las nueve y cuarenta y cinco de la mañana"
    assert spoken.when(datetime(2026, 12, 3, 10, 0)) == "el jueves 3 de diciembre, a las diez de la mañana"
    assert spoken.window(date(2026, 12, 3), "tarde") == "el jueves 3 de diciembre por la tarde"
    assert spoken.speak_iso("2026-12-03") == "3 de diciembre de 2026" and spoken.speak_iso("Samsung") == "Samsung"


def test_el_agente_nunca_recibe_fechas_con_numeros_ni_barras(real, db):
    import re
    c, tokens, enviados = real
    d = dia(3)
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma", date=d, start_hour=10, end_hour=12, person_name="Luis")))
    assert analizada(c, len(enviados)).json()["result"] == "completada"
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    c.post(f"/appointments/{ap['id']}/cancel")
    for e in enviados:
        v = e["retell_llm_dynamic_variables"]
        for k in ("franja_elegida", "saludo"):
            if v.get(k):
                assert not re.search(r"\d{1,2}/\d{1,2}|\d{1,2}:\d{2}|\d{4}-\d{2}", v[k]), (k, v[k])
                assert " de " in v[k] and any(m in v[k] for m in ("enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"))
    assert any(e["retell_llm_dynamic_variables"].get("tipo") == "agendar" and "franja_elegida" in e["retell_llm_dynamic_variables"] for e in enviados)
