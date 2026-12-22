"""Buscar el telefono de un negocio (Google Maps via Apify) y saber por donde se le habla: WhatsApp o llamada.
Lo usan los encargos ('Que Porfa busque') y 'buscar el numero' al agregar un contacto."""
import httpx

from ..config import get_settings
from . import whatsapp
from .providers import to_e164_mx


def lugares(consulta: str, ciudad: str, *, fuente=None, excluir=(), n: int = 3, max_resultados: int = 12) -> list[dict]:
    """Hasta `n` lugares abiertos con telefono, cada uno con su canal (whatsapp | llamada | None si no se pudo verificar).
    `fuente(consulta, ciudad)` solo se usa en pruebas."""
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
        tel = to_e164_mx(it.get("phoneUnformatted") or it.get("phone") or "")
        if not tel or tel in vistos:
            continue
        vistos.add(tel)
        out.append({"nombre": str(it["title"])[:120], "telefono": tel, "direccion": (it.get("address") or "")[:200], "calificacion": it.get("totalScore"),
                    "canal": whatsapp.canal_de(tel)})  # se verifica una vez, aqui; despues el canal queda guardado y ya no se prueba
        if len(out) == n:
            break
    return out
