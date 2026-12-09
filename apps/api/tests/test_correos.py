import re
import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from sqlalchemy import select

from app.config import get_settings
from app.models import (AssetDocument, AssetStatus, CareTask, EmailOutbox, EmailPreference, EmailSuppression, EquipmentAsset, ServiceAppointment,
                        ServiceRequest, User, Warranty)
from app.services import call_policy, email_templates as T, email_triggers, emails
from app.services import requests_flow as F
from app.services.email_sender import FakeSender, OutMessage, SmtpSender, to_mime
from app.services.email_samples import SAMPLES
from tests.test_servicios import buscar, caso, con_direccion, equipo, pedir  # noqa: F401


@pytest.fixture()
def correo(monkeypatch, db):
    db.rollback()
    db.query(EmailOutbox).delete()  # cola vacía: la base se comparte entre pruebas y flush envía primero lo más viejo
    db.commit()
    s = get_settings()
    monkeypatch.setattr(s, "emails_enabled", True)
    monkeypatch.setattr(s, "email_provider", "fake")
    monkeypatch.setattr(s, "emails_allowlist", "")
    monkeypatch.setattr(s, "admin_email", "")
    FakeSender.SENT.clear()
    yield
    FakeSender.SENT.clear()


def filas(db, template=None, rid=None, user_id=None):
    q = select(EmailOutbox).order_by(EmailOutbox.created_at)
    if template:
        q = q.where(EmailOutbox.template == template)
    rows = list(db.scalars(q))
    if rid:
        rows = [r for r in rows if (r.context or {}).get("rid") == rid]
    if user_id:
        rows = [r for r in rows if r.user_id == user_id]
    return rows


def con_clave(db, template, fragmento):
    """Los correos de esta prueba: la base se comparte entre pruebas, así que se cuenta solo lo que lleva el id de este hogar o cita."""
    return [r for r in filas(db, template) if str(fragmento) in r.dedupe_key]


def usuario(db, clerk="correo-user", email="persona@test.mx", **kw):
    u = db.scalar(select(User).where(User.clerk_id == clerk))
    if not u:
        u = User(clerk_id=clerk, email=email, first_name="Ana", **kw)
        db.add(u)
        db.commit()
    return u


# ------------------------------------------------------------------ plantillas
def test_todas_las_plantillas_se_arman_y_las_opcionales_llevan_baja():
    assert set(SAMPLES) == set(T.CATEGORY)
    for k, ctx in SAMPLES.items():
        r = T.render(k, ctx, "Ana", "https://api.nidoguard.com/email/baja/x")
        assert r.subject and "None" not in r.html and "None" not in r.text and "NidoGuard" in r.html and "Mejor vida. Más valor." in r.html
        assert ("Darte de baja" in r.html) == (T.CATEGORY[k] in T.OPTIONAL), k
        assert re.search(r"\b\d{1,2}/\d{1,2}(/\d{2,4})?\b", r.subject) is None, f"{k}: fecha numérica en el asunto"
        assert "Hola, Ana." in r.text


def test_los_correos_no_llevan_direccion_ni_telefonos_de_tecnicos():
    for k in ("visita_confirmada", "recordatorio_visita", "cotizaciones_listas", "visita_rechazada"):
        r = T.render(k, SAMPLES[k], "Ana")
        assert "Gabriel" not in r.html and "+52" not in r.html and "tel:" not in r.html


# ------------------------------------------------------------------ cola
def test_apagado_no_registra_nada(db, monkeypatch):
    monkeypatch.setattr(get_settings(), "emails_enabled", False)
    u = usuario(db)
    assert emails.queue(db, "bienvenida", f"apagado:{u.id}", user_id=u.id) is None
    db.commit()
    assert not filas(db, "bienvenida", user_id=u.id) or all(r.dedupe_key != f"apagado:{u.id}" for r in filas(db, "bienvenida", user_id=u.id))
    assert emails.flush(db) == {"enviados": 0, "omitidos": 0, "fallidos": 0, "reintentos": 0}


def test_un_correo_se_registra_y_se_envia_una_sola_vez(correo, db):
    u = usuario(db, "una-vez")
    assert emails.queue(db, "kit_activado", f"t:una:{u.id}", user_id=u.id, context={"n_tags": 5})
    assert emails.queue(db, "kit_activado", f"t:una:{u.id}", user_id=u.id, context={"n_tags": 5}) is None  # misma clave
    db.commit()
    assert emails.flush(db)["enviados"] >= 1
    mios = [m for m in FakeSender.SENT if m.to == "persona@test.mx"]
    assert len(mios) == 1 and "5 etiquetas" in mios[0].text and "Hola, Ana." in mios[0].text
    assert emails.flush(db)["enviados"] == 0  # ya no queda nada
    assert filas(db, "kit_activado", user_id=u.id)[0].status == "enviado"


def test_preferencias_bloqueos_y_lista_de_pruebas(correo, db, monkeypatch):
    u = usuario(db, "prefs", "prefs@test.mx")
    emails.set_prefs(db, u.id, recordatorios=False)
    a = emails.queue(db, "por_confirmar", f"t:p1:{u.id}", user_id=u.id, context={"n": 2, "dias": 3})
    b = emails.queue(db, "kit_activado", f"t:p2:{u.id}", user_id=u.id, context={"n_tags": 3})  # de cuenta: no se puede apagar
    db.commit()
    emails.flush(db)
    assert a.status == "omitido" and "apago" in a.reason and b.status == "enviado"
    emails.suppress(db, "Bloqueado@Test.mx", "rebote")
    z = emails.queue(db, "prueba", f"t:p3", to_email="bloqueado@test.mx", context={})
    db.commit()
    emails.flush(db)
    assert z.status == "omitido" and z.reason == "bloqueado"
    monkeypatch.setattr(get_settings(), "emails_allowlist", "solo@test.mx")
    y = emails.queue(db, "prueba", "t:p4", to_email="otro@test.mx", context={})
    ok = emails.queue(db, "prueba", "t:p5", to_email="solo@test.mx", context={})
    db.commit()
    emails.flush(db)
    assert y.status == "omitido" and "lista" in y.reason and ok.status == "enviado"


def test_sin_correo_en_el_token_se_pide_a_clerk_y_se_guarda(correo, db, monkeypatch):
    u = usuario(db, "sin-correo", email=None)
    monkeypatch.setattr(emails, "lookup_email", lambda clerk_id: "Real@Correo.mx")
    r = emails.queue(db, "bienvenida", f"t:clerk:{u.id}", user_id=u.id)
    db.commit()
    emails.flush(db)
    assert r.status == "enviado" and FakeSender.SENT[-1].to == "real@correo.mx"
    db.refresh(u)
    assert u.email == "Real@Correo.mx"
    v = usuario(db, "sin-correo-2", email=None)
    monkeypatch.setattr(emails, "lookup_email", lambda clerk_id: None)
    s = emails.queue(db, "bienvenida", f"t:clerk:{v.id}", user_id=v.id)
    db.commit()
    emails.flush(db)
    assert s.status == "omitido" and s.reason == "sin correo"


def test_un_fallo_se_reintenta_y_despues_queda_fallido(correo, db):
    class Roto:
        name = "roto"

        def send(self, msg):
            raise ConnectionError("sin red")
    r = emails.queue(db, "prueba", f"t:roto:{uuid.uuid4()}", to_email="x@test.mx", context={})
    db.commit()
    ahora = datetime.now(timezone.utc)
    for i in range(emails.MAX_ATTEMPTS):
        res = emails.flush(db, Roto(), now=ahora + timedelta(hours=i + 1))
    assert r.status == "fallido" and r.attempts == emails.MAX_ATTEMPTS and "sin red" in r.reason and res["fallidos"] == 1
    assert emails.flush(db, Roto(), now=ahora + timedelta(days=1))["fallidos"] == 0  # un fallido no se vuelve a intentar solo


def test_smtp_arma_el_mensaje_y_se_autentica_con_el_token(monkeypatch):
    s = get_settings()
    monkeypatch.setattr(s, "cloudflare_api_token", "TOKEN-DE-PRUEBA")
    visto = {}

    class FakeSMTP:
        def __init__(self, host, port, context=None, timeout=None):
            visto["host"], visto["port"] = host, port

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def login(self, user, pw):
            visto["login"] = (user, pw)

        def send_message(self, m, from_addr=None, to_addrs=None):
            visto["msg"], visto["from"], visto["to"] = m, from_addr, to_addrs
    monkeypatch.setattr("app.services.email_sender.smtplib.SMTP_SSL", FakeSMTP)
    from app.services.email_sender import Attachment
    SmtpSender().send(OutMessage("ana@test.mx", "Hola", "<p>Hola</p>", "Hola", {"List-Unsubscribe": "<https://x>"}, [Attachment("a.ics", b"BEGIN:VCALENDAR", "text/calendar")]))
    assert visto["host"] == "smtp.mx.cloudflare.net" and visto["port"] == 465 and visto["login"] == ("api_token", "TOKEN-DE-PRUEBA")
    assert visto["from"] == "hola@nidoguard.com" and visto["to"] == ["ana@test.mx"]
    m = visto["msg"]
    assert m["List-Unsubscribe"] == "<https://x>" and m["Reply-To"] == "hola@nidoguard.com"
    assert [p.get_content_type() for p in m.walk()] == ["multipart/mixed", "multipart/alternative", "text/plain", "text/html", "text/calendar"]
    monkeypatch.setattr(s, "cloudflare_api_token", "")
    with pytest.raises(RuntimeError):
        SmtpSender().send(OutMessage("ana@test.mx", "Hola", "<p>Hola</p>", "Hola"))


# ------------------------------------------------------------------ baja y preferencias
def test_baja_con_enlace_firmado_solo_con_post(correo, make_client, db):
    u = usuario(db, "baja-user", "baja@test.mx")
    token = emails.unsubscribe_token(u.id, "recordatorios")
    pub = make_client(None)
    assert pub.get(f"/email/baja/{token}").json()["category"] == "recordatorios"
    assert emails.prefs(db, u.id).recordatorios is True  # abrir el enlace (vista previa, antivirus) no da de baja a nadie
    assert pub.post(f"/email/baja/{token}").status_code == 200
    db.expire_all()
    assert emails.prefs(db, u.id).recordatorios is False and emails.prefs(db, u.id).comercial is True
    assert pub.post(f"/email/baja/{token[:-3]}xyz").status_code == 404
    assert pub.post(f"/email/baja/{emails.unsubscribe_token(u.id, 'servicio')}").status_code == 404  # los de servicio no se apagan
    assert make_client(None).get("/me/email-preferences").status_code == 401
    c = make_client("baja-user")
    assert c.put("/me/email-preferences", json={"comercial": False}).json() == {"recordatorios": False, "comercial": False}
    assert c.get("/me/email-preferences").json()["comercial"] is False


def test_los_correos_opcionales_llevan_el_encabezado_de_baja(correo, db):
    u = usuario(db, "encab", "encab@test.mx")
    emails.queue(db, "por_confirmar", f"t:enc:{u.id}", user_id=u.id, context={"n": 1, "dias": 3})
    emails.queue(db, "kit_activado", f"t:enc2:{u.id}", user_id=u.id, context={"n_tags": 1})
    db.commit()
    emails.flush(db)
    mios = {m.subject: m for m in FakeSender.SENT if m.to == "encab@test.mx"}
    opc, ser = mios["Tienes 1 equipo por confirmar"], mios["Activaste tu kit de NidoGuard"]
    assert opc.headers["List-Unsubscribe-Post"] == "List-Unsubscribe=One-Click" and "/email/baja/" in opc.headers["List-Unsubscribe"]
    assert not ser.headers and "Darte de baja" not in ser.html


# ------------------------------------------------------------------ ola 1: el flujo de servicio
def test_cotizacion_completa_manda_solicitud_y_cotizaciones_una_vez(correo, caso, db):
    c, tokens = caso
    r = buscar(c, db, tokens)
    for _ in range(3):  # volver a consultar no repite nada
        c.get(f"/service-requests/{r['id']}")
    rid = r["id"]
    assert [f.template for f in filas(db, rid=rid)] == ["solicitud_recibida", "cotizaciones_listas"]
    assert filas(db, "cotizaciones_listas", rid)[0].context["n"] == 5
    emails.flush(db)
    textos = " ".join(m.html + m.text for m in FakeSender.SENT)
    assert "Gabriel Mancera" not in textos and "Técnico 1" not in textos and "+52" not in textos


# Las visitas de estas pruebas se agendan con slot_index=1 (pasado mañana): una confirmada para mañana la tomaría el recordatorio por llamada
# de las pruebas de voz real, que comparten base.
def test_visita_confirmada_lleva_el_calendario_adjunto_con_la_direccion_solo_ahi(correo, caso, db):
    c, tokens = caso
    r = buscar(c, db, tokens)
    c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": r["quotes"][0]["id"], "slot_index": 1, "consent": True, "access_notes": "Caseta: dar nombre"})
    ap = c.get(f"/service-requests/{r['id']}").json()["appointment"]
    assert ap["status"] == "confirmada"
    c.get(f"/service-requests/{r['id']}")
    conf = filas(db, "visita_confirmada", r["id"])
    assert len(conf) == 1 and conf[0].context["ap_id"] == ap["id"] and "Gabriel Mancera" not in str(conf[0].context)
    emails.flush(db)
    m = next(x for x in FakeSender.SENT if x.subject.startswith("Visita confirmada"))
    assert "Gabriel Mancera" not in m.html + m.text
    assert len(m.attachments) == 1 and m.attachments[0].filename.endswith(".ics")
    ics = m.attachments[0].content.decode()
    assert "Gabriel Mancera" in ics and "Acceso: Caseta: dar nombre" in ics and "BEGIN:VEVENT" in ics and "TRIGGER:-PT1H" in ics


def test_otra_hora_propuesta_y_visita_rechazada(correo, caso, db):
    c, tokens = caso
    r = buscar(c, db, tokens)
    c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": r["quotes"][0]["id"], "slot_index": 0, "consent": True})
    req = db.get(ServiceRequest, uuid.UUID(r["id"]))
    ap = db.scalar(select(ServiceAppointment).where(ServiceAppointment.request_id == req.id))
    ap.status, ap.proposal_round = "por_reprogramar", 1
    ap.proposed_slot = {"date": (date.today() + timedelta(days=3)).isoformat(), "start_hour": 10, "end_hour": 13}
    email_triggers.sync(db, req)
    email_triggers.sync(db, req)
    db.commit()
    assert len(filas(db, "visita_reprogramar", r["id"])) == 1
    F.respond(db, req, ap, False, None, None)  # la persona deja la visita
    db.commit()
    rech = filas(db, "visita_rechazada", r["id"])
    assert len(rech) == 1 and rech[0].context["quedan"] == 4
    assert not filas(db, "sin_cotizaciones", r["id"])  # todavía hay cotizaciones: no se dice "nadie cotizó"


def test_sin_cotizaciones_avisa_y_dice_si_se_puede_ampliar(correo, caso, db, monkeypatch):
    c, tokens = caso

    class Vacia:
        def search(self, city, specialty):
            return []
    monkeypatch.setattr(F, "get_source", lambda: Vacia())
    monkeypatch.setattr(F, "candidates", lambda *a, **k: [])
    con_direccion(c, "Ciudad Vacia")
    r = pedir(c, equipo(c, db, tokens[0]))
    c.post(f"/service-requests/{r['id']}/start", json={"consent": True})
    c.get(f"/service-requests/{r['id']}")
    c.get(f"/service-requests/{r['id']}")
    f = filas(db, "sin_cotizaciones", r["id"])
    assert len(f) == 1 and f[0].context["puede_ampliar"] is True
    assert not filas(db, "cotizaciones_listas", r["id"])


def test_fabricante_confirma_y_la_tienda_con_garantia_avisa(correo, caso, db):
    c, tokens = caso
    con_direccion(c)
    a = equipo(c, db, tokens[0], "Licuadora Oster", "Oster", "Licuadora")
    r = pedir(c, a, "El motor no gira y la jarra gotea.")
    c.post(f"/service-requests/{r['id']}/start", json={"consent": True, "phone": "55 1234 5678"})
    c.get(f"/service-requests/{r['id']}")
    assert [f.template for f in filas(db, rid=r["id"])] == ["solicitud_recibida", "cita_fabricante"]
    cita = filas(db, "cita_fabricante", r["id"])[0]
    assert cita.context["folio"].startswith("OS-") and cita.context["centro"]
    # con la tienda cubriendo la garantía no se llama al fabricante: solo se avisa
    b = equipo(c, db, tokens[1], "Cafetera", "Oster", "Cafetera")
    c.put(f"/assets/{b['id']}/service-contacts", json={"store_name": "Liverpool", "store_phone": "55 5555 5555", "store_until": (date.today() + timedelta(days=60)).isoformat()})
    r2 = pedir(c, b, "No calienta el agua de la cafetera.")
    s = c.post(f"/service-requests/{r2['id']}/start", json={"consent": True, "phone": "55 1234 5678"})
    assert s.status_code == 200
    c.get(f"/service-requests/{r2['id']}")
    assert [f.template for f in filas(db, rid=r2["id"])] == ["garantia_tienda"] and not filas(db, "fabricante_sin_cita", r2["id"])
    assert filas(db, "garantia_tienda", r2["id"])[0].context["tienda"] == "Liverpool"


def test_recordatorio_y_despues_de_la_visita(correo, caso, db):
    c, tokens = caso
    r = buscar(c, db, tokens)
    c.post(f"/service-requests/{r['id']}/schedule", json={"quote_id": r["quotes"][0]["id"], "slot_index": 0, "consent": True})
    c.get(f"/service-requests/{r['id']}")
    ap = db.scalar(select(ServiceAppointment).where(ServiceAppointment.request_id == uuid.UUID(r["id"])))
    ahora = datetime.now(timezone.utc)
    mios = lambda t: len(filas(db, t, r["id"]))
    ap.address_shared_at = ahora - timedelta(days=3)
    ap.starts_at, ap.ends_at = ahora + timedelta(hours=20), ahora + timedelta(hours=22)
    db.commit()
    email_triggers.scan_reminders(db, ahora)
    email_triggers.scan_reminders(db, ahora)
    db.commit()
    assert mios("recordatorio_visita") == 1  # una sola vez aunque la revisión corra cada minuto
    ap.address_shared_at = ahora - timedelta(hours=2)  # confirmada con poco tiempo: ya basta con el correo de confirmación
    ap.starts_at = ahora + timedelta(hours=8)
    db.commit()
    email_triggers.scan_reminders(db, ahora)
    db.commit()
    assert mios("recordatorio_visita") == 1
    ap.starts_at, ap.ends_at = ahora - timedelta(hours=6), ahora - timedelta(hours=4)
    db.commit()
    email_triggers.scan_post_visit(db, ahora)
    email_triggers.scan_post_visit(db, ahora)
    db.commit()
    assert mios("post_visita") == 1
    ap.status = "realizada"
    db.commit()
    email_triggers.scan_post_visit(db, ahora + timedelta(days=1))
    db.commit()
    assert mios("post_visita") == 1  # una visita ya cerrada no vuelve a preguntar


# ------------------------------------------------------------------ ola 2: cuenta y equipos
def test_kit_activado_y_bienvenida(correo, caso, db):
    c, tokens = caso
    u = db.scalar(select(User).where(User.clerk_id.like("%")).order_by(User.created_at.desc()))
    kits = filas(db, "kit_activado")
    assert kits and kits[-1].context["n_tags"] == 6
    email_triggers.welcome(db, u)
    email_triggers.welcome(db, u)
    db.commit()
    assert len(filas(db, "bienvenida", user_id=u.id)) == 1


def test_equipos_por_confirmar_a_los_3_y_a_los_10_dias(correo, caso, db):
    c, tokens = caso
    a = equipo(c, db, tokens[0])
    row = db.get(EquipmentAsset, uuid.UUID(a["id"]))
    row.status = AssetStatus.por_confirmar
    ahora = datetime.now(timezone.utc)
    row.created_at = ahora - timedelta(days=1)
    db.commit()
    mios = lambda: len(con_clave(db, "por_confirmar", row.organization_id))
    email_triggers.scan_to_confirm(db, ahora)
    db.commit()
    assert mios() == 0
    row.created_at = ahora - timedelta(days=4)
    db.commit()
    for _ in range(2):
        email_triggers.scan_to_confirm(db, ahora)
        db.commit()
    assert mios() == 1 and con_clave(db, "por_confirmar", row.organization_id)[0].context["dias"] == 3
    for dias in (7, 8):
        email_triggers.scan_to_confirm(db, ahora + timedelta(days=dias))
        db.commit()
    assert mios() == 2  # ya van más de 10 días: un segundo aviso, no más
    row.status = AssetStatus.completo
    db.commit()
    email_triggers.scan_to_confirm(db, ahora + timedelta(days=30))
    db.commit()
    assert mios() == 2


def test_garantia_por_vencer_a_30_y_a_7_dias(correo, caso, db):
    c, tokens = caso
    a = equipo(c, db, tokens[0], "Lavadora LG")
    row = db.get(EquipmentAsset, uuid.UUID(a["id"]))
    doc = AssetDocument(asset_id=row.id, organization_id=row.organization_id, kind="garantia", filename="g.pdf", storage_key=f"k/{uuid.uuid4()}", content_type="application/pdf", size=10)
    db.add(doc)
    db.flush()
    hoy = date.today()
    db.add(Warranty(asset_id=row.id, organization_id=row.organization_id, document_id=doc.id, ends_on=hoy + timedelta(days=45)))
    db.commit()
    mios = lambda: [r for r in filas(db, "garantia_por_vencer") if r.context.get("asset_id") == str(row.id)]
    for dias in (0, 20, 21, 40, 46):
        email_triggers.scan_warranties(db, hoy + timedelta(days=dias))
        db.commit()
        if dias == 0:
            assert mios() == []  # todavía falta mucho
        if dias == 21:
            assert len(mios()) == 1  # el aviso de 30 días ya salió y no se repite
    assert len(mios()) == 2 and mios()[-1].context["dias"] == 5 and mios()[0].context["equipo"] == "Lavadora LG"  # a 5 días: segundo aviso; ya vencida (día 46) no se avisa


def test_resumen_de_cuidados_solo_los_lunes_y_si_hay_algo(correo, caso, db):
    c, tokens = caso
    a = equipo(c, db, tokens[0])
    row = db.get(EquipmentAsset, uuid.UUID(a["id"]))
    lunes = datetime(2026, 12, 7, 16, 0, tzinfo=timezone.utc)  # lunes 10:00 en México
    for t in db.scalars(select(CareTask).where(CareTask.asset_id == row.id)):
        db.delete(t)
    db.commit()
    mios = lambda: con_clave(db, "resumen_cuidado", row.organization_id)
    email_triggers.scan_care_digest(db, lunes)
    db.commit()
    assert mios() == []  # nada pendiente
    db.add(CareTask(asset_id=row.id, organization_id=row.organization_id, title="Limpiar el filtro", every_n=3, every_unit="mes", status="confirmada", next_due=date(2026, 12, 9)))
    db.commit()
    for cuando in (lunes + timedelta(days=1), lunes.replace(hour=14)):  # martes; y lunes 8:00 en México (todavía temprano)
        email_triggers.scan_care_digest(db, cuando)
        db.commit()
    assert mios() == []
    for _ in range(2):
        email_triggers.scan_care_digest(db, lunes)
        db.commit()
    assert len(mios()) == 1
    ctx = mios()[0].context
    assert ctx["total"] == 1 and ctx["items"][0]["titulo"] == "Limpiar el filtro"


# ------------------------------------------------------------------ ola 3: interno
def test_tope_de_gasto_para_juan_y_sin_resumen_diario(correo, db, monkeypatch):
    s = get_settings()
    ahora = datetime(2026, 12, 8, 15, 0, tzinfo=timezone.utc)  # 9:00 en México
    assert email_triggers.scan_admin(db, ahora) == 0  # sin ADMIN_EMAIL no se manda nada
    monkeypatch.setattr(s, "admin_email", "juan@test.mx")
    assert email_triggers.scan_admin(db, ahora) == 0  # el resumen diario ya no existe
    monkeypatch.setattr(call_policy, "spent", lambda *a, **k: s.max_cost_per_day_usd + 1)
    assert email_triggers.scan_admin(db, ahora + timedelta(hours=1)) == 1  # tope alcanzado
    assert email_triggers.scan_admin(db, ahora + timedelta(hours=2)) == 0
    db.commit()
    emails.flush(db)
    asuntos = [m.subject for m in FakeSender.SENT if m.to == "juan@test.mx"]
    assert any("tope de gasto" in a for a in asuntos) and not any("resumen" in a for a in asuntos)


def test_tick_corre_las_revisiones_y_envia(correo, caso, db, monkeypatch):
    from app.services import call_results
    from app.services.voice import FakeVoice
    c, tokens = caso
    r = buscar(c, db, tokens)
    out = call_results.tick(db, FakeVoice())
    assert out["correos"]["enviados"] >= 2
    asuntos = [m.subject for m in FakeSender.SENT]
    assert any(a.startswith("Ya tienes 5 cotizaciones") for a in asuntos)


def test_nuevo_cliente_avisa_a_new_client_email(correo, db, monkeypatch):
    """Cada persona nueva genera un aviso interno a NEW_CLIENT_EMAIL, una sola vez, aunque no haya ADMIN_EMAIL."""
    from app.services import email_triggers
    monkeypatch.setattr(get_settings(), "new_client_email", "dueno@example.com")
    u = usuario(db, "nuevo-cliente")
    email_triggers.new_client_alert(db, u)
    email_triggers.new_client_alert(db, u)
    db.commit()
    rows = [r for r in filas(db, "nuevo_cliente") if r.dedupe_key == f"nuevo_cliente:{u.id}"]
    assert len(rows) == 1 and rows[0].to_email == "dueno@example.com"
    emails.flush(db)
    assert [m for m in FakeSender.SENT if m.to == "dueno@example.com"]


def test_nuevo_cliente_sin_destino_no_hace_nada(correo, db, monkeypatch):
    from app.services import email_triggers
    monkeypatch.setattr(get_settings(), "new_client_email", "")
    u = usuario(db, "nuevo-sin-destino")
    email_triggers.new_client_alert(db, u)
    db.commit()
    assert not [r for r in filas(db, "nuevo_cliente") if r.dedupe_key == f"nuevo_cliente:{u.id}"]
