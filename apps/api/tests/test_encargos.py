"""Porfa: contactos de confianza, familia, preferencias y el ciclo de un encargo (preguntando -> respuesta -> confirmando -> listo)."""
from datetime import datetime, timedelta, timezone

import pytest

from app.config import get_settings


@pytest.fixture()
def pc(make_client):
    c = make_client("porfa-1")
    assert c.post("/home", json={"name": "Mi casa"}).status_code == 201
    assert c.put("/me/profile", json={"first_name": "Ana", "last_name": "López", "phone": "55 4321 8765"}).status_code == 200
    return c


def contacto(c, **kw):
    body = {"categoria": "citas", "tipo": "Dentista", "nombre": "Dra. Pérez", "pais": "MX", "telefono": "55 1234 5678", "canal": "whatsapp"}
    body.update(kw)
    return c.post("/contactos", json=body)


def test_contactos_alta_pais_y_baja(pc):
    r = contacto(pc)
    assert r.status_code == 201 and r.json()["telefono"] == "+525512345678"
    assert contacto(pc, pais="CO", telefono="300 123 4567", tipo="Doctor", nombre="Dr. Gómez").json()["telefono"] == "+573001234567"
    assert contacto(pc, telefono="123").status_code == 422
    lista = pc.get("/contactos").json()
    assert len(lista["contactos"]) == 2 and len(lista["catalogo"]["citas"]) == 10 and set(lista["catalogo"]) == {"citas", "servicios", "planes", "empresas"}
    cid = r.json()["id"]
    assert pc.patch(f"/contactos/{cid}", json={"con_quien": "Con María"}).json()["con_quien"] == "Con María"
    assert pc.delete(f"/contactos/{cid}").status_code == 204
    assert len(pc.get("/contactos").json()["contactos"]) == 1


def test_contactos_son_de_cada_hogar(pc, make_client):
    cid = contacto(pc).json()["id"]
    otro = make_client("porfa-2")
    otro.post("/home", json={"name": "Otra casa"})
    assert otro.get("/contactos").json()["contactos"] == []
    assert otro.delete(f"/contactos/{cid}").status_code == 404


def test_familia_y_preferencias(pc):
    f = pc.post("/familia", json={"clase": "mascota", "nombre": "Luna", "detalle": "perro", "notas": "le dan miedo las secadoras"}).json()
    assert pc.get("/familia").json()[0]["nombre"] == "Luna"
    assert pc.put(f"/familia/{f['id']}", json={"clase": "mascota", "nombre": "Luna", "detalle": "gato"}).json()["detalle"] == "gato"
    assert pc.get("/preferencias").json() == {"recordar_dia_antes": True, "recordar_hora_antes": True, "tope_gasto": 800, "forma_pedir": "paso"}
    assert pc.put("/preferencias", json={"tope_gasto": 1200, "forma_pedir": "rapido"}).json()["tope_gasto"] == 1200
    assert pc.delete(f"/familia/{f['id']}").status_code == 204


def test_encargo_ciclo_completo(pc, db, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_email", "porfa-1@test.mx")
    cid = contacto(pc).json()["id"]
    fam = pc.post("/familia", json={"clase": "persona", "nombre": "Sofi", "detalle": "hija"}).json()["id"]
    r = pc.post("/encargos", json={"tipo": "cita", "que": "Limpieza dental", "familiar_id": fam, "modo": "contacto", "contacto_id": cid, "cuando_texto": "Jueves en la tarde", "autorizo": True})
    assert r.status_code == 201
    e = r.json()
    assert e["estado"] == "preguntando" and e["para"] == "Sofi" and e["destino_nombre"] == "Dra. Pérez" and e["creditos"] == 0
    hoy = pc.get("/hoy").json()
    assert [x["id"] for x in hoy["en_eso"]] == [e["id"]] and hoy["necesita_ok"] == []
    # el equipo de Porfa ve el encargo y registra la respuesta
    assert [x["id"] for x in pc.get("/operador/encargos").json()] == [e["id"]]
    r = pc.post(f"/operador/encargos/{e['id']}/respuesta", json={"resumen": "Tiene jueves a las 5 o 6 pm", "precio": "$600", "horarios": ["Jueves 5:00 pm", "Jueves 6:00 pm"], "transcripcion": "Sí, claro…"})
    assert r.json()["estado"] == "respuesta" and r.json()["necesita_ok"] is True
    assert [x["id"] for x in pc.get("/hoy").json()["necesita_ok"]] == [e["id"]]
    # la persona decide apartar: Porfa vuelve a contactar
    r = pc.post(f"/encargos/{e['id']}/siguiente", json={"accion": "apartar", "nota": "a las 6"})
    assert r.json()["estado"] == "confirmando" and r.json()["vueltas"][0]["siguiente"]["accion"] == "apartar"
    inicio = datetime.now(timezone.utc) + timedelta(days=2)
    r = pc.post(f"/operador/encargos/{e['id']}/listo", json={"titulo": "Limpieza dental con la Dra. Pérez", "inicio": inicio.isoformat(), "fin": (inicio + timedelta(hours=1)).isoformat(), "lugar": "Consultorio Dra. Pérez", "folio": "A1"})
    assert r.json()["estado"] == "listo"
    assert [x["id"] for x in pc.get("/hoy").json()["agenda"]] == [e["id"]]
    ics = pc.get(f"/encargos/{e['id']}/ics")
    assert ics.status_code == 200 and "BEGIN:VEVENT" in ics.text and "holaporfa.app" in ics.text and "nidoguard" not in ics.text.lower()


def test_encargo_sin_ok_queda_borrador_y_busca_no_cobra_todavia(pc):
    r = pc.post("/encargos", json={"tipo": "servicio", "que": "Destapar el fregadero", "modo": "busca"})
    assert r.json()["estado"] == "borrador" and r.json()["creditos"] == 0  # la busqueda (0.5) se cobra al encontrar lugares, no al pedirla
    assert pc.post("/encargos", json={"tipo": "servicio", "que": "Algo", "modo": "contacto"}).status_code == 422  # falta a quien
    assert pc.post("/encargos", json={"tipo": "servicio", "que": "Algo", "modo": "numero", "destino_telefono": "12"}).status_code == 422


def test_yo_lo_mando_y_ya_me_contestaron(pc):
    cid = contacto(pc, tipo="Uñas", nombre="Karla Nails").json()["id"]
    e = pc.post("/encargos", json={"tipo": "cita", "que": "uñas con María", "modo": "yo", "contacto_id": cid, "cuando_texto": "el miércoles a las 6", "autorizo": True}).json()
    assert e["estado"] == "borrador"
    m = pc.get(f"/encargos/{e['id']}/mensaje").json()
    assert "de parte de" in m["texto"] and m["enlace"].startswith("https://wa.me/525512345678?text=")
    r = pc.post(f"/encargos/{e['id']}/ya-contestaron", json={"texto": "Sí, a las 6 está libre"})
    assert r.json()["estado"] == "respuesta" and r.json()["vueltas"][0]["de"] == "persona"


def test_bandeja_solo_para_el_equipo(pc, monkeypatch):
    monkeypatch.setattr(get_settings(), "admin_email", "otro@correo.mx")
    assert pc.get("/operador/encargos").status_code == 403


def test_datos_personales_sexo_y_fecha_de_nacimiento(pc):
    assert pc.put("/me/profile", json={"first_name": "Alex", "gender": "no_binario", "birth_date": "1990-05-20"}).status_code == 200
    u = pc.get("/me").json()["user"]
    assert u["gender"] == "no_binario" and u["birth_date"] == "1990-05-20"
    assert pc.put("/me/profile", json={"first_name": "Alex", "gender": "otro"}).status_code == 422
    assert pc.put("/me/profile", json={"first_name": "Alex", "birth_date": "2999-01-01"}).status_code == 422
    # sin mandar los campos no se borran
    assert pc.put("/me/profile", json={"first_name": "Alex"}).status_code == 200
    assert pc.get("/me").json()["user"]["gender"] == "no_binario"


def test_contactos_ver_y_editar_todo(pc):
    cid = contacto(pc).json()["id"]
    r = pc.patch(f"/contactos/{cid}", json={"tipo": "Abogado", "categoria": "servicios", "nombre": "Lic. Ruiz", "telefono": "55 9999 0000",
                                            "canal": "llamada", "con_quien": "Con Ana", "notas": "Solo por la tarde"})
    assert r.status_code == 200
    c = next(x for x in pc.get("/contactos").json()["contactos"] if x["id"] == cid)
    assert (c["tipo"], c["categoria"], c["nombre"], c["telefono"], c["canal"], c["con_quien"], c["notas"]) == \
           ("Abogado", "servicios", "Lic. Ruiz", "+525599990000", "llamada", "Con Ana", "Solo por la tarde")
    # cambiar solo el pais conserva el numero con la lada nueva
    assert pc.patch(f"/contactos/{cid}", json={"pais": "CO", "telefono": "300 123 4567"}).json()["telefono"] == "+573001234567"
    assert pc.patch(f"/contactos/{cid}", json={"pais": "MX"}).json()["telefono"] == "+523001234567"   # mismo numero, lada de Mexico
    assert pc.patch(f"/contactos/{cid}", json={"tipo": "  "}).status_code == 422
    assert pc.patch(f"/contactos/{cid}", json={"categoria": "compras"}).status_code == 422
    assert pc.patch(f"/contactos/{cid}", json={"con_quien": ""}).json()["con_quien"] is None
    assert pc.delete(f"/contactos/{cid}").status_code == 204
    assert cid not in [x["id"] for x in pc.get("/contactos").json()["contactos"]]


def test_quitar_un_encargo_del_historial(pc, db):
    cid = contacto(pc).json()["id"]
    e = pc.post("/encargos", json={"tipo": "cita", "que": "Deslanado", "modo": "contacto", "contacto_id": cid, "autorizo": False}).json()
    assert pc.delete(f"/encargos/{e['id']}").status_code == 204
    assert pc.get(f"/encargos/{e['id']}").status_code == 404
    assert e["id"] not in [x["id"] for x in pc.get("/encargos").json()]
    assert pc.delete(f"/encargos/{e['id']}").status_code == 404
