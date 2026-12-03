"""Conexion con Stripe (solo httpx, sin su libreria). Hay dos: la real y una falsa para pruebas y desarrollo.
Nunca se imprime ni se registra la clave. Los precios se buscan por `lookup_key`, asi no se guardan ids de Stripe en el codigo."""
import hashlib
import hmac
import json
import logging
import time
import uuid
from functools import lru_cache

import httpx
from fastapi import HTTPException

from ..config import get_settings

API = "https://api.stripe.com/v1"
TOLERANCE_S = 300  # un aviso con mas de 5 minutos se rechaza


def flatten(d: dict, prefix: str = "") -> list[tuple[str, str]]:
    """Stripe pide formularios: {'a': {'b': 1}, 'c': [{'d': 2}]} -> a[b]=1, c[0][d]=2."""
    out: list[tuple[str, str]] = []
    for k, v in d.items():
        key = f"{prefix}[{k}]" if prefix else str(k)
        if isinstance(v, dict):
            out += flatten(v, key)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                out += flatten(x, f"{key}[{i}]") if isinstance(x, dict) else [(f"{key}[{i}]", _s(x))]
        elif v is not None:
            out.append((key, _s(v)))
    return out


def _s(v) -> str:
    return "true" if v is True else "false" if v is False else str(v)


def sign(payload: bytes, secret: str, ts: int | None = None) -> str:
    """Cabecera `Stripe-Signature` (la usan las pruebas para simular a Stripe)."""
    ts = ts or int(time.time())
    mac = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    return f"t={ts},v1={mac}"


def verify(payload: bytes, header: str | None, secret: str, now: float | None = None) -> dict:
    if not secret:
        raise HTTPException(503, "Los cobros no están configurados.")
    try:
        parts = dict(p.split("=", 1) for p in (header or "").split(","))
        ts, v1 = int(parts["t"]), parts["v1"]
    except Exception:
        raise HTTPException(400, "Firma no válida.")
    if abs((now or time.time()) - ts) > TOLERANCE_S:
        raise HTTPException(400, "Aviso fuera de tiempo.")
    esperado = hmac.new(secret.encode(), f"{ts}.".encode() + payload, hashlib.sha256).hexdigest()
    if not hmac.compare_digest(esperado, v1):
        raise HTTPException(400, "Firma no válida.")
    return json.loads(payload)


def _log_error(method: str, path: str, r: "httpx.Response") -> None:
    """Deja en el registro por qué Stripe rechazó la llamada (sin llaves ni datos del cliente)."""
    try:
        err = r.json().get("error", {})
    except ValueError:
        err = {}
    msg = "" if r.status_code == 401 else str(err.get("message", ""))[:200]
    logging.getLogger("nidoguard.stripe").error(
        "Stripe rechazó %s %s: http=%s tipo=%s codigo=%s param=%s mensaje=%s",
        method, path, r.status_code, err.get("type"), err.get("code"), err.get("param"), msg)


class RealStripe:
    def __init__(self, key: str):
        self._key = key

    def _call(self, method: str, path: str, data: dict | None = None, params: dict | None = None) -> dict:
        try:
            r = httpx.request(method, f"{API}{path}", auth=(self._key, ""), data=dict(flatten(data)) if data else None,
                              params=flatten(params) if params else None, timeout=20)
        except httpx.HTTPError:
            raise HTTPException(502, "No pudimos conectar con el cobro. Inténtalo en unos minutos.")
        if r.status_code >= 400:
            _log_error(method, path, r)
            raise HTTPException(502, "El cobro no aceptó la operación. Inténtalo de nuevo.")
        return r.json()

    @lru_cache(maxsize=32)
    def price_id(self, lookup_key: str) -> str:
        res = self._call("GET", "/prices", params={"lookup_keys": [lookup_key], "active": True})
        if not res.get("data"):
            raise HTTPException(503, "Ese plan aún no está disponible.")
        return res["data"][0]["id"]

    def ensure_customer(self, org_name: str, email: str | None, org_id: str, existing: str | None) -> str:
        if existing:
            return existing
        return self._call("POST", "/customers", {"name": org_name, "email": email, "metadata": {"organization_id": org_id}})["id"]

    def checkout_credits(self, customer: str, lookup_key: str, quantity: int, method: str, success: str, cancel: str, meta: dict, amount_cents: int | None = None) -> dict:
        data = {"mode": "payment", "customer": customer, "locale": "es-419", "success_url": success, "cancel_url": cancel,
                "line_items": [self._credit_line(lookup_key, quantity, amount_cents)],
                "payment_method_types": ["oxxo"] if method == "oxxo" else ["card"],
                "metadata": meta, "payment_intent_data": {"metadata": meta}}
        if method == "oxxo":
            data["payment_method_options"] = {"oxxo": {"expires_after_days": 3}}
        s = self._call("POST", "/checkout/sessions", data)
        return {"id": s["id"], "url": s["url"], "payment_intent": s.get("payment_intent")}

    def _credit_line(self, lookup_key: str, quantity: int, amount_cents: int | None) -> dict:
        """Con un total ya calculado (precio por grupo de creditos) se cobra ese monto exacto; sin el, el precio por unidad de Stripe."""
        if amount_cents is None:
            return {"price": self.price_id(lookup_key), "quantity": quantity}
        return {"quantity": 1, "price_data": {"currency": "mxn", "unit_amount": amount_cents,
                                              "product_data": {"name": f"{quantity} {'crédito' if quantity == 1 else 'créditos'} NidoGuard"}}}

    def checkout_plan(self, customer: str, lookup_key: str, success: str, cancel: str, meta: dict) -> dict:
        data = {"mode": "subscription", "customer": customer, "locale": "es-419", "success_url": success, "cancel_url": cancel,
                "line_items": [{"price": self.price_id(lookup_key), "quantity": 1}], "metadata": meta,
                "subscription_data": {"metadata": meta}, "payment_method_types": ["card"]}
        s = self._call("POST", "/checkout/sessions", data)
        return {"id": s["id"], "url": s["url"]}

    def change_plan(self, subscription_id: str, lookup_key: str) -> None:
        sub = self._call("GET", f"/subscriptions/{subscription_id}")
        item = sub["items"]["data"][0]["id"]
        self._call("POST", f"/subscriptions/{subscription_id}", {"items": [{"id": item, "price": self.price_id(lookup_key)}],
                                                                 "proration_behavior": "create_prorations", "cancel_at_period_end": False})

    def set_cancel_at_period_end(self, subscription_id: str, value: bool) -> None:
        self._call("POST", f"/subscriptions/{subscription_id}", {"cancel_at_period_end": value})

    def portal(self, customer: str, return_url: str) -> str:
        return self._call("POST", "/billing_portal/sessions", {"customer": customer, "return_url": return_url, "locale": "es-419"})["url"]

    def payment_intent(self, intent_id: str) -> dict:
        return self._call("GET", f"/payment_intents/{intent_id}")

    def checkout_session(self, session_id: str) -> dict:
        return self._call("GET", f"/checkout/sessions/{session_id}")


class FakeStripe:
    """No llama a nadie: devuelve enlaces de mentira y guarda lo que se le pidio para que las pruebas lo revisen."""
    def __init__(self):
        self.calls: list[tuple] = []
        self.sessions: dict[str, dict] = {}  # las pruebas dejan aqui lo que "diria" Stripe de cada sesion

    def ensure_customer(self, org_name, email, org_id, existing):
        return existing or f"cus_fake_{org_id[:8]}"

    def checkout_credits(self, customer, lookup_key, quantity, method, success, cancel, meta, amount_cents=None):
        self.calls.append(("checkout_credits", lookup_key, quantity, method, meta))
        sid = f"cs_fake_{uuid.uuid4().hex[:12]}"
        return {"id": sid, "url": f"https://checkout.stripe.test/{sid}", "payment_intent": f"pi_fake_{sid[-8:]}"}

    def checkout_plan(self, customer, lookup_key, success, cancel, meta):
        self.calls.append(("checkout_plan", lookup_key, meta))
        sid = f"cs_fake_{uuid.uuid4().hex[:12]}"
        return {"id": sid, "url": f"https://checkout.stripe.test/{sid}"}

    def change_plan(self, subscription_id, lookup_key):
        self.calls.append(("change_plan", subscription_id, lookup_key))

    def set_cancel_at_period_end(self, subscription_id, value):
        self.calls.append(("cancel_at_period_end", subscription_id, value))

    def portal(self, customer, return_url):
        return "https://billing.stripe.test/portal"

    def payment_intent(self, intent_id):
        return {"id": intent_id, "next_action": {"oxxo_display_details": {"hosted_voucher_url": "https://payments.stripe.test/voucher",
                                                                          "expires_after": int(time.time()) + 3 * 86400}}}


    def checkout_session(self, session_id):
        return self.sessions.get(session_id) or {"id": session_id, "mode": "payment", "status": "open", "payment_status": "unpaid"}


_fake = FakeStripe()


def get_stripe():
    s = get_settings()
    if s.stripe_provider == "stripe":
        if not s.stripe_secret_key:
            raise HTTPException(503, "Los cobros no están configurados.")
        return RealStripe(s.stripe_secret_key)
    return _fake
