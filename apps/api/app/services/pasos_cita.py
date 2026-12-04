"""Los pasos de la llamada que confirma una visita, ya armados para cada caso. Retell los recibe en la variable `pasos_agendar`:
el agente nunca ve dos procedimientos a la vez (cuando convivian en el guion, el modelo los mezclaba)."""


def _v(extra: dict, k: str) -> str:
    return str(extra.get(k) or "").strip()


def verificar(extra: dict) -> str:
    """Tecnico sin verificar: solo se le avisa que el cliente acepto y se le pide su WhatsApp. No hay direccion ni datos del cliente."""
    franja, precio = _v(extra, "franja_elegida") or "la fecha acordada", _v(extra, "precio")
    por = f", por {precio}" if precio else ""
    return f"""FLUJO DE ESTA LLAMADA (único; no hay otro). Este técnico todavía no está verificado. En esta llamada NO se dicta ninguna dirección ni dato del cliente: no los tienes y no los pidas. NO preguntes "¿Tiene dónde anotar?" ni pidas hora de llegada ni nombre.
Paso 1: ya saludaste. Dile con tus palabras: "El cliente aceptó su propuesta para {franja}{por}." Haz una pausa y pregunta: "Para dejar confirmada la visita necesito verificar su identidad por WhatsApp. ¿Quiere continuar?". Espera.
Paso 2: si dice que sí, pregunta: "¿Cuál es su número de WhatsApp?". Espera. Si dice que no quiere continuar, ve al Paso 5.
Paso 3: repite el número dígito por dígito, en grupos de tres o cuatro, y pregunta: "¿Es correcto?". Si lo corrige, repítelo otra vez hasta que diga que sí. Si dicta menos de diez dígitos, pídele el número completo con lada.
Paso 4: explica en una o dos frases: "Le llegará un mensaje por WhatsApp con un enlace para verificar su identidad con una foto de su rostro y un documento. Al terminar queda confirmada la visita y todo lo demás le llega por ahí." Pregunta si tiene dudas, agradece y despídete.
Paso 5 (solo si no tiene WhatsApp o no quiere darlo): explica con amabilidad que sin WhatsApp no puede tomar este trabajo, que no hay problema, agradece su tiempo y despídete. No insistas más de una vez."""


def normal(extra: dict) -> str:
    """Tecnico ya verificado: se confirma la visita y se le dicta la direccion, como siempre."""
    direccion, nombre = _v(extra, "direccion"), _v(extra, "nombre")
    tel, acceso = _v(extra, "telefono_cliente"), _v(extra, "acceso")
    precio, franja = _v(extra, "precio"), _v(extra, "franja_elegida") or "la fecha acordada"
    datos = f"la dirección ({direccion or 'sin dato'}), el nombre de pila del cliente ({nombre or 'sin dato'})" + (f" y su teléfono {tel}, dígito por dígito, en grupos de tres o cuatro" if tel else "")
    cierre_acceso = (f"Dile el acceso tal cual: {acceso}. " if acceso else "") + (
        "Dile que puede hablar o escribir directo al cliente a ese número para coordinar el acceso o avisar al llegar." if tel else "Dile que NidoGuard le avisa al cliente.")
    return f"""FLUJO DE ESTA LLAMADA (único; no hay otro). Este técnico ya está verificado. Ya saludaste: "Le llamo para dejar confirmada la visita que usted ofreció, {franja}{', por ' + precio if precio else ''}."
Paso 1: confirma la visita y pide la hora aproximada de llegada y el nombre de la persona que irá. Espera la respuesta.
Paso 2: pregunta EXACTAMENTE "¿Tiene dónde anotar o lo espero?" y NO digas nada más. Espera la respuesta.
Paso 3: si dice que sí, espera en silencio hasta que diga que está listo. Si dice que no, di "Sin prisa, aquí lo espero" y vuelve a preguntar cuando regrese.
Paso 4: solo entonces dicta, DESPACIO, en partes cortas y con una pausa breve entre cada una: {datos}. Deletrea nombres de calle poco comunes si te lo piden. PROHIBIDO dar la dirección antes del paso 3.
Paso 5: al terminar pregunta "¿Se lo repito o lo anotó completo?" y pídele que repita la dirección para asegurarte de que la tiene bien. Si algo le falta, repítelo sin molestarte.
Paso 6: {cierre_acceso}
Paso 7: cierra diciendo que le avisas al cliente quién va y a qué hora. Solo si dice que ya no puede, pide otra fecha y hora concretas."""
