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


def cotizar(seed: str, *, zone: str, service: str, equipment: str, symptom: str | None, extra: dict) -> str:
    """Mismo guion que la llamada de cotizacion: trabajo, equipo, lo que reporta el cliente y las preguntas, en lineas separadas."""
    sintoma = f"\n*Lo que reporta la familia:* {scrub(symptom)[:160].rstrip('.')}." if symptom else ""
    cuerpo = (f"*Trabajo:* {service.rstrip('.')}.\n"
              f"*Equipo:* {_equipo(equipment, extra)}.{sintoma}\n"
              f"*Zona:* {zona(zone)}.")
    preguntas = ("Para cotizar, nos ayuda con:\n"
                 "1. Qué incluye el servicio.\n"
                 "2. Precio (fijo, rango o solo la revisión).\n"
                 "3. Si la visita se cobra aparte.\n"
                 "4. Dos o tres días y horarios en que podría ir.\n"
                 "5. Garantía del trabajo.\n"
                 "6. Si da factura.\n"
                 "7. Formas de pago que acepta.")
    cierre = "NidoGuard no cobra por el servicio; el pago es directo con usted."
    return _v(seed, [
        f"Hola, buen día. Le escribe el asistente de NidoGuard, de parte de una familia que busca un técnico.\n\n{cuerpo}\n\n{preguntas}\n\n{cierre}\n\n{BAJA}",
        f"Buen día. Del asistente de NidoGuard: le escribimos porque su sitio indica que atienden por WhatsApp.\n\n{cuerpo}\n\n{preguntas}\n\n{cierre}\n\n{BAJA}",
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
    """Mismo guion que la llamada de confirmacion: la visita ya esta acordada; pide hora aproximada y quien ira."""
    precio = f"\n*Precio:* {price}." if price else ""
    pedir = ("Para dejarla confirmada, nos ayuda con:\n"
             "1. Hora aproximada de llegada.\n"
             "2. Nombre de quien irá.\n\n"
             "Si ese día ya no le funciona, díganos otra fecha y hora.")
    return _v(seed, [
        f"Hola, buen día. Le escribimos de NidoGuard para confirmar la visita que usted ofreció.\n\n*Visita:* {when}.{precio}\n\n{pedir}\n\n{BAJA}",
        f"Buen día. De NidoGuard: la familia aceptó su cotización y queremos dejar confirmada la visita.\n\n*Visita:* {when}.{precio}\n\n{pedir}\n\n{BAJA}",
    ])


def direccion(*, when: str, address: str | None, access: str | None, name: str | None, phone: str | None) -> str:
    """Confirmacion final con los datos de la visita, en lineas separadas."""
    filas = [f"*Cuándo:* {when}"]
    if address:
        filas.append(f"*Dirección:* {address}")
    if access:
        filas.append(f"*Acceso:* {access}")
    if name:
        filas.append(f"*Le atenderá:* {name}")
    if phone:
        filas.append(f"*Teléfono de la familia:* {phone}")
    extra = ("Puede escribir o llamar directo a la familia a ese número para coordinar el acceso.\n" if phone else "")
    return ("Gracias, queda confirmada la visita.\n\n" + "\n".join(filas) + "\n\n" + extra +
            "Al llegar, la persona le compartirá su pase de visita para iniciar el trabajo.\n"
            "NidoGuard no cobra por el servicio; el pago es directo con usted.")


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
