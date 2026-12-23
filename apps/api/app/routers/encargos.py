"""Porfa: encargos, contactos de confianza, familia y preferencias. Lo que hoy no hace un agente lo ve y lo resuelve una persona del equipo (bandeja del operador)."""
import re
import logging
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Contacto, Encargo, Familiar, Organization, Preferencia, Property, User, WhatsappMessage
from ..security import current_org, current_user
from ..services import billing, clasificar, encargos as svc, encargos_motor, numeros, plans, preguntas, whatsapp as wa_svc
from .calendar import build_ics

router = APIRouter(tags=["Porfa"])


# ---- Contactos de confianza -------------------------------------------------
class ContactoIn(BaseModel):
    categoria: str = Field(pattern="^(citas|servicios|planes|empresas)$")
    tipo: str = Field(min_length=2, max_length=60)
    nombre: str = Field(min_length=2, max_length=120)
    pais: str = Field(default="MX", pattern="^(MX|CO)$")
    telefono: str = Field(max_length=30)
    canal: str = Field(pattern="^(whatsapp|llamada)$")  # obligatorio: la persona dice (o confirma lo que Porfa verifico) si es WhatsApp o telefono normal
    con_quien: str | None = Field(default=None, max_length=120)
    notas: str | None = Field(default=None, max_length=500)


class ContactoEdit(BaseModel):
    categoria: str | None = Field(default=None, pattern="^(citas|servicios|planes|empresas)$")
    tipo: str | None = Field(default=None, max_length=60)
    pais: str | None = Field(default=None, pattern="^(MX|CO)$")
    nombre: str | None = Field(default=None, max_length=120)
    telefono: str | None = Field(default=None, max_length=30)
    canal: str | None = Field(default=None, pattern="^(whatsapp|llamada)$")
    con_quien: str | None = Field(default=None, max_length=120)
    notas: str | None = Field(default=None, max_length=500)


def _contacto(c: Contacto) -> dict:
    return {"id": str(c.id), "categoria": c.categoria, "tipo": c.tipo, "nombre": c.nombre, "pais": c.pais,
            "telefono": c.telefono_e164, "canal": c.canal, "con_quien": c.con_quien, "notas": c.notas}


@router.get("/contactos")
def listar_contactos(org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    rows = db.scalars(select(Contacto).where(Contacto.organization_id == org.id).order_by(Contacto.created_at)).all()
    return {"catalogo": svc.CATALOGO, "contactos": [_contacto(c) for c in rows]}


@router.post("/contactos", status_code=201)
def agregar_contacto(body: ContactoIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    tel = svc.telefono(body.pais, body.telefono)
    if not tel:
        raise HTTPException(422, "Revisa el número: debe tener 10 dígitos.")
    n = len(db.scalars(select(Contacto.id).where(Contacto.organization_id == org.id)).all())
    if n >= 80:
        raise HTTPException(409, "Ya tienes muchos contactos guardados.")
    c = Contacto(organization_id=org.id, categoria=body.categoria, tipo=body.tipo.strip(), nombre=body.nombre.strip(), pais=body.pais,
                 telefono_e164=tel, canal=body.canal, con_quien=(body.con_quien or "").strip() or None, notas=(body.notas or "").strip() or None)
    db.add(c); db.commit()
    return _contacto(c)


def _propio(db: Session, model, org: Organization, id_: uuid.UUID):
    obj = db.scalar(select(model).where(model.id == id_, model.organization_id == org.id))
    if not obj:
        raise HTTPException(404, "No lo encontramos")
    return obj


@router.patch("/contactos/{contacto_id}")
def editar_contacto(contacto_id: uuid.UUID, body: ContactoEdit, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    c = _propio(db, Contacto, org, contacto_id)
    if body.tipo is not None and not body.tipo.strip():
        raise HTTPException(422, "Escribe qué tipo de contacto es.")
    if body.nombre is not None and not body.nombre.strip():
        raise HTTPException(422, "Escribe el nombre.")
    if body.pais is not None or body.telefono is not None:
        pais = body.pais or c.pais
        # Si solo cambia el país se vuelve a armar el mismo número con la lada nueva; si cambia el número se valida con el país.
        crudo = body.telefono if body.telefono is not None else re.sub(r"^\+(52|57)", "", c.telefono_e164 or "")
        tel = svc.telefono(pais, crudo)
        if not tel:
            raise HTTPException(422, "Revisa el número: debe tener 10 dígitos.")
        cambio = tel != c.telefono_e164
        c.pais, c.telefono_e164 = pais, tel
        if cambio and body.canal is None:
            c.canal = wa_svc.canal_de(tel) or c.canal  # numero nuevo: se verifica; si no se pudo, se queda el que tenia
    if body.categoria is not None:
        c.categoria = body.categoria
    for k in ("tipo", "nombre", "canal", "con_quien", "notas"):
        v = getattr(body, k)
        if v is not None:
            setattr(c, k, v.strip() or None if k in ("con_quien", "notas") else v.strip())
    db.commit()
    return _contacto(c)


@router.delete("/contactos/{contacto_id}", status_code=204)
def quitar_contacto(contacto_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    db.delete(_propio(db, Contacto, org, contacto_id)); db.commit()
    return Response(status_code=204)


# ---- Familia -------------------------------------------------------------------
class FamiliarIn(BaseModel):
    clase: str = Field(pattern="^(persona|mascota)$")
    nombre: str = Field(min_length=1, max_length=80)
    detalle: str | None = Field(default=None, max_length=60)
    raza: str | None = Field(default=None, max_length=60)
    edad: str | None = Field(default=None, max_length=20)
    notas: str | None = Field(default=None, max_length=500)


def _familiar(f: Familiar) -> dict:
    return {"id": str(f.id), "clase": f.clase, "nombre": f.nombre, "detalle": f.detalle, "raza": f.raza, "edad": f.edad, "notas": f.notas}


@router.get("/familia")
def listar_familia(org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    rows = db.scalars(select(Familiar).where(Familiar.organization_id == org.id).order_by(Familiar.created_at)).all()
    return [_familiar(f) for f in rows]


@router.post("/familia", status_code=201)
def agregar_familiar(body: FamiliarIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    f = Familiar(organization_id=org.id, clase=body.clase, nombre=body.nombre.strip(), detalle=body.detalle, raza=body.raza, edad=body.edad, notas=body.notas)
    db.add(f); db.commit()
    return _familiar(f)


@router.put("/familia/{familiar_id}")
def editar_familiar(familiar_id: uuid.UUID, body: FamiliarIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    f = _propio(db, Familiar, org, familiar_id)
    f.clase, f.nombre, f.detalle, f.raza, f.edad, f.notas = body.clase, body.nombre.strip(), body.detalle, body.raza, body.edad, body.notas
    db.commit()
    return _familiar(f)


@router.delete("/familia/{familiar_id}", status_code=204)
def quitar_familiar(familiar_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    db.delete(_propio(db, Familiar, org, familiar_id)); db.commit()
    return Response(status_code=204)


# ---- Preferencias ---------------------------------------------------------------
class PreferenciaIn(BaseModel):
    recordar_dia_antes: bool | None = None
    recordar_hora_antes: bool | None = None
    tope_gasto: int | None = Field(default=None, ge=0, le=100000)
    forma_pedir: str | None = Field(default=None, pattern="^(paso|rapido)$")


def _pref(db: Session, user: User) -> Preferencia:
    p = db.get(Preferencia, user.id)
    if not p:
        p = Preferencia(user_id=user.id, recordar_dia_antes=True, recordar_hora_antes=True, tope_gasto=800, forma_pedir="paso")
        db.add(p); db.flush()
    return p


def _pref_out(p: Preferencia) -> dict:
    return {"recordar_dia_antes": p.recordar_dia_antes, "recordar_hora_antes": p.recordar_hora_antes, "tope_gasto": p.tope_gasto, "forma_pedir": p.forma_pedir}


@router.get("/preferencias")
def ver_preferencias(user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _pref(db, user); db.commit()
    return _pref_out(p)


@router.put("/preferencias")
def guardar_preferencias(body: PreferenciaIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = _pref(db, user)
    for k, v in body.model_dump(exclude_none=True).items():
        setattr(p, k, v)
    db.commit()
    return _pref_out(p)


# ---- Encargos ---------------------------------------------------------------------
class EncargoIn(BaseModel):
    tipo: str = Field(pattern="^(cita|servicio|plan|empresa)$")
    subtipo: str | None = Field(default=None, max_length=60)
    que: str = Field(min_length=2, max_length=1000)
    familiar_id: uuid.UUID | None = None
    modo: str = Field(default="contacto", pattern="^(contacto|busca|numero|yo)$")
    contacto_id: uuid.UUID | None = None
    destino_nombre: str | None = Field(default=None, max_length=120)
    destino_telefono: str | None = Field(default=None, max_length=30)
    destino_canal: str | None = Field(default=None, pattern="^(whatsapp|llamada)$")  # con "numero": obligatorio
    cuando_texto: str | None = Field(default=None, max_length=120)
    detalles: str | None = Field(default=None, max_length=1500)  # respuestas a las preguntas previas
    property_id: uuid.UUID | None = None
    autorizo: bool = False  # el OK de la persona: sin esto el encargo queda en borrador


def _negocio_dijo(db: Session, e: Encargo) -> str | None:
    """Lo ultimo que el lugar escribio cuando la respuesta quedo sin datos (contesto tarde o a medias): la persona debe verlo."""
    ultima = (e.vueltas or [{}])[-1]
    if e.estado != "respuesta" or not (ultima.get("incompleta") or ultima.get("sin_respuesta")) or not e.destino_telefono:
        return None
    m = db.scalars(select(WhatsappMessage).where(WhatsappMessage.phone_e164 == e.destino_telefono, WhatsappMessage.direction == "ent",
                                                 WhatsappMessage.created_at >= e.created_at).order_by(WhatsappMessage.created_at.desc()).limit(1)).first()
    return (m.body or "")[:300] if m else None


def _encargo(db: Session, e: Encargo) -> dict:
    fam = db.get(Familiar, e.familiar_id) if e.familiar_id else None
    return {"id": str(e.id), "tipo": e.tipo, "subtipo": e.subtipo, "titulo": svc.titulo(e.tipo, e.que), "que": e.que, "estado": e.estado,
            "modo": e.modo, "para": fam.nombre if fam else None, "contacto_id": str(e.contacto_id) if e.contacto_id else None,
            "destino_nombre": e.destino_nombre, "destino_telefono": e.destino_telefono, "cuando_texto": e.cuando_texto,
            "vueltas": e.vueltas or [], "resultado": e.resultado, "inicio": e.inicio.isoformat() if e.inicio else None,
            "fin": e.fin.isoformat() if e.fin else None, "creditos": plans.a_creditos(e.creditos), "canal_destino": e.destino_canal,
            "aviso_intento": encargos_motor.aviso_intento(e), "detalles": e.detalles, "telefono_compartido": encargos_motor.telefono_compartido(e), "negocio_dijo": _negocio_dijo(db, e), "guardable": bool(e.destino_telefono and e.destino_nombre and e.modo == "numero" and _contacto_del_lugar(db, e) is None), "necesita_ok": e.estado == "respuesta", "resumen_listo": svc.resumen_listo(e, fam.nombre if fam else None) if e.estado == "listo" else None, "dato_pendiente": e.dato_pendiente if e.estado in ("preguntando", "confirmando") else None,
            "creado": e.created_at.isoformat() if e.created_at else None}


def _arrancar(bind, encargo_id) -> None:
    """Despues del OK, empieza al momento (no espera al siguiente minuto del tick). Con su propia sesion: la de la peticion ya se cerro."""
    from ..services import encargos_motor, whatsapp as wa
    try:
        with Session(bind=bind) as s:
            e = s.get(Encargo, encargo_id)
            if e is not None:
                encargos_motor.tick_uno(s, e)
                s.commit()
                if wa.enabled():
                    wa.flush(s)
                    s.commit()
    except Exception:
        logging.getLogger("porfa.encargos").exception("No se pudo arrancar el encargo %s", encargo_id)


class PreguntasIn(BaseModel):
    tipo: str = Field(pattern="^(cita|servicio|plan|empresa)$")
    subtipo: str | None = Field(default=None, max_length=60)
    que: str = Field(default="", max_length=1000)
    cuando_texto: str | None = Field(default=None, max_length=120)


class ClasificarIn(BaseModel):
    que: str = Field(max_length=1000)


@router.post("/encargos/clasificar")
def clasificar_pedido(body: ClasificarIn, user: User = Depends(current_user)):
    """Adivina el tipo y el lugar de lo que la persona escribio (no cuesta). Sin respuesta: la app usa sus palabras clave."""
    return clasificar.clasificar(body.que) or {"tipo": None, "subtipo": None}


@router.post("/encargos/preguntas")
def preguntas_previas(body: PreguntasIn, user: User = Depends(current_user)):
    """Lo que Porfa quiere saber antes de pedir (no cuesta; son opcionales)."""
    return {"preguntas": preguntas.sugerir(body.tipo, body.subtipo, body.que, body.cuando_texto)}


def _datos_para_reservar(user: User) -> None:
    """Para reservar o apartar, el lugar pide nombre completo y teléfono de la persona: se verifica antes, no a media charla."""
    faltan = []
    if not ((user.first_name or "").strip() and (user.last_name or "").strip()):
        faltan.append("tu nombre y apellidos")
    if not user.phone_e164:
        faltan.append("tu teléfono")
    if faltan:
        raise HTTPException(422, f"Antes de reservar, completa {' y '.join(faltan)} en Mi cuenta → Mis datos. Los lugares los piden para la reservación.")


@router.post("/encargos", status_code=201)
def crear_encargo(body: EncargoIn, bg: BackgroundTasks, user: User = Depends(current_user), org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    if body.tipo == "plan" and body.autorizo and body.modo != "yo":
        _datos_para_reservar(user)
    contacto = None
    if body.contacto_id:
        contacto = _propio(db, Contacto, org, body.contacto_id)
    if body.familiar_id:
        _propio(db, Familiar, org, body.familiar_id)
    if body.property_id and not db.scalar(select(Property.id).where(Property.id == body.property_id, Property.organization_id == org.id)):
        raise HTTPException(404, "No encontramos esa dirección")
    nombre, tel, canal = body.destino_nombre, None, None
    if contacto:
        nombre, tel, canal = contacto.nombre, contacto.telefono_e164, contacto.canal
    elif body.modo == "numero":
        tel = svc.telefono("MX", body.destino_telefono or "")
        if not tel:
            raise HTTPException(422, "Revisa el número: debe tener 10 dígitos.")
        canal = body.destino_canal
        if not canal:
            raise HTTPException(422, "Dime si ese número es de WhatsApp o un teléfono normal.")
    elif body.modo == "contacto":
        raise HTTPException(422, "Escoge a quién le escribo.")
    e = Encargo(organization_id=org.id, created_by=user.id, tipo=body.tipo, subtipo=body.subtipo, que=body.que.strip(), familiar_id=body.familiar_id,
                modo=body.modo, contacto_id=body.contacto_id, destino_nombre=nombre, destino_telefono=tel, cuando_texto=body.cuando_texto,
                property_id=body.property_id, estado="borrador", destino_canal=canal, detalles=(body.detalles or "").strip() or None)
    db.add(e); db.flush()
    if body.autorizo and body.modo != "yo":
        e.estado, e.mandato_at = "preguntando", datetime.now(timezone.utc)
        if e.modo == "busca":  # la busqueda de lugares cuesta 0.5 y se cobra al encontrar; aqui solo se revisa que alcance
            if billing.enforced() and billing.piezas_disponibles(db, org) < plans.COSTO_BUSQUEDA:
                billing._sin_saldo(billing.piezas_disponibles(db, org), plans.COSTO_BUSQUEDA)
        else:
            billing.asegurar_cobro_encargo(db, org, e)  # 0.5 por WhatsApp, 1 por llamada; 402 si no alcanza
    db.commit()
    if e.estado == "preguntando":
        bg.add_task(_arrancar, db.get_bind(), e.id)
    return _encargo(db, e)


@router.get("/encargos")
def listar_encargos(org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    rows = db.scalars(select(Encargo).where(Encargo.organization_id == org.id).order_by(Encargo.created_at.desc()).limit(100)).all()
    return [_encargo(db, e) for e in rows]


@router.get("/encargos/avisos")
def avisos_encargos(org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """Lo justo para que la app avise con ventanitas: que cambio en los encargos de los ultimos dias (sin las transcripciones)."""
    desde = datetime.now(timezone.utc) - timedelta(days=7)
    rows = db.scalars(select(Encargo).where(Encargo.organization_id == org.id, Encargo.estado.in_(("preguntando", "respuesta", "confirmando", "listo")),
                                            Encargo.updated_at >= desde).order_by(Encargo.updated_at.desc()).limit(40)).all()
    out = []
    for e in rows:
        v = (e.vueltas or [{}])[-1]
        out.append({"id": str(e.id), "tipo": e.tipo, "titulo": svc.titulo(e.tipo, e.que), "estado": e.estado, "vueltas": len(e.vueltas or []), "destino_nombre": e.destino_nombre,
                    "dato_pendiente": e.dato_pendiente, "no_confirmada": bool(v.get("no_confirmada")), "resumen": (v.get("resumen") or "")[:200],
                    "inicio": e.inicio.isoformat() if e.inicio else None, "lugar": (e.resultado or {}).get("lugar"), "guardado": bool((e.resultado or {}).get("guardado"))})
    return out


@router.get("/encargos/{encargo_id}")
def ver_encargo(encargo_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    return _encargo(db, _propio(db, Encargo, org, encargo_id))


@router.get("/hoy")
def hoy(org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """Inicio: lo que necesita tu OK, lo que Porfa esta haciendo y tu dia (citas listas de hoy en adelante)."""
    rows = db.scalars(select(Encargo).where(Encargo.organization_id == org.id, Encargo.estado.in_(("preguntando", "respuesta", "confirmando", "listo")))
                      .order_by(Encargo.created_at.desc()).limit(60)).all()
    ahora = datetime.now(timezone.utc)
    return {"necesita_ok": [_encargo(db, e) for e in rows if e.estado == "respuesta"],
            "en_eso": [_encargo(db, e) for e in rows if e.estado in ("preguntando", "confirmando")],
            "agenda": [_encargo(db, e) for e in sorted((e for e in rows if e.estado == "listo" and e.inicio and e.inicio >= ahora), key=lambda x: x.inicio)]}


class SiguienteIn(BaseModel):
    accion: str = Field(pattern="^(apartar|preguntar|comparar|guardar)$")
    nota: str | None = Field(default=None, max_length=500)


@router.post("/encargos/{encargo_id}/siguiente")
def siguiente_paso(encargo_id: uuid.UUID, bg: BackgroundTasks, body: SiguienteIn, user: User = Depends(current_user), org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """Despues de una respuesta, la persona escoge: apartar con esos datos, preguntar algo mas, comparar con otro lugar o guardarlo."""
    e = _propio(db, Encargo, org, encargo_id)
    if body.accion == "apartar" and e.tipo in ("plan", "cita"):
        _datos_para_reservar(user)
    if e.estado != "respuesta" or not e.vueltas:
        raise HTTPException(409, "Este encargo no está esperando tu respuesta.")
    ultima = e.vueltas[-1]
    if body.accion == "apartar" and not (body.nota or "").strip():
        if ultima.get("incompleta") or ultima.get("sin_respuesta"):
            raise HTTPException(422, f"Escribe qué día y a qué hora le propongo a {e.destino_nombre or 'ese lugar'}.")
        if ultima.get("horarios"):
            raise HTTPException(422, "Escoge primero el horario que quieres apartar.")
    v = dict(ultima); v["siguiente"] = {"accion": body.accion, "nota": body.nota}
    e.vueltas = [*e.vueltas[:-1], v]
    if body.accion == "guardar":
        e.estado = "listo"
        e.resultado = {"titulo": svc.titulo(e.tipo, e.que), "lugar": e.destino_nombre, "folio": None, "guardado": True}
    elif body.accion == "comparar":  # otro lugar cerca: Porfa busca de nuevo sin repetir los que ya ensenó
        if billing.enforced() and billing.piezas_disponibles(db, org) < plans.COSTO_BUSQUEDA:
            billing._sin_saldo(billing.piezas_disponibles(db, org), plans.COSTO_BUSQUEDA)
        e.estado, e.modo = "preguntando", "busca"
        encargos_motor.reiniciar(e)
    else:
        e.estado = "confirmando"
        encargos_motor.reiniciar(e)
    db.commit()
    if e.estado in ("preguntando", "confirmando"):
        bg.add_task(_arrancar, db.get_bind(), e.id)
    return _encargo(db, e)


class ElegirIn(BaseModel):
    indice: int = Field(ge=0, le=9)


@router.post("/encargos/{encargo_id}/elegir")
def elegir_opcion(encargo_id: uuid.UUID, body: ElegirIn, bg: BackgroundTasks, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """De las opciones que busco Porfa, la persona escoge a quien le pregunta."""
    e = _propio(db, Encargo, org, encargo_id)
    if e.estado != "respuesta" or not (e.vueltas and e.vueltas[-1].get("opciones")):
        raise HTTPException(409, "Este encargo no tiene opciones para escoger.")
    try:
        encargos_motor.elegir(e, body.indice)
    except ValueError as x:
        raise HTTPException(422, str(x))
    billing.asegurar_cobro_encargo(db, org, e)  # 402 si no alcanza: no se guarda nada
    db.commit()
    bg.add_task(_arrancar, db.get_bind(), e.id)
    return _encargo(db, e)


@router.post("/encargos/{encargo_id}/en-linea")
def reservar_en_linea(encargo_id: uuid.UUID, body: ElegirIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """La persona prefiere reservar ella misma en la pagina del lugar: Porfa no le escribe ni le llama; el encargo queda guardado con el enlace."""
    e = _propio(db, Encargo, org, encargo_id)
    ops = (e.vueltas[-1].get("opciones") if e.estado == "respuesta" and e.vueltas else None) or []
    if not 0 <= body.indice < len(ops) or not ops[body.indice].get("reservar_url"):
        raise HTTPException(409, "Ese lugar no tiene reservación en línea.")
    o = ops[body.indice]
    e.destino_nombre, e.destino_telefono, e.destino_canal, e.modo = o["nombre"], o["telefono"], o.get("canal"), "numero"
    v = dict(e.vueltas[-1]); v["siguiente"] = {"accion": "en_linea", "nota": None}
    e.vueltas = [*e.vueltas[:-1], v]
    e.estado = "listo"
    e.resultado = {"titulo": svc.titulo(e.tipo, e.que), "lugar": o["nombre"], "folio": None, "guardado": True, "en_linea": o["reservar_url"]}
    db.commit()
    return {**_encargo(db, e), "url": o["reservar_url"]}


CATEGORIA_DE_TIPO = {"cita": "citas", "servicio": "servicios", "plan": "planes", "empresa": "empresas"}


def _contacto_del_lugar(db: Session, e: Encargo) -> Contacto | None:
    """El contacto guardado con el telefono al que va (o iba) este encargo, si ya existe."""
    if e.contacto_id:
        return db.get(Contacto, e.contacto_id)
    if not e.destino_telefono:
        return None
    return db.scalar(select(Contacto).where(Contacto.organization_id == e.organization_id, Contacto.telefono_e164 == e.destino_telefono).limit(1))


@router.post("/encargos/{encargo_id}/guardar-contacto")
def guardar_contacto(encargo_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """El lugar que Porfa encontro queda en los contactos (en su categoria, por ejemplo Restaurantes) para la proxima vez."""
    e = _propio(db, Encargo, org, encargo_id)
    if not e.destino_telefono or not e.destino_nombre:
        raise HTTPException(409, "Este encargo todavía no tiene un lugar que guardar.")
    c = _contacto_del_lugar(db, e)
    if c is None:
        if len(db.scalars(select(Contacto.id).where(Contacto.organization_id == org.id)).all()) >= 80:
            raise HTTPException(409, "Ya tienes muchos contactos guardados.")
        c = Contacto(organization_id=org.id, categoria=CATEGORIA_DE_TIPO.get(e.tipo, "planes"), tipo=(e.subtipo or "Otro")[:60], nombre=e.destino_nombre[:120],
                     pais="CO" if e.destino_telefono.startswith("+57") else "MX", telefono_e164=e.destino_telefono, canal=e.destino_canal or wa_svc.canal_de(e.destino_telefono) or "llamada")
        db.add(c); db.flush()
    e.contacto_id = c.id
    db.commit()
    return _contacto(c)


@router.post("/encargos/{encargo_id}/cancelar")
def cancelar_encargo(encargo_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    e = _propio(db, Encargo, org, encargo_id)
    if e.estado != "listo":
        if e.estado in ("preguntando", "respuesta", "confirmando"):
            encargos_motor.avisar_cancelacion(db, e)  # si ya le escribimos al negocio, se le avisa que ya no hace falta
        e.estado = "cancelado"
        if not e.vueltas:  # nadie alcanzo a contestar: se devuelve lo que costo
            billing.devolver_encargo(db, e)
    db.commit()
    return _encargo(db, e)


@router.delete("/encargos/{encargo_id}", status_code=204)
def quitar_encargo(encargo_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """Quita un encargo del historial. Si seguia en curso, Porfa deja de atenderlo (no vuelve a escribirle ni llamarle al negocio)."""
    e = _propio(db, Encargo, org, encargo_id)
    if e.estado in encargos_motor.EN_CURSO and not e.vueltas:
        billing.devolver_encargo(db, e)
    db.delete(e)
    db.commit()


class VerificarIn(BaseModel):
    pais: str = Field(default="MX", pattern="^(MX|CO)$")
    telefono: str = Field(max_length=30)


@router.post("/numeros/verificar")
def verificar_numero(body: VerificarIn, org: Organization = Depends(current_org)):
    """Al escribir un numero: dice si tiene WhatsApp (canal 'whatsapp') o es un telefono normal ('llamada'). canal=None si no se pudo saber: la persona escoge."""
    tel = svc.telefono(body.pais, body.telefono)
    if not tel:
        raise HTTPException(422, "Revisa el número: debe tener 10 dígitos.")
    return {"telefono": tel, "canal": wa_svc.canal_de(tel) if body.pais == "MX" else None}


class BuscarNumeroIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=120)
    ciudad: str | None = Field(default=None, max_length=80)


@router.post("/contactos/buscar")
def buscar_numero(body: BuscarNumeroIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """Porfa busca el numero de un negocio. Cuesta 0.5 credito y solo se cobra si encuentra algo. Devuelve hasta 3 lugares para que la persona confirme cual es."""
    saldo = billing.piezas_disponibles(db, org)
    if billing.enforced() and saldo < plans.COSTO_BUSQUEDA:
        billing._sin_saldo(saldo, plans.COSTO_BUSQUEDA)
    try:
        lugares = numeros.lugares(body.nombre.strip(), (body.ciudad or "").strip() or "Ciudad de México")
    except Exception:
        logging.getLogger("porfa.encargos").exception("No se pudo buscar el numero de %s", body.nombre)
        raise HTTPException(502, "No pude buscar ahora. Intenta de nuevo en un momento; no se cobró nada.")
    if lugares:
        billing.cobrar_busqueda_numero(db, org, body.nombre)
        db.commit()
    return {"lugares": lugares, "cobrado": plans.a_creditos(plans.COSTO_BUSQUEDA) if lugares and billing.enforced() else 0,
            "saldo": billing.balance(db, org)["total"]}


@router.get("/encargos/{encargo_id}/mensaje")
def mensaje_yo_lo_mando(encargo_id: uuid.UUID, user: User = Depends(current_user), org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """'Yo lo mando': el mensaje ya redactado y el enlace de WhatsApp para que lo envie la propia persona."""
    e = _propio(db, Encargo, org, encargo_id)
    fam = db.get(Familiar, e.familiar_id) if e.familiar_id else None
    texto = svc.mensaje_yo_lo_mando(user.first_name or user.name, e.destino_nombre, e.que, fam.nombre if fam else None, e.cuando_texto)
    return {"texto": texto, "enlace": svc.enlace_whatsapp(e.destino_telefono, texto)}


class DatoIn(BaseModel):
    texto: str = Field(min_length=1, max_length=500)


@router.post("/encargos/{encargo_id}/dato")
def dar_dato(encargo_id: uuid.UUID, body: DatoIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    """La persona contesta el dato que el negocio pidio y Porfa no tenia; Porfa lo usa en la siguiente respuesta al negocio."""
    e = _propio(db, Encargo, org, encargo_id)
    if e.estado not in ("preguntando", "confirmando") or not e.dato_pendiente:
        raise HTTPException(409, "Ya no necesito ese dato.")
    e.charla = f"{(e.charla or '').strip()}\nCliente (contesta lo que pidió Porfa: {e.dato_pendiente}): {body.texto.strip()}"[-30000:]
    e.dato_pendiente, e.sin_leer = None, True
    db.commit()
    return _encargo(db, e)


class YaContestaronIn(BaseModel):
    texto: str = Field(min_length=1, max_length=2000)


@router.post("/encargos/{encargo_id}/ya-contestaron")
def ya_contestaron(encargo_id: uuid.UUID, body: YaContestaronIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    e = _propio(db, Encargo, org, encargo_id)
    svc.agregar_vuelta(e, resumen=body.texto, de="persona")
    svc.pasar_a_respuesta(e)
    db.commit()
    return _encargo(db, e)


@router.get("/encargos/{encargo_id}/ics")
def encargo_ics(encargo_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    e = _propio(db, Encargo, org, encargo_id)
    if e.estado != "listo" or not e.inicio:
        raise HTTPException(409, "Esta cita todavía no tiene fecha.")
    ev = {"uid": f"{e.id}@holaporfa.app", "title": (e.resultado or {}).get("titulo") or svc.titulo(e.tipo, e.que),
          "start": e.inicio.isoformat(), "end": (e.fin or e.inicio).isoformat(), "location": (e.resultado or {}).get("lugar") or "",
          "details": "Agendado por Porfa."}
    return Response(build_ics(ev), media_type="text/calendar; charset=utf-8", headers={"Content-Disposition": 'inline; filename="porfa.ics"', "Cache-Control": "no-store"})


# ---- Bandeja del operador (equipo de Porfa) ---------------------------------------
def operador(user: User = Depends(current_user)) -> User:
    admin = (get_settings().admin_email or "").strip().lower()
    if not admin or (user.email or "").lower() != admin:
        raise HTTPException(403, "Solo para el equipo de Porfa")
    return user


class RespuestaIn(BaseModel):
    resumen: str = Field(min_length=2, max_length=2000)
    precio: str | None = Field(default=None, max_length=60)
    incluye: list[str] = Field(default_factory=list, max_length=12)
    horarios: list[str] = Field(default_factory=list, max_length=8)
    condiciones: str | None = Field(default=None, max_length=500)
    transcripcion: str | None = Field(default=None, max_length=8000)


class ListoIn(BaseModel):
    titulo: str = Field(min_length=2, max_length=120)
    inicio: datetime | None = None
    fin: datetime | None = None
    lugar: str | None = Field(default=None, max_length=300)
    folio: str | None = Field(default=None, max_length=60)


@router.get("/operador/encargos")
def bandeja(_: User = Depends(operador), db: Session = Depends(get_db)):
    rows = db.scalars(select(Encargo).where(Encargo.estado.in_(("preguntando", "confirmando"))).order_by(Encargo.updated_at)).all()
    return [{**_encargo(db, e), "organization_id": str(e.organization_id), "nota_operador": e.nota_operador} for e in rows]


@router.post("/operador/encargos/{encargo_id}/respuesta")
def operador_respuesta(encargo_id: uuid.UUID, body: RespuestaIn, _: User = Depends(operador), db: Session = Depends(get_db)):
    e = db.get(Encargo, encargo_id)
    if not e:
        raise HTTPException(404, "No lo encontramos")
    svc.agregar_vuelta(e, **body.model_dump())
    svc.pasar_a_respuesta(e)
    db.commit()
    return _encargo(db, e)


@router.post("/operador/encargos/{encargo_id}/listo")
def operador_listo(encargo_id: uuid.UUID, body: ListoIn, _: User = Depends(operador), db: Session = Depends(get_db)):
    e = db.get(Encargo, encargo_id)
    if not e:
        raise HTTPException(404, "No lo encontramos")
    svc.marcar_listo(e, titulo_=body.titulo, inicio=body.inicio, fin=body.fin, lugar=body.lugar, folio=body.folio)
    db.commit()
    return _encargo(db, e)
