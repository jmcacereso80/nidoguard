"""Los mensajes de WhatsApp a los tecnicos. Cortos, claros, con quien escribe y por que, y siempre con la salida "BAJA".
Reglas: sin enlaces; sin direccion exacta, apellidos ni telefono de la persona hasta que el tecnico confirma la visita.
Hay dos o tres versiones de cada mensaje de apertura para que no salgan textos identicos a muchos numeros."""
import re

from .quote_extractor import scrub

BAJA = "Si no desea recibir más mensajes, responda BAJA."
OPT_OUT = re.compile(r"^\W*(baja|stop|alto|dar de baja|(ya )?no (me )?(escriban|escriba|manden|mande|molesten|moleste)( m[aá]s)?)( por favor| gracias)?\W*$", re.I)


def is_opt_out(text: str) -> bool:
    """Solo cuando todo el mensaje es la salida ("BAJA", "ya no me escriban"): una frase como "bajamos el precio" no cuenta."""
    t = (text or "").strip()
    return len(t) <= 40 and bool(OPT_OUT.match(t))


def _v(seed: str, options: list[str]) -> str:
    return options[sum(map(ord, seed)) % len(options)]


def _equipo(equipment: str, extra: dict) -> str:
    marca, modelo = extra.get("marca"), extra.get("modelo")
    return equipment + (f" ({' '.join(x for x in (marca, modelo) if x)})" if marca or modelo else "")


def espera(h: int | None) -> str:
    if not h:
        return ""
    if h >= 24 and h % 24 == 0:
        d = h // 24
        return f" La familia espera su respuesta por {d} {'día' if d == 1 else 'días'}."
    return f" La familia espera su respuesta por {h} {'hora' if h == 1 else 'horas'}."


def cotizar(seed: str, *, zone: str, service: str, equipment: str, symptom: str | None, extra: dict, wait_hours: int | None = None) -> str:
    detalle = f" Detalle: {scrub(symptom)[:160]}." if symptom else ""
    cuerpo = f"Una familia en {zona(zone)} necesita: {service.rstrip('.')}. Equipo: {_equipo(equipment, extra)}.{detalle}"
    pedir = "¿Puede cotizarlo? Indíquenos el precio (o un rango), qué incluye y qué días y horarios podría ir." + espera(wait_hours)
    return _v(seed, [
        f"Hola, buen día. Le escribe el asistente de NidoGuard: vimos en su sitio que atienden por WhatsApp. {cuerpo} {pedir} {BAJA}",
        f"Hola, buen día. Soy el asistente de NidoGuard y le escribo a este WhatsApp porque aparece en su sitio como medio de contacto. {cuerpo} {pedir} {BAJA}",
        f"Buen día. Del asistente de NidoGuard: su sitio indica que atienden por WhatsApp, por eso le escribimos. {cuerpo} {pedir} {BAJA}",
    ])


def zona(z: str) -> str:
    return z or "su zona"


def aclarar(kind: str) -> str:
    if kind == "agendar":
        return "Gracias. Para dejarlo registrado, ¿puede confirmarnos si la visita queda en la fecha indicada o proponer otra (día y hora)?"
    return "Gracias. Para registrarlo, ¿me confirma el precio (o un rango) y qué días y horarios podría ir?"


def cotizacion_registrada() -> str:
    return "Gracias, ya quedó registrada su cotización. Si la familia la elige, le avisamos por este medio."


def sin_cotizacion() -> str:
    return "Entendido, gracias por su tiempo."


def agendar(seed: str, *, price: str, when: str, nombre: str | None = None) -> str:
    precio = f" ({price})" if price else ""
    return _v(seed, [
        f"Hola, buen día. Le escribimos de NidoGuard: la familia eligió su cotización{precio} y quiere la visita {when}. ¿Puede confirmarla? Si necesita otra fecha u hora, indíquenos cuál. {BAJA}",
        f"Buen día. De NidoGuard: la familia aceptó su cotización{precio} y pide la visita {when}. ¿Nos confirma? Si no le acomoda, proponga otro día y hora. {BAJA}",
    ])


def direccion(*, when: str, address: str | None, access: str | None, name: str | None, phone: str | None) -> str:
    partes = [f"Gracias, queda confirmada la visita {when}."]
    if address:
        partes.append(f"Dirección: {address}.")
    if access:
        partes.append(f"Acceso: {access}.")
    if name:
        partes.append(f"Le atenderá {name}.")
    if phone:
        partes.append(f"Teléfono de la familia: {phone}.")
    partes.append("Al llegar, la persona le compartirá su pase de visita para iniciar el trabajo.")
    return " ".join(partes)


def espera_familia() -> str:
    return "Gracias. Le confirmamos en cuanto la familia responda a esa otra hora."


def visita_no() -> str:
    return "Entendido, gracias por avisar."


def recordatorio(*, when: str) -> str:
    return f"Hola, le recordamos la visita de NidoGuard de {when}. Si hay algún cambio, avísenos por aquí."


def cancelar(*, when: str) -> str:
    return f"Hola, le avisamos que la familia canceló la visita de {when}. Disculpe las molestias y gracias."


def cierre() -> str:
    return "Gracias por responder. La familia ya recibió las cotizaciones que necesitaba, así que por esta vez no hará falta la suya. Esperamos poder contar con usted en otra ocasión."


def baja_confirmada() -> str:
    return "Listo, no le enviaremos más mensajes. Gracias."
