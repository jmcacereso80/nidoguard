"""Motor de los encargos de Porfa: contacta al negocio por WhatsApp o llamada con el agente del caso, lee lo que contesta y deja el encargo en
'respuesta' (o 'listo' si era la segunda vuelta y confirmaron). Nunca aparta ni paga nada sin el OK de la persona: la primera vuelta solo pregunta.

Ciclo por intentos: SOLO por el canal del destino (whatsapp o llamada, ya verificado al guardar el numero); si nadie contesta, queda en 'respuesta' diciendo que no pude y ofreciendo buscar otro lugar.
Todo respeta los interruptores y listas permitidas de WhatsApp y llamadas (WHATSAPP_ENABLED/ALLOWLIST, CALLS_ENABLED/ALLOWLIST, ventana de horario)."""
import logging
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from fastapi import HTTPException

from ..models import Contacto, Encargo, Familiar, Organization, Property, User, WhatsappMessage
from . import billing, call_policy, numeros, plans, encargos as svc, encargos_agentes as ag, push, retell, whatsapp, whatsapp_texts as texts
from .providers import to_e164_mx
from .quote_extractor import Extractor, RespuestaDraft, scrub

log = logging.getLogger("porfa.encargos")
MX = ZoneInfo("America/Mexico_City")
ESPERA_WA_MIN = 120  # un WhatsApp sin respuesta en este tiempo se da por no contestado (no se cambia de canal: el tipo de numero ya se sabe)
ESPERA_LLAMADA_MIN = 120  # una llamada sin contestar se reintenta (otra llamada) despues de esto
CALMA_S = 75  # se lee la charla de WhatsApp cuando el negocio lleva este tiempo sin escribir (a veces contesta en varios mensajes)
MAX_INTENTOS_LLAMADA = 2  # una llamada sin contestar se reintenta una vez; un WhatsApp se manda una sola vez
MAX_PREGUNTAS = 2
MAX_TURNOS = 8  # mensajes de Porfa por vuelta de WhatsApp; despues se deja lo que haya para que la persona decida
ESPERA_CHARLA_MIN = 90  # el negocio ya contesto algo y dejo de escribir: se cierra con lo que haya
ESPERA_DATO_H = 6  # se espera tanto a que la persona conteste un dato que pidio el negocio
META = {
    "cita": "Conseguir los días y horarios disponibles (los más cercanos a lo que pide el cliente), el costo, y si piden anticipo o algo previo.",
    "servicio": "Conseguir si pueden ir y cuándo (dos o tres opciones de día y hora), cuánto cobran la visita o el diagnóstico y un rango aproximado del trabajo.",
    "plan": "Conseguir SOLO si hay lugar y la fecha y hora disponible más cercana para lo que quiere el cliente (o las opciones más cercanas). Sé breve y relajado: NO preguntes consumo mínimo, anticipo, costo ni políticas de cancelación; eso se ve después, cuando el cliente decida apartar. Si el negocio los menciona por su cuenta, solo apúntalos.",
    "empresa": "Conseguir el folio o número de caso, qué solución proponen, en cuánto tiempo y quién atiende.",
}
EN_CURSO = ("preguntando", "confirmando")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _cliente_completo(db: Session, e: Encargo) -> str:
    """Nombre y apellidos, para cuando el negocio pide el nombre de la reservacion."""
    u = db.get(User, e.created_by) if e.created_by else None
    if not u:
        return "su cliente"
    nombre = " ".join(x for x in ((u.first_name or "").strip(), (u.last_name or "").strip()) if x)
    return nombre or (u.name or "").strip() or "su cliente"


def _telefono_cliente(db: Session, e: Encargo) -> str | None:
    u = db.get(User, e.created_by) if e.created_by else None
    return (u.phone_e164 or None) if u else None


_DIGITOS = {"cero": "0", "uno": "1", "una": "1", "dos": "2", "tres": "3", "cuatro": "4", "cinco": "5", "seis": "6", "siete": "7", "ocho": "8", "nueve": "9"}


def _solo_digitos(texto: str) -> str:
    """Los digitos de lo dicho, tanto escritos (55 1234) como dictados con palabras (cinco cinco uno dos)."""
    return "".join(_DIGITOS.get(w, w if w.isdigit() else "") for w in re.findall(r"[a-záéíóúñ]+|\d+", (texto or "").lower()))


def _marcar_telefono(db: Session, e: Encargo, texto: str) -> bool:
    """Si en lo que se dijo al negocio va el telefono de la persona, queda marcado y se le avisa (la reservacion ya es suya)."""
    tel = _telefono_cliente(db, e)
    if not tel or not e.vueltas or e.estado != "confirmando":
        return False
    if re.sub(r"\D", "", tel)[-10:] not in _solo_digitos(texto):
        return False
    ultima = dict(e.vueltas[-1])
    if ultima.get("telefono_compartido"):
        return True
    ultima["telefono_compartido"] = True
    e.vueltas = [*e.vueltas[:-1], ultima]
    _avisar(db, e, "encargo_telefono", lugar=e.destino_nombre or "el lugar")
    return True


def telefono_compartido(e: Encargo) -> bool:
    return any(v.get("telefono_compartido") for v in (e.vueltas or []))


def _cliente(db: Session, e: Encargo) -> str:
    u = db.get(User, e.created_by) if e.created_by else None
    return ((u.first_name or u.name or "").strip().split(" ")[0] if u else "") or "su cliente"


def _para(db: Session, e: Encargo) -> str | None:
    f = db.get(Familiar, e.familiar_id) if e.familiar_id else None
    return f.nombre if f else None


def _datos_para(db: Session, e: Encargo) -> str:
    """Lo que Porfa sabe de la persona o mascota del encargo, para contestar lo que pregunte el negocio."""
    f = db.get(Familiar, e.familiar_id) if e.familiar_id else None
    if f is None:
        return "no se eligió a nadie en particular"
    clase = "mascota" if f.clase == "mascota" else "persona"
    partes = [f"nombre {f.nombre}", f"es {clase}" + (f" ({f.detalle})" if f.detalle else "")]
    falta = []
    for etiqueta, valor in (("raza", f.raza), ("edad", f.edad), ("notas", f.notas)):
        (partes.append(f"{etiqueta}: {valor}") if valor else falta.append(etiqueta))
    out = "; ".join(partes)
    return out + (f". No registrado: {', '.join(falta)}" if falta else "")


def _canal_preferido(db: Session, e: Encargo) -> str:
    """Por donde se le habla al negocio: el que quedo guardado en el encargo (la persona lo escogio o Porfa lo verifico al guardar el numero)."""
    if e.destino_canal:
        return e.destino_canal
    c = db.get(Contacto, e.contacto_id) if e.contacto_id else None
    return c.canal if c else "whatsapp"


def _max_intentos(e: Encargo) -> int:
    return MAX_INTENTOS_LLAMADA if (e.destino_canal or "whatsapp") == "llamada" else 1


def _con_quien(db: Session, e: Encargo) -> str:
    c = db.get(Contacto, e.contacto_id) if e.contacto_id else None
    return (c.con_quien if c else None) or "sin dato"


def acuerdo(e: Encargo) -> str:
    """Lo acordado en la ultima vuelta, para la segunda: lo que dijo el negocio mas el horario que escogio la persona."""
    v = (e.vueltas or [{}])[-1]
    # El resumen va dirigido a la persona (no al negocio): solo se usa lo concreto.
    partes = []
    if v.get("precio"):
        partes.append(f"precio {v['precio']}")
    sig = v.get("siguiente") or {}
    if sig.get("nota") and sig.get("accion") == "apartar":
        partes.append(f"la persona escogió: {sig['nota']}")
    elif v.get("horarios"):
        partes.append("horarios: " + ", ".join(v["horarios"]))
    return "; ".join(p for p in partes if p)[:500]


# ---------------------------------------------------------------- ciclo del encargo
def reiniciar(e: Encargo) -> None:
    """Deja el encargo listo para una nueva ronda de contacto (otra vuelta o otro lugar)."""
    e.contactado_at, e.intentos, e.charla, e.canal, e.sin_leer, e.retell_call_id = None, 0, None, None, False, None
    e.dato_pendiente = None


def _avisar(db: Session, e: Encargo, plantilla: str, **extra) -> None:
    try:
        push.notify(db, plantilla, {"id": str(e.id), "titulo": svc.titulo(e.tipo, e.que), **extra}, e.created_by)
    except Exception:
        log.exception("No se pudo avisar por push")


def _dejar_respuesta(db: Session, e: Encargo, resumen: str, plantilla: str = "encargo_respuesta", **kw) -> None:
    svc.agregar_vuelta(e, resumen=resumen, **kw)
    svc.pasar_a_respuesta(e)
    reiniciar(e)
    _avisar(db, e, plantilla)


def avisar_cancelacion(db: Session, e: Encargo) -> str | None:
    """La persona ya no quiere el encargo. Si el primer mensaje todavia no salia, se retira; si ya le escribimos al negocio, se le avisa en corto."""
    ultima = (e.vueltas or [{}])[-1]
    contactado = (e.estado in EN_CURSO and e.contactado_at) or (e.estado == "respuesta" and ultima.get("de") == "negocio")  # en "respuesta" el contacto se reinicia: la vuelta dice si hablaron
    if not e.destino_telefono or not contactado or (e.canal or e.destino_canal) != "whatsapp":
        return None
    en_cola = list(db.scalars(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == e.destino_telefono, WhatsappMessage.direction == "sal",
                                                           WhatsappMessage.kind == "encargo", WhatsappMessage.status == "en_cola")))
    if en_cola:
        for m in en_cola:
            m.status, m.reason = "omitido", "la persona canceló antes de que saliera"
        return "retirado"
    ok, _ = whatsapp.allowed(e.destino_telefono)
    if not (whatsapp.enabled() and ok) or texts.is_opt_out(e.charla or ""):
        return None
    cuerpo = f"Hola, de parte de {_cliente(db, e)}: ya no será necesario, muchas gracias por su tiempo y disculpe la molestia."
    whatsapp.queue(db, None, e.destino_telefono, "encargo", cuerpo, ventana=_ventana(e))
    e.charla = (e.charla or "") + f"\nPorfa: {cuerpo}"
    return "avisado"


def _marcar_no_confirmada(e: Encargo) -> None:
    """La segunda vuelta no termino en cita: la app lo dice claro en vez de parecer una respuesta mas."""
    v = dict(e.vueltas[-1]); v["no_confirmada"] = True
    e.vueltas = [*e.vueltas[:-1], v]


def _sin_respuesta(db: Session, e: Encargo, motivo: str = "") -> None:
    quien = e.destino_nombre or "ese lugar"
    billing.devolver_encargo(db, e)  # no se logro hablar con el negocio: se devuelve lo que costo
    contesto = "Negocio:" in (e.charla or "")  # si el lugar si escribio algo, no se dice que no se pudo hablar con el
    texto = f"{quien} contestó, pero no confirmó nada. Dime qué día y a qué hora le propongo y se lo mando." if contesto else f"No pude hablar con {quien}{motivo}. ¿Intento con otro lugar cerca?"
    _dejar_respuesta(db, e, texto, plantilla="encargo_sin_respuesta", transcripcion=(e.charla or None))
    v = dict(e.vueltas[-1]); v["sin_respuesta"] = True  # si el negocio contesta despues, esta vuelta se quita y se lee su respuesta
    e.vueltas = [*e.vueltas[:-1], v]


def _cuando_txt(t: datetime, now: datetime) -> str:
    l, hoy = t.astimezone(MX), now.astimezone(MX).date()
    dia = "hoy" if l.date() == hoy else "mañana" if (l.date() - hoy).days == 1 else l.strftime("%d/%m")
    h = l.hour % 12 or 12
    return f"{dia} a las {h}:{l.minute:02d} {'am' if l.hour < 12 else 'pm'}"


def _ventana(e: Encargo) -> str:
    """Horario de contacto de este encargo: un restaurante no se contacta como una oficina."""
    return call_policy.ventana_de(e.tipo, e.subtipo)


def proximo_intento(e: Encargo) -> datetime | None:
    """Cuando vuelve a intentar Porfa con este lugar. None si ya no hay mas intentos o no se esta esperando uno."""
    if e.estado != "preguntando" or e.intentos < 1 or e.intentos >= _max_intentos(e) or not e.contactado_at or e.retell_call_id or "Negocio:" in (e.charla or ""):
        return None
    t = _utc(e.contactado_at) + timedelta(minutes=ESPERA_LLAMADA_MIN if e.canal == "llamada" else ESPERA_WA_MIN)
    if e.canal == "llamada" and not call_policy.in_window(t, _ventana(e)):
        t = call_policy.next_open(t, _ventana(e))
    return t


def aviso_intento(e: Encargo, now: datetime | None = None) -> str | None:
    """Lo que la persona debe saber cuando un intento no funciono: que paso, cuando se vuelve a intentar y que puede cancelar."""
    t = proximo_intento(e)
    if t is None:
        return None
    now = now or _now()
    quien = e.destino_nombre or "ese lugar"
    return (f"Llamé a {quien} a las {_cuando_txt(_utc(e.contactado_at), now).split(' a las ')[1]} y no pude hablar con nadie (no contestaron o colgaron). "
            f"Vuelvo a intentar {_cuando_txt(t, now)}. Si prefieres que no siga, cancélalo.")


def _leer(db: Session, e: Encargo, extractor: Extractor, now: datetime, cerrar: bool = False) -> str:
    """Interpreta la charla acumulada. Devuelve que paso (para el log y las pruebas)."""
    era_confirmando = e.estado == "confirmando"
    fase = "segunda vuelta" if era_confirmando else "primera vuelta"
    texto = (e.charla or "").strip()
    e.sin_leer = False
    if len(texto) < 25:
        return "poco_texto"
    if e.canal == "whatsapp" and not cerrar and e.destino_telefono:
        r = _conversar(db, e, extractor, now, texto)
        if r:
            return r
    try:
        d: RespuestaDraft = extractor.encargo(texto[-12000:], e.que, fase, now.astimezone(MX).date())
    except Exception:
        log.exception("No se pudo leer la charla del encargo %s", e.id)
        e.nota_operador = "No se pudo leer la charla automáticamente; revísala a mano."
        return "error_de_lectura"
    resumen = scrub(d.resumen) or ""
    transcripcion = scrub(texto[-8000:])
    if d.resultado == "sin_info":
        if d.pregunta and e.canal == "whatsapp" and texto.count("Porfa:") <= MAX_PREGUNTAS:
            whatsapp.queue(db, None, e.destino_telefono, "encargo", ag.mensaje_pregunta(cliente=_cliente(db, e), pregunta=scrub(d.pregunta) or d.pregunta), ventana=_ventana(e))
            e.charla = texto + f"\nPorfa: {d.pregunta}"
            return "pregunta_de_seguimiento"
        if cerrar:
            quien = e.destino_nombre or "El negocio"
            _dejar_respuesta(db, e, f"{quien} no me dio horarios ni confirmó nada. Dime qué día y a qué hora le propongo y se lo mando.", transcripcion=transcripcion, de="negocio", incompleta=True)
            return "charla_incompleta"
        return "sin_info"
    if d.resultado == "rechazo":
        _dejar_respuesta(db, e, ("No quedó confirmada. " if era_confirmando else "") + (resumen or "No pueden atender este pedido."), condiciones=scrub(d.condiciones), transcripcion=transcripcion, de="negocio")
        _marcar_no_confirmada(e) if era_confirmando else None
        return "rechazo"
    if e.estado == "confirmando" and d.confirmado and e.tipo == "plan" and e.canal == "whatsapp" and e.destino_telefono and not cerrar and not _detalles_preguntados(texto):
        # Ya aceptaron los dos (la persona y el lugar): ahora si se pregunta lo aburrido, una vez, y se espera la respuesta.
        msg = ag.mensaje_detalles(cliente=_cliente(db, e))
        whatsapp.queue(db, None, e.destino_telefono, "encargo", msg, ventana=_ventana(e))
        e.charla = f"{texto}\nPorfa: {msg}"
        e.contactado_at = now
        return "pidiendo_detalles"
    if e.estado == "confirmando" and d.confirmado:
        inicio = None
        if d.inicio_iso:
            try:
                inicio = datetime.fromisoformat(d.inicio_iso).replace(tzinfo=MX).astimezone(timezone.utc)
            except ValueError:
                inicio = None
        svc.marcar_listo(e, titulo_=svc.titulo(e.tipo, e.que), inicio=inicio, fin=inicio + timedelta(hours=1) if inicio else None,
                         lugar=scrub(d.lugar) or e.destino_nombre, folio=d.folio, precio=d.precio, anticipo=d.anticipo, duracion=d.duracion, llevar=d.llevar,
                         atiende=scrub(d.atiende), garantia=d.garantia, solucion=scrub(d.solucion), plazo=d.plazo)
        reiniciar(e)
        _avisar(db, e, "encargo_listo")
        return "listo"
    _dejar_respuesta(db, e, ("No quedó confirmada. " if era_confirmando else "") + (resumen or "Esto me contestaron."), precio=d.precio, incluye=d.incluye, horarios=d.horarios,
                     condiciones=scrub(d.condiciones), transcripcion=transcripcion, de="negocio", llevar=d.llevar, anticipo=d.anticipo, duracion=d.duracion,
                     atiende=scrub(d.atiende), garantia=d.garantia, solucion=scrub(d.solucion), plazo=d.plazo, folio=d.folio)
    if era_confirmando:
        _marcar_no_confirmada(e)
    return "respuesta"


# ---------------------------------------------------------------- envio
def _contexto(db: Session, e: Encargo) -> str:
    prop = db.get(Property, e.property_id) if e.property_id else None
    c = db.get(Contacto, e.contacto_id) if e.contacto_id else None
    lineas = [f"Cliente (de parte de quien escribes): {_cliente(db, e)}", f"Tipo de encargo: {e.tipo}", f"Pedido del cliente, en sus palabras: {e.que}",
              f"Para quién es: {_datos_para(db, e)}", f"Cuándo lo quiere: {e.cuando_texto or 'lo antes posible'}",
              f"Negocio al que le escribes: {e.destino_nombre or 'sin nombre'}"]
    if c and c.con_quien:
        lineas.append(f"Con quién suele atenderse el cliente: {c.con_quien}")
    if c and c.notas:
        lineas.append(f"Notas sobre este negocio: {c.notas}")
    if e.tipo == "servicio":  # al domicilio: solo ahi tiene sentido la zona (nunca la direccion exacta)
        if prop and prop.city:
            lineas.append(f"Zona del cliente: {prop.city}")
    else:
        lineas.append("El cliente VA a ese lugar: nunca des su dirección, colonia ni zona de su casa. Si la piden, di que no hace falta.")
    if e.detalles:
        lineas.append(f"Lo que el cliente ya respondió de antemano (úsalo para contestar sin preguntarle): {e.detalles}")
    lineas.append(f"Saludo que corresponde ahora (hora de México): {ag.saludo_hora()}. Preséntate con estas palabras: «Soy Porfa, la asistente de {_cliente(db, e)}».")
    lineas.append(f"Nombre completo del cliente: {_cliente_completo(db, e)}. Si el negocio pide el nombre para la reservación o la cita, da este nombre COMPLETO, con apellidos (no solo el nombre de pila).")
    lineas.append(f"META: {META[e.tipo]}")
    tel = _telefono_cliente(db, e)
    if e.estado == "confirmando":
        lineas.append("Teléfono del cliente: " + (f"{tel}. Ya autorizó compartirlo: dalo SOLO si el negocio lo pide para mandarle la confirmación o información de la reservación; no lo des en otros casos." if tel else "no lo tenemos; si el negocio lo pide, usa preguntar_al_cliente."))
    else:
        lineas.append("Si el negocio pide el teléfono del cliente, dile que se lo das en cuanto se aparte la reservación; todavía no lo des.")
    if e.estado == "confirmando":
        lineas.append(f"FASE: segunda vuelta. La persona YA autorizó apartar exactamente esto y nada más: {acuerdo(e)}. Confírmalo con el negocio, pide folio y nombre de quien atiende.")
        if e.tipo == "plan":
            lineas.append("Consumo mínimo, anticipo o costo, tolerancia de llegada y política de cancelación: pregúntalos UNA sola vez y breve, SOLO cuando el negocio ya confirmó que hay mesa y a qué hora. Antes de que confirmen, no los preguntes. Si el negocio te pregunta algo que no sabes, usa preguntar_al_cliente.")
    else:
        lineas.append("FASE: primera vuelta. Solo consigues información; no apartas ni confirmas nada.")
    if e.dato_pendiente:
        lineas.append(f"dato_pendiente (ya se le preguntó a la persona y aún no contesta): {e.dato_pendiente}")
    return "\n".join(lineas)


def _primer_mensaje(db: Session, e: Encargo, extractor, now: datetime) -> str:
    """Primer mensaje al negocio: lo redacta el modelo con los datos del encargo; si falla o sale raro, va la plantilla."""
    base = ag.mensaje_inicial(e.tipo, cliente=_cliente(db, e), que=e.que, para=_para(db, e), cuando=e.cuando_texto, con_quien=_con_quien(db, e), seed=str(e.id), detalles=e.detalles)
    if extractor is None or e.estado == "confirmando":
        return base
    try:
        d = extractor.conversar(_contexto(db, e), "", now.astimezone(MX).date())
        m = (scrub(d.mensaje) or "").strip()
        if d.accion == "responder" and 40 <= len(m) <= 600 and "porfa" in m.lower() and "asistente" in m.lower():
            return f"{m} {texts.BAJA}"
    except Exception:
        log.warning("No se pudo redactar el primer mensaje del encargo %s; va la plantilla", e.id)
    return base


def _detalles_preguntados(texto: str) -> bool:
    """Si Porfa ya pregunto, en esta ronda, por consumo minimo o politicas de cancelacion."""
    porfa = " ".join(p.split("\nNegocio:")[0] for p in ("\n" + texto).split("\nPorfa:")[1:]).lower()
    return bool(re.search(r"cancelaci[oó]n|consumo m[ií]nimo", porfa))


def _negocio_repite(texto: str) -> bool:
    """True si el ultimo mensaje del negocio es igual a uno anterior: respuesta automatica, no hay con quien negociar."""
    partes = [p.split("\nPorfa:")[0].split("\nCliente")[0].strip() for p in ("\n" + texto).split("\nNegocio:")[1:]]
    return len(partes) >= 2 and bool(partes[-1]) and partes[-1] in partes[:-1]


def _conversar(db: Session, e: Encargo, extractor: Extractor, now: datetime, texto: str) -> str | None:
    """El negocio escribio por WhatsApp: Porfa entiende lo que dijo o pregunto, le contesta y sigue hacia la meta.
    None si ya no hay nada que decirle (la meta se logro, rechazo, o se acabaron los turnos): ahi se interpreta la charla."""
    if texto.count("Porfa:") >= MAX_TURNOS:
        return None
    try:
        d = extractor.conversar(_contexto(db, e), texto[-6000:], now.astimezone(MX).date())
    except Exception:
        log.warning("No se pudo conversar en el encargo %s; se interpreta la charla", e.id, exc_info=True)
        return None
    if d.accion == "terminar":
        return None
    mensaje = (scrub(d.mensaje) or "").strip()
    pidio_dato = d.accion == "preguntar_al_cliente" and (d.dato_cliente or "").strip()
    if not pidio_dato and not e.dato_pendiente and e.tipo == "plan" and _negocio_repite(texto):
        # El lugar contesta lo mismo una y otra vez (mensaje automatico que pide dia y hora): no se le repite la pregunta, se le piden las opciones a la persona.
        d.dato_cliente = f"{e.destino_nombre or 'El lugar'} te pide que propongas día y hora. ¿Qué días y horas te acomodan? Dame 2 o 3 opciones."
        pidio_dato = d.dato_cliente
        mensaje = "Gracias. En un momento le paso las opciones de día y hora."
    if pidio_dato and not e.dato_pendiente:
        e.dato_pendiente = scrub(d.dato_cliente.strip())[:300]
        _avisar(db, e, "encargo_dato")
    if not mensaje:
        return None
    whatsapp.queue(db, None, e.destino_telefono, "encargo", mensaje, ventana=_ventana(e))
    _marcar_telefono(db, e, mensaje)
    e.charla = f"{texto}\nPorfa: {mensaje}"
    e.contactado_at = now
    return "pregunta_al_cliente" if pidio_dato else "conversando"


def _enviar_whatsapp(db: Session, e: Encargo, now: datetime, extractor=None) -> bool:
    ok, _ = whatsapp.allowed(e.destino_telefono)
    if not (whatsapp.enabled() and ok and e.destino_telefono):
        return False
    cliente = _cliente(db, e)
    if e.estado == "confirmando":
        sig = ((e.vueltas or [{}])[-1].get("siguiente") or {})
        cuerpo = ag.mensaje_pregunta(cliente=cliente, pregunta=sig.get("nota") or "") if sig.get("accion") == "preguntar" else ag.mensaje_apartar(cliente=cliente, que=e.que, acuerdo=acuerdo(e), horario=sig.get("nota") if sig.get("accion") == "apartar" else None, precio=(e.vueltas or [{}])[-1].get("precio"), para=_para(db, e), nombre=_cliente_completo(db, e), plan=e.tipo == "plan")
    else:
        cuerpo = _primer_mensaje(db, e, extractor, now)
    whatsapp.queue(db, None, e.destino_telefono, "encargo", cuerpo, cold=True, now=now, ventana=_ventana(e))
    e.charla = (e.charla or "") + f"\nPorfa: {cuerpo}"
    return True


def _agente(e: Encargo) -> str:
    s = get_settings()
    rol = "confirmar" if e.estado == "confirmando" else ag.ROL_DE_TIPO[e.tipo]
    return getattr(s, f"retell_agent_id_{rol}", "") or ""


def _variables(db: Session, e: Encargo) -> dict[str, str]:
    prop = db.get(Property, e.property_id) if e.property_id else None
    zona = ((prop.city if prop and prop.city else "") or "su zona") if e.tipo == "servicio" else ""
    sig = ((e.vueltas or [{}])[-1].get("siguiente") or {}) if e.estado == "confirmando" else {}
    accion = sig.get("accion") or "apartar"
    v = {"cliente": _cliente(db, e), "tipo": e.tipo, "que": e.que, "subtipo": e.subtipo or "", "para": _para(db, e) or "el cliente",
         "cuando": e.cuando_texto or "lo antes posible", "detalles": e.detalles or "nada más", "con_quien": _con_quien(db, e), "notas": "", "zona": zona, "datos_para": _datos_para(db, e),
         "accion": accion, "acuerdo": acuerdo(e) if e.estado == "confirmando" else "", "pregunta": sig.get("nota") or "", "saludo_hora": ag.saludo_hora(), "cliente_completo": _cliente_completo(db, e), "telefono_cliente": (_telefono_cliente(db, e) or "") if e.estado == "confirmando" else ""}
    rol = "confirmar" if e.estado == "confirmando" else ag.ROL_DE_TIPO[e.tipo]
    saludo = ag.saludo(rol)
    if "{{peticion}}" in saludo:
        saludo = saludo.replace("{{peticion}}", ag.peticion(e.tipo, e.que, e.cuando_texto, e.detalles))
    v["saludo"] = saludo.replace("{{saludo_hora}}", v["saludo_hora"]).replace("{{cliente}}", v["cliente"]).replace("{{que}}", e.que)
    c = db.get(Contacto, e.contacto_id) if e.contacto_id else None
    if c and c.notas:
        v["notas"] = c.notas
    return v


def _llamar(db: Session, e: Encargo, now: datetime) -> bool:
    s = get_settings()
    ok, _ = retell.allowed(e.destino_telefono)
    agente = _agente(e)
    if not (s.voice == "retell" and ok and agente and call_policy.in_window(now, _ventana(e))):
        return False
    try:
        data = retell.RetellCaller()._post("/v2/create-phone-call", {
            "from_number": s.retell_from_number, "to_number": e.destino_telefono, "override_agent_id": agente,
            "retell_llm_dynamic_variables": _variables(db, e), "metadata": {"encargo_id": str(e.id)}})
    except Exception:
        log.warning("Retell no marco el encargo %s", e.id)
        return False
    e.retell_call_id = data.get("call_id")
    return True


def contactar(db: Session, e: Encargo, now: datetime, extractor=None) -> bool:
    """Un intento de contacto por el canal del destino (whatsapp o llamada). Nunca se prueba un canal y luego el otro. False si ese canal no sirvio."""
    c = _canal_preferido(db, e)
    if (_enviar_whatsapp(db, e, now, extractor) if c == "whatsapp" else _llamar(db, e, now)):
        e.canal, e.contactado_at = c, now
        e.intentos += 1
        return True
    return False


# ---------------------------------------------------------------- busqueda (Que Porfa busque)
def buscar_opciones(db: Session, e: Encargo, fuente=None) -> list[dict]:
    """Tres opciones cercanas con telefono y canal (Google Maps via Apify), sin repetir las que ya se ensenaron."""
    prop = db.get(Property, e.property_id) if e.property_id else None
    ciudad = (prop.city if prop and prop.city else None) or "Ciudad de México"
    vistos = {e.destino_telefono, *(o.get("telefono") for v in (e.vueltas or []) for o in v.get("opciones", []))}
    return numeros.lugares(f"{e.subtipo or e.que}", ciudad, fuente=fuente, excluir=vistos)


def buscar_lugar(db: Session, e: Encargo, pedido: dict, fuente=None) -> list[dict]:
    """El telefono del lugar que la persona nombro (no otros parecidos). Si hay varias sucursales con ese nombre, salen solo esas."""
    prop = db.get(Property, e.property_id) if e.property_id else None
    ciudad = pedido.get("ciudad") or (prop.city if prop and prop.city else None) or "Ciudad de México"
    # consulta chica: solo el nombre (la ciudad ya va en la ubicacion) y a lo mas 3 lugares de Maps; es mas rapido y cuesta menos
    return numeros.lugares(pedido["lugar"], ciudad, fuente=fuente, n=3, max_resultados=3, filtro=lambda nombre: numeros.coincide(nombre, pedido["lugar"]))


def elegir(e: Encargo, indice: int) -> None:
    """La persona escogio una de las opciones: Porfa ya le pregunta a ese lugar."""
    v = (e.vueltas or [{}])[-1]
    ops = v.get("opciones") or []
    if not 0 <= indice < len(ops):
        raise ValueError("Esa opción no existe.")
    e.destino_nombre, e.destino_telefono, e.modo, e.estado = ops[indice]["nombre"], ops[indice]["telefono"], "numero", "preguntando"
    e.destino_canal = ops[indice].get("canal") or whatsapp.canal_de(e.destino_telefono)
    reiniciar(e)


def _buscar(db: Session, e: Encargo, fuente=None) -> None:
    pedido = numeros.lugar_pedido(e.que)  # ¿nombro un lugar en concreto? entonces se busca ESE lugar, no opciones parecidas
    try:
        ops = buscar_lugar(db, e, pedido, fuente) if pedido else buscar_opciones(db, e, fuente)
    except Exception:
        log.exception("No se pudo buscar para el encargo %s", e.id)
        ops = []
    if not ops:
        if pedido:
            _dejar_respuesta(db, e, f"No encontré el teléfono de {pedido['lugar']}. Si lo tienes, mándamelo y le pregunto; o puedo buscarte opciones parecidas cerca.")
        else:
            _dejar_respuesta(db, e, "No encontré lugares con teléfono cerca. Si tienes un número, mándamelo y le pregunto.")
        return
    org = db.get(Organization, e.organization_id)
    try:
        billing.cobrar_encargo(db, org, e, plans.COSTO_BUSQUEDA, billing.NOTA_BUSQUEDA)  # solo se cobra si encontro algo
    except HTTPException:
        log.warning("Sin saldo para cobrar la busqueda del encargo %s; se deja sin cobrar", e.id)
    if pedido and len(ops) == 1 and not ops[0].get("reservar_url"):  # es el lugar que nombro y solo se puede por telefono: no hay nada que escoger, se le pregunta a ese
        o = ops[0]
        canal = o.get("canal") or whatsapp.canal_de(o["telefono"])
        antes = (e.destino_nombre, e.destino_telefono, e.modo, e.destino_canal)
        e.destino_nombre, e.destino_telefono, e.modo, e.destino_canal = o["nombre"], o["telefono"], "numero", canal
        try:
            billing.asegurar_cobro_encargo(db, org, e)  # el cobro del canal (0.5 WhatsApp, 1 llamada), como al escoger una opcion
            reiniciar(e)
            return
        except HTTPException:  # sin saldo para el canal: se le deja escoger y el cobro avisa
            e.destino_nombre, e.destino_telefono, e.modo, e.destino_canal = antes
    if pedido:
        _dejar_respuesta(db, e, (f"Encontré {len(ops)} sucursales de {pedido['lugar']}. ¿A cuál le pregunto?" if len(ops) > 1 else (f"Encontré {ops[0]['nombre']}. Se puede reservar en línea, o le pregunto yo por {'WhatsApp' if ops[0].get('canal') == 'whatsapp' else 'teléfono'}. ¿Cómo prefieres?" if ops[0].get("reservar_url") else f"Encontré {ops[0]['nombre']}. ¿Le pregunto a este?")), de="porfa")
    else:
        _dejar_respuesta(db, e, f"Encontré {len(ops)} opciones cerca. Escoge a quién le pregunto.", de="porfa")
    v = dict(e.vueltas[-1]); v["opciones"] = ops
    e.vueltas = [*e.vueltas[:-1], v]


# ---------------------------------------------------------------- entradas
def avanzar(db: Session, e: Encargo, extractor: Extractor, now: datetime | None = None, fuente=None) -> str:
    """Un paso de UN encargo en curso. Lo llama el tick cada minuto y el arranque inmediato despues del OK."""
    now = now or _now()
    if e.estado not in EN_CURSO:
        return "sin_cambio"
    if e.modo == "busca" and e.estado == "preguntando":
        _buscar(db, e, fuente)
        return "busqueda"
    if not e.destino_telefono:
        return "sin_telefono"
    if e.sin_leer:
        ultimo = db.scalar(select(func.max(WhatsappMessage.created_at)).where(WhatsappMessage.direction == "ent", WhatsappMessage.phone_e164 == e.destino_telefono))
        if e.canal == "llamada" or not ultimo or now - _utc(ultimo) >= timedelta(seconds=CALMA_S):
            return _leer(db, e, extractor, now)
        return "esperando_calma"
    if e.dato_pendiente and not e.sin_leer:  # el negocio pidio un dato que solo la persona tiene
        if e.contactado_at and now - _utc(e.contactado_at) >= timedelta(hours=ESPERA_DATO_H):
            return _leer(db, e, extractor, now, cerrar=True)
        return "esperando_cliente"
    if e.retell_call_id:  # llamada en curso; si se perdio el aviso, a la media hora se da por no contestada
        if e.contactado_at and now - _utc(e.contactado_at) > timedelta(minutes=30):
            e.retell_call_id = None
        return "llamando"
    if e.contactado_at is None:
        if _canal_preferido(db, e) == "llamada" and not call_policy.in_window(now, _ventana(e)):
            return "esperando_horario"  # a los negocios solo se les llama en horario de atencion; se espera, no se da por perdido
        if contactar(db, e, now, extractor):
            return "contactado"
        if e.intentos == 0 and not whatsapp.enabled() and get_settings().voice != "retell":
            return "canales_apagados"
        _sin_respuesta(db, e, " por ahora")
        return "sin_canal"
    en_charla = e.canal == "whatsapp" and "Negocio:" in (e.charla or "")
    espera = ESPERA_CHARLA_MIN if en_charla else ESPERA_WA_MIN if e.canal == "whatsapp" else ESPERA_LLAMADA_MIN
    if now - _utc(e.contactado_at) >= timedelta(minutes=espera):
        if en_charla:  # ya hubo charla: no se vuelve a escribir ni a llamar, se cierra con lo que haya
            e.sin_leer = True
            return _leer(db, e, extractor, now, cerrar=True)
        if e.intentos >= _max_intentos(e):
            _sin_respuesta(db, e)
            return "sin_respuesta"
        if contactar(db, e, now, extractor):
            return "reintento"
        _sin_respuesta(db, e)
        return "sin_respuesta"
    return "esperando"


def tick_uno(db: Session, e: Encargo, extractor: Extractor | None = None) -> str:
    """Arranque inmediato de un encargo (despues del OK de la persona)."""
    if extractor is None and e.sin_leer:
        from .quote_extractor import get_extractor
        extractor = get_extractor()
    return avanzar(db, e, extractor, _now())


def tick(db: Session, extractor: Extractor | None = None, now: datetime | None = None) -> dict:
    now = now or _now()
    n: dict[str, int] = {}
    rows = list(db.scalars(select(Encargo).where(Encargo.estado.in_(EN_CURSO)).order_by(Encargo.updated_at).limit(50)))
    if rows and extractor is None:
        from .quote_extractor import get_extractor
        extractor = get_extractor()
    for e in rows:
        try:
            r = avanzar(db, e, extractor, now)
        except Exception:
            log.exception("Fallo el encargo %s", e.id)
            continue
        n[r] = n.get(r, 0) + 1
    db.commit()
    if whatsapp.enabled():
        n["whatsapp"] = whatsapp.flush(db, now=now).get("enviados", 0)
        db.commit()
    return n


def handle_whatsapp(db: Session, inc, extractor: Extractor, now: datetime | None = None) -> str | None:
    """Un mensaje entrante de un negocio al que Porfa le pregunto algo. None si ese numero no tiene un encargo en curso."""
    e = db.scalar(select(Encargo).where(Encargo.destino_telefono == inc.number, Encargo.estado.in_(EN_CURSO)).order_by(Encargo.updated_at.desc()).limit(1))
    if e is None:
        return _respuesta_tardia(db, inc, now)
    db.add(WhatsappMessage(direction="ent", phone_e164=inc.number, kind="entrante", body=inc.text[:2000], status="recibido", external_id=inc.id))
    if texts.is_opt_out(inc.text):
        _dejar_respuesta(db, e, f"{e.destino_nombre or 'Ese lugar'} pidió que no le escribamos más. ¿Intento con otro lugar?")
        db.commit()
        return "baja"
    e.charla = ((e.charla or "") + f"\nNegocio: {inc.text[:2000]}").strip()[-30000:]
    e.sin_leer = True
    e.canal = e.canal or "whatsapp"
    db.commit()
    return "recibido"


TARDIA_H = 48  # una respuesta del negocio dentro de este tiempo despues de nuestro mensaje todavia cuenta


def _respuesta_tardia(db: Session, inc, now: datetime | None) -> str | None:
    """El negocio contesta cuando el encargo ya no esta en curso. Si Porfa lo dio por no contestado, se reabre y se lee su respuesta;
    si la persona ya cancelo, se guarda el mensaje y no se hace nada mas. None si no hay un encargo reciente con ese numero."""
    now = now or _now()
    e = db.scalar(select(Encargo).where(Encargo.destino_telefono == inc.number, Encargo.estado.in_(("respuesta", "cancelado", "listo")),
                                        Encargo.updated_at >= now - timedelta(hours=TARDIA_H)).order_by(Encargo.updated_at.desc()).limit(1))
    if e is None:
        return None
    db.add(WhatsappMessage(direction="ent", phone_e164=inc.number, kind="entrante", body=inc.text[:2000], status="recibido", external_id=inc.id))
    if texts.is_opt_out(inc.text):
        db.commit()
        return "baja"
    ultima = (e.vueltas or [{}])[-1]
    if e.estado == "respuesta" and (ultima.get("sin_respuesta") or ultima.get("incompleta")):
        e.vueltas = (e.vueltas or [])[:-1]  # se quita el "no pude hablar con ellos" o el "no dieron nada concreto": si contestaron
        e.estado, e.sin_leer, e.canal, e.contactado_at = "preguntando", True, "whatsapp", now
        previo = (e.charla or "").strip() or str(ultima.get("transcripcion") or "").strip()  # la charla se reinicio al dejar la respuesta: se recupera para no leer el mensaje sin contexto
        e.charla = (previo + f"\nNegocio: {inc.text[:2000]}").strip()[-30000:]
        org = db.get(Organization, e.organization_id)
        try:
            billing.asegurar_cobro_encargo(db, org, e)  # se devolvio al darlo por perdido: ya contestaron, se vuelve a cobrar si hay saldo
        except HTTPException:
            log.warning("Sin saldo para volver a cobrar el encargo %s que contestaron tarde", e.id)
        db.commit()
        return "tardio"
    db.commit()
    return "ignorado"


def handle_call(db: Session, payload: dict, extractor: Extractor, now: datetime | None = None) -> str | None:
    """Evento de Retell de una llamada de encargo (metadata.encargo_id). None si no es de un encargo."""
    from .call_results import NO_ANSWER
    data = payload.get("call") or {}
    eid = (data.get("metadata") or {}).get("encargo_id")
    if not eid:
        return None
    e = db.get(Encargo, eid)
    if e is None or e.estado not in EN_CURSO:
        return "ignorada"
    now = now or _now()
    event, razon = payload.get("event"), data.get("disconnection_reason")
    if event == "call_started":
        return "ignorada"
    if razon in NO_ANSWER or (event == "call_analyzed" and len((data.get("transcript") or "").strip()) < 40):
        e.retell_call_id = None
        e.contactado_at = now  # el reintento sigue el ritmo del tick
        t = proximo_intento(e)
        if t is not None:
            quien = e.destino_nombre or "ese lugar"
            que_paso = "no contestaron" if razon in NO_ANSWER else "contestaron pero colgaron antes de que pudiera preguntar"
            _avisar(db, e, "encargo_reintento", detalle=f"Llamé a {quien} y {que_paso}. Vuelvo a intentar {_cuando_txt(t, now)}. Si prefieres que no siga, entra y cancélalo.")
        return "no_contesto"
    if event == "call_analyzed":
        e.retell_call_id = None
        e.canal, e.charla, e.sin_leer = "llamada", str(data.get("transcript") or "")[:30000], True
        _marcar_telefono(db, e, e.charla)
        r = _leer(db, e, extractor, now)
        return r
    return "ignorada"
