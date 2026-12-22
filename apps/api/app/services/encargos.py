"""Encargos de Porfa: catalogo de contactos, telefonos, el ciclo preguntando -> respuesta -> confirmando -> listo y el mensaje 'Yo lo mando'."""
import re
from datetime import datetime, timezone
from urllib.parse import quote

from .providers import to_e164_mx

TIPOS_ENCARGO = ("cita", "servicio", "plan", "empresa")
CATEGORIA_DE = {"cita": "citas", "servicio": "servicios", "plan": "planes", "empresa": "empresas"}

# Los 10 tipos de cada categoria (la persona puede agregar los suyos con "+ Otro tipo").
CATALOGO = {
    "citas": ["Dentista", "Doctor", "Salón de belleza", "Uñas", "Barbería", "Spa o masajes", "Gimnasio o clases",
              "Veterinario", "Estética para tu mascota", "Laboratorio de análisis"],
    "servicios": ["Plomero", "Electricista", "Limpieza de casa", "Tintorería y lavandería", "Cerrajero", "Pintor",
                  "Jardinero", "Fumigación", "Técnico de aparatos", "Fletes y mudanzas"],
    "planes": ["Restaurantes", "Bares", "Cafeterías", "Salón de fiestas", "Pastelería", "Taquiza o banquete",
               "Cine y teatro", "Conciertos y eventos", "Hoteles", "Actividades con niños"],
    "empresas": ["Internet y cable", "Celular", "Luz", "Gas", "Agua", "Banco", "Tarjetas de crédito", "Seguros",
                 "Paquetería", "Tiendas en línea"],
}

ESTADOS = ("borrador", "preguntando", "respuesta", "confirmando", "listo", "cancelado")
ACTIVOS = ("preguntando", "respuesta", "confirmando")
SIGUIENTES = ("apartar", "preguntar", "comparar", "guardar")


def telefono(pais: str, raw: str) -> str | None:
    """Mexico +52 (10 digitos) o Colombia +57 (10 digitos, celular que empieza con 3)."""
    if pais == "CO":
        d = re.sub(r"\D", "", raw or "")
        if d.startswith("57") and len(d) == 12:
            d = d[2:]
        return "+57" + d if len(d) == 10 else None
    return to_e164_mx(raw)


def titulo(tipo: str, que: str) -> str:
    base = {"cita": "Cita", "servicio": "Servicio", "plan": "Plan", "empresa": "Empresa"}[tipo]
    q = re.sub(r"^(quiero|quisiera|necesito|busco|me gustaría|favor de)\s+", "", (que or "").strip().split("\n")[0], flags=re.I).strip()
    q = (q[:1].upper() + q[1:]) if q else q
    if len(q) > 50:  # se corta en una palabra completa, no a la mitad
        q = q[:50].rsplit(" ", 1)[0].rstrip(" ,;:.") + "…"
    return f"{base}: {q}" if q else base


def mensaje_yo_lo_mando(nombre_persona: str | None, destino: str | None, que: str, para: str | None, cuando: str | None) -> str:
    """Texto listo para que la persona lo mande ella desde su WhatsApp. Porfa siempre dice de parte de quien va."""
    quien = f" para {para}" if para else ""
    hora = f" {cuando}" if cuando else ""
    hola = f"Hola, buenas. Le escribo de parte de {nombre_persona}." if nombre_persona else "Hola, buenas."
    return f"{hola} ¿Tendrá lugar para {que.strip().rstrip('.')}{quien}{hora}? Gracias."


def enlace_whatsapp(tel: str | None, texto: str) -> str:
    d = re.sub(r"\D", "", tel or "")
    return f"https://wa.me/{d}?text={quote(texto)}" if d else f"https://wa.me/?text={quote(texto)}"


def agregar_vuelta(enc, *, resumen: str, precio: str | None = None, incluye: list[str] | None = None, horarios: list[str] | None = None,
                   condiciones: str | None = None, transcripcion: str | None = None, de: str = "porfa",
                   llevar: list[str] | None = None, anticipo: str | None = None, duracion: str | None = None,
                   atiende: str | None = None, garantia: str | None = None, solucion: str | None = None, plazo: str | None = None, folio: str | None = None,
                   incompleta: bool = False) -> dict:
    v = {"n": len(enc.vueltas or []) + 1, "de": de, "resumen": resumen.strip(), "precio": precio, "incluye": incluye or [],
         "horarios": horarios or [], "condiciones": condiciones, "transcripcion": transcripcion, "llevar": llevar or [], "anticipo": anticipo, "duracion": duracion,
         "atiende": atiende, "garantia": garantia, "solucion": solucion, "plazo": plazo, "folio": folio,
         "at": datetime.now(timezone.utc).isoformat(), "siguiente": None}
    if incompleta:  # el negocio no dio nada concreto: la persona debe proponer dia y hora
        v["incompleta"] = True
    enc.vueltas = [*(enc.vueltas or []), v]
    return v


def pasar_a_respuesta(enc) -> None:
    enc.estado = "respuesta"


def resumen_listo(enc, para: str | None = None) -> dict:
    """Lo que la persona necesita saber cuando ya quedo: cuanto cuesta, que llevar, anticipo, duracion, donde y con que folio.
    Junta lo que dijo el negocio en todas las vueltas (lo ultimo que dijo gana)."""
    r = {"tipo": enc.tipo, "folio": None, "precio": None, "anticipo": None, "duracion": None, "condiciones": None, "garantia": None, "solucion": None, "plazo": None, "llevar": [], "incluye": []}
    for v in enc.vueltas or []:
        if v.get("de") != "negocio":
            continue
        for k in ("precio", "anticipo", "duracion", "condiciones", "garantia", "solucion", "plazo", "folio"):
            if v.get(k):
                r[k] = v[k]
        for k in ("llevar", "incluye"):
            r[k] = [*r[k], *[x for x in (v.get(k) or []) if x not in r[k]]]
    res = enc.resultado or {}
    for k in ("precio", "anticipo", "duracion", "garantia", "solucion", "plazo"):
        if res.get(k):
            r[k] = res[k]
    r["llevar"] = [*r["llevar"], *[x for x in (res.get("llevar") or []) if x not in r["llevar"]]]
    r.update({"lugar": res.get("lugar") or enc.destino_nombre, "folio": res.get("folio") or r["folio"], "para": para, "negocio": enc.destino_nombre,
              "atiende": next((v.get("atiende") for v in reversed(enc.vueltas or []) if v.get("atiende")), None) or res.get("atiende")})
    return r


def marcar_listo(enc, *, titulo_: str, inicio: datetime | None, fin: datetime | None, lugar: str | None, folio: str | None = None, **extra) -> None:
    enc.estado = "listo"
    enc.inicio, enc.fin = inicio, fin
    enc.resultado = {"titulo": titulo_, "lugar": lugar, "folio": folio, **{k: v for k, v in extra.items() if v}}
