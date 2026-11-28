"""Pase de visita para el tecnico. Sin sesion: el token (que solo se abre una vez) es la llave. Siempre POST, nunca GET:
las vistas previas de WhatsApp y los robots solo hacen GET y no deben gastar el enlace."""
from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..services import visit_pass as V

router = APIRouter(tags=["visit-pass"])


class KeyIn(BaseModel):
    key: str = ""


@router.post("/visit-pass/{token}/claim")
def claim(token: str, db: Session = Depends(get_db)):
    return {"key": V.claim(db, token)}


@router.post("/visit-pass/{token}/view")
def view(token: str, body: KeyIn, db: Session = Depends(get_db)):
    return V.view(db, token, body.key)


@router.post("/visit-pass/{token}/start")
def start(token: str, body: KeyIn, db: Session = Depends(get_db)):
    return V.start(db, token, body.key)
