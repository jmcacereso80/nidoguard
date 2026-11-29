"""Webhook de WhatsApp (WasenderAPI). WasenderAPI no firma sus avisos, asi que el secreto va en la URL: /webhooks/whatsapp/<token>.
Sin WHATSAPP_WEBHOOK_TOKEN o con otro token responde 404 (no revela que existe). La misma forma servira en el servidor:
https://api.nidoguard.com/webhooks/whatsapp/<token>. Por ahora solo recibe, lee y registra (sin texto) lo que llega."""
import hmac
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request

from ..config import get_settings
from ..services.whatsapp_inbound import mask, parse_incoming

log = logging.getLogger("nidoguard.whatsapp")
router = APIRouter(tags=["webhooks"])
MAX_BODY = 256_000


@router.post("/webhooks/whatsapp/{token}")
async def whatsapp(token: str, request: Request):
    s = get_settings()
    if not s.whatsapp_webhook_token or not hmac.compare_digest(token.encode(), s.whatsapp_webhook_token.encode()):
        raise HTTPException(404, "No encontrado.")
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(413, "Cuerpo demasiado grande.")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Cuerpo inválido.")
    if s.whatsapp_capture_file:  # SOLO PRUEBAS: guarda el aviso tal cual llego (trae texto de terceros; el archivo no se sube a git)
        with open(s.whatsapp_capture_file, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "payload": payload}, ensure_ascii=False) + "\n")
    inc = parse_incoming(payload)
    if inc is None:
        if "received" in str(payload.get("event", "") if isinstance(payload, dict) else ""):
            log.warning("WhatsApp: llego un mensaje que no se pudo leer (campos: %s)", sorted(payload.keys()))
        return {"ok": True, "result": "ignorado"}
    log.info("WhatsApp recibido de %s: %s caracteres", mask(inc.number), len(inc.text))
    return {"ok": True, "result": "recibido"}
