"""Tecnicos de confianza: los que la persona ya conoce. Se les pide cotizacion directo, sin verificarlos y sin buscar a otros."""
import uuid

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..models import EquipmentAsset, ServiceProvider, TrustedProvider
from .providers import to_e164_mx

MAX_PER_HOME = 10
SOURCE = "confianza"


def is_trusted_provider(p: ServiceProvider | None) -> bool:
    """Tecnico que la persona trajo: no se verifica su identidad ni se le pide selfie al llegar."""
    return bool(p is not None and p.source == SOURCE)


def _clean_assets(db: Session, org_id, asset_ids) -> list[str]:
    ids = []
    for a in asset_ids or []:
        try:
            ids.append(uuid.UUID(str(a)))
        except ValueError:
            raise HTTPException(422, "Uno de los equipos no es válido.")
    if not ids:
        return []
    found = set(db.scalars(select(EquipmentAsset.id).where(EquipmentAsset.organization_id == org_id, EquipmentAsset.id.in_(ids))))
    if len(found) != len(set(ids)):
        raise HTTPException(404, "No encontramos alguno de los equipos.")
    return [str(i) for i in dict.fromkeys(ids)]


def _sync_provider(p: ServiceProvider, name: str, phone: str, is_whatsapp: bool) -> None:
    p.name, p.phone_e164, p.status, p.do_not_call = name, phone, "activo", False
    if is_whatsapp:
        p.whatsapp_e164, p.whatsapp_source_url = phone, "indicado por la persona (técnico de confianza)"
    else:
        p.whatsapp_e164, p.whatsapp_source_url = None, None


def create(db: Session, org, *, name: str, phone: str, is_whatsapp: bool, asset_ids) -> TrustedProvider:
    name = (name or "").strip()
    if len(name) < 2:
        raise HTTPException(422, "Escribe el nombre de tu técnico.")
    e164 = to_e164_mx(phone)
    if not e164:
        raise HTTPException(422, "Escribe el teléfono a 10 dígitos, con lada.")
    rows = list(db.scalars(select(TrustedProvider).where(TrustedProvider.organization_id == org.id)))
    if len(rows) >= MAX_PER_HOME:
        raise HTTPException(409, f"Puedes guardar hasta {MAX_PER_HOME} técnicos de confianza.")
    if any(t.phone_e164 == e164 for t in rows):
        raise HTTPException(409, "Ya tienes a un técnico con ese teléfono.")
    assets = _clean_assets(db, org.id, asset_ids)
    p = ServiceProvider(source=SOURCE, source_id=f"{SOURCE}:{org.id}:{e164}", name=name, specialties=[])
    _sync_provider(p, name, e164, is_whatsapp)
    db.add(p)
    db.flush()
    t = TrustedProvider(organization_id=org.id, provider_id=p.id, name=name, phone_e164=e164, is_whatsapp=is_whatsapp, asset_ids=assets)
    db.add(t)
    db.commit()
    return t


def get(db: Session, org, trusted_id) -> TrustedProvider:
    t = db.scalar(select(TrustedProvider).where(TrustedProvider.id == trusted_id, TrustedProvider.organization_id == org.id))
    if not t:
        raise HTTPException(404, "No encontramos a ese técnico.")
    return t


def update(db: Session, org, t: TrustedProvider, changes: dict) -> TrustedProvider:
    name = (changes.get("name", t.name) or "").strip()
    if len(name) < 2:
        raise HTTPException(422, "Escribe el nombre de tu técnico.")
    phone = t.phone_e164
    if "phone" in changes:
        phone = to_e164_mx(changes["phone"])
        if not phone:
            raise HTTPException(422, "Escribe el teléfono a 10 dígitos, con lada.")
        if phone != t.phone_e164 and db.scalar(select(TrustedProvider.id).where(TrustedProvider.organization_id == org.id, TrustedProvider.phone_e164 == phone)):
            raise HTTPException(409, "Ya tienes a un técnico con ese teléfono.")
    is_wa = bool(changes.get("is_whatsapp", t.is_whatsapp))
    if "asset_ids" in changes:
        t.asset_ids = _clean_assets(db, org.id, changes["asset_ids"])
    t.name, t.phone_e164, t.is_whatsapp = name, phone, is_wa
    _sync_provider(db.get(ServiceProvider, t.provider_id), name, phone, is_wa)
    db.commit()
    return t


def delete(db: Session, t: TrustedProvider) -> None:
    p = db.get(ServiceProvider, t.provider_id)
    if p is not None:
        p.status = "descartado"  # puede tener citas pasadas: la fila se queda, pero nadie vuelve a llamarlo
    db.delete(t)
    db.commit()


def handles(t: TrustedProvider, asset_id) -> bool:
    """Atiende este equipo (sin equipos marcados = todos)."""
    return not t.asset_ids or (asset_id is not None and str(asset_id) in t.asset_ids)


def out(t: TrustedProvider) -> dict:
    return {"id": str(t.id), "name": t.name, "phone": t.phone_e164[-10:], "is_whatsapp": t.is_whatsapp, "asset_ids": list(t.asset_ids or [])}
