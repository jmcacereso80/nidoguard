"""Los pasos de la llamada que confirma una visita. Hay UN solo procedimiento para todos los tecnicos: se les avisa que el cliente acepto
y se les pide su WhatsApp. La direccion, el pase de la visita y todo lo demas llegan solo por WhatsApp; por telefono no se dicta nada.
Retell los recibe en la variable `pasos_agendar` (el guion de Retell solo remite a ella)."""


def _v(extra: dict, k: str) -> str:
    return str(extra.get(k) or "").strip()


def agendar(extra: dict) -> str:
    franja, precio = _v(extra, "franja_elegida") or "la fecha acordada", _v(extra, "precio")
    por = f", por {precio}" if precio else ""
    fin = _v(extra, "whatsapp_terminacion")
    if fin:  # ya tenemos su WhatsApp: solo se confirma
        paso2 = (f"Paso 2: dile: \"Tenemos registrado su WhatsApp terminado en {fin}. ¿Le escribimos ahí o prefiere otro número?\". Espera. Si dice que ahí, ve al Paso 4. "
                 "Si da otro número, ve al Paso 3. Si dice que no tiene WhatsApp o no quiere usarlo, ve al Paso 5.")
    else:
        paso2 = "Paso 2: si dice que sí, pregunta: \"¿Cuál es su número de WhatsApp?\". Espera. Si dice que no tiene WhatsApp o que no quiere continuar, ve al Paso 5."
    return f"""FLUJO DE ESTA LLAMADA (único; no hay otro). En esta llamada NO se dicta ninguna dirección, hora, nombre ni dato del cliente: no los tienes y no los pidas. NO preguntes "¿Tiene dónde anotar?". Todo lo demás le llega al técnico por WhatsApp.
Paso 1: ya saludaste. Dile con tus palabras: "El cliente aceptó su propuesta para {franja}{por}." Haz una pausa y dile: "Para dejar confirmada la visita necesito verificar su identidad por WhatsApp. ¿Quiere continuar?". Espera.
{paso2}
Paso 3: repite el número dígito por dígito, en grupos de tres o cuatro, y pregunta: "¿Es correcto?". Si lo corrige, repítelo otra vez hasta que diga que sí. Si dicta menos de diez dígitos, pídele el número completo con lada.
Paso 4: explica en una o dos frases: "Le llegará un mensaje por WhatsApp con un enlace para verificar su identidad con una foto de su rostro y un documento. Al terminar queda confirmada la visita y por ahí le llegan la dirección y todo lo demás." Pregunta si tiene dudas, agradece y despídete.
Paso 5 (solo si no tiene WhatsApp o no quiere darlo): explica con amabilidad que sin WhatsApp no puede tomar este trabajo, que no hay problema, agradece su tiempo y despídete. No insistas más de una vez."""
