from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from ..config import get_settings
from ..db import get_db
from ..models import Organization, Purchase, User
from ..security import current_org, current_user
from ..services import billing, plans, stripe_client
from ..services.stripe_client import get_stripe

router = APIRouter(tags=["planes y creditos"])


class CreditsIn(BaseModel):
    quantity: int = Field(ge=plans.CREDIT_MIN, le=plans.CREDIT_MAX)
    method: str = Field(default="card", pattern="^(card|oxxo)$")


class PlanIn(BaseModel):
    plan: str = Field(pattern="^(plus|concierge)$")
    interval: str = Field(pattern="^(month|year)$")


class CancelIn(BaseModel):
    cancel: bool = True


def _urls(path_ok: str, path_cancel: str) -> tuple[str, str]:
    base = get_settings().app_url.rstrip("/")
    return f"{base}{path_ok}", f"{base}{path_cancel}"


def _customer(db: Session, org: Organization, user: User, stripe) -> str:
    org.stripe_customer_id = stripe.ensure_customer(org.name, user.email, str(org.id), org.stripe_customer_id)
    db.flush()
    return org.stripe_customer_id


@router.get("/billing/plans")
def catalog():
    return plans.catalog()


@router.get("/billing/summary")
def summary(org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    try:  # respaldo del webhook: abona las recargas que Stripe ya cobro aunque su aviso no haya llegado
        billing.reconcile_pending(db, org, get_stripe())
    except HTTPException:
        pass
    out = billing.summary(db, org)
    db.commit()  # el calculo del saldo puede registrar creditos vencidos
    return out


@router.post("/billing/gift", status_code=201)
def gift(user: User = Depends(current_user), org: Organization = Depends(current_org), db: Session = Depends(get_db)):
    n = billing.claim_gift(db, org, user)
    db.commit()
    return {"credits": n}


@router.post("/billing/credits/checkout", status_code=201)
def credits_checkout(body: CreditsIn, user: User = Depends(current_user), org: Organization = Depends(current_org), db: Session = Depends(get_db),
                     stripe=Depends(get_stripe)):
    plan = billing.plan_of(db, org)
    ok, cancel = _urls("/saldo/listo?cs={CHECKOUT_SESSION_ID}", "/saldo/recargar")
    meta = {"organization_id": str(org.id), "kind": "creditos", "quantity": str(body.quantity)}
    customer = _customer(db, org, user, stripe)
    total = plans.credits_total(plan, body.quantity)
    s = stripe.checkout_credits(customer, plan.credit_lookup, body.quantity, body.method, ok, cancel, meta, amount_cents=total * 100)
    p = Purchase(organization_id=org.id, created_by=user.id, kind="creditos", method=body.method, quantity=body.quantity, price_lookup_key=plan.credit_lookup,
                 amount_cents=total * 100, stripe_session_id=s["id"], stripe_payment_intent=s.get("payment_intent"))
    db.add(p)
    db.commit()
    return {"url": s["url"], "amount": total, "quantity": body.quantity}


@router.post("/billing/subscription/checkout", status_code=201)
def subscription_checkout(body: PlanIn, user: User = Depends(current_user), org: Organization = Depends(current_org), db: Session = Depends(get_db),
                          stripe=Depends(get_stripe)):
    target = plans.get(body.plan)
    lookup = target.lookup(body.interval)
    sub = billing.subscription_of(db, org)
    if sub and sub.status in ("activa", "pago_pendiente") and sub.stripe_subscription_id:
        if (sub.plan, sub.interval) == (body.plan, body.interval):
            raise HTTPException(409, "Ya tienes ese plan.")
        stripe.change_plan(sub.stripe_subscription_id, lookup)  # Stripe cobra solo la diferencia; el plan se actualiza con su aviso
        return {"changed": True, "url": None}
    ok, cancel = _urls("/saldo?plan=listo", "/plan")
    customer = _customer(db, org, user, stripe)
    s = stripe.checkout_plan(customer, lookup, ok, cancel, {"organization_id": str(org.id), "kind": "plan"})
    db.commit()
    return {"changed": False, "url": s["url"]}


@router.post("/billing/subscription/cancel")
def subscription_cancel(body: CancelIn, org: Organization = Depends(current_org), db: Session = Depends(get_db), stripe=Depends(get_stripe)):
    sub = billing.subscription_of(db, org)
    if not sub or not sub.stripe_subscription_id or sub.status == "cancelada":
        raise HTTPException(409, "No tienes un plan de pago activo.")
    stripe.set_cancel_at_period_end(sub.stripe_subscription_id, body.cancel)
    sub.cancel_at_period_end = body.cancel
    db.commit()
    return {"cancel_at_period_end": sub.cancel_at_period_end, "ends_at": sub.current_period_end.isoformat() if sub.current_period_end else None}


@router.post("/billing/portal")
def portal(org: Organization = Depends(current_org), stripe=Depends(get_stripe)):
    if not org.stripe_customer_id:
        raise HTTPException(409, "Todavía no tienes pagos registrados.")
    return {"url": stripe.portal(org.stripe_customer_id, get_settings().app_url.rstrip("/") + "/saldo")}


@router.post("/webhooks/stripe", include_in_schema=False)
async def stripe_webhook(request: Request, db: Session = Depends(get_db), stripe=Depends(get_stripe)):
    payload = await request.body()
    event = stripe_client.verify(payload, request.headers.get("stripe-signature"), get_settings().stripe_webhook_secret)
    billing.handle_event(db, event, stripe)
    db.commit()
    return {"ok": True}
