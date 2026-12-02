"""Avisos de Didit: cuando un tecnico termina su verificacion. Se autentican con la firma de las cabeceras, nunca con la ruta."""
import json
import logging
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..services import didit, verification

router = APIRouter(prefix="/webhooks", tags=["webhooks"])
log = logging.getLogger("nidoguard.didit")
MAX_BYTES = 256 * 1024


@router.post("/didit")
async def didit_webhook(request: Request, db: Session = Depends(get_db)):
    raw = await request.body()
    if len(raw) > MAX_BYTES:
        raise HTTPException(413, "Demasiado grande.")
    ahora = datetime.now(timezone.utc)
    if not didit.verify_signature(raw, request.headers, get_settings().didit_webhook_secret, ahora):
        log.warning("didit: aviso rechazado: %s", didit.signature_problem(raw, request.headers, get_settings().didit_webhook_secret, ahora))
        raise HTTPException(401, "Firma no válida.")
    try:
        event = json.loads(raw)
    except ValueError:
        raise HTTPException(400, "JSON no válido.")
    if not isinstance(event, dict):
        raise HTTPException(400, "JSON no válido.")
    result = verification.handle_event(db, event)
    db.commit()
    log.info("didit: %s (%s)", result, event.get("status"))  # nunca el contenido: trae datos del documento
    return {"ok": True, "result": result}
