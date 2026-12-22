"""Respuestas cortas del modelo rapido (Haiku) para tareas chicas: clasificar, armar una pregunta, detectar un lugar.
Sin 'pensamiento': con el pensamiento prendido el modelo se gasta el limite de tokens razonando y el texto sale cortado."""
import logging

from ..config import get_settings

log = logging.getLogger("porfa.llm")


def texto(prompt: str, *, max_tokens: int = 300, timeout: float = 8, max_retries: int = 0) -> str:
    """Devuelve el texto de la respuesta. Truena si no hay llave o falla la llamada (quien llama decide su respaldo)."""
    s = get_settings()
    if not s.claude_key:
        raise RuntimeError("sin llave")
    import anthropic
    r = anthropic.Anthropic(api_key=s.claude_key, timeout=timeout, max_retries=max_retries).messages.create(
        model=s.care_model, max_tokens=max_tokens, thinking={"type": "disabled"}, messages=[{"role": "user", "content": prompt}])
    t = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
    if getattr(r, "stop_reason", None) == "max_tokens":
        log.warning("La respuesta del modelo salió cortada por el límite de tokens (%s): %r", max_tokens, t[:80])
    return t
