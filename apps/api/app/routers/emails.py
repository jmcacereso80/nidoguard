"""Preferencias de avisos por correo y baja con un toque (enlace firmado de cada correo opcional; tambien sirve para List-Unsubscribe)."""
import uuid

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import User
from ..security import current_user
from ..services import emails

router = APIRouter(tags=["correos"])
LABELS = {"recordatorios": "recordatorios de cuidados y garantías", "comercial": "novedades y ofertas"}


class PrefsIn(BaseModel):
    recordatorios: bool | None = None
    comercial: bool | None = None


def _out(p) -> dict:
    return {"recordatorios": p.recordatorios, "comercial": p.comercial}


@router.get("/me/email-preferences")
def get_prefs(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return _out(emails.prefs(db, user.id))


@router.put("/me/email-preferences")
def put_prefs(body: PrefsIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    p = emails.set_prefs(db, user.id, body.recordatorios, body.comercial)
    db.commit()
    return _out(p)


def _read(token: str) -> tuple[uuid.UUID, str]:
    r = emails.read_unsubscribe_token(token)
    if not r:
        raise HTTPException(404, "Este enlace no es válido.")
    return uuid.UUID(r[0]), r[1]


@router.get("/email/baja/{token}")
def baja_info(token: str):
    """No cambia nada: los vistas previas y los antivirus abren los enlaces; la baja solo se aplica con POST."""
    _, cat = _read(token)
    return {"category": cat, "label": LABELS[cat]}


@router.post("/email/baja/{token}")
def baja(token: str, db: Session = Depends(get_db)):
    uid, cat = _read(token)
    if db.get(User, uid) is None:
        raise HTTPException(404, "Este enlace no es válido.")
    emails.set_prefs(db, uid, **{cat: False})
    db.commit()
    return {"ok": True, "category": cat, "label": LABELS[cat]}
