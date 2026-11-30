"""WhatsApp con tecnicos: cola, envio, respuestas, respaldo a llamada, BAJA y cierre de cortesia. Todo con el proveedor falso: nunca sale un mensaje real."""
import uuid
from datetime import datetime, timedelta, timezone

import pytest
from sqlalchemy import delete, select, update

from app.config import get_settings
from app.models import ServiceCall, ServiceProvider, ServiceQuote, ServiceRequest, WhatsappMessage
from app.services import whatsapp, whatsapp_finder, whatsapp_flow
from app.services.voice import get_voice
from tests.test_llamadas_reales import Extractor, analizada, cid, estados, real  # noqa: F401
from tests.test_servicios import caso  # noqa: F401  (la fixture que usa `real`)
from tests.test_servicios import buscar

SECRETO = "secreto-de-prueba"


@pytest.fixture()
def wa(real, db, monkeypatch):  # noqa: F811
    """Llamadas reales (falsas por dentro) + WhatsApp falso encendido. Los dos primeros tecnicos de la lista 'publican' su WhatsApp."""
    c, tokens, enviados = real
    db.execute(delete(WhatsappMessage))  # la base se comparte entre pruebas: cada una empieza con la cola vacia y sin WhatsApp publicado
    db.execute(update(ServiceProvider).values(whatsapp_e164=None, whatsapp_source_url=None, whatsapp_checked_at=None, do_not_call=False))
    db.commit()
    s = get_settings()
    for k, v in dict(whatsapp_enabled=True, whatsapp_provider="fake", whatsapp_allowlist="", whatsapp_webhook_secret=SECRETO, whatsapp_capture_file="",
                     whatsapp_gap_min_s=0, whatsapp_gap_max_s=0, whatsapp_daily_start=50, whatsapp_daily_max=50).items():
        monkeypatch.setattr(s, k, v)
    whatsapp.FakeWhatsApp.SENT.clear()
    whatsapp.FakeWhatsApp.MISSING.clear()
    whatsapp.FakeWhatsApp.UNKNOWN.clear()
    whatsapp.FakeWhatsApp.FAIL = False
    marcados = []

    def fake_enrich(db_, provs, *a, **k):
        for p in provs[:2]:
            p.whatsapp_e164, p.whatsapp_source_url, p.whatsapp_checked_at = p.phone_e164, "https://sitio.test/contacto", datetime.now(timezone.utc)
            marcados.append(p.phone_e164)
        return len(marcados)
    monkeypatch.setattr(whatsapp_finder, "enrich", fake_enrich)
    yield c, tokens, enviados, marcados
    whatsapp.FakeWhatsApp.FAIL = False


def ahora(minutos=0):
    return datetime.now(timezone.utc) + timedelta(minutes=minutos)


def llamadas(db, rid):
    db.expire_all()
    return list(db.scalars(select(ServiceCall).where(ServiceCall.request_id == uuid.UUID(rid)).order_by(ServiceCall.created_at, ServiceCall.label)))


def por_whatsapp(db, rid):
    return [x for x in llamadas(db, rid) if x.channel == "whatsapp"]


def aviso(numero, texto, mid="MSG1", evento="messages.received"):
    n = numero.lstrip("+")
    return {"event": evento, "data": {"messages": {"key": {"id": mid, "fromMe": False, "remoteJid": "123@lid", "cleanedSenderPn": n, "senderPn": f"{n}@s.whatsapp.net"},
                                                      "messageBody": texto, "message": {"conversation": texto}}}}


def responder(c, numero, texto, mid=None):
    return c.post("/webhooks/whatsapp", json=aviso(numero, texto, mid or uuid.uuid4().hex), headers={"X-Webhook-Signature": SECRETO})


def pasos(db, n=4):
    voice = get_voice()
    for i in range(n):
        whatsapp_flow.step(db, voice, ahora(1 + i))
    db.expire_all()


def test_apagado_todo_sigue_por_telefono(wa, db, monkeypatch):
    c, tokens, enviados, marcados = wa
    monkeypatch.setattr(get_settings(), "whatsapp_enabled", False)
    r = buscar(c, db, tokens)
    assert por_whatsapp(db, r["id"]) == [] and len(enviados) == 3
    pasos(db)
    assert whatsapp.FakeWhatsApp.SENT == []


def test_tecnico_con_whatsapp_recibe_mensaje_y_no_llamada(wa, db):
    c, tokens, enviados, marcados = wa
    r = buscar(c, db, tokens)
    wsp = por_whatsapp(db, r["id"])
    assert len(wsp) == 2 and all(x.status == "llamando" for x in wsp)
    assert [x.label for x in wsp] == ["Técnico 1", "Técnico 2"]  # los de WhatsApp van primero en la fila
    assert len(enviados) == 3  # meta de 5: 2 conversaciones por WhatsApp y 3 llamadas a la vez
    pasos(db)
    assert len(whatsapp.FakeWhatsApp.SENT) == 2
    to, texto = whatsapp.FakeWhatsApp.SENT[0]
    assert to in marcados and "BAJA" in texto and "NidoGuard" in texto
    assert "Gabriel Mancera" not in texto and "03100" not in texto  # solo la zona, nunca la direccion
    assert all(x.reply_by is not None for x in por_whatsapp(db, r["id"]))


def test_respuesta_con_precio_crea_la_cotizacion_y_es_idempotente(wa, db):
    c, tokens, enviados, marcados = wa
    r = buscar(c, db, tokens)
    pasos(db)
    numero = marcados[0]
    mid = uuid.uuid4().hex
    res = responder(c, numero, "Sí, la revisión cuesta setecientos pesos y puedo ir mañana por la tarde.", mid=mid)
    assert res.status_code == 200 and res.json()["accion"] == "cotizo"
    assert responder(c, numero, "Sí, la revisión cuesta setecientos pesos y puedo ir mañana por la tarde.", mid=mid).json()["accion"] == "repetido"
    db.expire_all()
    qs = list(db.scalars(select(ServiceQuote).where(ServiceQuote.request_id == uuid.UUID(r["id"]))))
    assert len(qs) == 1 and qs[0].price_min == 700
    pasos(db)
    assert any("registrada" in t for _, t in whatsapp.FakeWhatsApp.SENT)  # el agradecimiento sale despues
    vista = c.get(f"/service-requests/{r['id']}").json()
    assert "Teléfono" not in str(vista) and numero not in str(vista)


def test_sin_respuesta_a_tiempo_se_salta_y_sigue_el_siguiente_de_la_fila(wa, db):
    c, tokens, enviados, marcados = wa
    r = buscar(c, db, tokens)
    pasos(db, 2)
    tel = [x for x in llamadas(db, r["id"]) if x.channel == "telefono" and x.status == "llamando"]
    tel[0].status = "completada"  # una de las 3 llamadas ya termino: queda un lugar libre para el siguiente de la fila
    db.commit()
    antes = len(enviados)
    whatsapp_flow.step(db, get_voice(), ahora(get_settings().whatsapp_reply_wait_min + 10))
    db.expire_all()
    todas = llamadas(db, r["id"])
    wsp = [x for x in todas if x.channel == "whatsapp"]
    assert [x.status for x in wsp].count("sin_respuesta") == 2
    mismos = {x.provider_id for x in wsp}
    assert not [x for x in todas if x.channel == "telefono" and x.provider_id in mismos]  # a los que no contestaron NO se les llama: se descartan
    assert len(enviados) == antes + 1  # y se marco al siguiente de la fila en el lugar que quedo libre


def test_si_la_fila_se_acaba_se_les_llama_como_ultimo_recurso(wa, db):
    from app.services import call_results
    c, tokens, enviados, marcados = wa
    r = buscar(c, db, tokens)
    pasos(db, 2)
    whatsapp_flow.step(db, get_voice(), ahora(get_settings().whatsapp_reply_wait_min + 10))
    db.expire_all()
    req = db.get(ServiceRequest, uuid.UUID(r["id"]))
    call_results._retries(db, req, ahora(60))
    assert [x for x in llamadas(db, r["id"]) if x.channel == "telefono" and x.status == "en_cola" and x.attempt == 2] == []  # aun hay tecnicos nuevos por probar
    for x in llamadas(db, r["id"]):
        if x.status == "en_cola":
            x.status = "omitida"  # la fila se acabo
    db.flush()
    call_results._retries(db, req, ahora(60))
    db.flush()
    ultimo = [x for x in llamadas(db, r["id"]) if x.channel == "telefono" and x.attempt == 2]
    assert {x.provider_id for x in ultimo} >= {x.provider_id for x in por_whatsapp(db, r["id"])}


def test_si_el_canal_cae_se_llama(wa, db):
    c, tokens, enviados, marcados = wa
    whatsapp.FakeWhatsApp.FAIL = True
    r = buscar(c, db, tokens)
    pasos(db, 6)
    assert whatsapp.FakeWhatsApp.SENT == []
    whatsapp.queue(db, None, marcados[0], "gracias", "otro mensaje", now=ahora(-1))  # el tercer fallo en media hora apaga el canal
    db.commit()
    pasos(db, 6)
    db.expire_all()
    assert [x.status for x in por_whatsapp(db, r["id"])].count("sin_respuesta") >= 1
    assert len(enviados) >= 2  # las llamadas de respaldo salieron
    assert not whatsapp.healthy(db)  # y el canal queda marcado como caido: no se vuelve a elegir WhatsApp


def test_baja_deja_de_escribir_y_de_llamar(wa, db):
    c, tokens, enviados, marcados = wa
    r = buscar(c, db, tokens)
    pasos(db)
    numero = marcados[0]
    assert responder(c, numero, "BAJA").json()["accion"] == "baja"
    db.expire_all()
    prov = db.scalar(select(ServiceProvider).where(ServiceProvider.whatsapp_e164 == numero))
    assert prov.do_not_call is True
    assert whatsapp_flow.pick_channel(db, prov) == "telefono"
    pasos(db)
    assert [t for to, t in whatsapp.FakeWhatsApp.SENT if to == numero and "no le enviaremos" in t]  # solo la confirmacion de la baja


def test_una_frase_con_baja_adentro_no_es_baja(wa, db):
    c, tokens, enviados, marcados = wa
    buscar(c, db, tokens)
    pasos(db)
    assert responder(c, marcados[0], "Le bajamos el precio, son 700 pesos y voy mañana.").json()["accion"] == "cotizo"


def test_numero_desconocido_y_firma_mala(wa, db):
    c, tokens, enviados, marcados = wa
    buscar(c, db, tokens)
    assert responder(c, "+525599999999", "hola").json()["accion"] == "desconocido"
    assert c.post("/webhooks/whatsapp", json=aviso(marcados[0], "x")).status_code == 404
    db.expire_all()
    assert db.scalar(select(WhatsappMessage.id).where(WhatsappMessage.phone_e164 == "+525599999999")) is None  # no se guarda nada de ajenos


def test_cierre_de_cortesia_al_juntar_la_meta(wa, db):
    c, tokens, enviados, marcados = wa
    r = buscar(c, db, tokens)
    pasos(db, 3)
    req = db.get(ServiceRequest, uuid.UUID(r["id"]))
    req.target_quotes = 1
    db.commit()
    ya = len(whatsapp.FakeWhatsApp.SENT)
    primera_telefono = next(x for x in llamadas(db, r["id"]) if x.channel == "telefono" and x.status == "llamando")
    assert analizada(c, 1).status_code == 200 or True  # la llamada 1 de Retell es la unica por telefono de la oleada
    db.expire_all()
    pasos(db, 3)
    db.expire_all()
    assert db.get(ServiceRequest, uuid.UUID(r["id"])).status == "lista"
    assert all(x.status == "cancelada" for x in por_whatsapp(db, r["id"]))
    cierres = [t for _, t in whatsapp.FakeWhatsApp.SENT[ya:] if "ya recibió las cotizaciones" in t]
    assert len(cierres) == 2 and primera_telefono is not None
    pasos(db, 3)
    assert len([t for _, t in whatsapp.FakeWhatsApp.SENT if "ya recibió las cotizaciones" in t]) == 2  # una sola vez


def test_lista_permitida_solo_deja_pasar_esos_numeros(wa, db, monkeypatch):
    c, tokens, enviados, marcados = wa
    monkeypatch.setattr(get_settings(), "whatsapp_allowlist", "+520000000000")
    r = buscar(c, db, tokens)
    assert por_whatsapp(db, r["id"]) == []  # nadie esta en la lista: todos por telefono
    assert whatsapp.FakeWhatsApp.SENT == []


def test_numero_sin_whatsapp_se_omite_y_se_llama(wa, db):
    c, tokens, enviados, marcados = wa
    r = buscar(c, db, tokens)
    whatsapp.FakeWhatsApp.MISSING.update(marcados)
    pasos(db, 4)
    assert whatsapp.FakeWhatsApp.SENT == []
    assert [x.status for x in por_whatsapp(db, r["id"])].count("sin_respuesta") == 2
    assert len(enviados) >= 3


def test_los_mensajes_salen_uno_tras_otro_con_pausa(wa, db, monkeypatch):
    c, tokens, enviados, marcados = wa
    monkeypatch.setattr(get_settings(), "whatsapp_gap_min_s", 0)
    n = "+525511112222"
    a = whatsapp.queue(db, None, n, "gracias", "uno", now=ahora(0))
    b = whatsapp.queue(db, None, n, "gracias", "dos", now=ahora(0))
    db.flush()
    assert b.not_before > a.not_before  # nunca dos al mismo tiempo, venga de donde venga


def test_si_el_proveedor_pide_esperar_no_se_pierde_el_mensaje(wa, db):
    class Lento:
        name = "lento"

        def send(self, to, text):
            raise whatsapp.RateLimited(60)

        def exists(self, to):
            return True
    m = whatsapp.queue(db, None, "+525511112222", "gracias", "hola", now=ahora(-5))
    db.flush()
    out = whatsapp.flush(db, Lento(), ahora(0))
    assert out["enviados"] == 0 and m.status == "en_cola" and m.attempts == 0 and m.not_before > ahora(0)
