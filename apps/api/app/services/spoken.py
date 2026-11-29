"""Fechas y horas como se DICEN en voz alta. El agente lee tal cual lo que recibe: "03/12" lo dice "cero tres barra doce".
Aqui todo sale con palabras: "el jueves 3 de diciembre, a las diez de la mañana"."""
import re
from datetime import date, datetime

DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
_U = ["cero", "una", "dos", "tres", "cuatro", "cinco", "seis", "siete", "ocho", "nueve", "diez", "once", "doce", "trece", "catorce", "quince",
      "dieciséis", "diecisiete", "dieciocho", "diecinueve", "veinte", "veintiún", "veintidós", "veintitrés", "veinticuatro", "veinticinco",
      "veintiséis", "veintisiete", "veintiocho", "veintinueve"]
_D = {30: "treinta", 40: "cuarenta", 50: "cincuenta"}


def _num(n: int) -> str:
    if n < 30:
        return _U[n]
    d, u = n // 10 * 10, n % 10
    return _D[d] if u == 0 else f"{_D[d]} y {'un' if u == 1 else _U[u]}"


def day(d: date, weekday: bool = True) -> str:
    """"jueves 3 de diciembre" (el primero del mes se dice "primero")."""
    n = "primero" if d.day == 1 else str(d.day)
    return f"{DIAS[d.weekday()] + ' ' if weekday else ''}{n} de {MESES[d.month - 1]}"


def hour(h: int, m: int = 0) -> str:
    """"las diez de la mañana", "la una y media de la tarde", "las doce del día", "las doce de la noche"."""
    h12 = h % 12 or 12
    art = "la" if h12 == 1 else "las"
    periodo = "de la noche" if h in (0, 19, 20, 21, 22, 23) else "de la mañana" if h < 12 else "del día" if h == 12 else "de la tarde"
    mins = "" if m == 0 else " y media" if m == 30 else " y cuarto" if m == 15 else f" y {_num(m)}"
    return f"{art} {_U[h12]}{mins} {periodo}"


def when(dt: datetime) -> str:
    """"el jueves 3 de diciembre, a las diez de la mañana" (dt ya en hora de México)."""
    return f"el {day(dt.date())}, a {hour(dt.hour, dt.minute)}"


def window(d: date, name: str | None) -> str:
    """Franja amplia: "el jueves 3 de diciembre por la mañana"."""
    parte = "por la mañana" if name == "manana" else "por la tarde" if name == "tarde" else "por la mañana o por la tarde"
    return f"el {day(d)} {parte}"


_ISO = re.compile(r"^(\d{4})-(\d{2})-(\d{2})$")


def speak_iso(text: str) -> str:
    """Red de seguridad: una fecha ISO suelta ("2026-12-03") se vuelve "3 de diciembre de 2026" antes de llegar al agente."""
    m = _ISO.match(text.strip())
    if not m:
        return text
    d = date(int(m[1]), int(m[2]), int(m[3]))
    return f"{day(d, weekday=False)} de {d.year}"
