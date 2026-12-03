"""A quien se le escribe o llama primero. Cuatro criterios, cada uno vale lo mismo:

1. Cercania: mientras mas cerca de la casa, mas puntos.
2. Perfil de negocio de Google (esta en los mapas) y con telefono.
3. Tiene pagina web.
4. Tiene WhatsApp publicado en su propio sitio (y se le puede escribir: numero permitido y canal sano).

Los que tienen WhatsApp van PRIMERO (es menos riesgoso que llamar en frio); dentro de cada grupo, el que cumple mas criterios.
El historial de contestar y la calificacion solo desempatan.
"""
from dataclasses import dataclass
from typing import Callable

from ..models import ServiceProvider

TARGETS = (1, 3, 5, 10)  # cuantas cotizaciones puede pedir la persona (la app ofrece 1, 3 y 10)
DEFAULT_TARGET = 3
POINTS = 25.0  # cada criterio aporta hasta 25 de 100


def queue_size(target: int) -> int:
    """Cuantos tecnicos se forman en la fila: de sobra, porque muchos no contestan. 3 -> 12, 5 -> 20, 10 -> 40."""
    return min(40, max(12, target * 4))


@dataclass
class Ranked:
    provider: ServiceProvider
    distance_km: float
    cerca: float  # 0 a 1
    google: bool
    web: bool
    whatsapp: bool
    score: float  # 0 a 100

    @property
    def cumple(self) -> int:
        """Cuantos de los 4 cumple (la cercania cuenta si esta en la mitad mas cercana del radio)."""
        return int(self.cerca >= 0.5) + int(self.google) + int(self.web) + int(self.whatsapp)


def classify(p: ServiceProvider, distance_km: float, radius_km: float, whatsapp: bool) -> Ranked:
    cerca = max(0.0, min(1.0, 1 - distance_km / radius_km)) if radius_km > 0 else 0.0
    google = p.source == "maps" and bool(p.phone_e164)
    web = bool((p.website or "").strip())
    score = cerca * POINTS + (POINTS if google else 0) + (POINTS if web else 0) + (POINTS if whatsapp else 0)
    return Ranked(p, distance_km, cerca, google, web, whatsapp, round(score, 2))


def rank(items: list[tuple[ServiceProvider, float]], radius_km: float, whatsapp_ok: Callable[[ServiceProvider], bool]) -> list[Ranked]:
    out = [classify(p, d, radius_km, bool(whatsapp_ok(p))) for p, d in items]

    def key(r: Ranked):
        p = r.provider
        historial = (p.answered + 1) / (p.attempts + 2)  # contesta seguido: suavizado para que uno con 1 de 1 no parezca perfecto
        return (not r.whatsapp, -r.score, -historial, -(p.rating or 0), r.distance_km)
    out.sort(key=key)
    return out
