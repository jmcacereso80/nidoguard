"""Motor de encargos: contacto por WhatsApp o llamada con el agente del caso, lectura de la respuesta y segunda vuelta."""
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import CreditLot, Encargo, WhatsappMessage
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
    assert c.put("/me/profile", json={"first_name": "Juan", "last_name": "Cáceres", "phone": "55 1234 5678"}).status_code == 200
    s = get_settings()
    for k, v in dict(whatsapp_enabled=True, whatsapp_provider="fake", whatsapp_allowlist="", whatsapp_require_check=False, calls_window_enabled=False,
                     voice="retell", calls_enabled=True, calls_allowlist="", retell_api_key="k", retell_from_number="+5255000000",
                     retell_agent_id_citas="agent_citas", retell_agent_id_servicios="agent_servicios", retell_agent_id_confirmar="agent_conf").items():
        monkeypatch.setattr(s, k, v)
    llamadas = []
    monkeypatch.setattr(retell.RetellCaller, "_post", lambda self, path, body: (llamadas.append(body), {"call_id": f"call_{len(llamadas)}"})[1])
    monkeypatch.setattr(whatsapp, "in_window_ok", lambda *a, **k: True, raising=False)
    return c, llamadas


def pedir(c, tipo="cita", canal="whatsapp", **kw):
    cid = c.post("/contactos", json={"categoria": {"cita": "citas", "servicio": "servicios"}.get(tipo, "citas"), "tipo": "Dentista", "nombre": "Dra. Pérez", "telefono": "55 1234 5678", "canal": canal}).json()["id"]
    r = c.post("/encargos", json={"tipo": tipo, **{"que": "limpieza dental"}, **kw, "modo": "contacto", "contacto_id": cid, "autorizo": True, "cuando_texto": "Esta semana"})
    assert r.status_code == 201
    return r.json()["id"]


def enc(db, eid):
    db.expire_all()
    return db.get(Encargo, eid)


def test_cada_caso_tiene_su_agente_y_comparten_lo_comun():
    assert set(ag.ROL_DE_TIPO.values()) | {"confirmar"} == set(ag.ROLES)
    guiones = {r: ag.guion(r) for r in ag.ROLES}
    assert len(set(guiones.values())) == 5
    for g in guiones.values():  # lo comun: dice que es asistente virtual y nunca da datos del cliente
        assert "asistente virtual" in g and "NUNCA des tarjetas" in g and "NUNCA preguntes si tiene un momento" in g
    assert "PEDIR UNA CITA" in guiones["citas"] and "PEDIR UNA CITA" not in guiones["servicios"]


def test_whatsapp_primera_vuelta_y_respuesta(listo, db):
    c, llamadas = listo
    eid = pedir(c)
    e = enc(db, eid)
    assert e.canal == "whatsapp" and e.intentos == 1  # el arranque inmediato ya escribio, sin esperar al tick
    m = db.scalar(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == NEG, WhatsappMessage.direction == "sal"))
    assert "la asistente de" in m.body and "asistente virtual" not in m.body and "limpieza dental" in m.body and "Responda BAJA" not in m.body
    assert motor.handle_whatsapp(db, Incoming(number=NEG, text="Hola, hay lugar el jueves a las 10 y cuesta 800 pesos", id="w1"), Lector()) == "recibido"
    e = enc(db, eid)
    assert e.sin_leer and motor.avanzar(db, e, Lector(), datetime.now(timezone.utc)) == "esperando_calma"
    assert motor.avanzar(db, e, Lector(), datetime.now(timezone.utc) + timedelta(minutes=3)) == "respuesta"
    r = c.get(f"/encargos/{eid}").json()
    v = r["vueltas"][-1]
    assert r["estado"] == "respuesta" and v["precio"] == "$800" and "55 1234 5678" not in v["resumen"] and len(v["horarios"]) == 2


def test_whatsapp_sin_respuesta_no_cambia_de_canal_y_se_cierra(listo, db):
    """El tipo de numero ya se sabe: un WhatsApp sin respuesta no se prueba por llamada. Se cierra y se ofrece otro lugar."""
    c, llamadas = listo
    eid = pedir(c)
    e = enc(db, eid); t0 = e.contactado_at
    assert e.canal == "whatsapp" and e.destino_canal == "whatsapp"
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=25)) == "esperando"
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=125)) == "sin_respuesta"
    assert llamadas == []  # nunca se marco
    assert "No pude hablar con Dra. Pérez" in enc(db, eid).vueltas[-1]["resumen"] and enc(db, eid).estado == "respuesta"


def test_llamada_sin_contestar_se_reintenta_con_otra_llamada(listo, db):
    c, llamadas = listo
    eid = pedir(c, canal="llamada")
    e = enc(db, eid); t0 = e.contactado_at
    assert e.canal == "llamada" and llamadas[0]["override_agent_id"] == "agent_citas"
    v = llamadas[0]["retell_llm_dynamic_variables"]
    assert v["que"] == "limpieza dental" and "la asistente de" in v["saludo"] and "un momento" not in v["saludo"] and "asistente virtual" not in v["saludo"] and llamadas[0]["metadata"] == {"encargo_id": eid}
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=1)) == "llamando"
    r = motor.handle_call(db, {"event": "call_ended", "call": {"metadata": {"encargo_id": eid}, "disconnection_reason": "dial_no_answer"}}, None)
    assert r == "no_contesto"
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=130)) == "reintento"
    assert len(llamadas) == 2 and e.canal == "llamada"  # otra llamada, no WhatsApp
    motor.handle_call(db, {"event": "call_ended", "call": {"metadata": {"encargo_id": eid}, "disconnection_reason": "dial_no_answer"}}, None)
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=400)) == "sin_respuesta"
    assert "No pude hablar con Dra. Pérez" in enc(db, eid).vueltas[-1]["resumen"]


def test_llamada_fuera_de_horario_espera_y_no_se_da_por_perdida(listo, db, monkeypatch):
    c, llamadas = listo
    monkeypatch.setattr(get_settings(), "calls_window_enabled", True)
    monkeypatch.setattr(motor.call_policy, "in_window", lambda now, v="comercial": False)
    eid = pedir(c, canal="llamada")
    e = enc(db, eid)
    assert e.contactado_at is None and llamadas == []
    assert motor.avanzar(db, e, None, datetime.now(timezone.utc)) == "esperando_horario"
    assert enc(db, eid).estado == "preguntando"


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
    r = c.post("/encargos", json={"tipo": "servicio", "que": "destapar el fregadero", "modo": "busca", "autorizo": True})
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


# ---------------------------------------------------------------- la charla sigue hasta lograr la meta
class Conversador(Lector):
    """Lector que tambien decide que le dice Porfa al negocio (guion en `pasos`, uno por turno)."""
    def __init__(self, pasos, **over):
        super().__init__(**over)
        self.pasos, self.contextos = list(pasos), []

    def conversar(self, contexto, transcript, today):
        from app.services.quote_extractor import ConversaDraft
        self.contextos.append((contexto, transcript))
        return ConversaDraft(**self.pasos.pop(0))


def _con_perrita(c, db, **fam):
    f = c.post("/familia", json={"clase": "mascota", "nombre": "Capuchina", "detalle": "perro", **fam}).json()["id"]
    return pedir(c, que="Quiero verificar si hay agenda para un deslanado para mi perrita", familiar_id=f)


def _negocio_escribe(db, eid, texto, n):
    assert motor.handle_whatsapp(db, Incoming(number=NEG, text=texto, id=f"w{n}-{eid}"), Lector()) == "recibido"
    return enc(db, eid)


def _salientes(db):
    return [m.body for m in db.scalars(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == NEG, WhatsappMessage.direction == "sal").order_by(WhatsappMessage.created_at))]


def test_primer_mensaje_no_pega_frases_ni_repite_el_pedido_suelto(listo, db):
    c, _ = listo
    eid = _con_perrita(c, db, raza="Poodle")
    primero = _salientes(db)[-1]
    assert "Quisiera saber si hay lugar para Quiero" not in primero
    assert "«Quiero verificar si hay agenda para un deslanado para mi perrita»" in primero and "(para Capuchina)" in primero


def test_si_el_negocio_pregunta_porfa_contesta_con_lo_que_sabe_y_sigue_hasta_la_agenda(listo, db):
    c, _ = listo
    eid = _con_perrita(c, db, raza="Poodle", edad="3 años")
    ahora = datetime.now(timezone.utc)
    lector = Conversador([dict(accion="responder", mensaje="Capuchina es una perrita Poodle de 3 años. ¿Qué días y horas tienen disponibles la próxima semana, y cuánto cuesta el deslanado?")])
    e = _negocio_escribe(db, eid, "Que perrita es?", 1)
    assert motor.avanzar(db, e, lector, ahora + timedelta(minutes=3)) == "conversando"
    ctx, charla = lector.contextos[0]
    assert "Capuchina" in ctx and "Poodle" in ctx and "3 años" in ctx and "META:" in ctx and "Que perrita es?" in charla
    ultimo = _salientes(db)[-1]
    assert "Poodle" in ultimo and "¿Qué perrita es?" not in ultimo and "Una pregunta más" not in ultimo
    e = enc(db, eid)
    assert e.estado == "preguntando" and not e.sin_leer
    # el negocio da la agenda: la meta se logro, se interpreta y queda lista para la persona
    e = _negocio_escribe(db, eid, "Tenemos lugar el martes a las 11 y el jueves a las 4. El deslanado cuesta 600", 2)
    lector.pasos.append(dict(accion="terminar"))
    assert motor.avanzar(db, e, lector, ahora + timedelta(minutes=6)) == "respuesta"
    assert c.get(f"/encargos/{eid}").json()["estado"] == "respuesta"


def test_si_falta_un_dato_porfa_avisa_a_la_persona_y_con_su_respuesta_sigue(listo, db):
    c, _ = listo
    eid = _con_perrita(c, db)  # sin raza registrada
    ahora = datetime.now(timezone.utc)
    lector = Conversador([dict(accion="preguntar_al_cliente", dato_cliente="¿De qué raza es Capuchina?",
                               mensaje="Le confirmo la raza en un momento. Mientras, ¿qué días y horas tienen disponibles la próxima semana?")])
    e = _negocio_escribe(db, eid, "Que raza es?", 1)
    assert motor.avanzar(db, e, lector, ahora + timedelta(minutes=3)) == "pregunta_al_cliente"
    assert "No registrado: raza" in lector.contextos[0][0]
    r = c.get(f"/encargos/{eid}").json()
    assert r["dato_pendiente"] == "¿De qué raza es Capuchina?" and r["estado"] == "preguntando"
    assert motor.avanzar(db, enc(db, eid), lector, ahora + timedelta(minutes=10)) == "esperando_cliente"  # no reescribe ni llama mientras espera
    assert c.post(f"/encargos/{eid}/dato", json={"texto": "Es una Schnauzer"}).json()["dato_pendiente"] is None
    assert c.post(f"/encargos/{eid}/dato", json={"texto": "otra vez"}).status_code == 409
    lector.pasos.append(dict(accion="responder", mensaje="Capuchina es una Schnauzer. ¿Qué día y hora les queda bien?"))
    assert motor.avanzar(db, enc(db, eid), lector, ahora + timedelta(minutes=20)) == "conversando"
    assert "Es una Schnauzer" in lector.contextos[-1][1] and "Schnauzer" in _salientes(db)[-1]


def test_si_el_negocio_deja_de_contestar_a_media_charla_se_cierra_con_lo_que_hay(listo, db):
    c, _ = listo
    eid = _con_perrita(c, db)
    ahora = datetime.now(timezone.utc)
    lector = Conversador([dict(accion="responder", mensaje="Claro, ¿qué días tienen disponibles?")], resultado="sin_info", resumen="")
    e = _negocio_escribe(db, eid, "Hola, buen día, ¿en qué le ayudo?", 1)
    assert motor.avanzar(db, e, lector, ahora + timedelta(minutes=3)) == "conversando"
    assert motor.avanzar(db, enc(db, eid), lector, ahora + timedelta(minutes=30)) == "esperando"
    assert motor.avanzar(db, enc(db, eid), lector, ahora + timedelta(minutes=120)) == "charla_incompleta"
    j = c.get(f"/encargos/{eid}").json()
    assert j["estado"] == "respuesta" and j["vueltas"][-1]["incompleta"] is True
    assert "Esto fue lo último que hablamos" not in j["vueltas"][-1]["resumen"] and "qué día y a qué hora le propongo" in j["vueltas"][-1]["resumen"]
    # sin proponer un dia y hora no se puede apartar; con uno, al negocio solo le llega eso (nada de la charla interna)
    r = c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar"})
    assert r.status_code == 422 and "Escribe qué día y a qué hora" in r.json()["detail"]
    assert c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar", "nota": "Mañana 23 de diciembre a las 9 pm"}).status_code == 200
    e2 = enc(db, eid)
    assert "Mañana 23 de diciembre a las 9 pm" in motor.ag.mensaje_apartar(cliente="Juan", que=e2.que, acuerdo=motor.acuerdo(e2), horario="Mañana 23 de diciembre a las 9 pm")
    assert "hablamos" not in motor.acuerdo(e2) and "no me dio" not in motor.acuerdo(e2)


def test_si_conversar_falla_se_interpreta_la_charla_como_antes(listo, db):
    c, _ = listo
    eid = _con_perrita(c, db)
    e = _negocio_escribe(db, eid, "Hola, hay lugar el jueves a las 10 y cuesta 800 pesos", 1)
    assert motor.avanzar(db, e, Lector(), datetime.now(timezone.utc) + timedelta(minutes=3)) == "respuesta"  # Lector no sabe conversar


def test_titulo_corto_y_mensaje_de_apartar_concreto():
    from app.services import encargos as svc
    t = svc.titulo("cita", "Quiero revisar si hay disponibilidad la siguiente semana para un deslanado de mi perrita")
    assert t.startswith("Cita: Revisar si hay") and t.endswith("…") and len(t) <= 60 and "par…" not in t
    m = ag.mensaje_apartar(cliente="Juan", que="x", acuerdo="largo " * 30, horario="Martes 22 de diciembre, 14:00", precio="135 pesos", para="Capuchina")
    assert "Martes 22 de diciembre, 14:00 para Capuchina (135 pesos)" in m and "largo" not in m and "BAJA" in m


def test_si_no_confirman_la_segunda_vuelta_la_app_lo_dice_y_los_avisos_lo_reflejan(listo, db):
    c, llamadas = listo
    eid = pedir(c, canal="llamada")
    motor.handle_call(db, {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "x " * 40}}, Lector())
    assert c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar", "nota": "jueves a las 10"}).status_code == 200
    ev = {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "Ese horario ya se ocupó, no podemos. " * 3}}
    assert motor.handle_call(db, ev, Lector(confirmado=False, resumen="Ese horario ya no está.")) == "respuesta"
    r = c.get(f"/encargos/{eid}").json()
    assert r["estado"] == "respuesta" and r["vueltas"][-1]["no_confirmada"] and r["vueltas"][-1]["resumen"].startswith("No quedó confirmada.")
    a = next(x for x in c.get("/encargos/avisos").json() if x["id"] == eid)
    assert a["estado"] == "respuesta" and a["no_confirmada"] and a["vueltas"] == 2 and "transcripcion" not in a


def test_cuando_queda_listo_el_resumen_dice_cuanto_cuesta_y_que_llevar(listo, db):
    c, _ = listo
    eid = pedir(c, canal="llamada")
    primera = Lector(precio="$135", llevar=["Cartilla de vacunación al día"], duracion="1 hora", anticipo=None, condiciones="Llegar 10 minutos antes")
    motor.handle_call(db, {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "x " * 40}}, primera)
    assert c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar", "nota": "martes a las 2"}).status_code == 200
    segunda = Lector(confirmado=True, precio=None, condiciones=None, inicio_iso="2026-12-22T14:00", lugar="Veterinaria Luna", folio="V-9", llevar=["Collar con placa"])
    motor.handle_call(db, {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "Sí, queda el martes a las dos. " * 3}}, segunda)
    r = c.get(f"/encargos/{eid}").json()["resumen_listo"]
    assert r["precio"] == "$135" and r["duracion"] == "1 hora" and r["condiciones"] == "Llegar 10 minutos antes"
    assert r["llevar"] == ["Cartilla de vacunación al día", "Collar con placa"] and r["lugar"] == "Veterinaria Luna" and r["folio"] == "V-9"
    assert c.get(f"/encargos/{eid}").json()["estado"] == "listo"


def test_la_pantalla_listo_sirve_para_servicio_y_asuntos_sin_fecha(listo, db):
    c, _ = listo
    eid = pedir(c, tipo="servicio", canal="llamada")
    r = Lector(precio="$450 la visita", garantia="30 días", atiende="Don Luis", solucion="Cambiar el empaque", plazo="2 días", folio="F-77", llevar=[])
    motor.handle_call(db, {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "x " * 40}}, r)
    assert c.post(f"/encargos/{eid}/siguiente", json={"accion": "guardar"}).status_code == 200  # sin fecha: solo se guarda lo que dijeron
    e = c.get(f"/encargos/{eid}").json()
    rl = e["resumen_listo"]
    assert e["estado"] == "listo" and e["inicio"] is None and rl["tipo"] == "servicio"
    assert (rl["garantia"], rl["atiende"], rl["solucion"], rl["plazo"], rl["folio"], rl["precio"]) == ("30 días", "Don Luis", "Cambiar el empaque", "2 días", "F-77", "$450 la visita")
    a = next(x for x in c.get("/encargos/avisos").json() if x["id"] == eid)
    assert a["tipo"] == "servicio" and a["guardado"] is True


# ---------------------------------------------------------------- creditos en mitades y tipo de numero
def _org(db):
    from app.models import Organization
    db.expire_all()
    return db.scalars(select(Organization).order_by(Organization.created_at.desc())).first()


def _con_saldo(db, monkeypatch, creditos):
    from app.services import billing
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    org = _org(db)
    for lot in db.scalars(select(CreditLot).where(CreditLot.organization_id == org.id)):
        lot.remaining = 0  # el cliente de prueba se reutiliza entre pruebas: se parte siempre de saldo cero
    billing.grant(db, org.id, "regalo", creditos, note="t"); db.commit()
    return org


def _saldo(db, org):
    from app.services import billing
    db.expire_all()
    return billing.balance(db, org)["total"]


def test_un_encargo_por_whatsapp_cuesta_medio_credito_y_por_llamada_uno(listo, db, monkeypatch):
    c, _ = listo
    org = _con_saldo(db, monkeypatch, 2)
    pedir(c)  # whatsapp
    assert _saldo(db, org) == 1.5
    pedir(c, canal="llamada")
    assert _saldo(db, org) == 0.5
    pedir(c)  # el ultimo medio credito
    assert _saldo(db, org) == 0
    r = c.post("/contactos", json={"categoria": "citas", "tipo": "Dentista", "nombre": "Otro", "telefono": "55 9999 0000", "canal": "whatsapp"})
    r = c.post("/encargos", json={"tipo": "cita", "que": "limpieza dental", "modo": "contacto", "contacto_id": r.json()["id"], "autorizo": True, "cuando_texto": "Esta semana"})
    assert r.status_code == 402 and r.json()["detail"]["codigo"] == "creditos_insuficientes" and r.json()["detail"]["faltan"] == 0.5


def test_si_nadie_contesta_se_devuelve_lo_que_costo(listo, db, monkeypatch):
    c, _ = listo
    org = _con_saldo(db, monkeypatch, 1)
    eid = pedir(c)
    assert _saldo(db, org) == 0.5
    e = enc(db, eid)
    assert motor.avanzar(db, e, None, e.contactado_at + timedelta(minutes=125)) == "sin_respuesta"
    db.commit()
    assert _saldo(db, org) == 1
    assert c.get(f"/encargos/{eid}").json()["creditos"] == 0


def test_cancelar_antes_de_que_contesten_devuelve_el_cobro(listo, db, monkeypatch):
    c, _ = listo
    org = _con_saldo(db, monkeypatch, 1)
    eid = pedir(c, canal="llamada")
    assert _saldo(db, org) == 0
    assert c.post(f"/encargos/{eid}/cancelar").status_code == 200
    assert _saldo(db, org) == 1


def test_el_numero_siempre_dice_si_es_whatsapp_o_telefono_normal(listo, db):
    c, _ = listo
    # contacto: el tipo es obligatorio
    assert c.post("/contactos", json={"categoria": "citas", "tipo": "Dentista", "nombre": "Dra. Pérez", "telefono": "55 1234 5678"}).status_code == 422
    # numero suelto: tambien
    assert c.post("/encargos", json={"tipo": "cita", "que": "mesa", "modo": "numero", "destino_telefono": "55 1234 5678", "autorizo": True}).status_code == 422
    r = c.post("/encargos", json={"tipo": "cita", "que": "mesa", "modo": "numero", "destino_telefono": "55 1234 5678", "destino_canal": "llamada", "autorizo": True})
    assert r.status_code == 201 and r.json()["canal_destino"] == "llamada"
    assert enc(db, r.json()["id"]).canal == "llamada"  # se le llamo directo, sin probar WhatsApp


def test_verificar_numero_dice_el_tipo(listo):
    c, _ = listo
    whatsapp.FakeWhatsApp.MISSING = {"+525512345678"}
    try:
        assert c.post("/numeros/verificar", json={"telefono": "55 1234 5678"}).json() == {"telefono": "+525512345678", "canal": "llamada"}
        assert c.post("/numeros/verificar", json={"telefono": "55 9999 0000"}).json()["canal"] == "whatsapp"
        assert c.post("/numeros/verificar", json={"telefono": "12"}).status_code == 422
    finally:
        whatsapp.FakeWhatsApp.MISSING = set()


def test_buscar_el_numero_cuesta_medio_credito_solo_si_lo_encuentra(listo, db, monkeypatch):
    from app.services import numeros
    c, _ = listo
    org = _con_saldo(db, monkeypatch, 1)
    monkeypatch.setattr(numeros, "lugares", lambda *a, **k: [])
    r = c.post("/contactos/buscar", json={"nombre": "Lugar que no existe"})
    assert r.status_code == 200 and r.json()["lugares"] == [] and r.json()["cobrado"] == 0 and _saldo(db, org) == 1
    lugar = {"nombre": "Maximo Bistrot", "telefono": "+525512345678", "direccion": "Tonalá 133", "calificacion": 4.6, "canal": "llamada"}
    monkeypatch.setattr(numeros, "lugares", lambda *a, **k: [lugar])
    r = c.post("/contactos/buscar", json={"nombre": "Maximo Bistrot", "ciudad": "CDMX"})
    assert r.json()["lugares"] == [lugar] and r.json()["cobrado"] == 0.5 and r.json()["saldo"] == 0.5 and _saldo(db, org) == 0.5
    assert c.post("/contactos/buscar", json={"nombre": "Maximo Bistrot"}).status_code == 200
    assert _saldo(db, org) == 0
    assert c.post("/contactos/buscar", json={"nombre": "Maximo Bistrot"}).status_code == 402  # sin saldo no se busca


def test_la_peticion_va_directo_en_el_saludo_sin_pedir_un_momento(monkeypatch):
    from app.services import encargos_agentes as ag
    monkeypatch.setattr("app.config.get_settings", lambda: type("S", (), {"claude_key": ""})())
    p = ag.peticion("plan", "mesa para 6 en Maximo Bistrot", "el sábado")
    assert "mesa para 6 en Maximo Bistrot" in p and "sábado" in p
    s = ag.saludo("planes")
    assert s.startswith("Hola, {{saludo_hora}}. Soy Porfa, la asistente de {{cliente}}.") and "un momento" not in s and "virtual" not in s


def test_si_cuelgan_se_le_avisa_a_la_persona_y_se_dice_cuando_se_reintenta(listo, db, monkeypatch):
    c, llamadas = listo
    avisos = []
    monkeypatch.setattr(motor.push, "notify", lambda db_, plantilla, ctx, user: avisos.append((plantilla, ctx)))
    eid = pedir(c, canal="llamada")
    e = enc(db, eid)
    assert motor.aviso_intento(e) is None  # la primera llamada va en curso: nada que avisar todavia
    motor.handle_call(db, {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "disconnection_reason": "user_hangup", "transcript": "Agent: Hola, buen día."}}, None)
    db.commit()
    e = enc(db, eid)
    reintento = [a for a in avisos if a[0] == "encargo_reintento"]
    assert reintento and "colgaron" in reintento[0][1]["detalle"] and "Vuelvo a intentar" in reintento[0][1]["detalle"] and "cancél" in reintento[0][1]["detalle"]
    aviso = motor.aviso_intento(e)
    assert "Dra. Pérez" in aviso and "Vuelvo a intentar" in aviso and "cancélalo" in aviso
    assert c.get(f"/encargos/{eid}").json()["aviso_intento"] == aviso
    # segundo intento sin contestar: ya no hay mas, no se promete otro
    motor.avanzar(db, e, None, e.contactado_at + timedelta(minutes=130))
    motor.handle_call(db, {"event": "call_ended", "call": {"metadata": {"encargo_id": eid}, "disconnection_reason": "dial_no_answer"}}, None)
    db.commit()
    assert motor.aviso_intento(enc(db, eid)) is None


def test_preguntas_previas_y_las_respuestas_llegan_al_negocio(listo, db, monkeypatch):
    c, llamadas = listo
    monkeypatch.setattr(get_settings(), "claude_key", "")
    r = c.post("/encargos/preguntas", json={"tipo": "plan", "subtipo": "Restaurantes", "que": "ver la reserva más cercana en Maximo Bistrot"})
    assert r.status_code == 200
    qs = r.json()["preguntas"]
    assert 2 <= len(qs) <= 4 and any("personas" in q for q in qs) and any("horarios" in q for q in qs) and any("2 o 3 opciones" in q for q in qs)
    eid = pedir(c, detalles="¿Cuántas personas son?: 6\n¿Qué horarios te sirven?: de 8 a 10 de la noche")
    e = enc(db, eid)
    assert "6" in e.detalles and c.get(f"/encargos/{eid}").json()["detalles"] == e.detalles
    m = db.scalar(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == NEG, WhatsappMessage.direction == "sal").order_by(WhatsappMessage.created_at.desc()))
    assert "Datos:" in m.body and "de 8 a 10 de la noche" in m.body
    assert motor._variables(db, e)["detalles"] == e.detalles


def test_clasificar_sin_llave_no_adivina_y_no_truena(listo, monkeypatch):
    c, _ = listo
    monkeypatch.setattr(get_settings(), "claude_key", "")
    assert c.post("/encargos/clasificar", json={"que": "verificar en el tiffany cafe cuando hay para cenar"}).json() == {"tipo": None, "subtipo": None}


def test_clasificar_valida_lo_que_contesta_el_modelo(monkeypatch):
    from app.services import clasificar as cl
    import types, json as j

    class Fake:
        def __init__(self, **k): pass
        class messages:
            @staticmethod
            def create(**k):
                return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=j.dumps({"tipo": "plan", "subtipo": "Restaurantes"}))])
    monkeypatch.setattr(get_settings(), "claude_key", "x")
    monkeypatch.setitem(__import__("sys").modules, "anthropic", types.SimpleNamespace(Anthropic=Fake))
    assert cl.clasificar("cenar en el Tiffany Cafe") == {"tipo": "plan", "subtipo": "Restaurantes"}


def _busca_lugar(c, db, monkeypatch, fuente, lugar="Tiffany Cafe"):
    monkeypatch.setattr(motor.numeros, "lugar_pedido", lambda que: {"lugar": lugar, "ciudad": "Ciudad de México"})
    eid = c.post("/encargos", json={"tipo": "plan", "subtipo": "Restaurantes", "que": "Quiero ver en el Tiffany Cafe de CDMX la siguiente fecha para cenar", "modo": "busca", "autorizo": True}).json()["id"]
    e = enc(db, eid)
    e.estado, e.vueltas = "preguntando", []
    assert motor.avanzar(db, e, None, fuente=fuente) == "busqueda"
    db.commit()
    return eid


def test_si_nombra_un_lugar_se_busca_ese_lugar_y_no_opciones_parecidas(listo, db, monkeypatch):
    c, llamadas = listo
    consultas = []
    def fuente(q, ciudad):
        consultas.append(q)
        return [{"title": "Quattro Gastronomía Italiana", "phone": "55 1000 0001", "address": "Santa Fe", "totalScore": 4.7},
                {"title": "Tiffany Café Polanco", "phone": "55 1000 0002", "address": "Polanco", "totalScore": 4.5},
                {"title": "Casa Prime", "phone": "55 1000 0003", "address": "Santa Fe", "totalScore": 4.8}]
    eid = _busca_lugar(c, db, monkeypatch, fuente)
    e = enc(db, eid)
    assert consultas[0] == "Tiffany Cafe"  # se busca por el nombre solo (la ciudad va en la ubicacion), no por "Restaurantes"
    assert e.estado == "preguntando" and e.destino_nombre == "Tiffany Café Polanco" and e.modo == "numero" and e.destino_telefono.endswith("10000002")
    assert not (c.get(f"/encargos/{eid}").json()["vueltas"])  # sin opciones que escoger


def test_si_hay_varias_sucursales_salen_solo_esas_y_si_no_hay_se_dice(listo, db, monkeypatch):
    c, llamadas = listo
    dos = lambda q, ciudad: [{"title": "Tiffany Café Polanco", "phone": "55 1000 0002", "address": "Polanco"}, {"title": "Tiffany Café Reforma", "phone": "55 1000 0004", "address": "Reforma"},
                             {"title": "Casa Prime", "phone": "55 1000 0003", "address": "Santa Fe"}]
    eid = _busca_lugar(c, db, monkeypatch, dos)
    v = c.get(f"/encargos/{eid}").json()
    assert v["estado"] == "respuesta" and [o["nombre"] for o in v["vueltas"][-1]["opciones"]] == ["Tiffany Café Polanco", "Tiffany Café Reforma"]
    c.post(f"/encargos/{eid}/cancelar")
    ninguno = lambda q, ciudad: [{"title": "Casa Prime", "phone": "55 1000 0003", "address": "Santa Fe"}]
    eid = _busca_lugar(c, db, monkeypatch, ninguno)
    v = c.get(f"/encargos/{eid}").json()
    assert v["estado"] == "respuesta" and "No encontré el teléfono de Tiffany Cafe" in v["vueltas"][-1]["resumen"] and not v["vueltas"][-1].get("opciones")
    assert v["creditos"] == 0  # no encontro: no se cobra
    c.post(f"/encargos/{eid}/cancelar")


def test_coincide_ignora_acentos_y_palabras_comunes():
    from app.services import numeros
    assert numeros.coincide("Tiffany Café Polanco", "Tiffany Cafe") and numeros.coincide("TIFFANY CAFÉ", "tiffany café")
    assert not numeros.coincide("Casa Prime Santa Fe", "Tiffany Cafe") and not numeros.coincide("Café Punta del Cielo", "Tiffany Cafe")
    assert not numeros.coincide("Tiffany & Co.", "Tiffany Cafe") and numeros.coincide("Pujol", "Restaurante Pujol")  # una joyeria no es el cafe; "restaurante" se puede omitir


def test_el_modelo_chico_va_sin_pensamiento_y_con_margen(monkeypatch):
    """Con el pensamiento prendido Haiku gastaba los 80 tokens razonando y el JSON salia cortado."""
    from app.services import numeros, clasificar as cl, llm
    import types, json as j
    visto = []

    class Fake:
        def __init__(self, **k): pass
        class messages:
            @staticmethod
            def create(**k):
                visto.append(k)
                txt = j.dumps({"lugar": "Tiffany Café", "ciudad": "Ciudad de México"}) if "lugar" in k["messages"][0]["content"] else j.dumps({"tipo": "plan", "subtipo": "Restaurantes"})
                return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text=txt)], stop_reason="end_turn")
    monkeypatch.setattr(get_settings(), "claude_key", "x")
    monkeypatch.setitem(__import__("sys").modules, "anthropic", types.SimpleNamespace(Anthropic=Fake))
    assert numeros.lugar_pedido("cenar en el Tiffany café de CDMX") == {"lugar": "Tiffany Café", "ciudad": "Ciudad de México"}
    assert cl.clasificar("cenar en el Tiffany café")["subtipo"] == "Restaurantes"
    assert len(visto) == 2 and all(k["thinking"] == {"type": "disabled"} and k["max_tokens"] >= 200 for k in visto)


def test_respuesta_cortada_se_avisa_en_el_log(monkeypatch, caplog):
    from app.services import llm
    import types

    class Fake:
        def __init__(self, **k): pass
        class messages:
            @staticmethod
            def create(**k):
                return types.SimpleNamespace(content=[types.SimpleNamespace(type="text", text='{"lugar": "Tiffany')], stop_reason="max_tokens")
    monkeypatch.setattr(get_settings(), "claude_key", "x")
    monkeypatch.setitem(__import__("sys").modules, "anthropic", types.SimpleNamespace(Anthropic=Fake))
    with caplog.at_level("WARNING"):
        assert llm.texto("hola", max_tokens=10).startswith('{"lugar"')
    assert "cortada" in caplog.text


def test_consulta_a_apify_de_un_lugar_es_chica(monkeypatch):
    from app.services import numeros
    enviados = []

    class Resp:
        def raise_for_status(self): pass
        def json(self): return [{"title": "Tiffany Café Polanco", "phone": "55 1000 0002", "address": "Polanco"}]

    class Cliente:
        def __init__(self, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def post(self, url, headers=None, json=None):
            enviados.append(json)
            return Resp()
    monkeypatch.setattr(get_settings(), "apify_token", "x")
    monkeypatch.setattr(numeros.httpx, "Client", Cliente)
    monkeypatch.setattr(numeros.whatsapp, "canal_de", lambda tel: "llamada")
    ops = numeros.lugares("Tiffany Café", "Ciudad de México", n=3, max_resultados=3, filtro=lambda n: numeros.coincide(n, "Tiffany Café"))
    assert enviados[0]["searchStringsArray"] == ["Tiffany Café"] and enviados[0]["maxCrawledPlacesPerSearch"] == 3 and len(ops) == 1


def _mx(y, m, d, h, mi=0):
    from zoneinfo import ZoneInfo
    return datetime(y, m, d, h, mi, tzinfo=ZoneInfo("America/Mexico_City")).astimezone(timezone.utc)


def test_el_horario_de_contacto_depende_del_negocio(monkeypatch):
    from app.services import call_policy as cp
    monkeypatch.setattr(get_settings(), "calls_window_enabled", True)
    assert cp.ventana_de("plan", "Restaurantes") == "comida" and cp.ventana_de("plan", "Bares") == "comida" and cp.ventana_de("cita", "Dentista") == "comercial"
    lunes_8pm, lunes_10pm, domingo_4pm = _mx(2026, 12, 21, 20), _mx(2026, 12, 21, 22), _mx(2026, 12, 27, 16)
    assert not cp.in_window(lunes_8pm) and cp.in_window(lunes_8pm, "comida")  # a un restaurante se le escribe a las 8 pm
    assert not cp.in_window(lunes_10pm, "comida") and cp.in_window(_mx(2026, 12, 21, 10), "comida") and not cp.in_window(_mx(2026, 12, 21, 9, 59), "comida")
    assert cp.in_window(domingo_4pm, "comida") and not cp.in_window(domingo_4pm)  # y en domingo en la tarde
    assert cp.next_open(lunes_10pm, "comida") == _mx(2026, 12, 22, 10)


def test_whatsapp_a_un_restaurante_sale_de_noche_y_el_de_oficina_espera(db, monkeypatch):
    from app.services import whatsapp as wa
    from app.models import WhatsappMessage
    s = get_settings()
    for k, v in dict(whatsapp_enabled=True, whatsapp_provider="fake", whatsapp_allowlist="", whatsapp_require_check=False, calls_window_enabled=True).items():
        monkeypatch.setattr(s, k, v)
    db.query(WhatsappMessage).delete(); db.commit()  # sin mensajes de otras pruebas en la cola
    noche = _mx(2026, 12, 21, 20, 5)
    cena = wa.queue(db, None, "+525511110001", "encargo", "Hola, una mesa para 2", cold=True, now=noche, ventana="comida")
    dentista = wa.queue(db, None, "+525511110002", "encargo", "Hola, una limpieza", cold=True, now=noche)
    cena.not_before = dentista.not_before = None
    db.commit()
    out = wa.flush(db, now=noche)
    db.commit()
    db.expire_all()
    assert out["enviados"] == 1
    por = {m.phone_e164: m.status for m in db.scalars(select(WhatsappMessage).where(WhatsappMessage.phone_e164.in_(["+525511110001", "+525511110002"])))}
    assert por == {"+525511110001": "enviado", "+525511110002": "en_cola"}  # el del dentista espera a la mañana


def test_el_saludo_va_segun_la_hora_y_el_primer_mensaje_de_un_plan_es_relajado():
    from app.services import encargos_agentes as ag
    assert ag.saludo_hora(_mx(2026, 12, 21, 9)) == "buenos días" and ag.saludo_hora(_mx(2026, 12, 21, 15)) == "buenas tardes"
    assert ag.saludo_hora(_mx(2026, 12, 21, 20, 5)) == "buenas noches"
    m = ag.mensaje_inicial("plan", cliente="Juan", que="cenar en Cuerno Masaryk", para=None, cuando=None, con_quien=None, seed="x", detalles="¿Cuántas personas? 2")
    assert "la asistente de Juan" in m and "fecha y hora disponible más cercana" in m
    assert "consumo" not in m and "anticipo" not in m and "cancelación" not in m  # eso se pregunta despues, al apartar
    assert "consumo mínimo" in motor.META["plan"] and "NO preguntes" in motor.META["plan"]


def _busca_cuerno(c, db, items):
    from app.services import numeros
    eid = c.post("/encargos", json={"tipo": "plan", "subtipo": "Restaurantes", "que": "cenar en Cuerno Masaryk", "modo": "busca", "autorizo": True}).json()["id"]
    e = enc(db, eid)
    e.estado, e.vueltas = "preguntando", []
    assert motor.avanzar(db, e, None, fuente=lambda q, ciudad: items) == "busqueda"
    db.commit()
    return eid


CUERNO = {"title": "Cuerno Masaryk", "phone": "55 3386 8713", "address": "Masaryk", "categoryName": "Restaurante mexicano", "website": "http://cuerno.mx/",
          "reserveTableUrl": "https://www.google.com/maps/reserve/v/dine/c/abc?source=pa"}


def test_si_el_lugar_se_reserva_en_linea_la_persona_escoge_como(listo, db, monkeypatch):
    c, llamadas = listo
    monkeypatch.setattr(motor.numeros, "lugar_pedido", lambda que: {"lugar": "Cuerno Masaryk", "ciudad": "Ciudad de México"})
    eid = _busca_cuerno(c, db, [CUERNO])
    r = c.get(f"/encargos/{eid}").json()
    assert r["estado"] == "respuesta" and r["destino_nombre"] is None  # no se le escribio a nadie: la persona decide
    assert "reservar en línea" in r["vueltas"][-1]["resumen"]
    op = r["vueltas"][-1]["opciones"][0]
    assert op["reservar_url"].startswith("https://www.google.com/maps/reserve") and op["web"] == "http://cuerno.mx/" and op["categoria"] == "Restaurante mexicano"
    ok = c.post(f"/encargos/{eid}/en-linea", json={"indice": 0})
    assert ok.status_code == 200 and ok.json()["url"] == op["reservar_url"]
    r = c.get(f"/encargos/{eid}").json()
    assert r["estado"] == "listo" and r["resultado"]["en_linea"] == op["reservar_url"] and r["destino_nombre"] == "Cuerno Masaryk"
    assert c.post(f"/encargos/{eid}/en-linea", json={"indice": 0}).status_code == 409  # ya no esta esperando


def test_en_linea_solo_si_el_lugar_tiene_reservacion_y_que_porfa_pregunte_sigue_igual(listo, db, monkeypatch):
    c, llamadas = listo
    monkeypatch.setattr(motor.numeros, "lugar_pedido", lambda que: {"lugar": "Cuerno Masaryk", "ciudad": "Ciudad de México"})
    sin_link = {k: v for k, v in CUERNO.items() if k != "reserveTableUrl"}
    eid = _busca_cuerno(c, db, [sin_link])  # sin reservacion en linea: se le pregunta directo, como antes
    assert enc(db, eid).estado == "preguntando" and enc(db, eid).destino_nombre == "Cuerno Masaryk"
    c.post(f"/encargos/{eid}/cancelar")
    eid = _busca_cuerno(c, db, [CUERNO])
    assert c.post(f"/encargos/{eid}/en-linea", json={"indice": 3}).status_code == 409
    assert c.post(f"/encargos/{eid}/elegir", json={"indice": 0}).status_code == 200  # "que Porfa pregunte"
    assert enc(db, eid).estado == "preguntando" and enc(db, eid).destino_nombre == "Cuerno Masaryk"
    c.post(f"/encargos/{eid}/cancelar")


def test_el_lugar_encontrado_se_puede_guardar_en_contactos_una_sola_vez(listo, db, monkeypatch):
    c, llamadas = listo
    monkeypatch.setattr(motor.numeros, "lugar_pedido", lambda que: {"lugar": "Cuerno Masaryk", "ciudad": "Ciudad de México"})
    eid = _busca_cuerno(c, db, [{k: v for k, v in CUERNO.items() if k != "reserveTableUrl"}])
    assert c.get(f"/encargos/{eid}").json()["guardable"] is True
    g = c.post(f"/encargos/{eid}/guardar-contacto")
    assert g.status_code == 200 and g.json()["categoria"] == "planes" and g.json()["tipo"] == "Restaurantes" and g.json()["nombre"] == "Cuerno Masaryk"
    assert c.get(f"/encargos/{eid}").json()["guardable"] is False
    assert c.post(f"/encargos/{eid}/guardar-contacto").json()["id"] == g.json()["id"]  # no se duplica
    assert len([x for x in c.get("/contactos").json()["contactos"] if x["nombre"] == "Cuerno Masaryk"]) == 1
    c.post(f"/encargos/{eid}/cancelar")


def test_cancelar_retira_el_primer_mensaje_si_no_salio_y_avisa_si_ya_salio(listo, db):
    c, llamadas = listo
    eid = pedir(c)
    antes = _salientes(db)
    assert len(antes) == 1 and c.post(f"/encargos/{eid}/cancelar").status_code == 200
    db.expire_all()
    assert db.scalar(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == NEG, WhatsappMessage.direction == "sal")).status == "omitido"  # no salio y ya no saldra
    assert len(_salientes(db)) == 1  # y no se le manda un "ya no" a quien nunca recibio nada
    eid = pedir(c)
    for m in db.scalars(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == NEG, WhatsappMessage.status == "en_cola")):
        m.status = "enviado"  # ya salio
    db.commit()
    assert c.post(f"/encargos/{eid}/cancelar").status_code == 200
    ultimo = _salientes(db)[-1]
    assert "ya no será necesario" in ultimo and "muchas gracias" in ultimo


def test_si_el_negocio_contesta_tarde_se_reabre_y_si_ya_cancelaron_no_pasa_nada(listo, db):
    c, llamadas = listo
    db.query(Encargo).filter(Encargo.destino_telefono == NEG, Encargo.estado.in_(motor.EN_CURSO)).update({"estado": "cancelado"}, synchronize_session=False)  # sin encargos de otras pruebas con este numero
    db.commit()
    eid = pedir(c)
    e = enc(db, eid); t0 = e.contactado_at
    assert motor.avanzar(db, e, None, t0 + timedelta(minutes=125)) == "sin_respuesta"
    db.commit()
    assert enc(db, eid).vueltas[-1].get("sin_respuesta") is True
    assert motor.handle_whatsapp(db, Incoming(number=NEG, text="Hola, sí hay lugar el jueves a las 9", id="tarde-1"), Lector()) == "tardio"
    e = enc(db, eid)
    assert e.estado == "preguntando" and not e.vueltas and "hay lugar el jueves" in e.charla and e.sin_leer
    # se lee como cualquier respuesta: Porfa deja lo que dijo el negocio para que la persona decida
    assert motor.avanzar(db, e, Lector(), datetime.now(timezone.utc) + timedelta(minutes=5)) in ("respuesta", "leido", "conversando", "pregunta_al_cliente")
    # cancelado: se guarda el mensaje y no se reabre
    eid2 = pedir(c)
    c.post(f"/encargos/{eid2}/cancelar")
    r = motor.handle_whatsapp(db, Incoming(number=NEG, text="Perdón, ahora sí le contesto", id="tarde-2"), Lector())
    assert r == "ignorado" and enc(db, eid2).estado == "cancelado"


def test_al_apartar_un_plan_va_el_nombre_completo_y_ahi_si_se_piden_las_politicas():
    m = ag.mensaje_apartar(cliente="Juan", que="x", acuerdo="x", horario="Hoy 8:30 pm", para="2 personas", nombre="Juan Manuel Cáceres", plan=True)
    assert "a nombre de Juan Manuel Cáceres" in m and "Hoy 8:30 pm para 2 personas" in m
    assert "consumo mínimo" not in m and "cancelación" not in m  # eso se pregunta cuando el lugar ya confirmó
    # el primer paso del plan y la charla nunca piden las politicas
    assert "NO preguntes consumo mínimo" in motor.META["plan"]
    from app.services.quote_extractor import PROMPT_CONVERSA
    assert "NO preguntes consumo" in motor.META["plan"] and "5c)" in PROMPT_CONVERSA and "COMPLETO" in PROMPT_CONVERSA


def test_si_el_lugar_repite_su_mensaje_automatico_se_le_piden_las_opciones_a_la_persona():
    t = "Porfa: Hola.\nNegocio: Hola, ¿qué día y a qué hora?\nPorfa: ¿tienen lugar hoy?\nNegocio: Hola, ¿qué día y a qué hora?"
    assert motor._negocio_repite(t)
    assert not motor._negocio_repite("Porfa: Hola.\nNegocio: Hola, ¿qué día?\nPorfa: Hoy 9.\nNegocio: Sí, hay lugar.")
    assert not motor._negocio_repite("Porfa: Hola.\nNegocio: Hola, ¿qué día?")


def test_si_el_lugar_pide_el_telefono_al_apartar_se_da_y_la_persona_lo_sabe(listo, db):
    from app.models import User
    c, _ = listo
    eid = pedir(c, canal="llamada")
    motor.handle_call(db, {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "x " * 40}}, Lector())
    assert c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar", "nota": "jueves a las 10"}).status_code == 200
    e = enc(db, eid)
    u = db.get(User, e.created_by)
    u.phone_e164 = "+525512345678"
    db.commit()
    assert e.estado == "confirmando" and not motor.telefono_compartido(e)
    assert not motor._marcar_telefono(db, e, "Gracias, ¿cuál es su teléfono?")  # no va el número: no se marca
    assert "+525512345678" in motor._contexto(db, e) and "Ya autorizó compartirlo" in motor._contexto(db, e)
    assert motor._variables(db, e)["telefono_cliente"] == "+525512345678"
    assert motor._marcar_telefono(db, e, "Claro, su teléfono es 55 1234 5678.")
    db.commit()
    assert motor.telefono_compartido(enc(db, eid)) and c.get(f"/encargos/{eid}").json()["telefono_compartido"] is True
    # en la primera vuelta no se da
    e.estado = "preguntando"
    assert "todavía no lo des" in motor._contexto(db, e) and motor._variables(db, e)["telefono_cliente"] == ""


def test_el_telefono_dictado_con_palabras_tambien_se_detecta():
    assert motor._solo_digitos("es cinco cinco, uno dos tres cuatro, cinco seis siete ocho") == "5512345678"
    assert motor._solo_digitos("55 1234 5678") == "5512345678"


def test_para_reservar_hay_que_tener_nombre_con_apellidos_y_telefono(listo, db):
    c, _ = listo
    cid = c.post("/contactos", json={"categoria": "citas", "tipo": "Dentista", "nombre": "Dra. Pérez", "telefono": "55 9999 0000", "canal": "whatsapp"}).json()["id"]
    cuerpo = {"tipo": "plan", "que": "cenar", "modo": "contacto", "contacto_id": cid, "autorizo": True, "cuando_texto": "Hoy"}
    c.put("/me/profile", json={"first_name": "Juan", "last_name": "", "phone": ""})
    r = c.post("/encargos", json=cuerpo)
    assert r.status_code == 422 and "nombre y apellidos y tu teléfono" in r.json()["detail"] and "Mis datos" in r.json()["detail"]
    assert c.post("/encargos", json={**cuerpo, "modo": "yo"}).status_code == 201  # sin que Porfa contacte a nadie no hace falta
    c.put("/me/profile", json={"first_name": "Juan", "last_name": "Cáceres", "phone": "55 1234 5678"})
    assert c.post("/encargos", json=cuerpo).status_code == 201


def test_apartar_una_cita_tambien_pide_los_datos(listo, db):
    c, _ = listo
    eid = pedir(c, canal="llamada")
    motor.handle_call(db, {"event": "call_analyzed", "call": {"metadata": {"encargo_id": eid}, "transcript": "x " * 40}}, Lector())
    c.put("/me/profile", json={"first_name": "Juan", "last_name": "Cáceres", "phone": ""})
    r = c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar", "nota": "jueves"})
    assert r.status_code == 422 and "tu teléfono" in r.json()["detail"]
    c.put("/me/profile", json={"first_name": "Juan", "last_name": "Cáceres", "phone": "55 1234 5678"})
    assert c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar", "nota": "jueves"}).status_code == 200


def test_apartar_con_horarios_pide_escoger_uno_y_el_mensaje_no_lleva_el_resumen_interno():
    m = ag.mensaje_apartar(cliente="Juan", que="x", acuerdo="", para="2 personas")
    assert "Quiere apartar: lo que nos dijo para 2 personas." in m and "hablamos" not in m


def test_lo_aburrido_se_pregunta_hasta_que_la_persona_y_el_lugar_ya_aceptaron(listo, db):
    c, _ = listo
    eid = pedir(c, tipo="plan", que="cenar")
    ahora = datetime.now(timezone.utc)
    e = _negocio_escribe(db, eid, "Claro, hay mesa el jueves a las 9 pm.", 1)
    assert motor.avanzar(db, e, Lector(horarios=["jueves 9 pm"]), ahora + timedelta(minutes=3)) == "respuesta"
    assert c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar", "nota": "jueves 9 pm"}).status_code == 200
    apartar = _salientes(db)[-1]
    assert "jueves 9 pm" in apartar and "consumo mínimo" not in apartar and "cancelación" not in apartar
    e = _negocio_escribe(db, eid, "Listo, tu mesa queda confirmada.", 2)
    lector = Lector(confirmado=True, inicio_iso="2026-12-24T21:00", lugar="Cuerno", horarios=[], condiciones=None)
    assert motor.avanzar(db, e, lector, ahora + timedelta(minutes=6)) == "pidiendo_detalles"
    pregunta = _salientes(db)[-1]
    assert "consumo mínimo" in pregunta and "política de cancelación" in pregunta
    assert c.get(f"/encargos/{eid}").json()["estado"] == "confirmando"
    e = _negocio_escribe(db, eid, "No hay consumo mínimo; cancelan hasta 24 h antes.", 3)
    assert motor.avanzar(db, e, lector, ahora + timedelta(minutes=10)) == "listo"
    assert motor._detalles_preguntados("Porfa: ¿Hay consumo mínimo?") and not motor._detalles_preguntados("Porfa: Quiere apartar: jueves 9 pm.\nNegocio: ¿Cancelación?")


def test_a_un_restaurante_no_se_le_da_la_zona_ni_la_direccion_del_cliente(listo, db):
    from app.models import Property
    c, _ = listo
    plan = enc(db, pedir(c, tipo="plan", que="cenar"))
    prop = db.scalars(select(Property).limit(1)).first()
    prop.city = "Ciudad de México"
    plan.property_id = prop.id
    db.commit()
    ctx = motor._contexto(db, plan)
    assert "Ciudad de México" not in ctx and "nunca des su dirección, colonia ni zona" in ctx
    assert motor._variables(db, plan)["zona"] == "" and "nunca des su dirección, colonia ni zona" in ag.COMUN
    plan.tipo = "servicio"  # a domicilio, la zona si hace falta
    assert "Zona del cliente: Ciudad de México" in motor._contexto(db, plan) and motor._variables(db, plan)["zona"] == "Ciudad de México"


def test_si_el_lugar_contesta_despues_de_una_respuesta_incompleta_se_reabre_y_la_persona_lo_ve(listo, db):
    c, _ = listo
    db.query(Encargo).filter(Encargo.destino_telefono == NEG, Encargo.estado.in_(motor.EN_CURSO)).update({"estado": "cancelado"}, synchronize_session=False)  # sin encargos de otras pruebas con este numero
    db.commit()
    eid = pedir(c, tipo="plan", que="cenar")
    ahora = datetime.now(timezone.utc)
    e = enc(db, eid)
    motor._dejar_respuesta(db, e, "No dieron nada concreto.", transcripcion="Porfa: Hola\nNegocio: Hola, ¿qué día y hora?", de="negocio", incompleta=True)
    db.commit()
    j = c.get(f"/encargos/{eid}").json()
    assert j["estado"] == "respuesta" and j["negocio_dijo"] is None
    # el lugar escribe horas despues: nadie lo habia visto
    r = motor.handle_whatsapp(db, Incoming(number=NEG, text="¿En qué horario y para qué día sería?", id=f"t1-{eid}"), Lector())
    assert r == "tardio"
    e = enc(db, eid)
    assert e.estado == "preguntando" and "Negocio: Hola, ¿qué día y hora?" in e.charla and e.charla.rstrip().endswith("¿En qué horario y para qué día sería?")
    assert len(e.vueltas) == 0


def test_sin_respuesta_tambien_pide_dia_y_hora_y_muestra_lo_que_escribio_el_lugar(listo, db):
    c, _ = listo
    db.query(Encargo).filter(Encargo.destino_telefono == NEG, Encargo.estado.in_(motor.EN_CURSO)).update({"estado": "cancelado"}, synchronize_session=False)  # sin encargos de otras pruebas con este numero
    db.commit()
    eid = pedir(c, tipo="plan", que="cenar")
    e = enc(db, eid)
    motor._sin_respuesta(db, e)
    db.add(WhatsappMessage(direction="ent", phone_e164=NEG, kind="entrante", body="¿En qué horario y para qué día sería?", status="recibido", external_id=f"x-{eid}"))
    db.commit()
    j = c.get(f"/encargos/{eid}").json()
    assert j["vueltas"][-1]["sin_respuesta"] and j["negocio_dijo"] == "¿En qué horario y para qué día sería?"
    r = c.post(f"/encargos/{eid}/siguiente", json={"accion": "apartar"})
    assert r.status_code == 422 and "Escribe qué día y a qué hora" in r.json()["detail"]


def test_sin_respuesta_no_dice_que_no_pudo_hablar_si_el_lugar_si_contesto(listo, db):
    c, _ = listo
    db.query(Encargo).filter(Encargo.destino_telefono == NEG, Encargo.estado.in_(motor.EN_CURSO)).update({"estado": "cancelado"}, synchronize_session=False)
    db.commit()
    eid = pedir(c, tipo="plan", que="cenar")
    e = enc(db, eid)
    e.charla = "Porfa: Hola\nNegocio: ¿qué día y hora?"
    motor._sin_respuesta(db, e)
    db.commit()
    v = enc(db, eid).vueltas[-1]
    assert "contestó, pero no confirmó nada" in v["resumen"] and "No pude hablar" not in v["resumen"]
    assert "¿qué día y hora?" in (v.get("transcripcion") or "")
