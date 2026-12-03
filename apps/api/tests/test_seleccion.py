"""A quien se le marca primero y cuantas cotizaciones se piden: 1, 3 o 5."""
import uuid

import pytest

from app.models import ServiceProvider
from app.services import provider_ranking as R
from tests.test_servicios import caso, con_direccion, equipo, pedir  # noqa: F401


def prov(nombre, *, fuente="maps", web=True, rating=4.5, contesto=0, intentos=0):
    return ServiceProvider(id=uuid.uuid4(), source=fuente, source_id=nombre, name=nombre, phone_e164="+525500000000", website="https://x.mx" if web else None,
                           rating=rating, answered=contesto, attempts=intentos, specialties=[], brands=[])


def test_el_que_cumple_los_cuatro_es_el_mejor():
    p = prov("completo")
    r = R.classify(p, 0.0, 10, whatsapp=True)
    assert r.score == 100 and r.cumple == 4
    assert R.classify(prov("sin nada", fuente="manual", web=False), 10, 10, whatsapp=False).score == 0


def test_cada_criterio_suma_lo_mismo_y_la_cercania_es_gradual():
    lejos = R.classify(prov("a"), 9, 10, False)
    cerca = R.classify(prov("b"), 1, 10, False)
    assert cerca.score > lejos.score and round(cerca.cerca, 2) == 0.9
    assert R.classify(prov("g", fuente="maps", web=False), 10, 10, False).score == 25  # solo Google
    assert R.classify(prov("w", fuente="manual", web=True), 10, 10, False).score == 25  # solo pagina web
    assert R.classify(prov("m", fuente="manual", web=False), 10, 10, True).score == 25  # solo WhatsApp
    assert not R.classify(prov("m", fuente="manual"), 1, 10, False).google  # Google solo si salio de los mapas


def test_los_de_whatsapp_van_primero_aunque_cumplan_menos():
    wa = prov("whatsapp", fuente="manual", web=False)  # solo WhatsApp y lejos
    top = prov("completo sin whatsapp")  # Google + sitio + cerca, pero sin WhatsApp
    orden = R.rank([(top, 1.0), (wa, 9.0)], 10, lambda p: p.name == "whatsapp")
    assert [r.provider.name for r in orden] == ["whatsapp", "completo sin whatsapp"]


def test_entre_iguales_ordena_por_puntos_y_luego_por_historial():
    a, b, c = prov("a"), prov("b"), prov("c", contesto=9, intentos=10)
    orden = R.rank([(a, 5.0), (b, 2.0), (c, 5.0)], 10, lambda p: False)
    assert [r.provider.name for r in orden] == ["b", "c", "a"]  # b es el mas cercano; c y a empatan y c contesta mas


def test_tamano_de_la_fila_segun_la_meta():
    assert [R.queue_size(n) for n in R.TARGETS] == [12, 12, 20]
    assert R.TARGETS == (1, 3, 5)


def _empezar(c, db, tokens, **body):
    con_direccion(c)
    r = pedir(c, equipo(c, db, tokens[0]))
    res = c.post(f"/service-requests/{r['id']}/start", json={"consent": True, **body})
    return r, res


def test_solo_se_aceptan_3_5_o_10(caso, db):
    c, tokens = caso
    r, res = _empezar(c, db, tokens, target_quotes=4)
    assert res.status_code == 422 and "1, 3 o 5" in res.text
    assert c.get(f"/service-requests/{r['id']}").json()["status"] == "borrador"


@pytest.mark.parametrize("meta", [1, 3, 5])
def test_la_meta_elegida_se_respeta(caso, db, meta):
    c, tokens = caso
    r, res = _empezar(c, db, tokens, target_quotes=meta)
    assert res.status_code == 200
    s = c.get(f"/service-requests/{r['id']}").json()
    assert s["target_quotes"] == meta
    assert s["quote_count"] <= meta and len(s["calls"]) <= R.queue_size(meta)
    if meta == 3:
        assert s["status"] == "lista" and s["quote_count"] == 3
    if meta == 1:
        assert s["status"] == "lista" and s["quote_count"] == 1
    if meta == 5:
        assert s["quote_count"] >= 3  # con los tecnicos de prueba y los que no contestan, se junta lo que hay


def test_sin_meta_se_queda_en_5(caso, db):
    c, tokens = caso
    r, res = _empezar(c, db, tokens)
    assert res.status_code == 200 and c.get(f"/service-requests/{r['id']}").json()["target_quotes"] == 5
