# Planes y precios v1 (decidido 2026-12-01)

Todos los precios en MXN con IVA incluido. Stripe en modo de prueba; ofertas creadas con `apps/api/admin/stripe_ofertas.py` (idempotente, `lookup_key` por precio).

## Planes
| | Free | Plus | Concierge (todo con IA) |
|---|---|---|---|
| Precio anual | $0 | $249 | $795 |
| Precio mensual (~50% más caro que anual) | - | $32 | $99 |
| Equipos | 3 | 20 | 50 |
| Direcciones | 1 | 3 | 5 |
| Cotizaciones incluidas al año | 1 solicitud de regalo (3) | 6 | 15 |
| Máx. por solicitud / solicitudes activas | 3 / 1 | 5 / 2 | 10 / 3 |
| Precio del crédito extra | $35 | $32 | $30 |

- Mensual vs anual: Plus 249×1.5/12 = 31.1 → $32; Concierge 795×1.5/12 = 99.4 → $99.
- Créditos incluidos en mensual: propuesta (sin confirmar), proporcionales y acumulables (Plus 0.5/mes, Concierge 1.25/mes).
- Verificación del técnico: gratis en todos los planes.

## Créditos
- 1 crédito = 1 cotización recibida. Si el técnico no contesta o cancela, se devuelve.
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
