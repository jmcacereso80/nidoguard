"""Motor de encargos: contacto por WhatsApp o llamada con el agente del caso, lectura de la respuesta y segunda vuelta."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import Encargo, WhatsappMessage
from app.services import encargos_agentes as ag, encargos_motor as motor, retell, whatsapp
from app.services.quote_extractor import RespuestaDraft
from app.services.whatsapp_inbound import Incoming

NEG = "+525512345678"


class Lector:
    def __init__(self, **over):
        self.over, self.visto = over, []

    def encargo(self, transcript, que, fase, today):
        self.visto.append(fase)
        base = dict(resultado="respondio", resumen="Hay lugar el jueves. Cuesta $800 y marca al 55 1234 5678.", precio="$800", horarios=["jueves a las 10", "viernes a las 12"], condiciones="Piden $200 de anticipo")
        return RespuestaDraft(**{**base, **self.over})


@pytest.fixture()
def listo(make_client, db, monkeypatch):
    c = make_client("motor-1")
    c.post("/home", json={"name": "Mi casa"})
    s = get_settings()
    for k, v in dict(whatsapp_enabled=True, whatsapp_provider="fake", whatsapp_allowlist="", whatsapp_require_check=False, calls_window_enabled=False,
                     voice="retell", calls_enabled=True, calls_allowlist="", retell_api_key="k", retell_from_number="+5255000000",
                     retell_agent_id_citas="agent_citas", retell_agent_id_compras="agent_compras", retell_agent_id_confirmar="agent_conf").items():
        monkeypatch.setattr(s, k, v)
    llamadas = []
    monkeypatch.setattr(retell.RetellCaller, "_post", lambda self, path, body: (llamadas.append(body), {"call_id": f"call_{len(llamadas)}"})[1])
    monkeypatch.setattr(whatsapp, "in_window_ok", lambda *a, **k: True, raising=False)
    return c, llamadas


def pedir(c, tipo="cita", canal="whatsapp", **kw):
    cid = c.post("/contactos", json={"categoria": {"cita": "citas", "compra": "compras"}[tipo], "tipo": "Dentista", "nombre": "Dra. Pérez", "telefono": "55 1234 5678", "canal": canal}).json()["id"]
    r = c.post("/encargos", json={"tipo": tipo, "que": "limpieza dental", "modo": "contacto", "contacto_id": cid, "autorizo": True, "cuando_texto": "Esta semana", **kw})
    assert r.status_code == 201
    return r.json()["id"]


def enc(db, eid):
    db.expire_all()
    return db.get(Encargo, eid)


def test_cada_caso_tiene_su_agente_y_comparten_lo_comun():
    assert set(ag.ROL_DE_TIPO.values()) | {"confirmar"} == set(ag.ROLES)
    guiones = {r: ag.guion(r) for r in ag.ROLES}
    assert len(set(guiones.values())) == 6
    for g in guiones.values():  # lo comun: dice que es asistente virtual y nunca da datos del cliente
        assert "asistente virtual" in g and "NUNCA des tarjetas" in g
    assert "PEDIR UNA CITA" in guiones["citas"] and "PEDIR UNA CITA" not in guiones["compras"]


def test_whatsapp_primera_vuelta_y_respuesta(listo, db):
    c, llamadas = listo
    eid = pedir(c)
    e = enc(db, eid)
    assert e.canal == "whatsapp" and e.intentos == 1  # el arranque inmediato ya escribio, sin esperar al tick
    m = db.scalar(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == NEG, WhatsappMessage.direction == "sal"))
    assert "asistente virtual" in m.body and "limpieza dental" in m.body and "Responda BAJA" not in m.body
    assert motor.handle_whatsapp(db, Incoming(number=NEG, text="Hola, hay lugar el jueves a las 10 y cuesta 800 pesos", id="w1"), Lector()) == "recibido"
    e = enc(db, eid)
    assert e.sin_leer and motor.avanzar(db, e, Lector(), datetime.now(timezone.utc)) == "esperando_calma"
    assert motor.avanzar(db, e, Lector(), datetime.now(timezone.utc) + timedelta(minutes=3)) == "respuesta"
    r = c.get(f"/encargos/{eid}").json()
    v = r["vueltas"][-1]
    assert r["estado"] == "respuesta" and v["precio"] == "$800" and "55 1234 5678" not in v["resumen"] and len(v["horarios"]) == 2


def test_sin_respuesta_por_whatsapp_pasa_a_llamada_con_el_agente_del_caso(listo, db):
    c, llamadas = listo
    eid = pedir(c)
    e = enc(db, eid); t0 = e.contactado_at
    assert e.canal == "whatsapp"
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=5)) == "esperando"
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=25)) == "reintento"
    assert e.canal == "llamada" and llamadas[0]["override_agent_id"] == "agent_citas"
    v = llamadas[0]["retell_llm_dynamic_variables"]
    assert v["que"] == "limpieza dental" and "asistente virtual" in v["saludo"] and llamadas[0]["metadata"] == {"encargo_id": eid}
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=26)) == "llamando"
    r = motor.handle_call(db, {"event": "call_ended", "call": {"metadata": {"encargo_id": eid}, "disconnection_reason": "dial_no_answer"}}, None)
    assert r == "no_contesto"
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=300)) == "sin_respuesta"
    assert "No pude hablar con Dra. Pérez" in enc(db, eid).vueltas[-1]["resumen"] and enc(db, eid).estado == "respuesta"


def test_llamada_preferida_y_lectura_del_resultado(listo, db):
    c, llamadas = listo
    eid = pedir(c, canal="llamada")
    e = enc(db, eid)
    assert e.canal == "llamada" and e.retell_call_id == "call_1"
    ev = {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "Agente: Hola, le llamo de Porfa. Negocio: Sí, hay lugar el jueves a las diez, cuesta ochocientos pesos."}}
    assert motor.handle_call(db, ev, Lector()) == "respuesta"
    assert enc(db, eid).estado == "respuesta" and enc(db, eid).vueltas[-1]["de"] == "negocio"


def test_segunda_vuelta_usa_el_agente_confirmar_y_deja_listo(listo, db):
    c, llamadas = listo
    eid = pedir(c, canal="llamada")
    motor.handle_call(db, {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "x " * 40}}, Lector())
    assert c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar", "nota": "jueves a las 10"}).status_code == 200
    e = enc(db, eid)
    assert e.estado == "confirmando"
    assert e.canal == "llamada" and llamadas[-1]["override_agent_id"] == "agent_conf"  # el arranque ya llamo
    v = llamadas[-1]["retell_llm_dynamic_variables"]
    assert v["accion"] == "apartar" and "jueves a las 10" in v["acuerdo"]
    lector = Lector(confirmado=True, inicio_iso="2026-12-24T10:00", lugar="Consultorio 3", folio="A-12")
    ev = {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "Sí, queda apartado el jueves a las diez, folio A 12. " * 2}}
    assert motor.handle_call(db, ev, lector) == "listo" and lector.visto == ["segunda vuelta"]
    r = c.get(f"/encargos/{eid}").json()
    assert r["estado"] == "listo" and r["resultado"]["folio"] == "A-12" and r["inicio"].startswith("2026-12-24T16:00")  # 10:00 de Mexico = 16:00 UTC


def test_listas_permitidas_y_apagados_no_contactan(listo, db, monkeypatch):
    c, llamadas = listo
    monkeypatch.setattr(get_settings(), "whatsapp_allowlist", "+520000000000")
    monkeypatch.setattr(get_settings(), "calls_allowlist", "+520000000000")
    eid = pedir(c)
    e = enc(db, eid)
    assert not llamadas
    assert e.estado == "respuesta" and "No pude hablar" in e.vueltas[-1]["resumen"]


def test_que_porfa_busque_ensena_tres_y_la_persona_escoge(listo, db):
    c, llamadas = listo
    r = c.post("/encargos", json={"tipo": "compra", "que": "croquetas de 15 kg", "modo": "busca", "autorizo": True})
    eid = r.json()["id"]
    fuente = lambda q, ciudad: [{"title": f"Tienda {i}", "phone": f"55 1000 000{i}", "address": "Calle 1", "totalScore": 4.5} for i in range(5)]
    e = enc(db, eid)  # sin Apify en pruebas el arranque no encuentra nada: se vuelve a buscar con una fuente de prueba
    e.estado, e.vueltas = "preguntando", []
    assert motor.avanzar(db, e, None, fuente=fuente) == "busqueda"
    db.commit()
    v = c.get(f"/encargos/{eid}").json()["vueltas"][-1]
    assert len(v["opciones"]) == 3 and c.get(f"/encargos/{eid}").json()["estado"] == "respuesta"
    assert c.post(f"/encargos/{eid}/elegir", json={"indice": 1}).status_code == 200
    e = enc(db, eid)
    assert e.estado == "preguntando" and e.destino_nombre == "Tienda 1" and e.modo == "numero"
    assert c.post(f"/encargos/{eid}/elegir", json={"indice": 0}).status_code == 409  # ya no esta esperando respuesta
    c.post(f"/encargos/{eid}/cancelar")


def test_un_mensaje_de_un_numero_sin_encargo_no_es_del_motor(listo, db):
    assert motor.handle_whatsapp(db, Incoming(number="+525599999999", text="hola", id="z"), Lector()) is None
