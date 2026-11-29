"""Webhook de WhatsApp (WasenderAPI). WasenderAPI manda en cada aviso la cabecera X-Webhook-Signature con el "Webhook Secret" que se configura
en el panel de la sesion; aqui se compara con WHATSAPP_WEBHOOK_SECRET (en tiempo constante). Sin secreto valido responde 404 (no revela que existe).
  POST /webhooks/whatsapp  (en el servidor: https://api.nidoguard.com/webhooks/whatsapp). El secreto nunca va en la ruta: quedaria en los registros de acceso.
Lo que llega de un tecnico con el que hablamos se pasa a la conversacion (whatsapp_flow); lo demas se ignora. El log nunca lleva el texto."""
import hmac
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..services import emails, whatsapp_flow
from ..services.quote_extractor import Extractor, get_extractor
from ..services.voice import VoiceCaller, get_voice
from ..services.whatsapp_inbound import mask, parse_incoming

log = logging.getLogger("nidoguard.whatsapp")
router = APIRouter(tags=["webhooks"])
MAX_BODY = 256_000
SIGNATURE = "x-webhook-signature"


def _same(a: str | None, b: str) -> bool:
    return bool(a) and bool(b) and hmac.compare_digest(a.encode(), b.encode())


@router.post("/webhooks/whatsapp")
async def whatsapp(request: Request, db: Session = Depends(get_db), extractor: Extractor = Depends(get_extractor), voice: VoiceCaller = Depends(get_voice)):
    s = get_settings()
    if not _same(request.headers.get(SIGNATURE), s.whatsapp_webhook_secret):
        raise HTTPException(404, "No encontrado.")
    raw = await request.body()
    if len(raw) > MAX_BODY:
        raise HTTPException(413, "Cuerpo demasiado grande.")
    try:
        payload = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "Cuerpo inválido.")
    if s.whatsapp_capture_file:  # SOLO PRUEBAS: guarda el aviso tal cual llego (trae texto y numeros de terceros; no se sube a git).
        # De las cabeceras solo se guardan los NOMBRES y si la firma coincidio; nunca sus valores.
        with open(s.whatsapp_capture_file, "a", encoding="utf-8") as f:
            f.write(json.dumps({"at": datetime.now(timezone.utc).isoformat(), "headers": sorted(request.headers.keys()), "firma_ok": True, "payload": payload}, ensure_ascii=False) + "\n")
    inc = parse_incoming(payload)
    if inc is None:
        if "received" in str(payload.get("event", "") if isinstance(payload, dict) else ""):
            log.warning("WhatsApp: llego un mensaje que no se pudo leer (campos: %s)", sorted(payload.keys()))
        return {"ok": True, "result": "ignorado"}
    log.info("WhatsApp recibido de %s: %s caracteres", mask(inc.number), len(inc.text))
    result = whatsapp_flow.handle_inbound(db, inc, extractor, voice)
    emails.flush_quietly(db)
    return {"ok": True, "result": "recibido", "accion": result}
