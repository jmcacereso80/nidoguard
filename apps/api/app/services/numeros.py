"""Buscar el telefono de un negocio (Google Maps via Apify) y saber por donde se le habla: WhatsApp o llamada.
Lo usan los encargos ('Que Porfa busque') y 'buscar el numero' al agregar un contacto."""
import json
import logging
import unicodedata

import httpx

from ..config import get_settings
from . import whatsapp
from .providers import to_e164_mx


def lugares(consulta: str, ciudad: str, *, fuente=None, excluir=(), n: int = 3, max_resultados: int = 12, filtro=None) -> list[dict]:
    """Hasta `n` lugares abiertos con telefono, cada uno con su canal (whatsapp | llamada | None si no se pudo verificar).
    `fuente(consulta, ciudad)` solo se usa en pruebas. `filtro(nombre)` deja solo los que coinciden (para buscar un lugar en especifico)."""
    s = get_settings()
    if fuente is not None:
        items = fuente(consulta, ciudad)
    else:
        if not s.apify_token:
            return []
        body = {"searchStringsArray": [consulta], "locationQuery": f"{ciudad}, México", "maxCrawledPlacesPerSearch": max_resultados, "language": "es", "countryCode": "mx"}
        with httpx.Client(timeout=300) as c:
            r = c.post(f"https://api.apify.com/v2/acts/{s.apify_maps_actor}/run-sync-get-dataset-items", headers={"Authorization": f"Bearer {s.apify_token}"}, json=body)
            r.raise_for_status()
            items = r.json()
    vistos = set(excluir)
    out = []
    for it in items:
        if it.get("permanentlyClosed") or it.get("temporarilyClosed") or not it.get("title"):
            continue
        if filtro is not None and not filtro(str(it["title"])):
            continue
        tel = to_e164_mx(it.get("phoneUnformatted") or it.get("phone") or "")
        if not tel or tel in vistos:
            continue
        vistos.add(tel)
        out.append({"nombre": str(it["title"])[:120], "telefono": tel, "direccion": (it.get("address") or "")[:200], "calificacion": it.get("totalScore"),
                    "canal": whatsapp.canal_de(tel)})  # se verifica una vez, aqui; despues el canal queda guardado y ya no se prueba
        if len(out) == n:
            break
    return out


log = logging.getLogger("porfa.numeros")
GENERICAS = {"restaurante", "restaurant", "cafe", "cafeteria", "bar", "el", "la", "los", "las", "de", "del", "the", "y", "en", "casa", "grupo"}


def _norm(t: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", (t or "").lower()) if unicodedata.category(c) != "Mn")


def coincide(nombre: str, lugar: str) -> bool:
    """El resultado de Maps es el lugar que la persona nombro (por ejemplo 'Tiffany Cafe' coincide con 'Tiffany Café Polanco')."""
    n = _norm(nombre)
    toks = [t for t in _norm(lugar).replace("-", " ").split() if len(t) > 1]
    claves = [t for t in toks if t not in GENERICAS] or toks
    return bool(claves) and all(t in n for t in claves)


def lugar_pedido(que: str) -> dict | None:
    """Si la persona nombro un lugar en concreto ('en el Tiffany Cafe de CDMX'), devuelve {lugar, ciudad}. None si pide algo en general."""
    s = get_settings()
    q = (que or "").strip()
    if not s.claude_key or len(q) < 4:
        return None
    try:
        import anthropic
        r = anthropic.Anthropic(api_key=s.claude_key, timeout=6, max_retries=0).messages.create(
            model=s.care_model, max_tokens=80, messages=[{"role": "user", "content": (
                "Una persona le encarga algo a su asistente: «" + q[:500] + "». ¿Nombró un negocio o lugar EN CONCRETO (por ejemplo 'Tiffany Cafe', 'Dentista Sonrisas', 'Maximo Bistrot')? "
                "Si pidió algo en general (un dentista, un restaurante italiano, un plomero) NO hay lugar. "
                'Responde SOLO un JSON: {"lugar": "nombre del negocio o null", "ciudad": "ciudad o null"}.')}])
        t = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        d = json.loads(t[t.index("{"): t.rindex("}") + 1])
        lugar = d.get("lugar")
        if not isinstance(lugar, str) or len(lugar.strip()) < 3 or lugar.strip().lower() == "null":
            return None
        ciudad = d.get("ciudad") if isinstance(d.get("ciudad"), str) and d.get("ciudad").lower() != "null" else None
        return {"lugar": lugar.strip()[:80], "ciudad": ciudad}
    except Exception:
        log.warning("No se pudo saber si el pedido nombra un lugar; se buscan opciones cerca")
        return None
