# NidoGuard — Estado de producción (2026-12-04)

Documento de relevo: lo que un chat nuevo necesita para continuar sin repetir contexto. Sin claves ni valores de `.env`. Las decisiones detalladas viven en `docs/DECISIONES_RESUMEN.md` y los precios en `docs/PLANES_Y_PRECIOS.md`. Este documento sustituye a `docs/ESTADO_ETAPA_1.md`, que quedó viejo (25 nov).

## Qué es
PWA de Patrimonio Inteligente (es-MX, MXN). La persona registra los equipos de su casa con una foto de la placa (lectura con IA), pide cotizaciones y NidoGuard contacta técnicos por ella, agenda la visita y recuerda mantenimientos. Marca #183B56 / #7399B5 / #C18B58 / #F6F2EC, Manrope, estilo Liquid Glass. Versión visible: **1.0** (`apps/web/lib/release.ts`, solo al final de "Mi casa").

## Dónde corre
- Producción abierta (dic 2026): `app.nidoguard.com` y `api.nidoguard.com`, un servidor Ubuntu 24.04 (DigitalOcean, `nidoguardprodV2`) con Docker compose: api, web, worker, prefect y túnel de Cloudflare. Solo el puerto 22 está abierto; web y API entran por el túnel.
- Rama de despliegue: `fase-produccion` (se empuja desde `fase-whatsapp-tecnico`). Despliegue: `deploy/deploy.sh fase-produccion` como usuario `deploy` (compila, migra, revisa `/health` y vuelve atrás si falla). Claude entra por SSH como `root` con la llave `nidoguard_claude` (guardada en el Mac de Juan) y lanza el despliegue con `su - deploy`; el comando va con `nohup` y se revisa el log, porque tarda ~3 min.
- Producción y desarrollo se mantienen homologados (regla de Juan).
- Respaldo diario de la base a R2 (cron 09:15 UTC, `deploy/backup.sh`). Estuvo roto del 2 al 4 de dic por un valor con espacios en el `.env`; corregido.
- Endurecimiento del servidor (4 dic): SSH más estricto, sysctl, fail2ban (1 h y reincidentes 1 semana), ufw, actualizaciones automáticas. Falta el firewall de DigitalOcean (necesita token o crearlo en el panel: solo TCP 22 de entrada).
- Pagos: Stripe en modo real. Correos reales activos (Cloudflare). Listas de números de prueba vacías (todo "normal").

## Funciones ya hechas
- Cuenta y hogar (Clerk), espacios, alta rápida de equipos con foto de placa, lectura con Claude Haiku 5.5 (respaldo Sonnet 5.5), "Por confirmar", expediente, documentos y cuidado.
- Cotizar y agendar: la persona elige equipo y cuántas cotizaciones; NidoGuard busca técnicos (Apify), los contacta por WhatsApp y/o llamada (agentes Retell: cotizador, cita, cancelación), junta cotizaciones y agenda. La persona no ve el canal usado. Horario de llamadas por día: lunes a viernes, sábados 9 a 17 y domingos 9 a 14.
- Una sola llamada de agenda por técnico; la dirección solo se manda por WhatsApp. Si el técnico no da WhatsApp, la cita se cancela y se devuelven créditos.
- Saludo de voz y WhatsApp: "una plataforma con más de 5 mil clientes en el país"; los mensajes dicen "cliente", no "familia".
- Verificación de identidad del técnico (INE + selfie) y selfie de llegada con pase de visita, salvo técnicos de confianza.
- **Técnicos de confianza** (nuevo): en Mi casa, hasta 10 con nombre, teléfono, WhatsApp o línea normal y equipos que atienden. Al cotizar se puede elegir uno: 1 crédito, sin verificación ni selfie, y luego se agenda igual en nombre del cliente. "Quién ve mis datos" quedó como icono de info.
- Créditos y planes (Free, Plus $249, Concierge $795 al año; crédito extra $30 a $35) con Stripe.
- Tutorial de bienvenida de 7 pasos (primera vez y desde Mi casa), menú de cuenta de Clerk con fondo sólido, sin "API keys".
- Notificaciones push, correos transaccionales, PWA instalable.

## Costos medidos (muestra pequeña, pruebas)
Llamada de cotizar ~2.4 min, US$0.35 (~$6.3 MXN a ~$18/USD). Llamada de agendar ~1.6 min, US$0.24 (~$4.3). WhatsApp casi $0. Servicio completo (3 cotizaciones y cita): ~$23 todo por teléfono, ~$5 con 80% de técnicos ya en WhatsApp. Equilibrio con $300 USD/mes de operación: ~200 a 260 clientes de pago.

## Pendiente
1. Juan: regenerar la clave de Wasender (se imprimió por error); apagar "API keys" en el panel de Clerk; revisar la línea de `CLERK_SECRET_KEY` en el `.env` (trae espacios); decidir el firewall de DigitalOcean.
2. Sentry, Row Level Security, Playwright de punta a punta, evaluación con 50 a 100 placas reales, NFC en celular real.
3. Medir 2 semanas costo real por servicio y % de técnicos en WhatsApp; reporte semanal propuesto.
4. Endurecimiento opcional: pasar de `root` a un usuario con sudo, restricciones de Docker.
5. Landing: reorientar el hero (ya no se vende el kit de etiquetas).

## Reglas de trabajo
Español de México y lenguaje simple. Nunca imprimir valores de `.env`. Pedir permiso antes de crear buckets de R2, cambiar Cloudflare/Clerk, tocar la base real o borrar datos. Una rama por tarea, pruebas antes de subir, commits en español.
