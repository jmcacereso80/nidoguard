import uuid

from fastapi import APIRouter, Depends
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..db import get_db
from ..models import Organization, TrustedProvider
from ..security import current_org
from ..services import trusted

router = APIRouter(tags=["tecnicos de confianza"])


class TrustedIn(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(max_length=30)
    is_whatsapp: bool = False
    asset_ids: list[str] = Field(default_factory=list, max_length=100)


class TrustedEdit(BaseModel):
    name: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=30)
    is_whatsapp: bool | None = None
    asset_ids: list[str] | None = Field(default=None, max_length=100)


@router.get("/trusted-providers")
def list_trusted(org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    rows = db.scalars(select(TrustedProvider).where(TrustedProvider.organization_id == org.id).order_by(TrustedProvider.created_at))
    return {"providers": [trusted.out(t) for t in rows], "max": trusted.MAX_PER_HOME}


@router.post("/trusted-providers", status_code=201)
def add_trusted(body: TrustedIn, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    return trusted.out(trusted.create(db, org, name=body.name, phone=body.phone, is_whatsapp=body.is_whatsapp, asset_ids=body.asset_ids))


@router.patch("/trusted-providers/{trusted_id}")
def edit_trusted(trusted_id: uuid.UUID, body: TrustedEdit, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    t = trusted.get(db, org, trusted_id)
    return trusted.out(trusted.update(db, org, t, body.model_dump(exclude_unset=True, exclude_none=True)))


@router.delete("/trusted-providers/{trusted_id}", status_code=204)
def remove_trusted(trusted_id: uuid.UUID, org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    trusted.delete(db, trusted.get(db, org, trusted_id))
