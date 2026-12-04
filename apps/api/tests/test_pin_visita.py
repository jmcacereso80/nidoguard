"""PIN de la visita: el tecnico siempre escribe el PIN de 6 digitos que la persona ve en su pantalla, venga por el enlace o por el QR."""
from app.config import get_settings
from app.services.quote_extractor import AppointmentDraft
from tests.test_etapa_c import Ext, _confirmada_con_pase, agendada, dia, limpiar, usar  # noqa: F401
from tests.test_llamadas_reales import Extractor, analizada, cid, estados, evento, real  # noqa: F401
from tests.test_llegada import _llegada, _pase
from tests.test_servicios import buscar, caso, con_direccion, equipo, pedir  # noqa: F401


def _con_pin(monkeypatch):
    monkeypatch.setattr(get_settings(), "visit_pin_required", True)


def _pin(c, token, k, pin):
    return c.post(f"/visit-pass/{token}/pin", json={"key": k, "pin": pin})


def _vista(c, token, k):
    return c.post(f"/visit-pass/{token}/view", json={"key": k}).json()


def test_el_pase_trae_un_pin_de_seis_digitos_y_la_persona_lo_ve_cuando_quiera(real, db, monkeypatch):
    _con_pin(monkeypatch)
    c, tokens, enviados = real
    rid, ap, p = _confirmada_con_pase(c, db, tokens, enviados)
    assert len(p["pin"]) == 6 and p["pin"].isdigit()
    assert c.get(f"/appointments/{ap['id']}/visit-pass/pin").json() == {"pin": p["pin"]}  # "Mostrar PIN de la visita"
    nuevo = c.post(f"/appointments/{ap['id']}/visit-pass").json()  # un enlace nuevo trae su propio PIN y anula el anterior
    assert c.get(f"/appointments/{ap['id']}/visit-pass/pin").json() == {"pin": nuevo["pin"]}


def test_sin_pase_no_hay_pin_que_mostrar(real, db, monkeypatch):
    c, tokens, enviados = real
    rid, s = agendada(c, db, tokens, enviados, Ext(appt=AppointmentDraft(outcome="confirma", date=dia(3), start_hour=10, end_hour=12, person_name="Luis Pérez")))
    assert analizada(c, len(enviados)).json()["result"] == "completada"
    ap = c.get(f"/service-requests/{rid}").json()["appointment"]
    assert c.get(f"/appointments/{ap['id']}/visit-pass/pin").status_code == 404


def test_sin_pin_no_se_inicia_y_con_el_pin_correcto_si(real, db, monkeypatch):
    _con_pin(monkeypatch)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    pin = c.get(f"/appointments/{ap['id']}/visit-pass/pin").json()["pin"]
    vista = _vista(c, token, k)
    assert vista["llegada"]["requiere_pin"] is True and vista["llegada"]["pin"] == "pendiente"
    assert "pin" not in {x for x in vista if x != "llegada"} and pin not in str(vista)  # el PIN nunca viaja en el enlace del tecnico
    sin = c.post(f"/visit-pass/{token}/start", json={"key": k})
    assert sin.status_code == 409 and "PIN" in sin.json()["detail"]
    mal = _pin(c, token, k, "000000" if pin != "000000" else "111111")
    assert mal.status_code == 422 and "no es correcto" in mal.json()["detail"] and "4 intentos" in mal.json()["detail"]
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).status_code == 409
    bien = _pin(c, token, k, pin)
    assert bien.status_code == 200 and bien.json()["llegada"]["pin"] == "ok"
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).json()["iniciada"]
    assert c.get(f"/appointments/{ap['id']}/visit-pass/pin").status_code == 404  # ya inicio: no hay nada que mostrar


def test_el_pin_se_acepta_con_espacios_o_guiones(real, db, monkeypatch):
    _con_pin(monkeypatch)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    pin = c.get(f"/appointments/{ap['id']}/visit-pass/pin").json()["pin"]
    assert _pin(c, token, k, f"{pin[:3]} {pin[3:]}").status_code == 200


def test_cinco_pins_malos_bloquean_el_enlace_y_uno_nuevo_trae_otro_pin(real, db, monkeypatch):
    _con_pin(monkeypatch)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    pin = c.get(f"/appointments/{ap['id']}/visit-pass/pin").json()["pin"]
    malo = "000000" if pin != "000000" else "111111"
    for _ in range(5):
        assert _pin(c, token, k, malo).status_code == 422
    bloqueado = _pin(c, token, k, pin)  # ni el PIN correcto pasa ya
    assert bloqueado.status_code == 429 and "enlace nuevo" in bloqueado.json()["detail"]
    assert _vista(c, token, k)["llegada"]["pin_intentos_agotados"] is True
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).status_code == 409
    nuevo = c.post(f"/appointments/{ap['id']}/visit-pass").json()
    assert c.post(f"/visit-pass/{token}/view", json={"key": k}).status_code == 410  # el enlace viejo ya no sirve
    token2 = nuevo["url"].rsplit("/", 1)[1]
    k2 = c.post(f"/visit-pass/{token2}/claim").json()["key"]
    assert _pin(c, token2, k2, nuevo["pin"]).status_code == 200


def test_el_pin_va_antes_de_la_ubicacion_y_de_la_selfie(real, db, monkeypatch):
    _con_pin(monkeypatch)
    monkeypatch.setattr(get_settings(), "visit_proximity_required", True)
    c, tokens, enviados = real
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    pin = c.get(f"/appointments/{ap['id']}/visit-pass/pin").json()["pin"]
    sin = _llegada(c, token, k, req.lat, req.lng)  # intenta verificar su llegada sin haber escrito el PIN
    assert sin.status_code == 409 and "PIN" in sin.json()["detail"]
    assert _pin(c, token, k, pin).status_code == 200
    assert _llegada(c, token, k, req.lat + 0.001, req.lng).json()["llegada"]["cerca"] == "ok"
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).json()["iniciada"]


def test_con_el_pin_apagado_todo_sigue_como_antes(real, db, monkeypatch):
    c, tokens, enviados = real  # el conftest lo deja apagado
    rid, ap, token, k, req = _pase(c, db, tokens, enviados)
    assert _vista(c, token, k)["llegada"]["requiere_pin"] is False
    assert c.post(f"/visit-pass/{token}/start", json={"key": k}).json()["iniciada"]
