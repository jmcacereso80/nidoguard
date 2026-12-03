# Planes y precios v1 (decidido 2026-12-01)

Todos los precios en MXN con IVA incluido. Stripe en modo de prueba; ofertas creadas con `apps/api/admin/stripe_ofertas.py` (idempotente, `lookup_key` por precio).

## Planes
| | Free | Plus | Concierge (todo con IA) |
|---|---|---|---|
| Precio anual | $0 | $249 | $795 |
| Precio mensual (~50% más caro que anual) | - | $32 | $99 |
| Equipos | 3 | 20 | 50 |
| Direcciones | 1 | 3 | 5 |
| Créditos incluidos al año | 1 (regalo, solo WhatsApp) | 6 | 10 |
| Servicios incluidos al año (de hasta 3 cotizaciones) | 1 (de 1 cotización) | 3 | 5 |
| Servicio de 1 / hasta 3 / hasta 5 cotizaciones | 1 / 2 / 3 créditos | 1 / 2 / 3 créditos | 1 / 2 / 3 créditos |
| Solicitudes activas a la vez | Sin tope (las limitan los créditos) | Sin tope | Sin tope |
| Precio del crédito extra | $35; por grupo: 2 = $69, 3 = $98 | $32 | $30 |

- Mensual vs anual: Plus 249×1.5/12 = 31.1 → $32; Concierge 795×1.5/12 = 99.4 → $99.
- Créditos incluidos en mensual: propuesta (sin confirmar), proporcionales y acumulables (Plus 0.5/mes, Concierge ≈0.83/mes).
- Verificación del técnico: gratis en todos los planes.

## Créditos
- El cobro es por servicio: 1 crédito = 1 cotización, 2 = hasta 3, 3 = hasta 5. Se cobra completo si llega al menos una cotización; si no llega ninguna, se devuelve todo.
- Lo incluido en Plus y Concierge cubre servicios de hasta 3 cotizaciones (2 créditos). Uno de 5 cotizaciones cuesta 3 créditos del saldo. Pasado lo incluido, recarga sin límite al precio de su plan.
- Criterio de las cotizaciones: las de los primeros técnicos que responden; comparar es elegir más de una.
- El cliente no ve el canal con el que contactamos al técnico.
- Recarga por cantidad: mínimo 3, máximo 50, mismo precio unitario, sin paquetes. Tarjeta u OXXO.
- Duran 12 meses (confirmar con abogado).

## Reglas de operación
- Teléfono verificado para la cotización de regalo (una por persona); máx. 10 solicitudes al mes; uso personal (futuro plan Anfitrión/Negocio).
- Reembolso anual solo si no se usaron créditos (definir con abogado). Aviso de renovación 30 días antes.
- Revisar precios si: costo medido por cotización < MXN 6, >70% por WhatsApp, o conversión free→pago > 8%.

## Supuestos sin medir
- Costo por cotización ~MXN 12 (70% llamada ~16, 30% WhatsApp ~0.2). Medirlo con registros reales.
- Punto de equilibrio con US$50k/mes de operación y marketing: ~56,000 a 73,000 clientes de pago con 249/795.

## Pendiente de decidir
- Registro de seriales (no borrable; marca+modelo+serial; "dar de baja"; traspaso; cuidar LFPDPPP).
- Si las direcciones dejan de ser límite y solo cuenta el límite de equipos (propuesta en lienzo "Propiedades").
- Revisión legal: Profeco, LFPDPPP, vigencia de créditos, reembolsos.

## Implementación (fase-planes-precios)
- API: `app/services/plans.py` (catálogo), `billing.py` (saldo por bloques con vencimiento, apartar/devolver créditos, regalo, avisos de Stripe), `stripe_client.py` (real y falso), `routers/billing.py`.
- Rutas: `GET /billing/plans`, `GET /billing/summary`, `POST /billing/credits/checkout` (3 a 50, tarjeta u OXXO), `POST /billing/subscription/checkout` (alta o cambio con prorrateo), `POST /billing/subscription/cancel`, `POST /billing/portal`, `POST /billing/gift`, `POST /webhooks/stripe` (firma + un solo procesamiento por id de aviso).
- Se apartan los créditos de la meta al iniciar o ampliar una solicitud y se devuelven los de cotizaciones que no llegaron (también al cancelar). Solo con `BILLING_ENFORCED=true`; si no, todo sigue gratis.
- Variables (solo nombres): `STRIPE_PROVIDER` (fake|stripe), `STRIPE_SECRET_KEY`, `STRIPE_WEBHOOK_SECRET`, `BILLING_ENFORCED`.
- Eventos del webhook a activar en Stripe: `checkout.session.completed|expired|async_payment_succeeded|async_payment_failed`, `customer.subscription.created|updated|deleted`, `invoice.paid`, `invoice.payment_failed`.
- Correos nuevos (sin costos de llamadas ni costos internos): recarga_lista, recarga_oxxo, plan_activo, pago_fallido, creditos_devueltos.
- Web: `/saldo`, `/saldo/recargar`, `/saldo/listo`, `/plan`; entrada desde Mi casa.
