"""Adivina rapido que tipo de encargo es (cita, servicio, plan o empresa) y de que lugar, con un modelo chico.

Es una ayuda: si falla o tarda, la app usa sus palabras clave y la persona siempre puede corregirlo."""
import json
import logging

from ..config import get_settings

log = logging.getLogger("porfa.clasificar")

CATALOGO = {
    "cita": ["Dentista", "Doctor", "Salón de belleza", "Uñas", "Barbería", "Spa o masajes", "Gimnasio o clases", "Veterinario", "Estética para tu mascota", "Laboratorio de análisis"],
    "servicio": ["Plomero", "Electricista", "Limpieza de casa", "Tintorería y lavandería", "Cerrajero", "Pintor", "Jardinero", "Fumigación", "Técnico de aparatos", "Fletes y mudanzas"],
    "plan": ["Restaurantes", "Bares", "Cafeterías", "Salón de fiestas", "Pastelería", "Taquiza o banquete", "Cine y teatro", "Conciertos y eventos", "Hoteles", "Actividades con niños"],
    "empresa": ["Internet y cable", "Celular", "Luz", "Gas", "Agua", "Banco", "Tarjetas de crédito", "Seguros", "Paquetería", "Tiendas en línea"],
}

PROMPT = (
    "Clasifica lo que una persona le pide a su asistente. Tipos: "
    "cita (consulta o servicio personal con horario: dentista, doctor, estética, veterinario), "
    "servicio (alguien que va a casa o hace un trabajo: plomero, limpieza, mudanza), "
    "plan (salir o reservar: cenar, comer, mesa, bar, cafetería, fiesta, cine, hotel, evento), "
    "empresa (un asunto con una compañía: banco, luz, internet, paquetería). "
    "Comer, cenar, desayunar o reservar mesa SIEMPRE es plan > Restaurantes (o Cafeterías si es un café). "
    "Opciones por tipo: " + json.dumps(CATALOGO, ensure_ascii=False) + ". "
    'Responde SOLO un JSON: {"tipo": "...", "subtipo": "una opción exacta de ese tipo o null"}. Pedido: «'
)


def clasificar(que: str) -> dict | None:
    s = get_settings()
    q = (que or "").strip()
    if not s.claude_key or len(q) < 4:
        return None
    try:
        import anthropic
        r = anthropic.Anthropic(api_key=s.claude_key, timeout=4, max_retries=0).messages.create(
            model=s.care_model, max_tokens=80, messages=[{"role": "user", "content": PROMPT + q[:400] + "»"}])
        t = "".join(b.text for b in r.content if getattr(b, "type", "") == "text")
        d = json.loads(t[t.index("{"): t.rindex("}") + 1])
        tipo = d.get("tipo")
        if tipo not in CATALOGO:
            return None
        sub = d.get("subtipo")
        return {"tipo": tipo, "subtipo": sub if sub in CATALOGO[tipo] else None}
    except Exception:
        log.warning("No se pudo clasificar el pedido; la app usa sus palabras clave")
        return None
