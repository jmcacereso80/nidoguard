"""Didit: verificacion de identidad (INE + selfie con prueba de vida) por un enlace que se manda al tecnico. Sin app para el tecnico.
Aqui solo esta el cliente y la firma del aviso; las reglas de cuando se pide viven en verification.py.
La solicitud de sesion sigue lo que se conoce de la API v3 (POST /v3/session/, cabecera x-api-key): hay que confirmarla con una prueba real."""
import hashlib
import hmac
import json
import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

import httpx

from ..config import get_settings

MAX_SKEW_S = 300  # un aviso mas viejo que esto se rechaza


@dataclass
class DiditSession:
    id: str
    url: str


class DiditClient(Protocol):
    name: str

    def create_session(self, vendor_data: str) -> DiditSession: ...


class FakeDidit:
    """Para pruebas y para armar el flujo sin gastar verificaciones."""
    name = "fake"
    CREATED: list[str] = []

    def create_session(self, vendor_data):
        sid = f"fake-{uuid.uuid4().hex[:12]}"
        FakeDidit.CREATED.append(vendor_data)
        return DiditSession(id=sid, url=f"{get_settings().app_url.rstrip('/')}/verificar/{sid}")


class RealDidit:
    name = "didit"

    def create_session(self, vendor_data):
        s = get_settings()
        r = httpx.post(s.didit_base_url.rstrip("/") + "/v3/session/", headers={"x-api-key": s.didit_api_key, "Content-Type": "application/json"},
                       json={"workflow_id": s.didit_workflow_id, "vendor_data": vendor_data}, timeout=20)
        r.raise_for_status()
        d = r.json()
        sid, url = d.get("session_id"), d.get("url") or d.get("verification_url")
        if not sid or not url:
            raise RuntimeError("Didit no devolvio la sesion esperada.")
        return DiditSession(id=str(sid), url=str(url))


def get_didit() -> DiditClient:
    s = get_settings()
    return RealDidit() if s.didit_provider == "didit" and s.didit_api_key and s.didit_workflow_id else FakeDidit()


# ------------------------------------------------------------------ firma del aviso (webhook)
def _sort(v):
    if isinstance(v, dict):
        return {k: _sort(v[k]) for k in sorted(v)}
    if isinstance(v, list):
        return [_sort(x) for x in v]
    if isinstance(v, float) and v.is_integer():
        return int(v)  # los numeros enteros escritos como 1.0 se firman como 1
    return v


def canonical(payload) -> str:
    return json.dumps(_sort(payload), separators=(",", ":"), ensure_ascii=False)


def _hmac(secret: str, data: str | bytes) -> str:
    raw = data.encode("utf-8") if isinstance(data, str) else data
    return hmac.new(secret.encode("utf-8"), raw, hashlib.sha256).hexdigest()


def verify_signature(raw: bytes, headers, secret: str, now: datetime) -> bool:
    """Acepta X-Signature-V2 (JSON canonico) o X-Signature (bytes tal cual), con la firma vigente o la anterior (24 h tras rotar el secreto).
    Rechaza avisos de hace mas de 5 minutos. Sin secreto configurado, nunca acepta."""
    if not secret:
        return False
    try:
        ts = int(headers.get("x-timestamp") or 0)
    except ValueError:
        return False
    if not ts or abs(int(now.timestamp()) - ts) > MAX_SKEW_S:
        return False
    try:
        payload = json.loads(raw)
    except ValueError:
        return False
    v2 = _hmac(secret, canonical(payload))
    plain = _hmac(secret, raw)
    for h in ("x-signature-v2", "x-signature-v2-previous"):
        if headers.get(h) and hmac.compare_digest(headers[h], v2):
            return True
    for h in ("x-signature", "x-signature-previous"):
        if headers.get(h) and hmac.compare_digest(headers[h], plain):
            return True
    return False


def first_name(decision) -> str | None:
    """Solo el nombre de pila de lo que Didit leyo del documento. Nada mas se guarda."""
    try:
        docs = (decision or {}).get("id_verifications") or []
        name = (docs[0] or {}).get("first_name") if docs else None
        return str(name).strip().split(" ")[0].title()[:60] if name else None
    except (AttributeError, IndexError, TypeError):
        return None
