"""Tecnicos de confianza: la persona los agrega, les pide cotizacion directo, sin verificar ni selfie, y cuesta 1 credito."""
import uuid

import pytest
from sqlalchemy import delete, select

from app.config import get_settings
from app.models import ServiceCall, ServiceProvider, TrustedProvider
from app.services import trusted, verification, visit_pass, whatsapp_texts
from tests.test_servicios import caso, con_direccion, equipo, pedir  # noqa: F401


@pytest.fixture()
def tc(caso, db):  # noqa: F811
    c, tokens = caso
    db.execute(delete(TrustedProvider))
    db.commit()
    return c, tokens


def agregar(c, **kw):
    body = {"name": "Don Chuy", "phone": "55 1234 5678", "is_whatsapp": True, "asset_ids": []}
    body.update(kw)
    return c.post("/trusted-providers", json=body)


def test_alta_lista_edicion_y_baja(tc, db):
    c, tokens = tc
    r = agregar(c)
    assert r.status_code == 201
    t = r.json()
    assert t["name"] == "Don Chuy" and t["phone"] == "5512345678" and t["is_whatsapp"] is True
    p = db.scalar(select(ServiceProvider).where(ServiceProvider.source == "confianza", ServiceProvider.phone_e164 == "+525512345678"))
    assert p is not None and p.whatsapp_e164 == "+525512345678"  # marcado como WhatsApp: se le escribe por ahi
    assert [x["id"] for x in c.get("/trusted-providers").json()["providers"]] == [t["id"]]
    r = c.patch(f"/trusted-providers/{t['id']}", json={"is_whatsapp": False, "name": "Jesús Pérez"})
    assert r.status_code == 200 and r.json()["is_whatsapp"] is False and r.json()["name"] == "Jesús Pérez"
    db.expire_all()
    p = db.scalar(select(ServiceProvider).where(ServiceProvider.id == p.id))
    assert p.whatsapp_e164 is None and p.name == "Jesús Pérez"  # linea normal: se le llama
    assert c.delete(f"/trusted-providers/{t['id']}").status_code == 204
    db.expire_all()
    assert c.get("/trusted-providers").json()["providers"] == []
    assert db.scalar(select(ServiceProvider).where(ServiceProvider.id == p.id)).status == "descartado"


def test_validaciones(tc):
    c, tokens = tc
    assert agregar(c, phone="123").status_code == 422
    assert agregar(c, name="x").status_code == 422
    assert agregar(c).status_code == 201
    assert agregar(c, name="Otro").status_code == 409  # mismo telefono
    assert agregar(c, phone="5599887766", asset_ids=[str(uuid.uuid4())]).status_code == 404  # equipo que no es de la casa


def test_limite_de_tecnicos(tc, monkeypatch):
    c, tokens = tc
    monkeypatch.setattr(trusted, "MAX_PER_HOME", 2)
    assert agregar(c, phone="5511110001").status_code == 201 and agregar(c, phone="5511110002").status_code == 201
    assert agregar(c, phone="5511110003").status_code == 409


def test_cotizacion_solo_con_el_tecnico_de_confianza(tc, db):
    c, tokens = tc
    con_direccion(c)
    t = agregar(c).json()
    r = pedir(c, equipo(c, db, tokens[0]))
    s = c.post(f"/service-requests/{r['id']}/start", json={"consent": True, "trusted_provider_id": t["id"]})
    assert s.status_code == 200
    out = c.get(f"/service-requests/{r['id']}").json()
    assert out["target_quotes"] == 1 and out["trusted_provider"]["name"] == "Don Chuy"
    llamadas = list(db.scalars(select(ServiceCall).where(ServiceCall.request_id == uuid.UUID(r["id"]))))
    assert len(llamadas) == 1  # no se busca a nadie mas
    p = db.get(ServiceProvider, llamadas[0].provider_id)
    assert p.source == "confianza" and p.phone_e164 == "+525512345678"
    assert out["quote_count"] == 1 and out["quotes"][0]["trusted"] is True and out["quotes"][0]["verified"] is False


def test_solo_el_tecnico_que_atiende_ese_equipo(tc, db):
    c, tokens = tc
    con_direccion(c)
    otro = equipo(c, db, tokens[1], nombre="Lavadora")
    t = agregar(c, asset_ids=[otro["id"] if isinstance(otro, dict) else str(otro)]).json()
    r = pedir(c, equipo(c, db, tokens[0], nombre="Refri"))
    s = c.post(f"/service-requests/{r['id']}/start", json={"consent": True, "trusted_provider_id": t["id"]})
    assert s.status_code == 422 and "no atiende" in s.json()["detail"]


def test_el_tecnico_de_confianza_no_se_verifica_ni_lleva_selfie(tc, db, monkeypatch):
    c, tokens = tc
    s = get_settings()
    monkeypatch.setattr(s, "verification_required", True)
    monkeypatch.setattr(s, "visit_face_required", True)
    t = agregar(c).json()
    db.expire_all()
    p = db.scalar(select(ServiceProvider).where(ServiceProvider.source == "confianza", ServiceProvider.phone_e164 == "+525512345678"))
    assert verification.needs(p) is False
    assert verification.trust(db, p.id)["trusted"] is True
    normal = db.scalar(select(ServiceProvider).where(ServiceProvider.source != "confianza").limit(1))
    if normal is not None:
        assert verification.needs(normal) is True  # a los demas si se les sigue verificando


def test_mensaje_para_tecnico_de_confianza():
    base = dict(zone="Del Valle", service="Revisar", equipment="Microondas", symptom="No calienta")
    msg = whatsapp_texts.cotizar("s1", extra={"confianza": True}, **base)
    assert "técnico de confianza" in msg or "confía en usted" in msg
    assert "vimos en su sitio" not in msg and "aparece en su sitio" not in msg and "su sitio indica" not in msg
    normal = whatsapp_texts.cotizar("s1", extra={}, **base)
    assert "sitio" in normal
