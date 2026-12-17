"""Motor de los encargos de Porfa: contacta al negocio por WhatsApp o llamada con el agente del caso, lee lo que contesta y deja el encargo en
'respuesta' (o 'listo' si era la segunda vuelta y confirmaron). Nunca aparta ni paga nada sin el OK de la persona: la primera vuelta solo pregunta.

Ciclo por intentos: canal preferido, luego el otro canal; si nadie contesta, queda en 'respuesta' diciendo que no pude y ofreciendo buscar otro lugar.
Todo respeta los interruptores y listas permitidas de WhatsApp y llamadas (WHATSAPP_ENABLED/ALLOWLIST, CALLS_ENABLED/ALLOWLIST, ventana de horario)."""
import logging
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import Contacto, Encargo, Familiar, Property, User, WhatsappMessage
from . import call_policy, encargos as svc, encargos_agentes as ag, push, retell, whatsapp, whatsapp_texts as texts
from .providers import to_e164_mx
from .quote_extractor import Extractor, RespuestaDraft, scrub

log = logging.getLogger("porfa.encargos")
MX = ZoneInfo("America/Mexico_City")
ESPERA_WA_MIN = 20  # sin respuesta por WhatsApp en este tiempo, se intenta por llamada
ESPERA_LLAMADA_MIN = 120  # una llamada sin contestar se reintenta (por WhatsApp) despues de esto
CALMA_S = 75  # se lee la charla de WhatsApp cuando el negocio lleva este tiempo sin escribir (a veces contesta en varios mensajes)
MAX_INTENTOS = 2
MAX_PREGUNTAS = 2
EN_CURSO = ("preguntando", "confirmando")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _utc(d: datetime) -> datetime:
    return d if d.tzinfo else d.replace(tzinfo=timezone.utc)


def _cliente(db: Session, e: Encargo) -> str:
    u = db.get(User, e.created_by) if e.created_by else None
    return ((u.first_name or u.name or "").strip().split(" ")[0] if u else "") or "su cliente"


def _para(db: Session, e: Encargo) -> str | None:
    f = db.get(Familiar, e.familiar_id) if e.familiar_id else None
    return f.nombre if f else None


def _canal_preferido(db: Session, e: Encargo) -> str:
    c = db.get(Contacto, e.contacto_id) if e.contacto_id else None
    return c.canal if c else "whatsapp"


def _con_quien(db: Session, e: Encargo) -> str:
    c = db.get(Contacto, e.contacto_id) if e.contacto_id else None
    return (c.con_quien if c else None) or "sin dato"


def acuerdo(e: Encargo) -> str:
    """Lo acordado en la ultima vuelta, para la segunda: lo que dijo el negocio mas el horario que escogio la persona."""
    v = (e.vueltas or [{}])[-1]
    partes = [v.get("resumen") or ""]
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


def _avisar(db: Session, e: Encargo, plantilla: str) -> None:
    try:
        push.notify(db, plantilla, {"id": str(e.id), "titulo": svc.titulo(e.tipo, e.que)}, e.created_by)
    except Exception:
        log.exception("No se pudo avisar por push")


def _dejar_respuesta(db: Session, e: Encargo, resumen: str, **kw) -> None:
    svc.agregar_vuelta(e, resumen=resumen, **kw)
    svc.pasar_a_respuesta(e)
    reiniciar(e)
    _avisar(db, e, "encargo_respuesta")


def _sin_respuesta(db: Session, e: Encargo, motivo: str = "") -> None:
    quien = e.destino_nombre or "ese lugar"
    _dejar_respuesta(db, e, f"No pude hablar con {quien}{motivo}. ¿Intento con otro lugar cerca?")


def _leer(db: Session, e: Encargo, extractor: Extractor, now: datetime) -> str:
    """Interpreta la charla acumulada. Devuelve que paso (para el log y las pruebas)."""
    fase = "segunda vuelta" if e.estado == "confirmando" else "primera vuelta"
    texto = (e.charla or "").strip()
    e.sin_leer = False
    if len(texto) < 25:
        return "poco_texto"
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
            whatsapp.queue(db, None, e.destino_telefono, "encargo", ag.mensaje_pregunta(cliente=_cliente(db, e), pregunta=scrub(d.pregunta) or d.pregunta))
            e.charla = texto + f"\nPorfa: {d.pregunta}"
            return "pregunta_de_seguimiento"
        return "sin_info"
    if d.resultado == "rechazo":
        _dejar_respuesta(db, e, resumen or "No pueden atender este pedido.", condiciones=scrub(d.condiciones), transcripcion=transcripcion, de="negocio")
        return "rechazo"
    if e.estado == "confirmando" and d.confirmado:
        inicio = None
        if d.inicio_iso:
            try:
                inicio = datetime.fromisoformat(d.inicio_iso).replace(tzinfo=MX).astimezone(timezone.utc)
            except ValueError:
                inicio = None
        svc.marcar_listo(e, titulo_=svc.titulo(e.tipo, e.que), inicio=inicio, fin=inicio + timedelta(hours=1) if inicio else None,
                         lugar=scrub(d.lugar) or e.destino_nombre, folio=d.folio)
        reiniciar(e)
        _avisar(db, e, "encargo_listo")
        return "listo"
    _dejar_respuesta(db, e, resumen or "Esto me contestaron.", precio=d.precio, incluye=d.incluye, horarios=d.horarios, condiciones=scrub(d.condiciones),
                     transcripcion=transcripcion, de="negocio")
    return "respuesta"


# ---------------------------------------------------------------- envio
def _enviar_whatsapp(db: Session, e: Encargo, now: datetime) -> bool:
    ok, _ = whatsapp.allowed(e.destino_telefono)
    if not (whatsapp.enabled() and ok and e.destino_telefono):
        return False
    cliente = _cliente(db, e)
    if e.estado == "confirmando":
        sig = ((e.vueltas or [{}])[-1].get("siguiente") or {})
        cuerpo = ag.mensaje_pregunta(cliente=cliente, pregunta=sig.get("nota") or "") if sig.get("accion") == "preguntar" else ag.mensaje_apartar(cliente=cliente, que=e.que, acuerdo=acuerdo(e))
    else:
        cuerpo = ag.mensaje_inicial(e.tipo, cliente=cliente, que=e.que, para=_para(db, e), cuando=e.cuando_texto, con_quien=_con_quien(db, e), seed=str(e.id))
    whatsapp.queue(db, None, e.destino_telefono, "encargo", cuerpo, cold=True, now=now)
    e.charla = (e.charla or "") + f"\nPorfa: {cuerpo}"
    return True


def _agente(e: Encargo) -> str:
    s = get_settings()
    rol = "confirmar" if e.estado == "confirmando" else ag.ROL_DE_TIPO[e.tipo]
    return getattr(s, f"retell_agent_id_{rol}", "") or ""


def _variables(db: Session, e: Encargo) -> dict[str, str]:
    prop = db.get(Property, e.property_id) if e.property_id else None
    zona = (prop.city if prop and prop.city else "") or "su zona"
    sig = ((e.vueltas or [{}])[-1].get("siguiente") or {}) if e.estado == "confirmando" else {}
    accion = sig.get("accion") or "apartar"
    v = {"cliente": _cliente(db, e), "tipo": e.tipo, "que": e.que, "subtipo": e.subtipo or "", "para": _para(db, e) or "el cliente",
         "cuando": e.cuando_texto or "lo antes posible", "con_quien": _con_quien(db, e), "notas": "", "zona": zona,
         "accion": accion, "acuerdo": acuerdo(e) if e.estado == "confirmando" else "", "pregunta": sig.get("nota") or ""}
    rol = "confirmar" if e.estado == "confirmando" else ag.ROL_DE_TIPO[e.tipo]
    v["saludo"] = ag.saludo(rol).replace("{{cliente}}", v["cliente"]).replace("{{que}}", e.que)
    c = db.get(Contacto, e.contacto_id) if e.contacto_id else None
    if c and c.notas:
        v["notas"] = c.notas
    return v


def _llamar(db: Session, e: Encargo, now: datetime) -> bool:
    s = get_settings()
    ok, _ = retell.allowed(e.destino_telefono)
    agente = _agente(e)
    if not (s.voice == "retell" and ok and agente and call_policy.in_window(now)):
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


def contactar(db: Session, e: Encargo, now: datetime) -> bool:
    """Un intento de contacto: canal preferido y, si no esta disponible, el otro; el segundo intento va por el canal contrario. False si ninguno sirvio."""
    pref = _canal_preferido(db, e)
    orden = [pref, "llamada" if pref == "whatsapp" else "whatsapp"]
    candidatos = orden if e.intentos == 0 else orden[1:2] if e.intentos == 1 else []
    for c in candidatos:
        if (_enviar_whatsapp(db, e, now) if c == "whatsapp" else _llamar(db, e, now)):
            e.canal, e.contactado_at = c, now
            e.intentos += 1
            return True
    return False


# ---------------------------------------------------------------- busqueda (Que Porfa busque)
def buscar_opciones(db: Session, e: Encargo, fuente=None) -> list[dict]:
    """Tres opciones cercanas con telefono (Google Maps via Apify), sin repetir las que ya se ensenaron."""
    s = get_settings()
    prop = db.get(Property, e.property_id) if e.property_id else None
    ciudad = (prop.city if prop and prop.city else None) or "Ciudad de México"
    vistos = {e.destino_telefono, *(o.get("telefono") for v in (e.vueltas or []) for o in v.get("opciones", []))}
    if fuente is not None:
        items = fuente(f"{e.subtipo or e.que}", ciudad)
    else:
        if not s.apify_token:
            return []
        body = {"searchStringsArray": [f"{e.subtipo or e.que}"], "locationQuery": f"{ciudad}, México", "maxCrawledPlacesPerSearch": 12, "language": "es", "countryCode": "mx"}
        with httpx.Client(timeout=300) as c:
            r = c.post(f"https://api.apify.com/v2/acts/{s.apify_maps_actor}/run-sync-get-dataset-items", headers={"Authorization": f"Bearer {s.apify_token}"}, json=body)
            r.raise_for_status()
            items = r.json()
    out = []
    for it in items:
        if it.get("permanentlyClosed") or it.get("temporarilyClosed") or not it.get("title"):
            continue
        tel = to_e164_mx(it.get("phoneUnformatted") or it.get("phone") or "")
        if not tel or tel in vistos:
            continue
        vistos.add(tel)
        out.append({"nombre": str(it["title"])[:120], "telefono": tel, "direccion": (it.get("address") or "")[:200], "calificacion": it.get("totalScore")})
        if len(out) == 3:
            break
    return out


def elegir(e: Encargo, indice: int) -> None:
    """La persona escogio una de las opciones: Porfa ya le pregunta a ese lugar."""
    v = (e.vueltas or [{}])[-1]
    ops = v.get("opciones") or []
    if not 0 <= indice < len(ops):
        raise ValueError("Esa opción no existe.")
    e.destino_nombre, e.destino_telefono, e.modo, e.estado = ops[indice]["nombre"], ops[indice]["telefono"], "numero", "preguntando"
    reiniciar(e)


def _buscar(db: Session, e: Encargo, fuente=None) -> None:
    try:
        ops = buscar_opciones(db, e, fuente)
    except Exception:
        log.exception("No se pudo buscar para el encargo %s", e.id)
        ops = []
    if not ops:
        _dejar_respuesta(db, e, "No encontré lugares con teléfono cerca. Si tienes un número, mándamelo y le pregunto.")
        return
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
    if e.retell_call_id:  # llamada en curso; si se perdio el aviso, a la media hora se da por no contestada
        if e.contactado_at and now - _utc(e.contactado_at) > timedelta(minutes=30):
            e.retell_call_id = None
        return "llamando"
    if e.contactado_at is None:
        if contactar(db, e, now):
            return "contactado"
        if e.intentos == 0 and not whatsapp.enabled() and get_settings().voice != "retell":
            return "canales_apagados"
        _sin_respuesta(db, e, " por ahora")
        return "sin_canal"
    espera = ESPERA_WA_MIN if e.canal == "whatsapp" else ESPERA_LLAMADA_MIN
    if now - _utc(e.contactado_at) >= timedelta(minutes=espera):
        if e.intentos >= MAX_INTENTOS:
            _sin_respuesta(db, e)
            return "sin_respuesta"
        if contactar(db, e, now):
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
        return None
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
        return "no_contesto"
    if event == "call_analyzed":
        e.retell_call_id = None
        e.canal, e.charla, e.sin_leer = "llamada", str(data.get("transcript") or "")[:30000], True
        r = _leer(db, e, extractor, now)
        return r
    return "ignorada"
