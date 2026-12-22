"""Notificaciones push (Web Push). Salen del mismo registro que los correos: cuando hay una notificacion para un correo clave y la persona
tiene un dispositivo suscrito, se le avisa por ahi y el correo queda de respaldo (solo sale si no se pudo avisar por push).
Nunca llevan costos de llamadas ni datos de la direccion: solo lo que la persona necesita para abrir la app."""
import json
import logging
from datetime import datetime, timezone
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import PushSubscription

log = logging.getLogger("nidoguard.push")
KEEP_EMAIL = ("visita_confirmada",)  # el correo lleva el evento de calendario: sale aunque ya se haya avisado por push


def _equipo(c: dict) -> str:
    return c.get("equipo") or "tu equipo"


def _n(n, one: str, many: str) -> str:
    n = int(n or 0)
    return f"{n} {one if n == 1 else many}"


# plantilla -> (titulo, texto, ruta a la que lleva al tocarla)
MESSAGES = {
    "cotizaciones_listas": lambda c: (f"Ya tienes {_n(c.get('n'), 'cotización', 'cotizaciones')}", f"Para {_equipo(c)}. Compáralas y elige.", f"/servicios/{c.get('rid')}"),
    "visita_confirmada": lambda c: ("Visita confirmada", f"El técnico confirmó la visita para {_equipo(c)}.", f"/servicios/{c.get('rid')}"),
    "recordatorio_visita": lambda c: ("Tu visita es pronto", f"Que alguien pueda recibir al técnico de {_equipo(c)}.", f"/servicios/{c.get('rid')}"),
    "encargo_respuesta": lambda c: ("Ya me contestaron", f"{c.get('titulo', 'Tu encargo')}: entra y dime qué hacemos.", f"/encargo/{c.get('id')}"),
    "encargo_reintento": lambda c: ("Aún no logro hablar con el lugar", f"{c.get('titulo', 'Tu encargo')}: {c.get('detalle', 'Voy a intentar de nuevo.')}", f"/encargo/{c.get('id')}"),
    "encargo_sin_respuesta": lambda c: ("No logré hablar con el lugar", f"{c.get('titulo', 'Tu encargo')}: te devolví lo que costó. Entra y dime si intento con otro lugar.", f"/encargo/{c.get('id')}"),
    "encargo_telefono": lambda c: ("Di tu número para tu reservación", f"{c.get('lugar', 'El lugar')} lo pidió para mandarte la información. Desde aquí la reservación es tuya: ahí te escriben.", f"/encargo/{c.get('id')}"),
    "encargo_dato": lambda c: ("Necesito un dato tuyo", f"{c.get('titulo', 'Tu encargo')}: el negocio preguntó algo que no sé. Entra y respóndelo.", f"/encargo/{c.get('id')}"),
    "encargo_listo": lambda c: ("Listo, quedó agendado", f"{c.get('titulo', 'Tu encargo')}", f"/encargo/{c.get('id')}"),
    "garantia_por_vencer": lambda c: (f"La garantía de {_equipo(c)} vence pronto", "Si tiene algún detalle, reclámala antes.", f"/equipos/{c.get('asset_id')}"),
}


class PushSender(Protocol):
    def send(self, sub: PushSubscription, payload: dict) -> bool:
        """True si se entrego. False si el dispositivo ya no existe (hay que borrarlo). Otro fallo, una excepcion."""


class FakeSender:
    def __init__(self) -> None:
        self.sent: list[tuple[str, dict]] = []

    def send(self, sub: PushSubscription, payload: dict) -> bool:
        self.sent.append((sub.endpoint, payload))
        return True


class WebPushSender:
    def send(self, sub: PushSubscription, payload: dict) -> bool:
        from pywebpush import WebPushException, webpush
        s = get_settings()
        try:
            webpush(subscription_info={"endpoint": sub.endpoint, "keys": {"p256dh": sub.p256dh, "auth": sub.auth}}, data=json.dumps(payload),
                    vapid_private_key=s.vapid_private_key, vapid_claims={"sub": s.vapid_subject}, ttl=60 * 60 * 12)
            return True
        except WebPushException as e:
            if getattr(e.response, "status_code", None) in (404, 410):
                return False
            raise


_fake = FakeSender()


def get_sender() -> PushSender:
    return WebPushSender() if get_settings().push_provider == "webpush" else _fake


def configured() -> bool:
    s = get_settings()
    return s.push_provider == "fake" or bool(s.vapid_public_key and s.vapid_private_key and s.vapid_subject)


def public_key() -> str:
    return get_settings().vapid_public_key


def notify(db: Session, template: str, context: dict, user_id, sender: PushSender | None = None) -> int:
    """Avisa por push a todos los dispositivos de la persona. Devuelve a cuantos llego. Nunca rompe el correo: un fallo solo se registra."""
    if template not in MESSAGES or not user_id or not configured():
        return 0
    subs = list(db.scalars(select(PushSubscription).where(PushSubscription.user_id == user_id)))
    if not subs:
        return 0
    title, body, url = MESSAGES[template](context or {})
    payload = {"title": title, "body": body, "url": url, "tag": f"{template}:{url}"}
    sender = sender or get_sender()
    ok = 0
    for sub in subs:
        try:
            if sender.send(sub, payload):
                sub.last_ok_at = datetime.now(timezone.utc)
                ok += 1
            else:
                db.delete(sub)  # el dispositivo ya no existe (desinstalaron o quitaron el permiso)
        except Exception:
            log.exception("No se pudo mandar el push a un dispositivo")
    return ok
