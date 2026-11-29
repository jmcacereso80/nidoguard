import json
import logging

import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.services.whatsapp_inbound import mask, parse_incoming

NUM = "+525532667724"


def nested(text="Hola, cotizo en 700 pesos", from_me=False, jid="5215532667724@s.whatsapp.net", event="messages.received"):
    return {"event": event, "data": {"messages": {"key": {"id": "ABC123", "fromMe": from_me, "remoteJid": jid}, "messageBody": text}}}


SECRETO = "secreto-de-wasender-de-prueba"


@pytest.fixture()
def cliente(monkeypatch):
    """Cliente que ya manda la firma correcta en la cabecera."""
    monkeypatch.setattr(get_settings(), "whatsapp_webhook_secret", SECRETO)
    monkeypatch.setattr(get_settings(), "whatsapp_capture_file", "")
    c = TestClient(app)
    c.headers.update({"X-Webhook-Signature": SECRETO})
    return c


@pytest.fixture()
def firmado(monkeypatch):
    monkeypatch.setattr(get_settings(), "whatsapp_webhook_secret", SECRETO)
    monkeypatch.setattr(get_settings(), "whatsapp_capture_file", "")
    return TestClient(app)


def test_la_ruta_con_token_ya_no_existe(cliente):
    assert cliente.post("/webhooks/whatsapp/cualquiera", json=nested()).status_code == 404


def test_mensaje_valido_se_recibe(cliente):
    r = cliente.post("/webhooks/whatsapp", json=nested())
    assert r.status_code == 200 and r.json() == {"ok": True, "result": "recibido", "accion": "desconocido"}  # un numero que no es de un tecnico nuestro


def test_cuerpo_invalido_y_demasiado_grande(cliente):
    assert cliente.post("/webhooks/whatsapp", content=b"no es json").status_code == 400
    assert cliente.post("/webhooks/whatsapp", content=b"x" * 300_000).status_code == 413


def test_lo_que_no_es_un_mensaje_personal_se_ignora(cliente):
    for p in (nested(from_me=True), nested(jid="120363000000@g.us"), nested(event="messages.update"), nested(text=""), {"event": "session.status", "data": {"status": "connected"}}, []):
        r = cliente.post("/webhooks/whatsapp", json=p)
        assert r.status_code == 200 and r.json()["result"] == "ignorado"


def test_el_lector_acepta_varias_formas():
    assert parse_incoming(nested()).number == NUM  # 521 + 10 digitos (formato viejo de celular) se normaliza a +52 + 10
    plano = {"event": "messages.received", "data": {"from": "5532667724@s.whatsapp.net", "messageBody": "ok", "id": "Z"}}
    assert parse_incoming(plano).number == NUM and parse_incoming(plano).id == "Z"
    wa = {"event": "messages.received", "data": {"messages": {"key": {"remoteJid": "123456@lid", "cleanedSenderPn": "5215532667724", "id": "Q"},
                                                           "message": {"extendedTextMessage": {"text": "Sí puedo ir mañana"}}}}}
    got = parse_incoming(wa)
    assert got.number == NUM and got.text == "Sí puedo ir mañana"
    assert parse_incoming(nested(jid="445512345678@s.whatsapp.net")) is None  # solo numeros de Mexico


def test_la_captura_guarda_el_aviso_y_el_log_no_lleva_el_texto(cliente, monkeypatch, tmp_path, caplog):
    f = tmp_path / "captura.jsonl"
    monkeypatch.setattr(get_settings(), "whatsapp_capture_file", str(f))
    with caplog.at_level(logging.INFO, logger="nidoguard.whatsapp"):
        cliente.post("/webhooks/whatsapp", json=nested(text="Mi secreto 5512345678"))
    assert json.loads(f.read_text().splitlines()[0])["payload"]["data"]["messages"]["messageBody"] == "Mi secreto 5512345678"
    log = " ".join(r.getMessage() for r in caplog.records)
    assert "secreto" not in log and "5532667724" not in log and "caracteres" in log


def test_el_numero_se_enmascara():
    assert mask("+525532667724") == "+********7724"


def test_con_firma_en_la_cabecera_se_recibe(firmado):
    r = firmado.post("/webhooks/whatsapp", json=nested(), headers={"X-Webhook-Signature": SECRETO})
    assert r.status_code == 200 and r.json()["result"] == "recibido"


def test_sin_firma_o_con_firma_falsa_responde_404(firmado):
    assert firmado.post("/webhooks/whatsapp", json=nested()).status_code == 404
    assert firmado.post("/webhooks/whatsapp", json=nested(), headers={"X-Webhook-Signature": "otra"}).status_code == 404


def test_sin_ningun_secreto_configurado_todo_es_404(monkeypatch):
    monkeypatch.setattr(get_settings(), "whatsapp_webhook_secret", "")
    c = TestClient(app)
    assert c.post("/webhooks/whatsapp", json=nested(), headers={"X-Webhook-Signature": ""}).status_code == 404


def test_la_captura_guarda_nombres_de_cabeceras_y_si_la_firma_coincidio_pero_nunca_el_secreto(firmado, monkeypatch, tmp_path, caplog):
    f = tmp_path / "captura.jsonl"
    monkeypatch.setattr(get_settings(), "whatsapp_capture_file", str(f))
    with caplog.at_level(logging.INFO, logger="nidoguard.whatsapp"):
        firmado.post("/webhooks/whatsapp", json=nested(), headers={"X-Webhook-Signature": SECRETO})
    linea = f.read_text()
    fila = json.loads(linea)
    assert "x-webhook-signature" in fila["headers"] and fila["firma_ok"] is True
    assert SECRETO not in linea and SECRETO not in " ".join(r.getMessage() for r in caplog.records)


def test_el_secreto_acepta_el_nombre_que_ya_puso_en_el_env(monkeypatch):
    from app.config import Settings
    monkeypatch.setenv("WHATSAPP_WEBHOOK_TOKEN_GIVEN", "dado-por-la-pagina")
    assert Settings(_env_file=None).whatsapp_webhook_secret == "dado-por-la-pagina"
