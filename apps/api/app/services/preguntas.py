"""Preguntas previas: lo que Porfa necesita saber ANTES de pedir, para no tener que preguntarselo a la persona a media charla.

Cambian segun lo que se pide (una mesa en un restaurante no se pregunta igual que una cita con el dentista). Las arma Claude;
si falla, salen las de siempre de cada tipo. Son opcionales: la persona puede dejarlas vacias."""
import json
import logging

from ..config import get_settings

log = logging.getLogger("porfa.preguntas")
MAX = 4

BASE = {
    "cita": ["¿Qué día y horario te conviene más? Si tienes 2 o 3 opciones, dímelas todas.", "¿Hay algún día u horario que NO puedas?", "¿Algo que deba saber el lugar antes (primera vez, motivo)?"],
    "servicio": ["¿Qué pasa exactamente? (qué falla o qué necesitas)", "¿Qué días y horarios puede recibir alguien en casa?", "¿Hay un presupuesto máximo?"],
    "plan": ["¿Cuántas personas son?", "¿Qué día y hora quieres? Si tienes 2 o 3 opciones, dímelas todas.", "¿Qué horarios te sirven? (por ejemplo, de 8 a 10 de la noche)", "¿Algún pendiente especial? (cumpleaños, alergias, terraza o interior)"],
    "empresa": ["¿Tienes número de folio, cuenta o contrato?", "¿Qué solución esperas?", "¿Desde cuándo pasa esto?"],
}
RESTAURANTE = ["¿Cuántas personas son?", "¿Qué día y hora quieres? Si tienes 2 o 3 opciones, dímelas todas: así no vuelvo a preguntarte.", "¿Qué horarios te sirven? (por ejemplo, de 8 a 10 de la noche)", "¿Algo especial? (cumpleaños, alergias, terraza o interior)"]


def _base(tipo: str, subtipo: str | None, que: str) -> list[str]:
    t = f"{subtipo or ''} {que or ''}".lower()
    if tipo == "plan" and any(w in t for w in ("restaur", "mesa", "reserv", "cenar", "comer", "bistro", "bar")):
        return RESTAURANTE
    return BASE.get(tipo, BASE["cita"])


def sugerir(tipo: str, subtipo: str | None, que: str, cuando: str | None) -> list[str]:
    s = get_settings()
    q = (que or "").strip()
    if s.claude_key and len(q) >= 6:
        try:
            from . import llm
            t = llm.texto((
                    f"Una persona le encarga a su asistente esto ({tipo}{', ' + subtipo if subtipo else ''}): «{q}»" + (f". Para cuándo: «{cuando}»" if cuando else "") +
                    ". Antes de contactar al negocio, la asistente necesita saber de la persona los datos que el negocio va a pedir y que NO vienen en el texto "
                    "(por ejemplo, para una mesa: cuántas personas, qué día y hora quiere y si tiene 2 o 3 opciones, ocasión; para una cita: horarios que sí y que no; para un técnico: qué falla y cuándo puede recibir). "
                    f"Escribe de 2 a {MAX} preguntas cortas, en español de México, de tú, sencillas y distintas entre sí, sin repetir lo que ya dijo. "
                    "Responde SOLO un arreglo JSON de textos, por ejemplo [\"¿Cuántas personas son?\"]."), max_tokens=500, timeout=10)
            qs = json.loads(t[t.index("["): t.rindex("]") + 1])
            qs = [str(x).strip() for x in qs if isinstance(x, str) and 8 <= len(str(x).strip()) <= 140 and "?" in str(x)]
            if len(qs) >= 2:
                if tipo in ("plan", "cita") and not any(w in x.lower() for x in qs for w in ("día", "dia", "hora", "fecha")):
                    qs.insert(0, "¿Qué día y hora quieres? Si tienes 2 o 3 opciones, dímelas todas.")  # el lugar casi siempre las pide
                return qs[:MAX]
        except Exception:
            log.warning("No se pudieron armar las preguntas previas con Claude; van las de siempre", exc_info=True)
    return _base(tipo, subtipo, q)[:MAX]
