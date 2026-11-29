# Correos transaccionales (Cloudflare Email Service)

Remitente: `NidoGuard <hola@nidoguard.com>` (responder va al mismo buzón). Envío por **SMTP autenticado de Cloudflare** (`smtp.mx.cloudflare.net:465`, usuario `api_token`, contraseña = `CLOUDFLARE_API_TOKEN` con permiso de Email Sending). Requiere Workers Paid y el dominio con SPF y DKIM. El envío está en beta: medir entregabilidad antes de abrirlo a todos.
Detrás de la interfaz `EmailSender`: `fake` (por defecto, no envía) y `smtp`. Cambiar de proveedor no toca los flujos.

## Cómo funciona
- Los flujos **registran** el correo en `email_outbox` con una clave única (no se repite aunque el flujo pase dos veces por el mismo estado). Nunca envían dentro de la petición.
- `tick` (Prefect o `python -m admin.tick`, cada minuto) corre las revisiones periódicas y **envía** lo pendiente. El webhook de Retell también vacía la cola al terminar. Si el proveedor falla: reintenta (4 intentos, cada vez más espaciados) y queda `fallido`.
- El correo de la persona viene de `users.email`; si el token de Clerk no lo trae, se pide a Clerk una vez y se guarda.
- Contexto de cada correo: solo ids y datos cortos. **Nunca** dirección exacta, teléfono o nombre completo de un técnico. La dirección solo viaja dentro del `.ics` adjunto, hacia la propia persona.
- Categorías: `servicio` y `cuenta` no se pueden apagar; `recordatorios` y `comercial` llevan baja (enlace firmado, solo POST, y `List-Unsubscribe` de un toque); `interno` va a `ADMIN_EMAIL`.
- Seguridad de pruebas: `EMAILS_ENABLED` (apagado = no se registra nada), `EMAILS_ALLOWLIST` (solo a esos correos), bloqueos por rebote o queja (`email_suppressions`).

## Catálogo
| Plantilla | Categoría | Cuándo | Clave (no se repite) |
|---|---|---|---|
| solicitud_recibida | servicio | Al empezar la búsqueda (técnico o fabricante) | solicitud |
| cotizaciones_listas | servicio | La solicitud queda "lista" con cotizaciones | solicitud + radio |
| sin_cotizaciones | servicio | Nadie cotizó (si ya hubo cotizaciones descartadas no se manda) | solicitud + radio |
| visita_confirmada | servicio | El técnico confirma (lleva .ics) | cita + hora |
| visita_reprogramar | servicio | El técnico propone otra hora | cita + ronda |
| visita_rechazada | servicio | El técnico no puede o no contesta la confirmación | cita |
| cita_fabricante | servicio | El fabricante agenda (lleva .ics); no si la persona la registró ella | cita |
| fabricante_sin_cita | servicio | El fabricante no pudo agendar | solicitud |
| garantia_tienda | servicio | La tienda aún cubre la garantía: no se llama al fabricante | solicitud |
| recordatorio_visita | servicio | 24 h antes (no si se confirmó con menos de 12 h) | cita + hora |
| post_visita | servicio | 2 h después de terminar la visita, hasta 3 días | cita |
| bienvenida | cuenta | Primer inicio de sesión | usuario |
| kit_activado | cuenta | Al activar un kit | kit |
| por_confirmar | recordatorios | Equipos por confirmar: a los 3 y a los 10 días, uno por hogar | hogar + 3/10 |
| garantia_por_vencer | recordatorios | A 30 y a 7 días de vencer | garantía + fecha + 30/7 |
| resumen_cuidado | recordatorios | Lunes desde las 9:00 (CDMX), solo si hay cuidados en 7 días | hogar + semana |
| etiquetas_compra, etiquetas_envio, etiquetas_listas, limite_plan, comprobante | comercial | **Plantillas listas, sin conectar**: faltan la compra de etiquetas y los planes | — |
| resumen_diario | interno | Diario desde las 8:00 (CDMX) a `ADMIN_EMAIL` | día |
| tope_gasto | interno | Se alcanzó `MAX_COST_PER_DAY_USD` | día |

## Operación
`python -m admin.correos plantillas | ver | estado | enviar-pendientes | probar --a correo | bloquear correo`. Para producción: `EMAIL_PROVIDER=smtp`, `EMAILS_ENABLED=true`, `EMAILS_ALLOWLIST` vacío, `ADMIN_EMAIL` con tu correo y DNS (SPF, DKIM, DMARC) verificado en Cloudflare.

## Pendiente
- Rebotes y quejas: por ahora se registran a mano (`bloquear`); falta leer los eventos de Cloudflare (cola de eventos de Email Sending) si ofrecen webhook.
- Conectar las plantillas comerciales cuando existan pedidos de etiquetas y planes.
- La API REST de Cloudflare no se usó: el formato exacto del cuerpo no se verificó. SMTP sí está documentado.
