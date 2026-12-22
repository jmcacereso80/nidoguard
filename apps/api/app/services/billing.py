"""Planes, creditos y cobros. Una sola regla de oro: el saldo sale de los bloques (`credit_lots`) y cada cambio queda en el libro
(`credit_movements`). Un credito = una cotizacion recibida. Al pedir cotizaciones se apartan los creditos de la meta y, cuando la
busqueda termina, se devuelven los que no se usaron (tecnico que no contesto, cancelacion). Todo esto solo aplica con BILLING_ENFORCED=true.
Los correos de aqui nunca llevan costos de llamadas ni costos internos: solo lo que la persona compro o recibio."""
import hashlib
import logging
from datetime import datetime, timedelta, timezone

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from ..config import get_settings
from ..models import (CreditLot, CreditMovement, EquipmentAsset, Membership, Organization, Property, Purchase, ServiceQuote, ServiceRequest,
                      StripeEvent, Subscription, User)
from . import emails, plans

log = logging.getLogger("nidoguard.billing")
ACTIVE_STATUSES = ("buscando", "lista", "sin_respuesta", "sin_cita")  # solicitudes en curso (solo se muestran en el resumen de uso; el plan ya no limita cuantas puede haber)
SETTLED = ("lista", "sin_respuesta", "sin_cita", "agendada", "terminada", "cancelada")  # la busqueda ya termino
SUB_STATES = {"active": "activa", "trialing": "activa", "past_due": "pago_pendiente", "unpaid": "pago_pendiente", "canceled": "cancelada"}


def _now() -> datetime:
    return datetime.now(timezone.utc)


def enforced() -> bool:
    return get_settings().billing_enforced


def _add_months(d: datetime, months: int) -> datetime:
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    day = min(d.day, [31, 29 if year % 4 == 0 and (year % 100 or year % 400 == 0) else 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31][month - 1])
    return d.replace(year=year, month=month, day=day)


# ------------------------------------------------------------------ plan
def subscription_of(db: Session, org) -> Subscription | None:
    return db.scalar(select(Subscription).where(Subscription.organization_id == org.id))


def plan_of(db: Session, org) -> plans.Plan:
    sub = subscription_of(db, org)
    return plans.get(sub.plan) if sub and sub.status in ("activa", "pago_pendiente") else plans.get("free")


def usage(db: Session, org) -> dict:
    equipos = db.scalar(select(func.count()).select_from(EquipmentAsset).where(EquipmentAsset.organization_id == org.id)) or 0
    direcciones = db.scalar(select(func.count()).select_from(Property).where(Property.organization_id == org.id)) or 0
    activas = db.scalar(select(func.count()).select_from(ServiceRequest).where(ServiceRequest.organization_id == org.id,
                                                                              ServiceRequest.status.in_(ACTIVE_STATUSES))) or 0
    return {"equipos": equipos, "direcciones": direcciones, "solicitudes_activas": activas}


def check_limit(db: Session, org, what: str) -> None:
    """what: equipos | direcciones. Solo con BILLING_ENFORCED. Lanza 402 con un mensaje claro y a donde ir."""
    if not enforced():
        return
    p, u = plan_of(db, org), usage(db, org)
    limite = {"equipos": p.equipment, "direcciones": p.properties}[what]
    if u[what] >= limite:
        raise HTTPException(402, {"codigo": "limite_plan", "que": what, "limite": limite,
                                  "mensaje": f"Tu plan {p.name} incluye {limite} {what}. Para agregar más, cambia de plan."})


# ------------------------------------------------------------------ saldo
def expire_due(db: Session, org_id) -> None:
    for lot in db.scalars(select(CreditLot).where(CreditLot.organization_id == org_id, CreditLot.remaining > 0, CreditLot.expires_at <= _now())):
        db.add(CreditMovement(organization_id=org_id, lot_id=lot.id, kind="vencimiento", delta=-lot.remaining, note="Vencieron"))
        lot.remaining = 0


def _live_lots(db: Session, org_id) -> list[CreditLot]:
    return list(db.scalars(select(CreditLot).where(CreditLot.organization_id == org_id, CreditLot.remaining > 0, CreditLot.expires_at > _now())
                           .order_by(CreditLot.expires_at, CreditLot.created_at)))


def balance(db: Session, org) -> dict:
    expire_due(db, org.id)
    lots = _live_lots(db, org.id)
    por = {"compra": 0, "plan": 0, "regalo": 0, "ajuste": 0}
    for l in lots:
        por[l.source] = por.get(l.source, 0) + l.remaining
    nxt = min((l.expires_at for l in lots), default=None)
    return {"total": plans.a_creditos(sum(por.values())), "compra": plans.a_creditos(por["compra"]), "plan": plans.a_creditos(por["plan"]),
            "regalo": plans.a_creditos(por["regalo"]), "ajuste": plans.a_creditos(por["ajuste"]),
            "vence_primero": nxt.isoformat() if nxt else None}


def piezas_disponibles(db: Session, org) -> int:
    expire_due(db, org.id)
    return sum(l.remaining for l in _live_lots(db, org.id))


def grant(db: Session, org_id, source: str, amount: int, *, purchase=None, subscription=None, note: str | None = None,
          months: int = plans.CREDIT_VALID_MONTHS, piezas: bool = False) -> CreditLot | None:
    """`amount` va en creditos (0.5, 1, 3...); con piezas=True ya viene en piezas (devoluciones de lo que se cobro en piezas)."""
    amount = amount if piezas else plans.a_piezas(amount)
    if amount <= 0:
        return None
    lot = CreditLot(organization_id=org_id, source=source, amount=amount, remaining=amount, expires_at=_add_months(_now(), months),
                    purchase_id=purchase.id if purchase else None, subscription_id=subscription.id if subscription else None, note=note)
    db.add(lot)
    db.flush()
    db.add(CreditMovement(organization_id=org_id, lot_id=lot.id, kind="ingreso", delta=amount, note=note))
    return lot


def _net_used(db: Session, req_id) -> int:
    """Creditos que hoy cuesta una solicitud: usos menos devoluciones."""
    return -(db.scalar(select(func.coalesce(func.sum(CreditMovement.delta), 0)).where(CreditMovement.request_id == req_id)) or 0)


UNVERIFIED_NOTE = "Técnico sin verificar: crédito devuelto"


def _last_unverified_refund(db: Session, req_id):
    return db.scalar(select(func.max(CreditMovement.created_at)).where(CreditMovement.request_id == req_id, CreditMovement.kind == "devolucion",
                                                                      CreditMovement.note == UNVERIFIED_NOTE))


def _received(db: Session, req_id) -> int:
    """Cotizaciones recibidas. Cuentan aunque el tecnico despues no pueda ir: el credito paga la cotizacion, no la visita.
    Salvo las de antes de una devolucion por tecnico sin verificar: esas ya se devolvieron y no vuelven a contar."""
    q = select(func.count()).select_from(ServiceQuote).where(ServiceQuote.request_id == req_id)
    last = _last_unverified_refund(db, req_id)
    if last is not None:
        q = q.where(ServiceQuote.created_at > last)
    return db.scalar(q) or 0


def refund_unverified(db: Session, req: ServiceRequest) -> int:
    """El tecnico no dio su WhatsApp o no pudo verificarse: la cita cae por algo que la persona no controla. Si ya no le quedan
    cotizaciones que elegir, se le devuelven los creditos de la solicitud para que busque con otros tecnicos. Devuelve cuantos."""
    if not enforced() or req.route != "tecnico":
        return 0
    if db.scalar(select(func.count()).select_from(ServiceQuote).where(ServiceQuote.request_id == req.id, ServiceQuote.declined.is_(False))):
        return 0  # todavia puede elegir a otro tecnico de los que cotizaron: no hace falta devolver nada
    net = _net_used(db, req.id)
    if net <= 0:
        return 0
    back = net
    usos = list(db.scalars(select(CreditMovement).where(CreditMovement.request_id == req.id, CreditMovement.kind == "uso").order_by(CreditMovement.created_at.desc())))
    for m in usos:
        if back <= 0:
            break
        give = min(-m.delta, back)
        lot = db.get(CreditLot, m.lot_id)
        if lot.expires_at <= _now():  # el bloque ya vencio: lo devuelto se guarda 30 dias para que se alcance a usar
            lot = CreditLot(organization_id=req.organization_id, source="ajuste", amount=give, remaining=give, expires_at=_add_months(_now(), 1), note="Devolución")
            db.add(lot)
            db.flush()
        else:
            lot.remaining += give
        db.add(CreditMovement(organization_id=req.organization_id, lot_id=lot.id, request_id=req.id, kind="devolucion", delta=give, note=UNVERIFIED_NOTE))
        back -= give
    return plans.a_creditos(net - back)  # en creditos


def unverified_refund_pending(db: Session, req: ServiceRequest) -> bool:
    """True si la ultima devolucion por tecnico sin verificar sigue vigente (la persona aun no volvio a buscar)."""
    last = _last_unverified_refund(db, req.id)
    if last is None:
        return False
    return not db.scalar(select(CreditMovement.id).where(CreditMovement.request_id == req.id, CreditMovement.kind == "uso", CreditMovement.created_at > last).limit(1))


def solo_regalo(db: Session, req: ServiceRequest) -> bool:
    """True si la solicitud se pago solo con el regalo (plan Free sin saldo comprado): esa va solo por WhatsApp, que cuesta
    casi nada. Con creditos comprados o de un plan tambien se llama. Sin cobro activo o con la ruta del fabricante: False."""
    if not enforced() or req.route != "tecnico":
        return False
    fuentes = set(db.scalars(select(CreditLot.source).join(CreditMovement, CreditMovement.lot_id == CreditLot.id)
                             .where(CreditMovement.request_id == req.id, CreditMovement.kind == "uso")))
    return bool(fuentes) and fuentes == {"regalo"}


def hold_to_target(db: Session, org, req: ServiceRequest) -> None:
    """Aparta los creditos de la meta de cotizaciones. Con la ruta del fabricante no se gasta nada."""
    if not enforced() or req.route != "tecnico":
        return
    # Sin tope por plan ni de solicitudes activas: mientras haya creditos con que pagarlo, se puede pedir cualquier servicio.
    need = plans.service_cost(req.target_quotes) * plans.PIEZAS - _net_used(db, req.id)
    if need <= 0:
        return
    expire_due(db, org.id)
    lots = _live_lots(db, org.id)
    saldo = sum(l.remaining for l in lots)
    if saldo < need:
        _sin_saldo(saldo, need)
    for lot in lots:
        if need <= 0:
            break
        take = min(lot.remaining, need)
        lot.remaining -= take
        need -= take
        db.add(CreditMovement(organization_id=org.id, lot_id=lot.id, request_id=req.id, kind="uso", delta=-take, note="Servicio de cotizaciones"))


def _sin_saldo(saldo: int, need: int):
    """402 con lo que falta, en creditos (se muestran con medios: 0.5, 1.5...)."""
    faltan = plans.a_creditos(need - saldo)
    raise HTTPException(402, {"codigo": "creditos_insuficientes", "saldo": plans.a_creditos(saldo), "faltan": faltan, "minimo_recarga": plans.CREDIT_MIN,
                              "mensaje": f"Te {'falta' if faltan == 1 else 'faltan'} {faltan} {'crédito' if faltan == 1 else 'créditos'} para esto."})


def _charge_late(db: Session, req: ServiceRequest, n: int) -> None:
    """Cobra las cotizaciones tardias con el saldo que haya. Si ya no hay saldo no se pide nada: la cotizacion se queda gratis."""
    expire_due(db, req.organization_id)
    for lot in _live_lots(db, req.organization_id):
        if n <= 0:
            break
        take = min(lot.remaining, n)
        lot.remaining -= take
        n -= take
        db.add(CreditMovement(organization_id=req.organization_id, lot_id=lot.id, request_id=req.id, kind="uso", delta=-take, note="Cotización que llegó tarde"))


def settle(db: Session, req: ServiceRequest) -> int:
    """Cuando la busqueda termina, devuelve los creditos de las cotizaciones que no llegaron. Se puede llamar muchas veces."""
    if not enforced() or req.route != "tecnico" or req.status not in SETTLED:
        return 0
    net = _net_used(db, req.id)
    # El servicio se cobra completo si llego al menos una cotizacion; si no llego ninguna, se devuelve todo.
    cobra = plans.service_cost(req.target_quotes) * plans.PIEZAS if _received(db, req.id) > 0 else 0
    refund = net - cobra
    if refund < 0:  # llego una cotizacion tarde, cuando ya se habia devuelto el servicio: se cobra ahora si hay saldo
        _charge_late(db, req, -refund)
        return 0
    if refund == 0:
        return 0
    usos = list(db.scalars(select(CreditMovement).where(CreditMovement.request_id == req.id, CreditMovement.kind == "uso").order_by(CreditMovement.created_at.desc())))
    back = refund
    for m in usos:
        if back <= 0:
            break
        give = min(-m.delta, back)
        lot = db.get(CreditLot, m.lot_id)
        if lot.expires_at <= _now():  # el bloque ya vencio: la devolucion se guarda 30 dias para que se alcance a usar
            lot = grant(db, req.organization_id, "ajuste", give, note="Devolución", months=1, piezas=True)
        else:
            lot.remaining += give
            db.add(CreditMovement(organization_id=req.organization_id, lot_id=lot.id, request_id=req.id, kind="devolucion", delta=give, note="Servicio sin cotizaciones"))
        back -= give
    emails.queue(db, "creditos_devueltos", f"devolucion:{req.id}:{net}", user_id=req.created_by,
                 context={"rid": str(req.id), "equipo": req.equipment_label or "tu equipo", "n": plans.a_creditos(refund)})
    return plans.a_creditos(refund)  # en creditos


# ------------------------------------------------------------------ regalo
def claim_gift(db: Session, org, user: User) -> int:
    """Una cotizacion de regalo por persona (por telefono). Va solo por WhatsApp (ver solo_regalo)."""
    if not user.phone_e164:
        raise HTTPException(422, {"codigo": "falta_telefono", "mensaje": "Agrega tu teléfono para recibir tu regalo."})
    marca = "regalo:" + hashlib.sha256(user.phone_e164.encode()).hexdigest()[:20]
    if db.scalar(select(CreditLot.id).where(CreditLot.note == marca)):
        raise HTTPException(409, {"codigo": "regalo_usado", "mensaje": "Ese teléfono ya recibió su regalo."})
    grant(db, org.id, "regalo", 1, note=marca)
    return 2  # citas por WhatsApp que alcanzan con 1 credito de regalo (0.5 cada una)


# ------------------------------------------------------------------ compras
def owner_user_id(db: Session, org_id):
    return db.scalar(select(Membership.user_id).where(Membership.organization_id == org_id).order_by(Membership.created_at))


def _purchase_by(db: Session, **kw) -> Purchase | None:
    return db.scalar(select(Purchase).filter_by(**kw))


def fulfill_credits(db: Session, p: Purchase) -> None:
    if p.status == "pagada" or p.kind != "creditos":
        return
    p.status, p.paid_at = "pagada", _now()
    db.flush()
    grant(db, p.organization_id, "compra", p.quantity or 0, purchase=p, note="Recarga")
    uid = p.created_by or owner_user_id(db, p.organization_id)
    emails.queue(db, "recarga_lista", f"recarga:{p.id}", user_id=uid, context={"n": p.quantity, "total": balance(db, db.get(Organization, p.organization_id))["total"]})
    emails.queue(db, "comprobante", f"comprobante:{p.id}", user_id=uid,
                 context={"concepto": f"Recarga de {p.quantity} créditos", "monto": (p.amount_cents or 0) / 100, "referencia": f"NG-{str(p.id)[:8].upper()}"})


def _org_for(db: Session, obj: dict) -> Organization | None:
    oid = (obj.get("metadata") or {}).get("organization_id")
    org = db.get(Organization, oid) if oid else None
    if not org and obj.get("customer"):
        org = db.scalar(select(Organization).where(Organization.stripe_customer_id == obj["customer"]))
    return org


def on_checkout_session(db: Session, session: dict, stripe, event: str) -> None:
    p = _purchase_by(db, stripe_session_id=session.get("id"))
    if session.get("mode") != "payment" or not p:
        return
    pi = session.get("payment_intent")
    if pi:
        p.stripe_payment_intent = pi
    if event == "checkout.session.expired":
        if p.status == "pendiente":
            p.status = "vencida"
        return
    if event == "checkout.session.async_payment_failed":
        p.status = "fallida"
        emails.queue(db, "pago_fallido", f"fallo:{p.id}", user_id=p.created_by or owner_user_id(db, p.organization_id), context={"concepto": f"Recarga de {p.quantity} créditos"})
        return
    if session.get("payment_status") == "paid":
        fulfill_credits(db, p)
    elif p.method == "oxxo" and pi and not p.voucher_url:  # ficha de OXXO: ya se genero, falta que la persona pague
        d = ((stripe.payment_intent(pi).get("next_action") or {}).get("oxxo_display_details") or {})
        p.voucher_url = d.get("hosted_voucher_url")
        if d.get("expires_after"):
            p.expires_at = datetime.fromtimestamp(int(d["expires_after"]), timezone.utc)
        emails.queue(db, "recarga_oxxo", f"oxxo:{p.id}", user_id=p.created_by or owner_user_id(db, p.organization_id),
                     context={"n": p.quantity, "ficha": p.voucher_url, "vence": p.expires_at.isoformat() if p.expires_at else None})


_REVISADAS: dict = {}  # compra -> ultima vez que se le pregunto a Stripe (para no preguntar en cada pantalla)


def reconcile_pending(db: Session, org: Organization, stripe, min_gap: int = 20) -> int:
    """Respaldo del aviso de Stripe: pregunta por las recargas pendientes y abona las que ya estan pagadas.
    Es seguro repetirlo (fulfill_credits no duplica) y nunca rompe la pantalla si Stripe no responde."""
    desde = _now() - timedelta(days=4)
    pend = list(db.scalars(select(Purchase).where(Purchase.organization_id == org.id, Purchase.kind == "creditos", Purchase.status == "pendiente",
                                                  Purchase.stripe_session_id.is_not(None), Purchase.created_at >= desde)))
    hecho, ahora = 0, _now().timestamp()
    for p in pend:
        if ahora - _REVISADAS.get(p.id, 0) < min_gap:
            continue
        _REVISADAS[p.id] = ahora
        try:
            ses = stripe.checkout_session(p.stripe_session_id)
            if ses.get("status") == "complete":
                on_checkout_session(db, {**ses, "id": p.stripe_session_id}, stripe, "checkout.session.completed")
            elif ses.get("status") == "expired":
                on_checkout_session(db, {**ses, "id": p.stripe_session_id}, stripe, "checkout.session.expired")
            if p.status != "pendiente":
                hecho += 1
                log.info("Compra %s conciliada con Stripe: %s", p.id, p.status)
        except Exception:  # noqa: BLE001 - un fallo de Stripe no debe tumbar el saldo
            log.warning("No se pudo conciliar la compra %s con Stripe", p.id, exc_info=True)
    return hecho


# ------------------------------------------------------------------ suscripciones
def _period(sub: dict) -> tuple[datetime | None, datetime | None]:
    item = ((sub.get("items") or {}).get("data") or [{}])[0]
    ini = sub.get("current_period_start") or item.get("current_period_start")
    fin = sub.get("current_period_end") or item.get("current_period_end")
    f = lambda t: datetime.fromtimestamp(int(t), timezone.utc) if t else None  # noqa: E731
    return f(ini), f(fin)


def on_subscription(db: Session, s: dict, event: str) -> Subscription | None:
    org = _org_for(db, s)
    if not org:
        log.warning("Suscripcion de Stripe sin hogar conocido")
        return None
    item = ((s.get("items") or {}).get("data") or [{}])[0]
    found = plans.by_lookup((item.get("price") or {}).get("lookup_key"))
    sub = subscription_of(db, org)
    status = "cancelada" if event == "customer.subscription.deleted" else SUB_STATES.get(s.get("status"))
    if status is None:  # incomplete, incomplete_expired, paused: todavia no hay plan
        return sub
    if not found and not sub:
        return None
    if not sub:
        sub = Subscription(organization_id=org.id, plan=found[0].code, interval=found[1], status=status)
        db.add(sub)
    if found:
        sub.plan, sub.interval, sub.price_lookup_key = found[0].code, found[1], item["price"]["lookup_key"]
    sub.status, sub.stripe_subscription_id = status, s.get("id")
    sub.cancel_at_period_end = bool(s.get("cancel_at_period_end"))
    sub.current_period_start, sub.current_period_end = _period(s)
    db.flush()
    if status == "pago_pendiente":
        emails.queue(db, "pago_fallido", f"fallo_plan:{sub.id}:{sub.current_period_end}", user_id=owner_user_id(db, org.id),
                     context={"concepto": f"Tu plan {plans.get(sub.plan).name}"})
    return sub


def on_invoice_paid(db: Session, inv: dict) -> None:
    sub_id = inv.get("subscription") or (((inv.get("parent") or {}).get("subscription_details") or {}).get("subscription"))
    sub = db.scalar(select(Subscription).where(Subscription.stripe_subscription_id == sub_id)) if sub_id else None
    if not sub or not inv.get("id") or _purchase_by(db, stripe_invoice_id=inv["id"]):
        return
    reason = inv.get("billing_reason")
    p = Purchase(organization_id=sub.organization_id, kind="plan", status="pagada", price_lookup_key=sub.price_lookup_key, method="card",
                 amount_cents=inv.get("amount_paid"), currency=inv.get("currency") or "mxn", stripe_invoice_id=inv["id"], paid_at=_now())
    db.add(p)
    db.flush()
    plan = plans.get(sub.plan)
    uid = owner_user_id(db, sub.organization_id)
    if reason in ("subscription_create", "subscription_cycle"):
        sub.invoices_paid += 1
        n = plan.credits_per_year if sub.interval == "year" else plans.monthly_grant(plan, sub.invoices_paid)
        grant(db, sub.organization_id, "plan", n, subscription=sub, note=f"Incluidos en tu plan {plan.name}")
        if reason == "subscription_create":
            emails.queue(db, "plan_activo", f"plan:{sub.id}", user_id=uid, context={"plan": plan.name, "intervalo": sub.interval, "n": n,
                                                                                    "renueva": sub.current_period_end.isoformat() if sub.current_period_end else None})
    emails.queue(db, "comprobante", f"comprobante:{p.id}", user_id=uid,
                 context={"concepto": f"Plan {plan.name}, {'anual' if sub.interval == 'year' else 'mensual'}", "monto": (inv.get("amount_paid") or 0) / 100,
                          "referencia": f"NG-{str(p.id)[:8].upper()}"})


# ------------------------------------------------------------------ avisos de Stripe
def handle_event(db: Session, event: dict, stripe) -> bool:
    """Procesa un aviso una sola vez. Devuelve False si ya estaba procesado."""
    eid, typ, obj = event.get("id"), event.get("type", ""), (event.get("data") or {}).get("object") or {}
    if not eid or db.get(StripeEvent, eid):
        return False
    try:
        db.add(StripeEvent(id=eid, type=typ))
        db.flush()
    except IntegrityError:
        db.rollback()
        return False
    if typ.startswith("checkout.session."):
        on_checkout_session(db, obj, stripe, typ)
    elif typ.startswith("customer.subscription."):
        on_subscription(db, obj, typ)
    elif typ == "invoice.paid":
        on_invoice_paid(db, obj)
    elif typ == "invoice.payment_failed":
        sub_id = obj.get("subscription")
        sub = db.scalar(select(Subscription).where(Subscription.stripe_subscription_id == sub_id)) if sub_id else None
        if sub and sub.status == "activa":
            sub.status = "pago_pendiente"
            emails.queue(db, "pago_fallido", f"fallo_plan:{sub.id}:{eid}", user_id=owner_user_id(db, sub.organization_id), context={"concepto": f"Tu plan {plans.get(sub.plan).name}"})
    return True


# ------------------------------------------------------------------ lo que ve la app
def summary(db: Session, org) -> dict:
    sub, p = subscription_of(db, org), plan_of(db, org)
    u, b = usage(db, org), balance(db, org)
    movs = db.scalars(select(CreditMovement).where(CreditMovement.organization_id == org.id).order_by(CreditMovement.created_at.desc()).limit(30))
    pend = db.scalars(select(Purchase).where(Purchase.organization_id == org.id, Purchase.kind == "creditos", Purchase.status == "pendiente",
                                                Purchase.method == "oxxo", Purchase.voucher_url.is_not(None)).order_by(Purchase.created_at.desc()))
    return {"plan": {"code": p.code, "name": p.name, "interval": sub.interval if sub and p.code != "free" else None,
                     "status": sub.status if sub else "activa", "renews_at": sub.current_period_end.isoformat() if sub and sub.current_period_end else None,
                     "cancel_at_period_end": bool(sub and sub.cancel_at_period_end)},
            "limits": {"equipos": p.equipment, "direcciones": p.properties, "creditos_por_ano": p.credits_per_year},
            "usage": u, "credit_price": p.credit_price, "credit_bundles": plans.bundles_of(p), "balance": b,
            "movements": [{"kind": m.kind, "delta": plans.a_creditos(m.delta), "note": m.note, "at": m.created_at.isoformat(),
                           "request_id": str(m.request_id) if m.request_id else None} for m in movs],
            "pending_oxxo": [{"quantity": x.quantity, "voucher_url": x.voucher_url, "expires_at": x.expires_at.isoformat() if x.expires_at else None} for x in pend],
            "enforced": enforced()}


# ------------------------------------------------------------------ encargos de Porfa (medios creditos)
def _neto_encargo(db: Session, encargo_id) -> int:
    """Piezas que hoy cuesta un encargo: usos menos devoluciones."""
    return -(db.scalar(select(func.coalesce(func.sum(CreditMovement.delta), 0)).where(CreditMovement.encargo_id == encargo_id)) or 0)


def cobrar_encargo(db: Session, org, e, piezas: int, nota: str, *, unico: str | None = None) -> bool:
    """Cobra `piezas` del saldo por un encargo. 402 si no alcanza. `unico`: si ya hay un cobro con esa nota para este encargo, no cobra otra vez."""
    if not enforced() or piezas <= 0:
        return False
    if unico and db.scalar(select(CreditMovement.id).where(CreditMovement.encargo_id == e.id, CreditMovement.kind == "uso", CreditMovement.note == unico).limit(1)):
        return False
    _gastar(db, org, piezas, nota, e.id)
    e.creditos = _neto_encargo(db, e.id)
    return True


def _gastar(db: Session, org, piezas: int, nota: str, encargo_id=None) -> None:
    expire_due(db, org.id)
    lots = _live_lots(db, org.id)
    saldo = sum(l.remaining for l in lots)
    if saldo < piezas:
        _sin_saldo(saldo, piezas)
    need = piezas
    for lot in lots:
        if need <= 0:
            break
        take = min(lot.remaining, need)
        lot.remaining -= take
        need -= take
        db.add(CreditMovement(organization_id=org.id, lot_id=lot.id, encargo_id=encargo_id, kind="uso", delta=-take, note=nota))


def cobrar_busqueda_numero(db: Session, org, nombre: str) -> None:
    """Buscar el numero de un negocio para un contacto: 0.5 credito. Se llama solo cuando la busqueda encontro algo."""
    if enforced():
        _gastar(db, org, plans.COSTO_BUSQUEDA, f"{NOTA_BUSQUEDA}: {nombre.strip()[:80]}")


def asegurar_cobro_encargo(db: Session, org, e) -> None:
    """El encargo se paga por el canal por donde se le habla al negocio: 0.5 credito por WhatsApp, 1 por llamada. Una sola vez por intento (si se devolvio, vuelve a cobrar)."""
    if not enforced() or not e.destino_canal:
        return
    falta = plans.costo_encargo(e.destino_canal) - sum(-m.delta for m in db.scalars(select(CreditMovement).where(
        CreditMovement.encargo_id == e.id, CreditMovement.note.in_((NOTA_ENCARGO, NOTA_ENCARGO_DEV)))))
    if falta > 0:
        cobrar_encargo(db, org, e, falta, NOTA_ENCARGO)


NOTA_ENCARGO = "Encargo de Porfa"
NOTA_ENCARGO_DEV = "Encargo de Porfa: devuelto"
NOTA_BUSQUEDA = "Búsqueda de número"


def devolver_encargo(db: Session, e, nota: str = NOTA_ENCARGO_DEV) -> int:
    """Devuelve lo que se cobro por el encargo (no la busqueda del numero, que ya se hizo). Piezas devueltas."""
    if not enforced():
        return 0
    usos = list(db.scalars(select(CreditMovement).where(CreditMovement.encargo_id == e.id, CreditMovement.kind == "uso", CreditMovement.note == NOTA_ENCARGO)))
    ya = sum(m.delta for m in db.scalars(select(CreditMovement).where(CreditMovement.encargo_id == e.id, CreditMovement.kind == "devolucion", CreditMovement.note == nota)))
    back = sum(-m.delta for m in usos) - ya
    total = max(0, back)
    for m in usos:
        if back <= 0:
            break
        give = min(-m.delta, back)
        lot = db.get(CreditLot, m.lot_id)
        if lot.expires_at <= _now():
            grant(db, e.organization_id, "ajuste", give, note="Devolución", months=1, piezas=True)
        else:
            lot.remaining += give
            db.add(CreditMovement(organization_id=e.organization_id, lot_id=lot.id, encargo_id=e.id, kind="devolucion", delta=give, note=nota))
        back -= give
    e.creditos = _neto_encargo(db, e.id)
    return total
