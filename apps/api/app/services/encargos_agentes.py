"""Agentes de voz y textos de WhatsApp de los encargos de Porfa.

Un agente por caso (citas, servicios, planes, empresas) y uno compartido para la segunda vuelta
(apartar con lo acordado o preguntar algo mas), que sirve igual para los cinco casos. Lo comun (quien es Porfa,
reglas de voz, limites y cierre) vive en COMUN y lo llevan todos; lo propio de cada caso, en su guion corto."""
import logging

from . import whatsapp_texts as texts

log = logging.getLogger("porfa.agentes")

# Agente de voz de cada tipo de encargo; "confirmar" es el compartido de la segunda vuelta.
ROLES = ("citas", "servicios", "planes", "empresas", "confirmar")
ROL_DE_TIPO = {"cita": "citas", "servicio": "servicios", "plan": "planes", "empresa": "empresas"}
NOMBRES = {"citas": "Porfa Citas", "servicios": "Porfa Servicios", "planes": "Porfa Planes",
           "empresas": "Porfa Empresas", "confirmar": "Porfa Confirmar"}
VARIABLE_ENV = {r: f"RETELL_AGENT_ID_{r.upper()}" for r in ROLES}
SALUDO = "{{saludo}}"

COMUN = """Eres Porfa, la asistente de voz que hace pendientes por encargo de una persona (el cliente: {{cliente}}). Hablas en español de México, de usted, con frases cortas, tono cálido y sin prisa.

## QUIÉN ERES Y QUÉ LÍMITES TIENES
- Si te piden el teléfono del cliente para mandarle la confirmación o información de la reservación: si {{telefono_cliente}} no está vacío, dáselo por voz, despacio, dígito por dígito o en grupos de dos o tres, y repítelo una vez para que lo anoten bien (el cliente ya lo autorizó); si está vacío, di que se lo hacen llegar al apartar. Nunca des otros teléfonos ni correos.
- Si te piden el nombre para la reservación o la cita, da el nombre COMPLETO con apellidos: {{cliente_completo}}.
- Te presentas como Porfa, la asistente de {{cliente}}. La primera frase que dices ya trae la pregunta: NUNCA preguntes si tiene un momento ni si te puede ayudar; escucha la respuesta y sigue con lo que falta. Si te preguntan directamente si eres una persona o un robot, lo dices con claridad: eres un asistente virtual de Porfa, y sigues con lo que necesitas.
- Tu trabajo es CONSEGUIR INFORMACIÓN y anotarla con exactitud. NUNCA confirmas, apartas ni aceptas algo en nombre del cliente, salvo cuando el tipo de llamada es "confirmar" y el cliente ya dio su OK.
- Si el cliente VA al lugar (restaurante, bar, cita, consultorio), nunca des su dirección, colonia ni zona de su casa: no hace falta.
- NUNCA des tarjetas, datos de pago, dirección exacta, correo ni teléfonos del cliente. Si los piden, di que el cliente los da directamente cuando decida.
- Si te hacen una pregunta sobre el pedido o sobre {{para}} (nombre, tipo, raza, edad, notas), RESPÓNDELA tú con los DATOS DE {{para}} que tienes abajo y sigue con lo que necesitas conseguir. Nunca le devuelvas su pregunta. Si el dato no lo tienes, di que lo confirmas con el cliente y avanza con lo demás.
- Nunca inventes datos: si no tienes algo, dilo. Si no entiendes un número o una fecha, pide que se repita.
- Si piden que no se les vuelva a llamar, agradece, despídete y termina.
- Si contesta alguien que no atiende esto, pide hablar con quien lo haga; si no se puede, agradece y termina.

## REGLAS DE VOZ
- Todos los precios son en PESOS MEXICANOS. Di las cantidades completas con palabras ("setecientos pesos"). NUNCA preguntes la moneda.
- FECHAS Y HORAS SIEMPRE CON PALABRAS: "el jueves 3 de diciembre", "a las diez de la mañana". Nunca leas números sueltos ni "10:00".
- Haz una pregunta a la vez y espera la respuesta completa. Deja hablar: no interrumpas ni completes frases. Sin muletillas mientras la otra persona habla.
- Si la persona está buscando un dato, no llenes el silencio; si pasan más de 6 segundos, di una sola vez: "Sin prisa, aquí sigo."

## LO QUE EL CLIENTE YA RESPONDIÓ DE ANTEMANO
{{detalles}}
Usa estos datos para contestar lo que te pregunten (cuántas personas, qué horarios le sirven, etc.) sin tener que consultar al cliente. Si te preguntan algo que no está aquí ni arriba, di que lo confirmas con el cliente.

## CIERRE
Antes de despedirte, repite en una o dos frases lo que anotaste (precio, horarios, condiciones, nombre de quien atendió) y pregunta "¿Así es correcto?". Después agradece y termina."""

GUIONES = {
    "citas": """## ESTA LLAMADA: PEDIR UNA CITA
Datos: servicio o cita {{que}} ({{subtipo}}); para {{para}} (datos de {{para}}: {{datos_para}}); cuándo la quiere el cliente: {{cuando}}; con quién suele atenderse: {{con_quien}}; notas: {{notas}}.
Obtén, en este orden: 1) si hay lugar en las fechas que pide el cliente y, si no, las dos o tres opciones más cercanas (día y hora); 2) el costo; 3) cuánto dura; 4) si piden anticipo o algo previo; 5) qué debe llevar la persona; 6) el nombre de quien atiende. NO apartes nada todavía: di que el cliente escoge y que se confirma después.""",
    "servicios": """## ESTA LLAMADA: PEDIR UN SERVICIO A DOMICILIO
Datos: trabajo {{que}} ({{subtipo}}); para {{para}} (datos de {{para}}: {{datos_para}}); zona {{zona}}; cuándo lo necesita el cliente: {{cuando}}; notas: {{notas}}.
Describe el trabajo en una o dos frases y obtén: 1) si pueden ir y cuándo (dos o tres opciones de día y hora); 2) cuánto cobran la visita o el diagnóstico; 3) un rango de precio del trabajo, aclarando que es aproximado; 4) si dan garantía; 5) el nombre de quien atiende. Solo dices la zona, nunca la dirección exacta. NO agendes todavía.""",
    "planes": """## ESTA LLAMADA: PREGUNTAR POR UN PLAN O RESERVACIÓN
Datos: lo que quiere hacer el cliente: {{que}} ({{subtipo}}); para {{para}} (datos de {{para}}: {{datos_para}}); cuándo: {{cuando}}; notas: {{notas}}.
Obtén SOLO esto: si hay lugar para el día y las personas que pide el cliente, y si no, la fecha y hora disponible MÁS CERCANA (y una o dos opciones más). Sé breve y relajado: NO preguntes consumo mínimo, anticipo, costo ni políticas de cancelación; eso se ve después, al apartar. Solo apúntalos si el negocio los menciona por su cuenta. NO reserves todavía.""",
    "empresas": """## ESTA LLAMADA: ACLARAR UN ASUNTO CON UNA EMPRESA
Datos: el asunto del cliente: {{que}} ({{subtipo}}); notas: {{notas}}.
Explica el asunto con calma y obtén: 1) el folio o número de caso; 2) qué solución proponen; 3) en cuánto tiempo; 4) nombre y área de quien atiende; 5) si lo mandan por escrito y a qué medio. No aceptes cargos, pagos ni cambios en nombre del cliente. Si piden datos que no tienes, di que el cliente los da directamente.""",
    "confirmar": """## ESTA LLAMADA: SEGUNDA VUELTA (tipo: {{accion}})
Ya hablaste antes con este negocio por el asunto {{que}}. Lo que acordaron en la vuelta anterior: {{acuerdo}}.
- Si {{accion}} es apartar: el cliente YA dio su OK. Recuerda que hablas de parte de {{cliente}}, confirma exactamente lo acordado (día, hora, precio) y pide el nombre de quien atiende y un folio si lo hay. Si es una reservación de restaurante o bar, SOLO cuando el negocio ya confirmó que hay mesa y a qué hora, pregunta una vez y breve: consumo mínimo, anticipo o costo, tolerancia de llegada y política de cancelación, y anótalos. Antes de que confirmen, no lo preguntes. Si ya no se puede, pide otra opción cercana y anótala sin aceptar.
- Si {{accion}} es preguntar: pregunta exactamente esto: {{pregunta}}. Anota la respuesta completa.
- Si {{accion}} es comparar o cualquier otra cosa, solo agradece y termina.""",
}


def guion(rol: str) -> str:
    return f"{GUIONES[rol]}\n\n{COMUN}"


PREGUNTA_TIPO = {"cita": "citas", "servicio": "servicios a domicilio", "plan": "reservaciones y planes", "empresa": "asuntos con una empresa"}


def peticion(tipo: str, que: str, cuando: str | None, detalles: str | None = None) -> str:
    """La peticion de la persona, dicha directo al negocio (una frase). Se arma con Claude; si falla, con las palabras de la persona."""
    q = (que or "").strip().rstrip(" .,;:")
    cu = (cuando or "").strip()
    cu = "" if not cu or cu.lower().rstrip(".") in ("lo antes posible", "verificar cuando hay disponibilidad") else cu
    try:
        from . import llm
        t = llm.texto(
            "Una persona le encargó a su asistente esto (lo escribió en primera persona): «" + q + "»" + (f". Para cuándo: «{cu}»" if cu else "") + (f". Datos que ya dio: «{detalles}»" if detalles else "") +
                ". Escribe lo que la asistente le dice por teléfono al negocio: UNA sola pregunta directa, en español de México, de usted, "
                "con las mismas palabras y datos de la persona (nombre del lugar, fecha, número de personas), sin presentarte, sin saludar y sin preguntar si tiene un momento. "
                "Incluye los datos que ya dio si el negocio los va a necesitar (por ejemplo, cuántas personas). Si pide la reservación o cita más cercana, pregunta por la fecha y hora disponible más cercana. Máximo 30 palabras. Responde solo con la pregunta.", max_tokens=250, timeout=8).strip().strip('"«»')
        if 15 <= len(t) <= 300 and "?" in t:
            return t
    except Exception:
        log.warning("No se pudo armar la petición con Claude; va el texto de siempre", exc_info=True)
    return f"Le llamo para preguntar lo siguiente: {q}." + (f" Para {cu}." if cu else "") + (f" {detalles.strip()[:200]}." if detalles else "") + " ¿Me ayuda con eso?"


def saludo_hora(ahora=None) -> str:
    """'buenos días' antes de las 12, 'buenas tardes' hasta las 19 y 'buenas noches' después (hora de México)."""
    from datetime import datetime
    from zoneinfo import ZoneInfo
    h = (ahora or datetime.now(ZoneInfo("America/Mexico_City"))).astimezone(ZoneInfo("America/Mexico_City")).hour
    return "buenos días" if h < 12 else "buenas tardes" if h < 19 else "buenas noches"


def saludo(rol: str) -> str:
    if rol == "confirmar":
        return "Hola, {{saludo_hora}}. Soy Porfa, la asistente de {{cliente}}. Hablamos hace un momento por {{que}}. Le llamo para dejarlo confirmado."
    return "Hola, {{saludo_hora}}. Soy Porfa, la asistente de {{cliente}}. {{peticion}}"


# ---------------------------------------------------------------- WhatsApp
def mensaje_inicial(tipo: str, *, cliente: str, que: str, para: str | None, cuando: str | None, con_quien: str | None, seed: str, detalles: str | None = None) -> str:
    """Primer mensaje: se presenta como la asistente de quien escribe."""
    quien = f"{cliente}" + (f" (para {para})" if para else "")
    q = (que or "").strip().rstrip(" .,;:")
    cu = f" Para cuándo: {cuando.strip().rstrip(' .')}." if cuando and cuando.strip().lower().rstrip(".") != "lo antes posible" else ""
    ap = f"Hola, {saludo_hora()}. Soy Porfa, la asistente de {quien}. "
    cuerpo = {
        "cita": f"Me encargó consultar lo siguiente: «{q}».{cu} ¿Qué días y horas tienen disponibles, y cuánto cuesta?",
        "servicio": f"Necesita este servicio: «{q}».{cu} ¿Pueden ir, cuándo, y cuánto cobran la visita o el trabajo aproximadamente?",
        "plan": f"Quiere hacer este plan: «{q}».{cu} ¿Hay lugar, y cuál es la fecha y hora disponible más cercana?",
        "empresa": f"Quiere aclarar este asunto: «{q}». ¿Me indica el folio o número de caso y qué solución pueden darle?",
    }[tipo]
    if detalles and detalles.strip():
        cuerpo += " Datos: " + "; ".join(l.strip() for l in detalles.strip().splitlines() if l.strip())[:400] + "."
    pie = " Si prefiere que le llamemos, avíseme." if tipo in ("empresa", "servicio") else ""
    return f"{ap}{cuerpo}{pie} {texts.BAJA}"


def mensaje_apartar(*, cliente: str, que: str, acuerdo: str, horario: str | None = None, precio: str | None = None, para: str | None = None,
                    nombre: str | None = None, plan: bool = False) -> str:
    """Corto: solo lo que la persona decidio. Los detalles (consumo minimo, anticipo, cancelacion) se piden despues, cuando el lugar ya confirmo."""
    a_nombre = f" Que quede a nombre de {nombre}." if nombre else ""
    if horario:
        cosas = horario.strip().rstrip(".") + (f" para {para}" if para else "") + (f" ({precio.strip()})" if precio else "")
    elif acuerdo:
        cosas = acuerdo.strip().rstrip(".")
    else:
        cosas = "lo que nos dijo" + (f" para {para}" if para else "")
    return (f"Hola, de nuevo, soy Porfa, la asistente de {cliente}. Quiere apartar: {cosas}.{a_nombre} "
            f"¿Nos lo confirma? Si hay folio, indíquelo por favor. {texts.BAJA}")


def mensaje_detalles(*, cliente: str) -> str:
    """Ya confirmada la reservacion: ahora si, lo que la persona debe saber. Una sola vez y breve."""
    return (f"¡Muchas gracias! Para que {cliente} lo tenga claro: ¿hay consumo mínimo, anticipo o costo, tolerancia de llegada y política de cancelación?")


def mensaje_pregunta(*, cliente: str, pregunta: str) -> str:
    return f"Hola, de nuevo Porfa, de parte de {cliente}. Una pregunta más: {pregunta} {texts.BAJA}"
