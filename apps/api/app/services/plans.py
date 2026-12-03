"""Planes y precios v1 (docs/PLANES_Y_PRECIOS.md). Precios en MXN con IVA incluido; en Stripe van en centavos.
Los `lookup_key` son los mismos que crea `admin/stripe_ofertas.py`: asi el codigo nunca guarda ids de Stripe."""
from dataclasses import dataclass

CREDIT_MIN = 3  # recarga minima
CREDIT_MAX = 50  # maxima por compra
CREDIT_VALID_MONTHS = 12  # los creditos (comprados o incluidos) duran 12 meses; confirmar con abogado


@dataclass(frozen=True)
class Plan:
    code: str  # free | plus | concierge
    name: str
    equipment: int
    properties: int
    credits_per_year: int  # incluidos en el plan
    credit_price: int  # MXN por credito extra
    annual: int  # MXN, 0 si no se vende
    monthly: int

    @property
    def credit_lookup(self) -> str:
        return f"nidoguard_credito_{self.code}"

    def lookup(self, interval: str) -> str | None:
        if self.code == "free":
            return None
        return f"nidoguard_{self.code}_{'anual' if interval == 'year' else 'mensual'}"


PLANS = {
    "free": Plan("free", "Free", 3, 1, 0, 35, 0, 0),
    "plus": Plan("plus", "Plus", 20, 3, 6, 32, 249, 32),
    "concierge": Plan("concierge", "Concierge", 50, 5, 15, 30, 795, 99),
}
INTERVALS = ("month", "year")


def service_cost(target: int) -> int:
    """Creditos que cuesta un servicio segun cuantas cotizaciones pide la persona: 1 cotizacion = 1 credito,
    hasta 3 = 2 creditos, hasta 5 = 3 creditos. Igual en todos los planes: lo que cambia es el precio del credito."""
    return 1 if target <= 1 else 2 if target <= 3 else 3


# Precio de Free por grupo de creditos: 1 = $35, 2 = $69, 3 = $98. En Plus y Concierge el credito ya es mas barato (32 y 30) y se cobra por unidad.
FREE_BUNDLES = {3: 98, 2: 69}


def credits_total(plan: "Plan", n: int) -> int:
    """MXN que cuesta una recarga de n creditos. Free: grupos de 3 a $98 y lo que sobre (1 = $35, 2 = $69)."""
    if plan.code != "free":
        return n * plan.credit_price
    total, resto = 0, n
    for size in sorted(FREE_BUNDLES, reverse=True):
        total += (resto // size) * FREE_BUNDLES[size]
        resto %= size
    return total + resto * plan.credit_price


def get(code: str | None) -> Plan:
    return PLANS.get(code or "free", PLANS["free"])


def by_lookup(lookup_key: str | None) -> tuple[Plan, str] | None:
    """('plus', 'year') a partir de 'nidoguard_plus_anual'."""
    for p in PLANS.values():
        for iv in INTERVALS:
            if p.lookup(iv) and p.lookup(iv) == lookup_key:
                return p, iv
    return None


def monthly_grant(plan: Plan, nth_invoice: int) -> int:
    """Creditos incluidos en la factura numero `nth_invoice` (1, 2, 3...) de un plan mensual: se reparten parejos en el ano
    y se acumulan con decimales (Plus 0.5 al mes, Concierge 1.25), asi que algunos meses no traen y otros traen uno o dos."""
    per_month = plan.credits_per_year / 12
    return int(per_month * nth_invoice + 1e-9) - int(per_month * (nth_invoice - 1) + 1e-9)


def bundles_of(plan: "Plan") -> dict | None:
    return {str(k): v for k, v in FREE_BUNDLES.items()} if plan.code == "free" else None


def catalog() -> dict:
    return {"credit_min": CREDIT_MIN, "credit_max": CREDIT_MAX, "credit_valid_months": CREDIT_VALID_MONTHS,
            "plans": [{"code": p.code, "name": p.name, "equipment": p.equipment, "properties": p.properties,
                       "credits_per_year": p.credits_per_year,
                       "credit_price": p.credit_price, "bundles": bundles_of(p),
                       "annual": p.annual, "monthly": p.monthly} for p in PLANS.values()]}
