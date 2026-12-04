"""Reglas de las llamadas reales: horario y topes de costo. Todo es funcion pura o consulta simple."""
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import ServiceCall, ServiceProvider

TZ = ZoneInfo("America/Mexico_City")
SPENT_STATUS = ("completada", "sin_respuesta", "rechazo", "llamando", "error")


def _hours(weekday: int) -> tuple[int, int]:
    """Hora de apertura y de cierre de las llamadas ese dia: lunes a viernes, sabado y domingo tienen horarios distintos."""
    s = get_settings()
    return s.calls_window_start, (s.calls_window_end, s.calls_window_end, s.calls_window_end, s.calls_window_end, s.calls_window_end,
                                  s.calls_window_end_sat, s.calls_window_end_sun)[weekday]


def in_window(now: datetime) -> bool:
    if not get_settings().calls_window_enabled:
        return True
    t = now.astimezone(TZ)
    start, end = _hours(t.weekday())
    return start <= t.hour < end


def next_open(now: datetime) -> datetime:
    """Proxima hora en que se puede llamar (ahora mismo si ya se puede)."""
    if in_window(now):
        return now
    t = now.astimezone(TZ)
    for i in range(8):
        day = (t + timedelta(days=i)).replace(minute=0, second=0, microsecond=0)
        start, end = _hours(day.weekday())
        opens = day.replace(hour=start)
        if opens > t:
            return opens.astimezone(timezone.utc)
    return now  # no deberia pasar: hay horario todos los dias


def spent(db: Session, request_id=None, since: datetime | None = None) -> float:
    q = select(func.coalesce(func.sum(ServiceCall.cost_usd), 0.0))
    if request_id is not None:
        q = q.where(ServiceCall.request_id == request_id)
    if since is not None:
        q = q.where(ServiceCall.created_at >= since)
    return float(db.scalar(q) or 0.0)


def over_budget(db: Session, request_id, now: datetime) -> bool:
    s = get_settings()
    day = now.astimezone(TZ).replace(hour=0, minute=0, second=0, microsecond=0)
    return spent(db, request_id) >= s.max_cost_per_request_usd or spent(db, since=day) >= s.max_cost_per_day_usd
