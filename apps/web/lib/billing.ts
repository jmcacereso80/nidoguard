export type PlanCode = "free" | "plus" | "concierge";
export type Interval = "month" | "year";
export type Summary = {
  plan: { code: PlanCode; name: string; interval: Interval | null; status: "activa" | "pago_pendiente" | "cancelada"; renews_at: string | null; cancel_at_period_end: boolean };
  limits: { equipos: number; direcciones: number; creditos_por_ano: number; max_por_solicitud: number; solicitudes_activas: number };
  usage: { equipos: number; direcciones: number; solicitudes_activas: number };
  credit_price: number;
  balance: { total: number; compra: number; plan: number; regalo: number; ajuste: number; vence_primero: string | null };
  movements: { kind: "ingreso" | "uso" | "devolucion" | "vencimiento"; delta: number; note: string | null; at: string }[];
  pending_oxxo: { quantity: number; voucher_url: string; expires_at: string | null }[];
  enforced: boolean;
};
export type CatalogPlan = { code: PlanCode; name: string; equipment: number; properties: number; credits_per_year: number; max_per_request: number; active_requests: number; credit_price: number; annual: number; monthly: number };

export const CREDIT_MIN = 3;
export const CREDIT_MAX = 50;
const mxn = new Intl.NumberFormat("es-MX", { style: "currency", currency: "MXN", maximumFractionDigits: 0 });
export const pesos = (n: number) => mxn.format(n);
export const creditos = (n: number) => `${n} ${Math.abs(n) === 1 ? "crédito" : "créditos"}`;
export const total = (cantidad: number, precio: number) => cantidad * precio;
export function clampCantidad(n: number) { return Math.min(CREDIT_MAX, Math.max(CREDIT_MIN, Math.round(Number.isFinite(n) ? n : CREDIT_MIN))); }
export const MOV_LABEL: Record<string, string> = { ingreso: "Créditos agregados", uso: "Cotizaciones pedidas", devolucion: "Te devolvimos", vencimiento: "Créditos vencidos" };
export const fechaCorta = (iso: string) => new Date(iso).toLocaleDateString("es-MX", { day: "numeric", month: "short", year: "numeric" });
/** Ahorro anual al elegir pago anual frente a 12 meses. */
export const ahorroAnual = (p: CatalogPlan) => p.monthly * 12 - p.annual;

/** Lo que cuesta pedir `meta` cotizaciones con el saldo y el plan actuales. Un crédito = una cotización recibida; lo que no llega se devuelve. */
export function costoSolicitud(s: Pick<Summary, "balance" | "enforced" | "limits">, meta: number) {
  const faltan = Math.max(0, meta - s.balance.total);
  const topePlan = s.limits.max_por_solicitud;
  return {
    cobra: s.enforced, creditos: meta, faltan, excedePlan: meta > topePlan, topePlan,
    recargaSugerida: Math.min(CREDIT_MAX, Math.max(CREDIT_MIN, faltan)),
    mensaje: `Esta búsqueda usa hasta ${creditos(meta)}`,
  };
}
