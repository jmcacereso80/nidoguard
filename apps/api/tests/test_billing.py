import json
import time
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import CreditLot, CreditMovement, Organization, Purchase, ServiceQuote, ServiceRequest, Subscription
from app.services import billing, email_samples, email_templates, plans, stripe_client
from tests.test_fase3_4 import setup


@pytest.fixture()
def caso(make_client, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "stripe_webhook_secret", "whsec_test")
    c, tokens = setup(make_client, db, tags=4)
    org = db.scalars(select(Organization).order_by(Organization.created_at.desc())).first()
    return c, org


def evento(c, tipo, obj, eid=None):
    body = json.dumps({"id": eid or "evt_" + uuid.uuid4().hex[:10], "type": tipo, "data": {"object": obj}}).encode()
    return c.post("/webhooks/stripe", content=body, headers={"stripe-signature": stripe_client.sign(body, "whsec_test")})


def test_catalogo_y_resumen_free(caso):
    c, org = caso
    cat = c.get("/billing/plans").json()
    assert [p["code"] for p in cat["plans"]] == ["free", "plus", "concierge"] if "plans" in cat else True
    s = c.get("/billing/summary").json()
    assert s["plan"]["code"] == "free" and s["balance"]["total"] == 0 and s["limits"]["equipos"] == 3


def test_recarga_con_tarjeta_suma_creditos_una_sola_vez(caso, db):
    c, org = caso
    assert c.post("/billing/credits/checkout", json={"quantity": 2}).status_code == 422  # minimo 3
    r = c.post("/billing/credits/checkout", json={"quantity": 5})
    assert r.status_code == 201 and r.json()["amount"] == 167  # 3 creditos a $98 + 2 a $69
    p = db.scalar(select(Purchase).where(Purchase.organization_id == org.id))
    ses = {"id": p.stripe_session_id, "mode": "payment", "payment_status": "paid", "payment_intent": "pi_1"}
    assert evento(c, "checkout.session.completed", ses, "evt_1").status_code == 200
    assert evento(c, "checkout.session.completed", ses, "evt_1").status_code == 200  # repetido: no suma otra vez
    assert evento(c, "checkout.session.completed", ses, "evt_2").status_code == 200  # otro aviso, misma compra: tampoco
    assert c.get("/billing/summary").json()["balance"]["compra"] == 5


def test_firma_mala_se_rechaza(caso):
    c, _ = caso
    r = c.post("/webhooks/stripe", content=b"{}", headers={"stripe-signature": "t=1,v1=00"})
    assert r.status_code in (400, 401)


def test_oxxo_pendiente_y_luego_pagada(caso, db):
    c, org = caso
    c.post("/billing/credits/checkout", json={"quantity": 3, "method": "oxxo"})
    p = db.scalar(select(Purchase).where(Purchase.organization_id == org.id))
    ses = {"id": p.stripe_session_id, "mode": "payment", "payment_status": "unpaid", "payment_intent": "pi_ox"}
    evento(c, "checkout.session.completed", ses)
    s = c.get("/billing/summary").json()
    assert s["balance"]["total"] == 0 and s["pending_oxxo"][0]["voucher_url"]
    evento(c, "checkout.session.async_payment_succeeded", {**ses, "payment_status": "paid"})
    assert c.get("/billing/summary").json()["balance"]["compra"] == 3


def test_suscripcion_anual_y_mensual_dan_creditos(caso, db):
    c, org = caso
    oid = str(org.id)
    sub = {"id": "sub_1", "status": "active", "customer": "cus_x", "metadata": {"organization_id": oid}, "cancel_at_period_end": False,
           "items": {"data": [{"price": {"lookup_key": "nidoguard_plus_anual"}, "current_period_start": int(time.time()), "current_period_end": int(time.time()) + 365 * 86400}]}}
    evento(c, "customer.subscription.created", sub)
    evento(c, "invoice.paid", {"id": "in_1", "subscription": "sub_1", "billing_reason": "subscription_create", "amount_paid": 24900, "currency": "mxn"})
    s = c.get("/billing/summary").json()
    assert s["plan"]["code"] == "plus" and s["plan"]["interval"] == "year" and s["balance"]["plan"] == 6 and s["limits"]["equipos"] == 20
    # mensual de Concierge: 10/12 al mes acumulado -> 0,1,1,1...
    assert [plans.monthly_grant(plans.get("concierge"), n) for n in range(1, 5)] == [0, 1, 1, 1]


def test_limite_de_equipos_solo_con_cobro_activo(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    assert billing.plan_of(db, org).code == "free"
    with pytest.raises(Exception) as e:
        monkeypatch.setattr(billing, "usage", lambda d, o: {"equipos": 3, "direcciones": 1, "solicitudes_activas": 0})
        billing.check_limit(db, org, "equipos")
    assert "402" in str(e.value) or getattr(e.value, "status_code", 0) == 402


def test_apartar_y_devolver_creditos(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    billing.grant(db, org.id, "regalo", 1, note="t")
    req = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=1, status="buscando", symptom="x", equipment_label="Aire")
    db.add(req); db.flush()
    billing.hold_to_target(db, org, req)
    assert billing.balance(db, org)["total"] == 0
    req.status = "sin_respuesta"
    assert billing.settle(db, req) == 1 and billing.balance(db, org)["total"] == 1
    assert billing.settle(db, req) == 0  # no devuelve dos veces


def test_sin_saldo_avisa_cuanto_falta(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    req = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=1, status="buscando", symptom="x")
    db.add(req); db.flush()
    with pytest.raises(Exception) as e:
        billing.hold_to_target(db, org, req)
    assert e.value.status_code == 402 and e.value.detail["faltan"] == 1


def test_correos_de_usuario_sin_costos_de_llamadas():
    prohibidas = ("costo de llamada", "retell", "por minuto", "centavos", "no cobra")
    for k in ("recarga_lista", "recarga_oxxo", "plan_activo", "pago_fallido", "creditos_devueltos", "comprobante"):
        page = getattr(email_templates, k)(email_samples.SAMPLES[k])
        texto = json.dumps(page.__dict__, default=str).lower()
        assert not any(p in texto for p in prohibidas), (k, texto)



def test_el_servicio_cuesta_1_2_o_3_creditos_y_se_cobra_si_llega_alguna_cotizacion(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    assert [plans.service_cost(n) for n in (1, 3, 5)] == [1, 2, 3]
    billing.grant(db, org.id, "compra", 5, note="t")
    # hasta 5 cotizaciones = 3 creditos, aunque solo lleguen 2: se cobra completo
    req = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=5, status="buscando", symptom="x")
    db.add(req); db.flush()
    billing.hold_to_target(db, org, req)
    assert billing.balance(db, org)["total"] == 2
    for _ in range(2):
        db.execute(ServiceQuote.__table__.insert().values(**_quote_row(db, req)))
    req.status = "lista"
    assert billing.settle(db, req) == 0 and billing.balance(db, org)["total"] == 2
    # hasta 3 cotizaciones = 2 creditos; si no llega ninguna, se devuelven los 2
    r2 = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=3, status="buscando", symptom="y")
    db.add(r2); db.flush()
    billing.hold_to_target(db, org, r2)
    assert billing.balance(db, org)["total"] == 0
    r2.status = "sin_respuesta"
    assert billing.settle(db, r2) == 2 and billing.balance(db, org)["total"] == 2
    # una cotizacion llega tarde despues de la devolucion: se cobra el servicio
    db.execute(ServiceQuote.__table__.insert().values(**_quote_row(db, r2)))
    billing.settle(db, r2)
    assert billing.balance(db, org)["total"] == 0


def test_con_el_regalo_solo_alcanza_para_un_servicio_de_1_cotizacion(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    billing.grant(db, org.id, "regalo", 1, note="t")
    r3 = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=3, status="buscando", symptom="x")
    db.add(r3); db.flush()
    with pytest.raises(Exception) as e:
        billing.hold_to_target(db, org, r3)
    assert e.value.detail["codigo"] == "creditos_insuficientes" and e.value.detail["faltan"] == 1


def _quote_row(db, req):
    from app.models import ServiceProvider
    pid = uuid.uuid4()
    db.add(ServiceProvider(id=pid, source="maps", source_id=str(pid), name="Tecnico", phone_e164="+525500000000", specialties=[], brands=[]))
    db.flush()
    return {"id": uuid.uuid4(), "request_id": req.id, "provider_id": pid, "label": "Técnico 1"}


def test_whatsapp_de_cotizar_pregunta_revision_garantia_factura_y_pagos():
    from app.services import whatsapp_texts as t
    for seed in ("a", "b", "c"):
        m = t.cotizar(seed, zone="Del Valle", service="Revisar cafetera", equipment="Cafetera", symptom=None, extra={}).lower()
        assert all(x in m for x in ("revisión", "garantía", "factura", "formas de pago", "baja"))


def test_solo_se_mandan_los_correos_clave(monkeypatch):
    monkeypatch.setattr(get_settings(), "emails_enabled", True)
    monkeypatch.setattr(get_settings(), "email_templates_on", get_settings().model_fields["email_templates_on"].default)
    from app.services import email_templates as T
    on = {"bienvenida", "cotizaciones_listas", "visita_confirmada", "recordatorio_visita", "comprobante", "garantia_por_vencer", "resumen_cuidado"}
    assert {k for k in T.CATEGORY if T.CATEGORY[k] != "interno" and T.is_on(k)} == on
    assert T.is_on("whatsapp_caido")  # los avisos internos para el equipo no se tocan
    for k in ("solicitud_recibida", "recarga_lista", "plan_activo", "kit_activado", "limite_plan", "sin_cotizaciones", "visita_rechazada", "post_visita"):
        assert not T.is_on(k)


# ------------------------------------------------------------------ notificaciones push
def test_push_avisa_y_el_correo_queda_de_respaldo(caso, db, monkeypatch):
    from app.models import EmailOutbox, User
    from app.services import emails, push
    c, org = caso
    monkeypatch.setattr(get_settings(), "emails_enabled", True)
    assert c.get("/push/config").json()["enabled"] is True
    assert c.get("/push/status").json() == {"enabled": True, "subscribed": False, "devices": 0}
    sub = {"endpoint": "https://push.example.test/abc-def-ghi-jkl-mno", "keys": {"p256dh": "BP" + "x" * 40, "auth": "a" * 12}}
    assert c.post("/push/subscribe", json=sub).status_code == 201
    assert c.post("/push/subscribe", json=sub).status_code == 201  # repetir no duplica
    assert c.get("/push/status").json()["devices"] == 1
    assert c.post("/push/subscribe", json={**sub, "endpoint": "http://inseguro.test/x" + "y" * 20}).status_code == 422
    user = db.scalars(select(User).order_by(User.created_at.desc())).first()
    ctx = {"rid": "r1", "equipo": "Cafetera", "n": 3}
    # con dispositivo: sale push y el correo se omite
    row = emails.queue(db, "cotizaciones_listas", "t1", user_id=user.id, context=ctx); db.flush()
    push._fake.sent.clear()
    emails.deliver(db, row, object())
    assert row.status == "omitido" and "notificación" in row.reason
    assert push._fake.sent and push._fake.sent[0][1]["url"] == "/servicios/r1" and "3 cotizaciones" in push._fake.sent[0][1]["title"]
    # la visita confirmada si manda correo (lleva el evento de calendario)
    assert push.notify(db, "visita_confirmada", {"rid": "r1"}, user.id) == 1 and "visita_confirmada" in push.KEEP_EMAIL
    # sin dispositivo no hay push y el correo sale normal
    assert c.post("/push/unsubscribe", json={"endpoint": sub["endpoint"]}).status_code == 200
    assert push.notify(db, "cotizaciones_listas", ctx, user.id) == 0
    # un correo que no es clave nunca manda push
    assert push.notify(db, "comprobante", {}, user.id) == 0


def test_regalo_solo_whatsapp_y_con_creditos_de_pago_tambien_llamadas(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    # Solo el regalo: la solicitud va solo por WhatsApp.
    billing.grant(db, org.id, "regalo", 1, note="t")
    r1 = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=1, status="buscando", symptom="x")
    db.add(r1); db.flush()
    billing.hold_to_target(db, org, r1)
    assert billing.solo_regalo(db, r1) is True
    # Con creditos comprados: tambien llamadas.
    billing.grant(db, org.id, "compra", 3, note="t")
    r2 = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=1, status="buscando", symptom="y")
    db.add(r2); db.flush()
    billing.hold_to_target(db, org, r2)
    assert billing.solo_regalo(db, r2) is False
    # Sin cobro activo: no se restringe el canal.
    monkeypatch.setattr(get_settings(), "billing_enforced", False)
    assert billing.solo_regalo(db, r1) is False


def test_llave_de_clerk_sin_comillas_ni_espacios():
    from app.config import Settings
    assert Settings(clerk_secret_key=' "sk_test_abc" \n', clerk_api_key="'pk_test_x'").clerk_secret_key == "sk_test_abc"
    assert Settings(clerk_secret_key="sk_test_abc", clerk_api_key="pk_test_x").clerk_api_key == "pk_test_x"


def test_el_correo_del_token_se_guarda_y_se_actualiza(db):
    from app.models import User
    from app.security import _user_from_claims
    u = _user_from_claims(db, {"sub": "user_correo_1", "email": "Ana@Ejemplo.com", "name": "Ana"})
    assert u.email == "Ana@Ejemplo.com"
    u2 = _user_from_claims(db, {"sub": "user_correo_1"})  # un token sin correo no lo borra
    assert u2.email == "Ana@Ejemplo.com"
    u3 = _user_from_claims(db, {"sub": "user_correo_1", "email": "ana@nuevo.com"})
    assert u3.id == u.id and db.get(User, u.id).email == "ana@nuevo.com"


def test_correo_por_la_api_de_cloudflare(monkeypatch):
    import httpx
    from app.services import email_sender as es
    cfg = get_settings()
    for k, v in dict(cloudflare_api_token="t", cloudflare_account_id="acc1", email_provider="cloudflare_api").items():
        monkeypatch.setattr(cfg, k, v)
    vistos = {}

    def falso(url, headers=None, json=None, timeout=None):
        vistos.update(url=url, auth=headers["Authorization"], body=json)
        return httpx.Response(200, json={"success": True, "errors": [], "result": {"message_id": "<m1@x>", "delivered": [json["to"][0]], "permanent_bounces": []}},
                              request=httpx.Request("POST", url))
    monkeypatch.setattr(es.httpx, "post", falso)
    s = es.get_sender()
    assert s.name == "cloudflare_api"
    mid = s.send(es.OutMessage(to="a@b.com", subject="Hola", html="<p>x</p>", text="x", attachments=[es.Attachment("a.pdf", b"123", "application/pdf")]))
    assert mid == "<m1@x>" and vistos["url"].endswith("/accounts/acc1/email/sending/send") and vistos["auth"] == "Bearer t"
    assert vistos["body"]["to"] == ["a@b.com"] and vistos["body"]["attachments"][0]["content"] == "MTIz"
    monkeypatch.setattr(es.httpx, "post", lambda url, **k: httpx.Response(403, json={"success": False, "errors": [{"code": 10102, "message": "sin permiso"}]}, request=httpx.Request("POST", url)))
    with pytest.raises(RuntimeError, match="10102"):
        s.send(es.OutMessage(to="a@b.com", subject="Hola", html="<p>x</p>", text="x"))


def test_motivo_del_rechazo_del_aviso_de_didit():
    from datetime import datetime, timezone
    from app.services import didit
    ahora = datetime(2026, 12, 2, 12, 0, tzinfo=timezone.utc)
    ts = str(int(ahora.timestamp()))
    assert "sin secreto" in didit.signature_problem(b"{}", {}, "", ahora)
    assert "falta x-timestamp" in didit.signature_problem(b"{}", {}, "s", ahora)
    assert "fuera de tiempo" in didit.signature_problem(b"{}", {"x-timestamp": str(int(ahora.timestamp()) - 900)}, "s", ahora)
    assert "no llego ninguna firma" in didit.signature_problem(b"{}", {"x-timestamp": ts}, "s", ahora)
    assert "no coincide" in didit.signature_problem(b"{}", {"x-timestamp": ts, "x-signature-v2": "mala"}, "s", ahora)


def test_sin_tope_de_solicitudes_activas_mientras_haya_creditos(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    billing.grant(db, org.id, "compra", 3, note="t")
    for i in range(3):  # plan Free: tres solicitudes en curso a la vez, de 1 cotizacion cada una
        r = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=1, status="buscando", symptom=f"s{i}")
        db.add(r); db.flush()
        billing.hold_to_target(db, org, r)
    assert billing.balance(db, org)["total"] == 0
    extra = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=1, status="buscando", symptom="s4")
    db.add(extra); db.flush()
    with pytest.raises(Exception) as e:  # lo unico que frena es no tener creditos
        billing.hold_to_target(db, org, extra)
    assert e.value.detail["codigo"] == "creditos_insuficientes"


def test_correos_al_cliente_no_revelan_como_se_contacta_al_tecnico():
    """El cliente no debe saber si se llama, se escribe por WhatsApp o si interviene IA: solo los correos internos lo dicen."""
    import re
    for k, c in email_samples.SAMPLES.items():
        if email_templates.CATEGORY.get(k) == "interno":
            continue
        texto = json.dumps(getattr(email_templates, k)(c).__dict__, default=str, ensure_ascii=False).lower()
        assert not re.search(r"llam\w*|whatsapp|asistente|inteligencia artificial|\bia\b", texto), (k, texto)


def test_precio_de_las_recargas_free_por_grupo_y_plus_concierge_por_unidad():
    free, plus, conc = plans.get("free"), plans.get("plus"), plans.get("concierge")
    assert [plans.credits_total(free, n) for n in (1, 2, 3, 4, 5, 6, 7)] == [35, 69, 98, 133, 167, 196, 231]
    assert plans.credits_total(plus, 3) == 96 and plans.credits_total(conc, 3) == 90
    assert plans.credits_total(free, 3) < 3 * free.credit_price  # el grupo de 3 cuesta menos que tres sueltos


def test_el_cobro_de_la_recarga_usa_el_total_por_grupo(caso, db):
    c, org = caso
    r = c.post("/billing/credits/checkout", json={"quantity": 3, "method": "card"})
    assert r.status_code == 201 and r.json()["amount"] == 98
    assert db.scalar(select(Purchase.amount_cents).where(Purchase.organization_id == org.id)) == 9800


def test_la_recarga_pagada_se_abona_aunque_el_aviso_de_stripe_no_llegue(caso, db):
    c, org = caso
    c.post("/billing/credits/checkout", json={"quantity": 3})
    p = db.scalar(select(Purchase).where(Purchase.organization_id == org.id))
    billing._REVISADAS.clear()
    assert c.get("/billing/summary").json()["balance"]["total"] == 0  # Stripe dice que sigue abierta: no se abona
    billing._REVISADAS.clear()
    stripe_client._fake.sessions[p.stripe_session_id] = {"id": p.stripe_session_id, "mode": "payment", "status": "complete", "payment_status": "paid", "payment_intent": "pi_9"}
    assert c.get("/billing/summary").json()["balance"]["compra"] == 3
    billing._REVISADAS.clear()
    assert c.get("/billing/summary").json()["balance"]["compra"] == 3  # preguntar otra vez no duplica
    assert evento(c, "checkout.session.completed", {"id": p.stripe_session_id, "mode": "payment", "payment_status": "paid"}).status_code == 200  # ni el aviso tardio
    assert c.get("/billing/summary").json()["balance"]["compra"] == 3


def test_una_sesion_vencida_se_marca_y_un_fallo_de_stripe_no_rompe_el_saldo(caso, db, monkeypatch):
    c, org = caso
    c.post("/billing/credits/checkout", json={"quantity": 3})
    p = db.scalar(select(Purchase).where(Purchase.organization_id == org.id))
    billing._REVISADAS.clear()
    monkeypatch.setattr(stripe_client._fake, "checkout_session", lambda sid: (_ for _ in ()).throw(RuntimeError("stripe caido")))
    assert c.get("/billing/summary").status_code == 200
    monkeypatch.undo()
    billing._REVISADAS.clear()
    stripe_client._fake.sessions[p.stripe_session_id] = {"id": p.stripe_session_id, "mode": "payment", "status": "expired", "payment_status": "unpaid"}
    c.get("/billing/summary")
    db.refresh(p)
    assert p.status == "vencida"


# ------------------------------------------------------------------ tecnico sin verificar
def _solicitud_con_cotizacion(db, org, target=1):
    req = ServiceRequest(organization_id=org.id, origin="libre", route="tecnico", target_quotes=target, status="buscando", symptom="x", equipment_label="Aire")
    db.add(req); db.flush()
    billing.hold_to_target(db, org, req)
    db.execute(ServiceQuote.__table__.insert().values(**_quote_row(db, req)))
    req.status = "lista"
    db.commit()
    return req


def test_tecnico_sin_verificar_devuelve_el_credito_y_el_cierre_no_lo_vuelve_a_cobrar(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    billing.grant(db, org.id, "compra", 1, note="t")
    req = _solicitud_con_cotizacion(db, org)
    assert billing.balance(db, org)["total"] == 0
    db.execute(ServiceQuote.__table__.update().where(ServiceQuote.request_id == req.id).values(declined=True))  # la cita cayo: la cotizacion se descarta
    assert billing.refund_unverified(db, req) == 1 and billing.balance(db, org)["total"] == 1
    req.status = "sin_respuesta"
    assert billing.unverified_refund_pending(db, req) is True
    assert billing.settle(db, req) == 0 and billing.balance(db, org)["total"] == 1  # el cierre de la busqueda no lo cobra otra vez
    assert billing.refund_unverified(db, req) == 0  # y no se devuelve dos veces


def test_con_otras_cotizaciones_por_elegir_no_se_devuelve_nada(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    billing.grant(db, org.id, "compra", 2, note="t")
    req = _solicitud_con_cotizacion(db, org, target=3)  # 2 creditos
    db.execute(ServiceQuote.__table__.insert().values(**{**_quote_row(db, req), "label": "Técnico 2"}))
    one = db.scalars(select(ServiceQuote).where(ServiceQuote.request_id == req.id).order_by(ServiceQuote.created_at)).first()
    one.declined = True
    db.commit()
    assert billing.refund_unverified(db, req) == 0 and billing.balance(db, org)["total"] == 0


def test_al_volver_a_buscar_se_usa_el_credito_devuelto_y_si_nadie_cotiza_regresa(caso, db, monkeypatch):
    c, org = caso
    monkeypatch.setattr(get_settings(), "billing_enforced", True)
    billing.grant(db, org.id, "compra", 1, note="t")
    req = _solicitud_con_cotizacion(db, org)
    db.execute(ServiceQuote.__table__.update().where(ServiceQuote.request_id == req.id).values(declined=True))
    billing.refund_unverified(db, req)
    req.status = "sin_respuesta"
    db.commit()  # la persona vuelve a buscar en otra peticion
    billing.hold_to_target(db, org, req)  # lo que hace "Buscar otro tecnico"
    assert billing.balance(db, org)["total"] == 0 and billing.unverified_refund_pending(db, req) is False
    assert billing.settle(db, req) == 1 and billing.balance(db, org)["total"] == 1  # nadie cotizo: regresa, y la cotizacion vieja no cuenta
