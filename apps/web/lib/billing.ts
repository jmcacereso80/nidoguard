export type PlanCode = "free" | "plus" | "concierge";
export type Interval = "month" | "year";
export type Summary = {
  plan: { code: PlanCode; name: string; interval: Interval | null; status: "activa" | "pago_pendiente" | "cancelada"; renews_at: string | null; cancel_at_period_end: boolean };
  limits: { equipos: number; direcciones: number; creditos_por_ano: number };
  usage: { equipos: number; direcciones: number; solicitudes_activas: number };
  credit_price: number;
  credit_bundles: Record<string, number> | null; // Free: precio por grupo de créditos ({"3": 98, "2": 69})
  balance: { total: number; compra: number; plan: number; regalo: number; ajuste: number; vence_primero: string | null };
  movements: { kind: "ingreso" | "uso" | "devolucion" | "vencimiento"; delta: number; note: string | null; at: string }[];
  pending_oxxo: { quantity: number; voucher_url: string; expires_at: string | null }[];
  enforced: boolean;
};
export type CatalogPlan = { code: PlanCode; name: string; equipment: number; properties: number; credits_per_year: number; credit_price: number; annual: number; monthly: number };

export const CREDIT_MIN = 3;
export const CREDIT_MAX = 50;
const mxn = new Intl.NumberFormat("es-MX", { style: "currency", currency: "MXN", maximumFractionDigits: 0 });
export const pesos = (n: number) => mxn.format(n);
/** Créditos para mostrar: enteros o con medio (0.5, 1.5, 2.5). */
export const creditos = (n: number) => (n === 0.5 ? "medio crédito" : `${Number.isInteger(n) ? n : n.toFixed(1)} ${Math.abs(n) === 1 ? "crédito" : "créditos"}`);
/** Lo que cuesta, en créditos: medio crédito un encargo por WhatsApp o buscar un número; un crédito un encargo por llamada. */
export const COSTO_WHATSAPP = 0.5, COSTO_BUSQUEDA = 0.5, COSTO_LLAMADA = 1;
export const costoEncargo = (canal: "whatsapp" | "llamada" | null | undefined) => (canal === "llamada" ? COSTO_LLAMADA : COSTO_WHATSAPP);
/** Lo que cuesta una recarga. Free tiene precio por grupo (3 = $98, 2 = $69) y lo que sobre a precio unitario; Plus y Concierge, por unidad. */
export function total(cantidad: number, precio: number, bundles?: Record<string, number> | null) {
  let resto = cantidad, suma = 0;
  for (const tam of Object.keys(bundles ?? {}).map(Number).sort((a, b) => b - a)) { suma += Math.floor(resto / tam) * (bundles as Record<string, number>)[String(tam)]; resto %= tam; }
  return suma + resto * precio;
}
export function clampCantidad(n: number) { return Math.min(CREDIT_MAX, Math.max(CREDIT_MIN, Math.round(Number.isFinite(n) ? n : CREDIT_MIN))); }
export const MOV_LABEL: Record<string, string> = { ingreso: "Créditos agregados", uso: "Servicio pedido", devolucion: "Te devolvimos", vencimiento: "Créditos vencidos" };
export const fechaCorta = (iso: string) => new Date(iso).toLocaleDateString("es-MX", { day: "numeric", month: "short", year: "numeric" });
/** Ahorro anual al elegir pago anual frente a 12 meses. */
export const ahorroAnual = (p: CatalogPlan) => p.monthly * 12 - p.annual;

/** Créditos que cuesta un servicio según cuántas cotizaciones pide: 1 cotización = 1 crédito, hasta 3 = 2, hasta 5 = 3. Igual en todos los planes. */
export const costoServicio = (meta: number) => (meta <= 1 ? 1 : meta <= 3 ? 2 : 3);

/** Lo que cuesta pedir un servicio de `meta` cotizaciones con el saldo actual. Si no llega ninguna cotización, se devuelven los créditos. */
export function costoSolicitud(s: Pick<Summary, "balance" | "enforced">, meta: number) {
  const creditosServicio = costoServicio(meta);
  const faltan = Math.max(0, creditosServicio - s.balance.total);
  return {
    cobra: s.enforced, creditos: creditosServicio, faltan,
    recargaSugerida: Math.min(CREDIT_MAX, Math.max(CREDIT_MIN, faltan)),
    mensaje: `Este servicio usa ${creditos(creditosServicio)}`,
  };
}
