"""Pase de visita para el tecnico. Sin sesion: el token (que solo se abre una vez) es la llave. Siempre POST, nunca GET:
las vistas previas de WhatsApp y los robots solo hacen GET y no deben gastar el enlace."""
from datetime import datetime

from fastapi import APIRouter, Depends
from pydantic import BaseModel
from sqlalchemy.orm import Session

from ..db import get_db
from ..services import visit_pass as V

router = APIRouter(tags=["visit-pass"])


class KeyIn(BaseModel):
    key: str = ""


class StartIn(KeyIn):
    started_at: datetime | None = None  # la hora en que el tecnico toco "Iniciar", si lo hizo sin senal


@router.post("/visit-pass/{token}/claim")
def claim(token: str, db: Session = Depends(get_db)):
    return {"key": V.claim(db, token)}


@router.post("/visit-pass/{token}/view")
def view(token: str, body: KeyIn, db: Session = Depends(get_db)):
    return V.view(db, token, body.key)


class ArriveIn(KeyIn):
    lat: float | None = None
    lng: float | None = None
    accuracy: float | None = None  # metros, como lo reporta el telefono


@router.post("/visit-pass/{token}/arrive")
def arrive(token: str, body: ArriveIn, db: Session = Depends(get_db)):
    return V.arrive(db, token, body.key, body.lat, body.lng, body.accuracy)


class PinIn(KeyIn):
    pin: str = ""


@router.post("/visit-pass/{token}/pin")
def pin(token: str, body: PinIn, db: Session = Depends(get_db)):
    return V.check_pin(db, token, body.key, body.pin)


@router.post("/visit-pass/{token}/start")
def start(token: str, body: StartIn, db: Session = Depends(get_db)):
    return V.start(db, token, body.key, tapped_at=body.started_at)
