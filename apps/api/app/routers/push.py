from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import PushSubscription, User
from ..security import current_user
from ..services import push

router = APIRouter(tags=["notificaciones"])


class Keys(BaseModel):
    p256dh: str = Field(min_length=10, max_length=200)
    auth: str = Field(min_length=5, max_length=100)


class SubIn(BaseModel):
    endpoint: str = Field(min_length=20, max_length=2000, pattern=r"^https://")
    keys: Keys


class EndpointIn(BaseModel):
    endpoint: str


@router.get("/push/config")
def config():
    """La llave publica que necesita el navegador para suscribirse. No es secreta."""
    return {"enabled": push.configured(), "public_key": push.public_key()}


@router.get("/push/status")
def status(user: User = Depends(current_user), db: Session = Depends(get_db)):
    n = len(list(db.scalars(select(PushSubscription.id).where(PushSubscription.user_id == user.id))))
    return {"enabled": push.configured(), "subscribed": n > 0, "devices": n}


@router.post("/push/subscribe", status_code=201)
def subscribe(body: SubIn, request: Request, user: User = Depends(current_user), db: Session = Depends(get_db)):
    if not push.configured():
        raise HTTPException(503, "Las notificaciones todavía no están disponibles.")
    row = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint))
    if row is None:
        row = PushSubscription(user_id=user.id, endpoint=body.endpoint, p256dh=body.keys.p256dh, auth=body.keys.auth)
        db.add(row)
    row.user_id, row.p256dh, row.auth = user.id, body.keys.p256dh, body.keys.auth  # el mismo navegador puede cambiar de persona
    row.user_agent = (request.headers.get("user-agent") or "")[:300]
    db.commit()
    return {"subscribed": True}


@router.post("/push/unsubscribe")
def unsubscribe(body: EndpointIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    row = db.scalar(select(PushSubscription).where(PushSubscription.endpoint == body.endpoint, PushSubscription.user_id == user.id))
    if row:
        db.delete(row)
        db.commit()
    return {"subscribed": False}
