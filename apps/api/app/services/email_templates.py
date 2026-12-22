"""Plantillas de correo (es-MX, lenguaje simple). Funciones puras: reciben el contexto guardado en la cola y devuelven asunto, HTML y texto.
Nunca llevan direccion exacta, telefono ni nombre completo de un tecnico: eso se ve dentro de la app, con la sesion iniciada.
Marca Porfa: #2B4BF2 / #12263F / #FFA683 / #C9DCFF / #F5F7FC. Los clientes de correo no cargan fuentes web: Manrope va primero y cae a la del sistema."""
from dataclasses import dataclass
from datetime import date, datetime
from html import escape
from zoneinfo import ZoneInfo

from ..config import get_settings
from . import spoken

MX = ZoneInfo("America/Mexico_City")
NAVY, BLUE, COPPER, CREAM = "#2B4BF2", "#C9DCFF", "#FFA683", "#F5F7FC"  # nombres viejos: NAVY=azul Porfa, BLUE=cielo, COPPER=durazno, CREAM=nube
TINTA, GRIS = "#12263F", "#4A5B73"  # texto y texto secundario
CATEGORY = {
    "solicitud_recibida": "servicio", "cotizaciones_listas": "servicio", "sin_cotizaciones": "servicio", "fabricante_sin_cita": "servicio",
    "visita_confirmada": "servicio", "visita_reprogramar": "servicio", "visita_rechazada": "servicio", "cita_fabricante": "servicio",
    "recordatorio_visita": "servicio", "post_visita": "servicio", "garantia_tienda": "servicio",
    "bienvenida": "cuenta", "kit_activado": "cuenta",
    "recarga_lista": "cuenta", "recarga_oxxo": "cuenta", "plan_activo": "cuenta", "pago_fallido": "cuenta", "creditos_devueltos": "servicio",
    "por_confirmar": "recordatorios", "garantia_por_vencer": "recordatorios", "resumen_cuidado": "recordatorios",
    "etiquetas_compra": "comercial", "etiquetas_envio": "comercial", "etiquetas_listas": "comercial", "limite_plan": "comercial", "comprobante": "comercial",
    "resumen_diario": "interno", "nuevo_cliente": "interno", "tope_gasto": "interno", "whatsapp_caido": "interno", "prueba": "interno",
}
def is_on(template: str) -> bool:
    """Solo se mandan los correos de la lista EMAIL_TEMPLATES_ON (los internos para el equipo siempre). "*" los permite todos (pruebas)."""
    from ..config import get_settings
    on = {x.strip() for x in get_settings().email_templates_on.split(",") if x.strip()}
    return "*" in on or template in on or CATEGORY.get(template) == "interno"


OPTIONAL = ("recordatorios", "comercial")  # las unicas que la persona puede apagar


@dataclass
class Rendered:
    subject: str
    html: str
    text: str


@dataclass
class Page:
    subject: str
    preheader: str
    title: str
    paragraphs: list[str]
    button: tuple[str, str] | None = None  # (texto, ruta o URL)
    facts: list[tuple[str, str]] | None = None  # filas "etiqueta: valor"
    bullets: list[str] | None = None
    note: str | None = None


def link(path: str | None) -> str:
    if not path:
        return get_settings().app_url
    return path if path.startswith("http") else get_settings().app_url.rstrip("/") + path


def _dt(iso: str | None) -> datetime | None:
    return datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(MX) if iso else None


def _hh(dt: datetime) -> str:
    return dt.strftime("%H:%M")


def fecha(iso: str | None) -> str:
    """"jueves 3 de diciembre" (con palabras, como en las llamadas)."""
    dt = _dt(iso)
    return spoken.day(dt.date()) if dt else ""


def horario(start: str | None, end: str | None) -> str:
    a, b = _dt(start), _dt(end)
    if not a:
        return ""
    return f"{spoken.day(a.date())}, de {_hh(a)} a {_hh(b)}" if b else f"{spoken.day(a.date())}, a las {_hh(a)}"


def _dia_iso(d: str | None) -> str:
    return spoken.day(date.fromisoformat(d)) if d else ""


def pesos(n: float) -> str:
    return f"${n:,.0f} MXN"


# ------------------------------------------------------------------ diseño base
def _facts_html(rows):
    out = "".join(
        f'<tr><td style="padding:6px 14px 6px 0;color:{GRIS};font-size:13px;vertical-align:top;white-space:nowrap">{escape(k)}</td>'
        f'<td style="padding:6px 0;color:{TINTA};font-size:15px;font-weight:700">{escape(v)}</td></tr>' for k, v in rows)
    return f'<table role="presentation" style="margin:18px 0 6px;border-collapse:collapse">{out}</table>'


def layout(p: Page, nombre: str | None, baja_url: str | None) -> Rendered:
    hola = f"Hola, {escape(nombre)}." if nombre else "Hola."
    paras = "".join(f'<p style="margin:0 0 14px;font-size:16px;line-height:1.55;color:{TINTA}">{t}</p>' for t in p.paragraphs)
    facts = _facts_html(p.facts) if p.facts else ""
    bullets = ("<ul style=\"margin:4px 0 16px;padding-left:20px\">" + "".join(
        f'<li style="margin:0 0 6px;font-size:15px;line-height:1.5;color:{TINTA}">{t}</li>' for t in p.bullets) + "</ul>") if p.bullets else ""
    button = (f'<p style="margin:22px 0 8px"><a href="{escape(link(p.button[1]))}" style="display:inline-block;background:{NAVY};color:#ffffff;'
              f'text-decoration:none;font-weight:800;font-size:16px;padding:14px 26px;border-radius:999px">{escape(p.button[0])}</a></p>') if p.button else ""
    note = f'<p style="margin:18px 0 0;font-size:13px;line-height:1.5;color:#4A5B73">{p.note}</p>' if p.note else ""
    baja = (f'<p style="margin:10px 0 0;font-size:12px;color:#7d8c98">¿Prefieres no recibir este tipo de avisos? '
            f'<a href="{escape(baja_url)}" style="color:{NAVY}">Darte de baja</a>.</p>') if baja_url else ""
    html = f"""<!doctype html><html lang="es-MX"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="color-scheme" content="light"><title>{escape(p.subject)}</title></head>
<body style="margin:0;padding:0;background:{CREAM};font-family:Manrope,-apple-system,'Segoe UI',Roboto,Helvetica,Arial,sans-serif">
<span style="display:none;max-height:0;overflow:hidden;opacity:0">{escape(p.preheader)}</span>
<table role="presentation" width="100%" style="background:{CREAM}"><tr><td align="center" style="padding:28px 14px">
<table role="presentation" width="100%" style="max-width:560px">
<tr><td style="padding:0 6px 14px;font-weight:800;font-size:20px;letter-spacing:-0.2px;color:{TINTA}">p<span style="color:{NAVY}">o</span>rfa</td></tr>
<tr><td style="background:#ffffff;border-radius:22px;padding:30px 28px;border:1px solid #e1e7f0">
<h1 style="margin:0 0 16px;font-size:24px;line-height:1.25;color:{TINTA};font-weight:800">{escape(p.title)}</h1>
<p style="margin:0 0 14px;font-size:16px;line-height:1.55;color:{TINTA}">{hola}</p>
{paras}{facts}{bullets}{button}{note}
</td></tr>
<tr><td style="padding:16px 8px 0;text-align:center;font-size:12px;line-height:1.5;color:#7d8c98">
<span style="color:{NAVY};font-weight:800">Tú dile a Porfa.</span><br>Porfa · holaporfa.app{baja}
</td></tr></table></td></tr></table></body></html>"""
    import re
    plain = lambda t: re.sub(r"<[^>]+>", "", t).replace("&amp;", "&")
    lines = [f"Hola, {nombre}." if nombre else "Hola.", ""] + [plain(t) for t in p.paragraphs]
    if p.facts:
        lines += [""] + [f"{k}: {v}" for k, v in p.facts]
    if p.bullets:
        lines += [""] + [f"- {plain(t)}" for t in p.bullets]
    if p.button:
        lines += ["", f"{p.button[0]}: {link(p.button[1])}"]
    if p.note:
        lines += ["", plain(p.note)]
    lines += ["", "Tú dile a Porfa.", "Porfa · holaporfa.app"]
    if baja_url:
        lines += [f"Darte de baja de este tipo de avisos: {baja_url}"]
    return Rendered(p.subject, html, "\n".join(lines))


# ------------------------------------------------------------------ servicio
HONESTO = "Las cotizaciones se dan sin ver el equipo y pueden cambiar cuando el técnico lo revise. El servicio se paga directo al técnico."


def _equipo(c: dict) -> str:
    return escape(c.get("equipo") or "tu equipo")


def solicitud_recibida(c: dict) -> Page:
    e = _equipo(c)
    if c.get("ruta") == "fabricante":
        return Page(f"Estamos agendando con el fabricante: {c.get('equipo') or 'tu equipo'}", "Ya contactamos al centro de servicio en tu nombre.",
                    "Ya estamos con el fabricante", [f"Pedimos tu cita de servicio para <b>{e}</b>. Te avisamos en cuanto quede o si hace falta algo de tu parte."],
                    ("Ver mi solicitud", f"/servicios/{c['rid']}"))
    zona = f" cerca de {escape(c['zona'])}" if c.get("zona") else ""
    return Page(f"Estamos buscando técnicos para tu {c.get('equipo') or 'equipo'}", "Te avisamos cuando tengas cotizaciones.",
                "Ya estamos buscando técnicos",
                [f"Empezamos a contactar a técnicos{zona} para cotizar <b>{e}</b>. Puedes cerrar la app: te escribimos cuando haya cotizaciones.",
                 "No compartimos tu dirección ni tu teléfono con nadie hasta que elijas a un técnico."],
                ("Ver mi solicitud", f"/servicios/{c['rid']}"))


def cotizaciones_listas(c: dict) -> Page:
    n = int(c.get("n") or 0)
    cuantas = f"{n} cotización" if n == 1 else f"{n} cotizaciones"
    return Page(f"Ya tienes {cuantas} para tu {c.get('equipo') or 'equipo'}", "Compáralas y elige con calma.",
                f"Ya tienes {cuantas}", [f"Contactamos a técnicos para <b>{_equipo(c)}</b> y esto fue lo que respondieron. Compara precio, fecha disponible y garantía, y elige el que más te convenga.",
                                          "Al elegir, el técnico confirma la visita y entonces le damos tu dirección."],
                ("Ver las cotizaciones", f"/servicios/{c['rid']}"), note=HONESTO)


def sin_cotizaciones(c: dict) -> Page:
    amplia = ["Amplía la búsqueda a 25 km y volvemos a buscar", "O inténtalo de nuevo más tarde"] if c.get("puede_ampliar") else ["Inténtalo de nuevo más tarde, o escríbenos para ayudarte"]
    return Page(f"Hoy nadie pudo cotizar tu {c.get('equipo') or 'equipo'}", "Te dejamos opciones para seguir.",
                "Hoy nadie pudo cotizar",
                [f"Contactamos a los técnicos de tu zona para <b>{_equipo(c)}</b> y ninguno alcanzó a darnos una cotización. Pasa: a veces no responden o no atienden ese equipo."],
                ("Ver mis opciones", f"/servicios/{c['rid']}"), bullets=amplia)


def fabricante_sin_cita(c: dict) -> Page:
    return Page(f"No pudimos agendar con el fabricante: {c.get('equipo') or 'tu equipo'}", "En la app tienes cómo seguir.",
                "No pudimos agendar por ti",
                [f"El centro de servicio no nos pudo dar cita para <b>{_equipo(c)}</b>. En la app te dejamos el teléfono y lo que te van a pedir para que agendes tú en un par de minutos."],
                ("Ver cómo agendar", f"/servicios/{c['rid']}"))


def visita_confirmada(c: dict) -> Page:
    quien = c.get("quien")
    facts = [("Cuándo", horario(c.get("starts_at"), c.get("ends_at"))), ("Equipo", c.get("equipo") or "")]
    if quien:
        facts.append(("Irá", quien))
    if c.get("colonia"):
        facts.append(("Zona", c["colonia"]))
    return Page(f"Visita confirmada: {fecha(c.get('starts_at'))}", "Te dejamos el evento para tu calendario.",
                "Tu visita está confirmada",
                [f"El técnico confirmó la visita para <b>{_equipo(c)}</b>. Adjuntamos el evento para que lo agregues a tu calendario, con aviso una hora antes.",
                 "Por seguridad no ponemos tu dirección en este correo; la ves dentro de la app."],
                ("Ver la visita", f"/servicios/{c['rid']}"), facts=facts,
                note="Si necesitas cambiar o cancelar la visita, hazlo desde la app: avisamos al técnico por ti.")


def visita_reprogramar(c: dict) -> Page:
    p = c.get("propuesta") or {}
    cuando = _dia_iso(p.get("date"))
    if p.get("start_hour") is not None:
        cuando += f", a partir de las {int(p['start_hour']):02d}:00"
    return Page(f"El técnico propone otra hora: {_dia_iso(p.get('date'))}", "Necesitamos tu respuesta para confirmar la visita.",
                "El técnico propone otra hora",
                [f"Para <b>{_equipo(c)}</b>, el técnico no puede en el horario que elegiste y propone: <b>{escape(cuando)}</b>.",
                 "Dinos si te funciona. Si no, puedes elegir otro horario o dejar la visita."],
                ("Responder ahora", f"/servicios/{c['rid']}"))


def visita_rechazada(c: dict) -> Page:
    quedan = int(c.get("quedan") or 0)
    if c.get("sin_verificar"):  # no es culpa de la persona: se le devuelve el crédito y puede buscar con otros técnicos
        dev = int(c.get("devueltos") or 0)
        sigue = (f"Todavía tienes {quedan} cotización{'es' if quedan != 1 else ''} para elegir." if quedan
                 else (f"Te devolvimos {_creditos(dev)} a tu saldo para que busques con otros técnicos." if dev else "Puedes buscar con otros técnicos."))
        return Page(f"Ese técnico no pudo verificarse: {c.get('equipo') or 'tu equipo'}", "No confirmamos la visita.",
                    "Ese técnico no pudo verificarse",
                    [f"Antes de confirmar una visita verificamos la identidad de cada técnico, y el que cotizó <b>{_equipo(c)}</b> no pudo completarla, así que no confirmamos su visita. {sigue}"],
                    ("Elegir otro técnico" if quedan else "Buscar otro técnico", f"/servicios/{c['rid']}"))
    sigue = (f"Todavía tienes {quedan} cotización{'es' if quedan != 1 else ''} para elegir." if quedan
             else "Ya no quedan cotizaciones: puedes ampliar la búsqueda y volvemos a buscar.")
    return Page(f"El técnico no pudo confirmar la visita: {c.get('equipo') or 'tu equipo'}", "Puedes elegir a otro técnico.",
                "El técnico no pudo ir", [f"No logramos que el técnico confirmara la visita para <b>{_equipo(c)}</b>. {sigue}"],
                ("Elegir otro técnico" if quedan else "Ver mis opciones", f"/servicios/{c['rid']}"))


def cita_fabricante(c: dict) -> Page:
    facts = [("Cuándo", horario(c.get("starts_at"), c.get("ends_at"))), ("Equipo", c.get("equipo") or "")]
    if c.get("centro"):
        facts.append(("Dónde", c["centro"] + (f" · {c['direccion']}" if c.get("direccion") else "")))
    if c.get("folio"):
        facts.append(("Folio", c["folio"]))
    return Page(f"Cita con el fabricante: {fecha(c.get('starts_at'))}", "Guarda el folio y lo que debes llevar.",
                "Tu cita con el fabricante quedó", [f"Quedó la cita de servicio para <b>{_equipo(c)}</b>. Adjuntamos el evento para tu calendario."],
                ("Ver mi cita", f"/servicios/{c['rid']}"), facts=facts, bullets=[escape(x) for x in c.get("llevar") or []] or None)


def recordatorio_visita(c: dict) -> Page:
    facts = [("Cuándo", horario(c.get("starts_at"), c.get("ends_at"))), ("Equipo", c.get("equipo") or "")]
    if c.get("quien"):
        facts.append(("Irá", c["quien"]))
    return Page(f"Recordatorio: tu visita es {fecha(c.get('starts_at'))}", "Que alguien pueda atender y recibir al técnico.",
                "Tu visita es pronto", [f"Te recordamos la visita para <b>{_equipo(c)}</b>. Revisa que alguien pueda recibir al técnico y que el acceso al edificio o fraccionamiento esté avisado."],
                ("Ver la visita", f"/servicios/{c['rid']}"), facts=facts)


def post_visita(c: dict) -> Page:
    return Page(f"¿Cómo te fue con {c.get('equipo') or 'la visita'}?", "Tu opinión toma un minuto y ayuda a otras personas.",
                "¿Cómo te fue?", [f"Ya pasó la visita para <b>{_equipo(c)}</b>. Cuéntanos cómo salió: califica la atención y anota lo que pagaste. Con eso queda registrado en el historial de tu equipo."],
                ("Terminar y calificar", f"/servicios/{c['rid']}"), note="Si la visita no se hizo, ábrela en la app y cancélala para que no te sigamos preguntando.")


def garantia_tienda(c: dict) -> Page:
    tel = f" Su teléfono: <b>{escape(c['telefono'])}</b>." if c.get("telefono") else ""
    hasta = f" hasta el {_dia_iso(c['hasta'])}" if c.get("hasta") else ""
    return Page(f"Tu garantía todavía es con {c.get('tienda') or 'la tienda'}", "Reclámala primero, antes de pagar un técnico.",
                f"Tu garantía sigue con {escape(c.get('tienda') or 'la tienda')}",
                [f"Para <b>{_equipo(c)}</b>, la garantía de la tienda cubre{hasta}.{tel} Conviene reclamarla con ellos antes de agendar con el fabricante, así no pierdes la cobertura."],
                ("Ver mi equipo", f"/servicios/{c['rid']}"))


# ------------------------------------------------------------------ cuenta
def bienvenida(c: dict) -> Page:
    return Page("Te damos la bienvenida a Porfa", "Tres pasos para empezar.", "Te damos la bienvenida",
                ["Aquí vas a tener cada equipo de tu casa identificado, con su manual, su garantía y lo que necesita para durar más."],
                ("Abrir Porfa", "/inicio"), bullets=["<b>Crea tu hogar</b> y agrega tu dirección.", "<b>Registra un equipo:</b> toma una foto de la etiqueta del fabricante y nosotros leemos marca, modelo y serie.",
                                                         "<b>Pide cotizaciones</b> cuando algo falle o toque mantenimiento: nosotros buscamos al técnico."])


def kit_activado(c: dict) -> Page:
    n = int(c.get("n_tags") or 0)
    return Page("Activaste tu kit de Porfa", "Ya puedes identificar tus equipos.", "Tu kit está activado",
                [f"Tu kit quedó en tu cuenta{f' con {n} etiquetas' if n else ''}. Pega una etiqueta en cada equipo, escanéala desde la app y toma una foto de su placa."],
                ("Registrar un equipo", "/escanear"))


# ------------------------------------------------------------------ recordatorios (se pueden apagar)
def por_confirmar(c: dict) -> Page:
    n = int(c.get("n") or 0)
    return Page(f"Tienes {n} equipo{'s' if n != 1 else ''} por confirmar", "Un toque por equipo y quedan listos.", "Te faltan por confirmar",
                [f"Tienes <b>{n}</b> equipo{'s' if n != 1 else ''} esperando que confirmes lo que leímos de su placa. Es rápido, y con eso podemos armarte sus cuidados y su garantía."],
                ("Confirmar mis equipos", "/por-confirmar"))


def garantia_por_vencer(c: dict) -> Page:
    d = int(c.get("dias") or 0)
    cuando = "esta semana" if d <= 7 else "en menos de un mes"
    return Page(f"La garantía de tu {c.get('equipo') or 'equipo'} vence {cuando}", "Si algo falla, este es el momento de reclamarla.",
                f"Tu garantía vence {cuando}",
                [f"La garantía de <b>{_equipo(c)}</b> vence el <b>{_dia_iso(c.get('ends_on'))}</b>" + (f" ({d} días)." if d > 1 else ".") +
                 " Si el equipo tiene algún detalle, reclámala antes: después, la reparación corre por tu cuenta."],
                ("Ver mi equipo", f"/equipos/{c['asset_id']}"))


def resumen_cuidado(c: dict) -> Page:
    items = c.get("items") or []
    total, atrasadas = int(c.get("total") or len(items)), int(c.get("atrasadas") or 0)
    lineas = [f"<b>{escape(i['titulo'])}</b> · {escape(i['equipo'])} · {escape(_dia_iso(i.get('vence')))}" + (" · requiere técnico" if i.get("tecnico") else "") for i in items]
    if total > len(items):
        lineas.append(f"Y {total - len(items)} más en la app.")
    ex = f" ({atrasadas} ya pasaron su fecha)" if atrasadas else ""
    return Page("Tus cuidados de esta semana", "Lo que toca para que tus equipos duren más.", "Esto toca esta semana",
                [f"Tienes <b>{total}</b> cuidado{'s' if total != 1 else ''} para los próximos días{ex}. Hacerlos a tiempo alarga la vida de tus equipos."],
                ("Ver mis cuidados", "/cuidado"), bullets=lineas)


# ------------------------------------------------------------------ comercial (listas para cuando existan las compras y los planes)
def etiquetas_compra(c: dict) -> Page:
    return Page("Recibimos tu pedido de etiquetas", "Te avisamos cuando salga.", "Recibimos tu pedido",
                [f"Gracias. Tu pedido <b>{escape(str(c.get('pedido') or ''))}</b> está en preparación: {escape(str(c.get('detalle') or 'etiquetas Porfa'))}."],
                ("Ver mi pedido", c.get("ruta") or "/hogar"), facts=[("Total", pesos(float(c["total"])))] if c.get("total") else None)


def etiquetas_envio(c: dict) -> Page:
    return Page("Tus etiquetas van en camino", "Con guía de rastreo.", "Tus etiquetas van en camino",
                ["Ya salió tu pedido. Cuando lleguen, activa tu kit con el código de la hoja."],
                (("Rastrear mi envío", c["rastreo_url"]) if c.get("rastreo_url") else ("Abrir Porfa", "/inicio")),
                facts=[("Paquetería", c.get("paqueteria") or ""), ("Guía", c.get("guia") or "")] if c.get("guia") else None)


def etiquetas_listas(c: dict) -> Page:
    return Page("Tus etiquetas para imprimir están listas", "Descárgalas e imprímelas.", "Tus etiquetas están listas",
                ["Ya puedes descargar la hoja de etiquetas. Imprímela en papel adhesivo y pega una en cada equipo."],
                ("Descargar las etiquetas", c.get("ruta") or "/hogar"))


def limite_plan(c: dict) -> Page:
    cosa = escape(c.get("que") or "equipos")
    return Page(f"Llegaste al límite de {c.get('que') or 'equipos'} de tu plan", "Puedes crecer cuando quieras.", "Llegaste al límite de tu plan",
                [f"Tu plan incluye <b>{escape(str(c.get('limite') or ''))}</b> {cosa} y ya los usaste. Para agregar más, cambia de plan; todo lo que ya registraste se queda como está."],
                ("Ver planes", c.get("ruta") or "/hogar"))


def comprobante(c: dict) -> Page:
    return Page("Tu comprobante de Porfa", "Guárdalo para tus registros.", "Tu comprobante",
                [f"Registramos tu pago por <b>{escape(c.get('concepto') or 'tu compra')}</b>."], ("Abrir Porfa", "/inicio"),
                facts=[("Total", pesos(float(c.get("monto") or 0))), ("Referencia", str(c.get("referencia") or ""))])


# ------------------------------------------------------------------ planes y creditos
# Estos correos solo dicen lo que la persona compro o recibio. Nunca costos de llamadas, de mensajes ni de nada interno.
def _creditos(n) -> str:
    n = float(n or 0)
    n = int(n) if n == int(n) else n  # medios creditos: 2.5
    return f"{n} crédito" if n == 1 else f"{n} créditos"


def recarga_lista(c: dict) -> Page:
    return Page(f"Ya tienes {_creditos(c.get('n'))} más", "Tu saldo está listo para usarse.", "Tu recarga está lista",
                [f"Sumamos <b>{_creditos(c.get('n'))}</b> a tu saldo. Cada cotización que recibas usa un crédito, y si un técnico no contesta, el crédito vuelve.",
                 "Tus créditos duran 12 meses."],
                ("Pedir cotizaciones", "/servicios"), facts=[("Tu saldo ahora", _creditos(c.get("total")))] if c.get("total") is not None else None)


def recarga_oxxo(c: dict) -> Page:
    vence = _dt(c.get("vence"))
    return Page("Tu ficha para pagar en OXXO", "Págala antes de que venza.", "Paga en OXXO",
                [f"Generamos tu ficha para recargar <b>{_creditos(c.get('n'))}</b>. Págala en cualquier OXXO y en cuanto llegue el pago, tus créditos aparecen en tu saldo.",
                 "Si no la pagas a tiempo, se vence y no pasa nada: puedes generar otra."],
                ("Ver mi ficha", c.get("ficha") or "/saldo"), facts=[("Vence", f"{fecha(c['vence'])}, {_hh(vence)}")] if vence else None)


def plan_activo(c: dict) -> Page:
    cuando = "al año" if c.get("intervalo") == "year" else "al mes"
    filas = [("Plan", str(c.get("plan") or "")), ("Se paga", cuando)]
    if c.get("renueva"):
        filas.append(("Se renueva", fecha(c["renueva"])))
    if c.get("n"):
        filas.append(("Créditos incluidos", _creditos(c["n"])))
    return Page(f"Ya tienes el plan {c.get('plan') or ''}", "Gracias por confiar en Porfa.", "Tu plan está activo",
                ["Ya puedes usar todo lo que incluye tu plan. Te avisamos 30 días antes de cada renovación."],
                ("Ver mi plan", "/saldo"), facts=filas)


def pago_fallido(c: dict) -> Page:
    return Page("No pudimos cobrar tu pago", "Revisa tu forma de pago.", "No se pudo cobrar",
                [f"No pudimos procesar el pago de <b>{escape(c.get('concepto') or 'tu compra')}</b>. No se te cobró nada de más.",
                 "Revisa tu forma de pago o intenta con otra tarjeta."], ("Revisar mi pago", "/saldo"))


def creditos_devueltos(c: dict) -> Page:
    return Page(f"Te devolvimos {_creditos(c.get('n'))}", "Ya están otra vez en tu saldo.", "Te devolvimos tus créditos",
                [f"Para <b>{_equipo(c)}</b> no llegó ninguna cotización, así que <b>{_creditos(c.get('n'))}</b> regresaron a tu saldo."],
                ("Ver mi saldo", "/saldo"))


# ------------------------------------------------------------------ interno (para Juan)
def resumen_diario(c: dict) -> Page:
    f = [(k, str(v)) for k, v in (c.get("filas") or [])]
    return Page(f"Porfa · resumen del {_dia_iso(c.get('dia'))}", "Llamadas, costo y pendientes de ayer.", "Resumen de las últimas 24 horas",
                ["Esto pasó en la operación de servicios y correos."], ("Abrir Porfa", "/inicio"), facts=f, bullets=[escape(x) for x in c.get("avisos") or []] or None)


def nuevo_cliente(c: dict) -> Page:
    nombre = escape(str(c.get("nombre") or "Sin nombre"))
    f = [("Nombre", str(c.get("nombre") or "Sin nombre")), ("Correo", str(c.get("correo") or "No disponible")),
         ("Se registró", str(c.get("cuando") or "")), ("Clientes en total", str(c.get("total") or ""))]
    return Page(f"Porfa · nuevo cliente: {c.get('nombre') or c.get('correo') or 'sin nombre'}", "Alguien nuevo se registró.", "Llegó un cliente nuevo",
                [f"<b>{nombre}</b> acaba de crear su cuenta en Porfa."], ("Abrir Porfa", "/inicio"), facts=f)


def tope_gasto(c: dict) -> Page:
    return Page("Porfa · se alcanzó el tope de gasto de llamadas", "Las llamadas se detuvieron por hoy.", "Se alcanzó el tope diario",
                [f"El gasto de llamadas de hoy llegó a <b>US${float(c.get('gastado') or 0):.2f}</b> (tope: US${float(c.get('tope') or 0):.2f}). No se marcan más llamadas hasta mañana, salvo que subas el tope."],
                None)


def whatsapp_caido(c: dict) -> Page:
    return Page("Porfa · WhatsApp dejó de enviar", "Las tareas pasaron a llamadas.", "WhatsApp dejó de enviar",
                [f"Fallaron <b>{int(c.get('fallos') or 3)} mensajes</b> en los últimos {int(c.get('minutos') or 30)} minutos. Mientras tanto, los técnicos se llaman por teléfono, sin perder solicitudes.",
                 "Revisa que la sesión de WasenderAPI siga conectada (si el teléfono cerró sesión, hay que escanear el código QR otra vez)."], None)


def prueba(c: dict) -> Page:
    return Page("Prueba de correo de Porfa", "Si lo ves, el envío funciona.", "El envío funciona",
                ["Este es un correo de prueba de Porfa. Si lo estás leyendo, el dominio, la firma (SPF y DKIM) y el SMTP de Cloudflare están bien."],
                ("Abrir Porfa", "/inicio"), facts=[("Plantilla", "prueba"), ("Enviado", datetime.now(MX).strftime("%d/%m/%Y %H:%M"))])


PAGES = {k: globals()[k] for k in CATEGORY}


def render(template: str, ctx: dict, nombre: str | None = None, baja_url: str | None = None) -> Rendered:
    if template not in PAGES:
        raise KeyError(f"No existe la plantilla de correo '{template}'")
    return layout(PAGES[template](ctx), nombre, baja_url if CATEGORY[template] in OPTIONAL else None)
