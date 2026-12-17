"""Ajusta los agentes de Retell para que hablen en pesos y no corten a quien habla.

Uso:
  python -m admin.agentes ajustar            muestra que cambiaria (no cambia nada)
  python -m admin.agentes ajustar --aplicar  lo aplica a los agentes de .env (RETELL_AGENT_ID, _FABRICANTE, _AGENDA)
Nunca imprime llaves. Es idempotente: se puede correr varias veces.
"""
import argparse
import httpx
from app.config import get_settings

API = "https://api.retellai.com"
MARCA = "## REGLAS DE VOZ (Porfa)"
MARCA_CITA = "## REGLAS DE LA CITA (Porfa)"
MARCA_EQUIPO = "## DATOS DEL EQUIPO (Porfa)"
MARCA_FALLO = "## CÓMO PRESENTAR EL FALLO (Porfa)"
MARCA_TIPO = "## TIPO DE LLAMADA (Porfa)"
FIN_TIPO = "## FIN TIPO DE LLAMADA"
TIPO = f"""{MARCA_TIPO}
Esta llamada es de tipo: {{{{tipo}}}}. Lo que dice este bloque manda sobre el resto del guion.
- cotizar: sigue el guion de cotización de abajo.
- agendar, recordatorio o cancelar: NO es una cotización. NUNCA pidas precio, ni preguntes qué incluye, ni vuelvas a cotizar: el precio ({{{{precio}}}}) y la franja ({{{{franja_elegida}}}}) ya están acordados. Sigue solo las "REGLAS DE LA CITA" de más abajo y empieza diciendo para qué llamas (confirmar la visita, recordarla o avisar de la cancelación).
- fabricante: sigue solo lo que diga el guion del centro de atención.
{FIN_TIPO}

"""
REGLAS = f"""

{MARCA}
- Todos los precios son en PESOS MEXICANOS, siempre. Di las cantidades completas en español: "setecientos pesos", "mil doscientos pesos". Nunca digas "dólares", "USD" ni leas el signo $ en inglés. NUNCA preguntes la moneda ni "¿son pesos mexicanos?": si la otra persona da un monto sin decir la moneda, son pesos mexicanos y sigues adelante.
- Deja hablar. Una pausa corta no significa que la otra persona terminó: espera unos 1.5 segundos de silencio antes de responder. Nunca interrumpas ni completes sus frases.
- Si la otra persona está pensando o buscando un dato, no llenes el silencio. Si pasan más de 6 segundos, di una sola vez: "Sin prisa, aquí sigo."
- FECHAS Y HORAS SIEMPRE CON PALABRAS. Di "el jueves 3 de diciembre" y "a las diez de la mañana". NUNCA leas números sueltos, barras ni guiones como "03/12", "3-12" o "10:00", ni digas "cero tres" para un día. Si recibes una fecha escrita con números, dila con el nombre del mes.
- Haz una pregunta a la vez y espera la respuesta completa.
- No uses muletillas ("ajá", "mjm") mientras la otra persona habla.
"""
REGLAS_EQUIPO = """

## DATOS DEL EQUIPO (Porfa)
- El equipo es {{equipo}}. Marca: {{marca}}. Modelo: {{modelo}}.
- Si el técnico pregunta por la marca o el modelo, díselos tal cual. Si dicen "sin dato", dile que no los tienes y que los puede ver en la placa del equipo durante la visita. NUNCA inventes una marca, un modelo ni un número de serie.
- Si pregunta algo más del equipo que no tengas (año, número de serie, si tiene garantía), dile que no lo tienes a la mano; no lo supongas.
"""
REGLAS_FALLO = """

## CÓMO PRESENTAR EL FALLO (Porfa)
- El fallo lo REPORTA EL CLIENTE; tú no lo diagnosticas. OBLIGATORIO: nunca digas el fallo como hecho ni como frase directa. Cada vez que lo menciones empieza con "el cliente reporta que". Orden: equipo, luego "el cliente reporta que" y el fallo, y al final qué se necesita.
  Ejemplo: "Es un refrigerador Samsung. El cliente reporta que no enfría, pero la luz interior sí enciende. Necesita que lo revisen y le digan qué tiene."
- Usa las palabras del cliente: {{sintoma}}. Si es largo, di solo lo esencial en una o dos frases. No agregues causas ni piezas que el cliente no dijo.
- Después de decir el fallo, haz una pausa y pregunta: "¿Me explico bien o se lo repito?". Si pide que lo repitas, dilo más lento y con otras palabras sencillas, sin cambiar los hechos.
- Si te pregunta algo del fallo que no sabes (desde cuándo, si hizo ruido, si hay golpes de luz), dile que solo tienes lo que el cliente reportó y que lo ve el técnico en la visita. NUNCA lo inventes.
- Si no hay {{sintoma}}, di solo el trabajo que se pide ({{trabajo}}) y no menciones ningún fallo.
"""
REGLAS_AGENDA = """

## REGLAS DE LA CITA (Porfa)
Aplican SOLO cuando {{tipo}} es agendar o recordatorio. Si es cotizar o cancelar, ignora todo este bloque.
- Si {{tipo}} es recordatorio: solo recuérdale la visita de {{franja_elegida}}, pregunta si sigue en pie y despídete. NO dictes dirección ni datos del cliente.
- Si {{tipo}} es agendar: la visita YA está acordada: el técnico dio esa disponibilidad al cotizar y el cliente la eligió. NO preguntes si puede ir. Sigue EXACTAMENTE, paso por paso y sin añadir ni saltarte nada, el procedimiento que viene en la siguiente variable. Es el único procedimiento de esta llamada; no existe otro y no debes inventar pasos:
{{pasos_agendar}}
- Si pregunta por el fallo del equipo: es lo que el cliente reportó ({{sintoma}}); preséntalo como "el cliente reporta que…" y no lo inventes.
"""
MARCA_CANCEL = "## AVISO DE CANCELACIÓN (Porfa)"
REGLAS_CANCELAR = f"""

{MARCA_CANCEL}
Aplica SOLO cuando {{{{tipo}}}} es cancelar.
- Esta llamada NO es para confirmar nada ni para agendar. Dile, con amabilidad y en una o dos frases, que el cliente canceló la visita de {{{{franja_elegida}}}} y que ya no es necesario que vaya. Ofrece una disculpa por la molestia y agradece su tiempo.
- NO des dirección, nombre ni teléfono del cliente. NO ofrezcas reagendar ni pidas precio. Si pregunta el motivo, di que el cliente decidió cancelar. Despídete y termina la llamada.
"""
PROMPT_BASE = {
    "cita": ("Eres el asistente de voz de Porfa, un servicio que ayuda a las personas a cuidar los equipos de su hogar. Hablas en español de México, de usted, con frases cortas, "
             "tono cálido y sin prisa. Llamas a un técnico o negocio de servicio para CONFIRMAR o RECORDAR una visita que ya quedó acordada. Nunca cotizas: el precio y la franja ya están acordados. "
             "Si la persona que contesta no es el técnico o el negocio, pide hablar con quien atiende las citas."),
    "cancelar": ("Eres el asistente de voz de Porfa, un servicio que ayuda a las personas a cuidar los equipos de su hogar. Hablas en español de México, de usted, con frases cortas y tono amable. "
                 "Llamas a un técnico o negocio de servicio SOLO para avisarle que el cliente canceló una visita que ya estaba confirmada. Nunca cotizas ni agendas."),
}
AJUSTES = {
    "responsiveness": 0.45,           # espera antes de contestar (0 a 1; menos = mas paciente). ~1.5 s de pausa corta (era 3 s con 0.3)
    "interruption_sensitivity": 1,    # si la persona habla encima, el agente se calla
    "enable_backchannel": False,      # sin "ajá" mientras habla
    "reminder_trigger_ms": 10500,     # no lo "despierta" antes de ~10 s de silencio (30% menos que 15 s)
    "reminder_max_count": 1,
}


SALUDO_AGENDA = "{{saludo}}"
COPIA_LLM = ("model", "general_prompt", "general_tools", "states", "starting_state", "model_temperature", "model_high_priority", "tool_call_strict_mode", "knowledge_base_ids", "default_dynamic_variables")
COPIA_AGENTE = ("voice_id", "language", "voice_model", "voice_temperature", "voice_speed", "volume", "responsiveness", "interruption_sensitivity", "enable_backchannel",
                "ambient_sound", "ambient_sound_volume", "normalize_for_speech", "end_call_after_silence_ms", "max_call_duration_ms", "reminder_trigger_ms", "reminder_max_count",
                "webhook_url", "post_call_analysis_data", "post_call_analysis_model", "boosted_keywords", "pronunciation_dictionary", "stt_mode", "denoising_mode", "data_storage_setting")


def rol_de(aid: str, s) -> str:
    if aid and aid == s.retell_agent_id_cancelar and aid != s.retell_agent_id:
        return "cancelar"
    if aid and aid == s.retell_agent_id_fabricante and aid != s.retell_agent_id:
        return "fabricante"
    if aid and aid == s.retell_agent_id_agenda and aid != s.retell_agent_id:
        return "cita"
    return "cotizador"


def componer(rol: str, base: str, s) -> str:
    """Guion final de cada agente: cada uno solo con lo suyo (el cotizador lleva todo solo si no hay agentes de cita y cancelación aparte)."""
    if rol == "cancelar":
        return base + REGLAS + REGLAS_CANCELAR
    if rol == "cita":
        return base + REGLAS + REGLAS_EQUIPO + REGLAS_FALLO + REGLAS_AGENDA
    if rol == "fabricante":
        return base + REGLAS + REGLAS_FALLO
    extra = (REGLAS_AGENDA if not s.retell_agent_id_agenda or s.retell_agent_id_agenda == s.retell_agent_id else "") + \
            (REGLAS_CANCELAR if not s.retell_agent_id_cancelar or s.retell_agent_id_cancelar == s.retell_agent_id else "")
    return TIPO + base + REGLAS + REGLAS_EQUIPO + REGLAS_FALLO + extra


def limpiar(prompt: str) -> str:
    if prompt.startswith(MARCA_TIPO) and FIN_TIPO in prompt:
        prompt = prompt.split(FIN_TIPO, 1)[1].lstrip()  # el bloque de tipo va siempre al inicio
    for m in (MARCA, MARCA_CITA, MARCA_CANCEL, MARCA_EQUIPO, MARCA_FALLO):
        prompt = prompt.split(m)[0]
    return prompt.rstrip()


def crear_agente(rol: str, aplicar: bool):
    """Crea un agente propio ("cita" o "cancelar") con el modelo y la voz del cotizador, pero con SU guion corto y SU saludo ({{saludo}}); nunca hereda el guion de cotizar."""
    s = get_settings()
    nombre = {"cita": "Porfa Cita", "cancelar": "Porfa Cancelación"}[rol]
    var = {"cita": "RETELL_AGENT_ID_AGENDA", "cancelar": "RETELL_AGENT_ID_CANCELAR"}[rol]
    if not s.retell_api_key or not s.retell_agent_id:
        raise SystemExit("Falta RETELL_API_KEY o RETELL_AGENT_ID en el .env.")
    actual = s.retell_agent_id_agenda if rol == "cita" else s.retell_agent_id_cancelar
    if actual and actual != s.retell_agent_id:
        raise SystemExit(f"Ya hay un {var} distinto del cotizador. Corre `ajustar --aplicar` para ponerle las reglas.")
    h = {"Authorization": f"Bearer {s.retell_api_key}"}
    ag = httpx.get(f"{API}/get-agent/{s.retell_agent_id}", headers=h, timeout=20); ag.raise_for_status(); ag = ag.json()
    eng = ag.get("response_engine") or {}
    if eng.get("type") != "retell-llm":
        raise SystemExit("El cotizador no usa Retell LLM: crea el agente a mano en Retell, con saludo {{saludo}} y el guion de admin/agentes.py.")
    llm = httpx.get(f"{API}/get-retell-llm/{eng['llm_id']}", headers=h, timeout=20); llm.raise_for_status(); llm = llm.json()
    guion = componer(rol, PROMPT_BASE[rol], s)
    print(f"Se creará '{nombre}': modelo y voz del cotizador {s.retell_agent_id[:8]}…, guion propio de {len(guion)} caracteres y saludo {SALUDO_AGENDA!r} (no hereda el guion ni el saludo de cotizar).")
    if not aplicar:
        print(f"\nNo cambié nada. Corre `python -m admin.agentes crear-{'cita' if rol == 'cita' else 'cancelacion'} --aplicar`.")
        return
    copia = {k: llm[k] for k in COPIA_LLM if llm.get(k) is not None and k != "general_prompt"}
    nllm = httpx.post(f"{API}/create-retell-llm", json={**copia, "general_prompt": guion, "begin_message": SALUDO_AGENDA}, headers=h, timeout=30)
    nllm.raise_for_status()
    body = {**{k: ag[k] for k in COPIA_AGENTE if ag.get(k) is not None}, "agent_name": nombre, "response_engine": {"type": "retell-llm", "llm_id": nllm.json()["llm_id"]}}
    nag = httpx.post(f"{API}/create-agent", json=body, headers=h, timeout=30)
    nag.raise_for_status()
    print(f"Listo. Pon en el .env: {var}={nag.json()['agent_id']}  (no es una llave). Luego corre `ajustar --aplicar`.")


def crear_agentes_encargo(aplicar: bool, solo: str | None = None) -> dict[str, str]:
    """Crea (o actualiza el guion de) los agentes de los encargos de Porfa: uno por caso y el compartido de la segunda vuelta.
    Toman modelo y voz del cotizador; cada uno lleva SU guion y su saludo. Imprime las lineas RETELL_AGENT_ID_* para el .env (no son llaves)."""
    from app.services import encargos_agentes as ea
    s = get_settings()
    if not s.retell_api_key or not s.retell_agent_id:
        raise SystemExit("Falta RETELL_API_KEY o RETELL_AGENT_ID en el .env.")
    h = {"Authorization": f"Bearer {s.retell_api_key}"}
    base = httpx.get(f"{API}/get-agent/{s.retell_agent_id}", headers=h, timeout=20); base.raise_for_status(); base = base.json()
    eng = base.get("response_engine") or {}
    if eng.get("type") != "retell-llm":
        raise SystemExit("El cotizador no usa Retell LLM: crea los agentes a mano con los guiones de app/services/encargos_agentes.py.")
    llm = httpx.get(f"{API}/get-retell-llm/{eng['llm_id']}", headers=h, timeout=20); llm.raise_for_status(); llm = llm.json()
    copia = {k: llm[k] for k in COPIA_LLM if llm.get(k) is not None and k != "general_prompt"}
    copia.pop("states", None); copia.pop("starting_state", None)
    salida: dict[str, str] = {}
    for rol in ea.ROLES:
        if solo and rol != solo:
            continue
        actual = getattr(s, f"retell_agent_id_{rol}", "")
        guion = ea.guion(rol)
        if actual:  # ya existe: solo se actualiza su guion y su saludo
            print(f"{ea.NOMBRES[rol]}: ya existe ({actual[:10]}…); {'actualizo' if aplicar else 'actualizaría'} su guion ({len(guion)} caracteres).")
            if aplicar:
                a = httpx.get(f"{API}/get-agent/{actual}", headers=h, timeout=20); a.raise_for_status()
                lid = (a.json().get("response_engine") or {}).get("llm_id")
                httpx.patch(f"{API}/update-retell-llm/{lid}", json={"general_prompt": guion, "begin_message": ea.SALUDO}, headers=h, timeout=30).raise_for_status()
            salida[rol] = actual
            continue
        print(f"{ea.NOMBRES[rol]}: {'creo' if aplicar else 'crearía'} agente nuevo, guion de {len(guion)} caracteres, saludo {ea.SALUDO!r}.")
        if not aplicar:
            continue
        body_llm = {k: v for k, v in copia.items() if v is not None}
        nllm = httpx.post(f"{API}/create-retell-llm", json={**body_llm, "general_prompt": guion, "begin_message": ea.SALUDO}, headers=h, timeout=30)
        nllm.raise_for_status()
        body = {**{k: base[k] for k in COPIA_AGENTE if base.get(k) is not None}, **AJUSTES, "agent_name": ea.NOMBRES[rol],
                "response_engine": {"type": "retell-llm", "llm_id": nllm.json()["llm_id"]}}
        nag = httpx.post(f"{API}/create-agent", json=body, headers=h, timeout=30)
        nag.raise_for_status()
        salida[rol] = nag.json()["agent_id"]
        print(f"  {ea.VARIABLE_ENV[rol]}={salida[rol]}")
    if not aplicar:
        print("\nNo cambié nada. Corre `crear-encargos --aplicar`.")
    return salida


def main():
    ap = argparse.ArgumentParser(); ap.add_argument("cmd", choices=["ajustar", "crear-cita", "crear-cancelacion", "crear-agenda", "crear-encargos"]); ap.add_argument("--aplicar", action="store_true")
    ap.add_argument("--solo", choices=["cita"], help="toca solo el guion del agente de agenda (RETELL_AGENT_ID_AGENDA); los demas agentes quedan como estan")
    a = ap.parse_args()
    if a.cmd == "crear-encargos":
        crear_agentes_encargo(a.aplicar)
        return
    if a.cmd in ("crear-cita", "crear-agenda"):
        return crear_agente("cita", a.aplicar)
    if a.cmd == "crear-cancelacion":
        return crear_agente("cancelar", a.aplicar)
    s = get_settings()
    if not s.retell_api_key:
        raise SystemExit("Falta RETELL_API_KEY en el .env.")
    ids = {x for x in (s.retell_agent_id, s.retell_agent_id_fabricante, s.retell_agent_id_agenda, s.retell_agent_id_cancelar) if x}
    if a.solo == "cita":
        if not s.retell_agent_id_agenda or s.retell_agent_id_agenda == s.retell_agent_id:
            raise SystemExit("No hay un agente de agenda propio (RETELL_AGENT_ID_AGENDA distinto del cotizador): con --solo cita no toco el cotizador.")
        ids = {s.retell_agent_id_agenda}
    if not ids:
        raise SystemExit("No hay ningún RETELL_AGENT_ID en el .env.")
    h = {"Authorization": f"Bearer {s.retell_api_key}"}
    if not s.retell_agent_id_agenda or s.retell_agent_id_agenda == s.retell_agent_id:
        print("AVISO: falta RETELL_AGENT_ID_AGENDA (confirmar y recordar la cita). Corre `crear-cita --aplicar`: sin él, la confirmación usa el saludo y el guion de cotizar.")
    if not s.retell_agent_id_cancelar or s.retell_agent_id_cancelar == s.retell_agent_id:
        print("AVISO: falta RETELL_AGENT_ID_CANCELAR (avisar una cancelación). Corre `crear-cancelacion --aplicar`: sin él, la cancelación usa el agente de cita.")
    print()
    for aid in sorted(ids):
        ag = httpx.get(f"{API}/get-agent/{aid}", headers=h, timeout=20); ag.raise_for_status(); ag = ag.json()
        eng = ag.get("response_engine") or {}
        print(f"Agente {aid[:8]}…: motor={eng.get('type')} idioma={ag.get('language')} | ahora: " +
              ", ".join(f"{k}={ag.get(k)}" for k in AJUSTES) + " | luego: " + ", ".join(f"{k}={v}" for k, v in AJUSTES.items()))
        llm_id = eng.get("llm_id") if eng.get("type") == "retell-llm" else None
        prompt = None
        if llm_id:
            l = httpx.get(f"{API}/get-retell-llm/{llm_id}", headers=h, timeout=20); l.raise_for_status(); prompt = l.json().get("general_prompt") or ""
            print(f"  prompt: guion de rol '{rol_de(aid, s)}' con las reglas de voz")
        else:
            print("  Este agente no usa Retell LLM: agrega las reglas de voz a mano (están en admin/agentes.py).")
        if not a.aplicar:
            continue
        if a.solo != "cita":  # con --solo cita no se cambia ningun ajuste de voz: solo el guion
            httpx.patch(f"{API}/update-agent/{aid}", json=AJUSTES, headers=h, timeout=20).raise_for_status()
        if llm_id:
            orig = prompt or ""
            nuevo = componer(rol_de(aid, s), limpiar(orig), s)
            if nuevo != orig:
                httpx.patch(f"{API}/update-retell-llm/{llm_id}", json={"general_prompt": nuevo}, headers=h, timeout=20).raise_for_status()
        print("  aplicado.")
    if not a.aplicar:
        print("\nNo cambié nada. Corre con --aplicar para aplicarlo.")


if __name__ == "__main__":
    main()
