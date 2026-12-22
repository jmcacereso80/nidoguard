"""Preguntas previas: lo que Porfa necesita saber ANTES de pedir, para no tener que preguntarselo a la persona a media charla.

Cambian segun lo que se pide (una mesa en un restaurante no se pregunta igual que una cita con el dentista). Las arma Claude;
si falla, salen las de siempre de cada tipo. Son opcionales: la persona puede dejarlas vacias."""
import json
import logging

from ..config import get_settings

log = logging.getLogger("porfa.preguntas")
MAX = 4

BASE = {
    "cita": ["¿Qué día y horario te conviene más?", "¿Hay algún día u horario que NO puedas?", "¿Algo que deba saber el lugar antes (primera vez, motivo)?"],
    "servicio": ["¿Qué pasa exactamente? (qué falla o qué necesitas)", "¿Qué días y horarios puede recibir alguien en casa?", "¿Hay un presupuesto máximo?"],
    "plan": ["¿Cuántas personas son?", "¿Qué horarios te sirven? (por ejemplo, de 8 a 10 de la noche)", "¿Algún pendiente especial? (cumpleaños, alergias, terraza o interior)"],
    "empresa": ["¿Tienes número de folio, cuenta o contrato?", "¿Qué solución esperas?", "¿Desde cuándo pasa esto?"],
}
RESTAURANTE = ["¿Cuántas personas son?", "¿Qué horarios te sirven? (por ejemplo, de 8 a 10 de la noche)", "¿Qué día prefieres, y cuál otro te serviría?", "¿Algo especial? (cumpleaños, alergias, terraza o interior)"]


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
            import anthropic
            r = anthropic.Anthropic(api_key=s.claude_key, timeout=10).messages.create(
                model=s.care_model, max_tokens=350,
                messages=[{"role": "user", "content": (
                    f"Una persona le encarga a su asistente esto ({tipo}{', ' + subtipo if subtipo else ''}): «{q}»" + (f". Para cuándo: «{cuando}»" if cuando else "") +
                    ". Antes de contactar al negocio, la asistente necesita saber de la persona los datos que el negocio va a pedir y que NO vienen en el texto "
                    "(por ejemplo, para una mesa: cuántas personas, qué horarios le sirven, ocasión; para una cita: horarios que sí y que no; para un técnico: qué falla y cuándo puede recibir). "
                    f"Escribe de 2 a {MAX} preguntas cortas, en español de México, de tú, sencillas y distintas entre sí, sin repetir lo que ya dijo. "
                    "Responde SOLO un arreglo JSON de textos, por ejemplo [\"¿Cuántas personas son?\"].")}])
            t = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
            qs = json.loads(t[t.index("["): t.rindex("]") + 1])
            qs = [str(x).strip() for x in qs if isinstance(x, str) and 8 <= len(str(x).strip()) <= 140 and "?" in str(x)]
            if len(qs) >= 2:
                return qs[:MAX]
        except Exception:
            log.warning("No se pudieron armar las preguntas previas con Claude; van las de siempre")
    return _base(tipo, subtipo, q)[:MAX]
