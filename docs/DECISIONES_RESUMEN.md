# NidoGuard — Decisiones vigentes (resumen para desarrollo)

Versión completa en el Project NIDOGUARD de claude.ai (`docs/DECISIONS.md`). Dominio definitivo (desde 16 dic 2026): **holaporfa.app** (`app.` PWA, `api.` FastAPI; antes nidoguard.com, ya retirado). Donde la versión completa dice `.mx`, vale `.com`.

## Aprobadas
- **D-001** La cuenta se crea primero; sin cuenta no hay equipos ni uso de etiquetas.
- **D-002** Solo valen etiquetas de NidoGuard; un token que no existe en el sistema es inválido.
- **D-003/D-004** El kit es la unidad de activación. Se reclama una sola vez y deja disponibles todas sus etiquetas. La hoja trae un QR que lleva solo el código corto (XXXXX-XXXXX, sin 0/O/1/I), que se imprime debajo y también se puede teclear. (Cambio 2026-11-26: antes el QR llevaba una URL con código largo de 120 bits; se cambió para que el escáner lea el mismo código que se escribe a mano.) Intentos fallidos limitados por usuario e IP. Límites hipotéticos: 20 (Basic), 45 (Premium).
- **D-010** El escaneo ocurre dentro de la app; las URLs viven en el dominio de la app; el escáner solo acepta URLs de NidoGuard con token válido. Rutas: `/k/<codigo>` (kit) y `/t/<token>` (etiqueta). El subdominio de la app queda fijo una vez impreso.
- **D-005** Clerk + Next.js + FastAPI + PostgreSQL. **D-007** Prefect para flujos (Postgres es la fuente de verdad, pasos idempotentes).
- **D-015** Alta rápida: solo foto de placa, ubicación y nombre. Todo lo demás opcional y después. Ubicación nueva en el momento. Datos a mano si la placa no se lee. Modo ráfaga con contador del kit ("7 de 20"). Lectura en segundo plano; los problemas aparecen después ("Foto borrosa", "Faltan datos"). Pantalla "Por confirmar" con confirmación individual y en bloque.
- **D-012** Ubicaciones definidas por el usuario (se sugieren Cocina, Sala…). **D-013** Pestañas del expediente: Resumen, Documentos (manuales, garantía, factura opcionales), Cuidado (siempre etiquetado: manual del fabricante vs sugerencia por confirmar), Historial. **D-014** Una investigación por modelo, reutilizada; manuales con copia propia; lo privado nunca entra a la base compartida. **D-006** Dirección visual Liquid Glass.

## Propuestas en uso
- **D-008** R2: bucket privado `nidoguard-private` (fotos/placas/facturas), `nidoguard-knowledge` para manuales; subida directa con URL firmada; nombres sin datos personales; borrar subidas no confirmadas en 24 h; quitar EXIF.
- **D-009** Claude lee la placa desde el backend con salida estructurada y solo extrae marca, modelo y número de serie, iguales para todos los equipos (el tipo solo nombra el equipo; voltaje, capacidad y demás quedan en la transcripción para Documentos y Cuidado); `null` para lo ilegible, nunca adivinar, guardar transcripción literal. Interfaz `PlateReader`. Haiku 5.5 esfuerzo medio, respaldo Sonnet 5.5; decidir con 50 a 100 placas reales de México.
- Tabla `AssetEvent` de solo agregar. RLS como segunda barrera (pendiente).

## Abiertas que afectan el código
Q-007 métodos de login (hoy: lo que Clerk ofrezca) · Q-010 Prefect Cloud o propio · Q-013 nombre sugerido por IA (el mockup lo supone) · Q-014 garantía estimada · Q-015 plan de cuidado oculto hasta confirmar modelo · Q-012 cómo llega el pedido para marcar un kit "vendido".

## Flujo del cliente (resumen)
Nuevo: escanea QR de la hoja → "Crea tu cuenta para activar tu kit" → kit reclamado → crea hogar → escanea etiqueta dentro de la app → foto de placa + nombre + ubicación → lectura en segundo plano → "Por confirmar". Con cuenta: sin sesión inicia sesión y regresa; compra otro kit y lo reclama directo; etiqueta disponible de su kit se vincula; etiqueta vinculada abre el expediente; etiqueta ajena no muestra nada privado. En iPhone, Safari y la PWA no comparten sesión: guiar la instalación tras reclamar el kit.

## Cotizar y agendar servicio (2026-11-26)
- **NidoGuard no cobra por el servicio.** El pago es directo entre la persona y el técnico. (Matiz 2026-12-01: sí se venden las cotizaciones comparadas mediante créditos, no la conexión ni el trabajo; ver Planes y precios v1.)
- **Cotizaciones anónimas:** al técnico se le da la zona (colonia y ciudad), nunca la dirección ni el nombre de la persona.
- **Llamadas en oleadas de 3, hasta 5 cotizaciones:** se detiene al llegar a 5.
- **Todo apagado por defecto:** `CALLS_ENABLED=false`. Solo se marca a `CALLS_ALLOWLIST` mientras se prueba.

## Mi casa (2026-11-27)
- **Todo lo personal vive en Mi casa (`/hogar`):** nombres, apellidos, teléfono y hasta 5 direcciones. El teléfono ya no está en la pantalla de dirección.
- **Nombre de pila al técnico = primera palabra de "nombres";** los apellidos solo van al fabricante cuando agenda garantía.
- **Dirección principal:** una por hogar; se usa si no se elige otra. Al eliminar una dirección, sus lugares y equipos pasan a otra (nunca se borran).
- **Teléfono:** se comparte con el técnico solo si la persona lo permite en cada cita.

## Llamada de cita (2026-11-27)
- **La visita ya viene acordada:** la llamada de agendar confirma, no pregunta si el técnico puede ir. Solo pide hora aproximada y quién irá; después le da la dirección exacta y el nombre de pila de la persona.
- **La persona ve quién irá:** nombre de pila que dice el técnico al confirmar (migración 0014, `visit_person`).
- **Contacto recíproco:** teléfono de la persona al técnico solo con su permiso; si lo da, ve el del técnico al confirmarse la visita. Nota de acceso opcional (migración 0015). Sin guardar documentos.
- **Sin descanso del técnico (2026-11-27):** se quitó la regla de no llamar a un técnico más de una vez cada 7 días entre solicitudes distintas. Si tiene disponibilidad, él acepta o rechaza en la llamada. Siguen: do_not_call, máx. 2 intentos y topes de costo.
- **Cancelar siempre (2026-11-27):** la persona puede cancelar en cualquier momento: al comparar cotizaciones, al pedir la visita, con la visita confirmada. Cancelar la visita también cancela la llamada de confirmación en cola. Si la confirmación espera por el horario de llamadas (lun-sáb 9-19), la app dice cuándo se llama al técnico.
- **Aviso de cancelación (2026-11-27):** si la persona cancela una visita que el técnico ya confirmó, se le llama para avisarle (propósito `cancelar`, agente de agenda; sin dirección, nombre ni teléfono; no se reagenda). Si la visita no estaba confirmada, no se llama. Antes de cancelar cualquier cosa la app muestra un popup de confirmación.
- **PRUEBAS: llamadas 24 horas (2026-11-27):** `calls_window_enabled` quedó en `False` por defecto. **ANTES DE PRODUCCIÓN volver a `True`** (lun-sáb 9-19, hora de México) y quitar `CALLS_ALLOWLIST` de pruebas. La API avisa en el arranque si hay llamadas habilitadas sin horario.

## Calificación y calendario (2026-11-27)
- **Calificación 1 a 5 estrellas** de la atención, al cerrar el servicio ("Ya me atendieron") o después desde la solicitud terminada, con comentario opcional (300 caracteres). Solo la ve la persona; por ahora se guarda por cita (`service_rating`, migración 0016) y no cambia las estrellas del directorio. Pendiente decidir cómo usarla para recomendar técnicos.
- **Agregar al calendario:** Apple (archivo .ics, con aviso 1 h antes), Google y Outlook (personal y Microsoft 365), con fecha, técnico y su teléfono (si se compartió), lo acordado y precio, garantía, acceso y la dirección de la persona. En la cita con el fabricante: centro, folio y qué llevar. Los enlaces de Google y Outlook se arman en el navegador de la persona; NidoGuard no se conecta a su calendario.
- **Razón real al fallar con el fabricante (2026-11-27):** la app ya no dice siempre "puede que pida al titular". `manufacturer.reason`: `sin_linea` (no hay línea verificada de la marca), `no_se_llamo` (llamadas apagadas o número fuera de la lista), `no_contestaron`, `no_se_pudo` (sí se llamó y no se agendó). Para probar con una marca hace falta una línea verificada (`python -m admin.fabricantes agregar/verificar`).

## Líneas de servicio de las marcas: búsqueda automática (2026-11-27)
- **NidoGuard busca solo el teléfono de servicio de cada marca** (Claude con búsqueda web, `line_finder.py`) cuando una solicitud va con el fabricante, en segundo plano y una sola vez por marca (si no encuentra, reintenta tras 14 días). Lo guarda `por_verificar` con la página donde lo vio (`source`).
- **Lo encontrado se le muestra a la persona de inmediato** (para que llame ella) con "Me contestaron aquí / No era esa línea". **El asistente de voz NO llama a una línea sin verificar**: una persona de NidoGuard la verifica (`python -m admin.fabricantes verificar`). `listar` marca las que ya tienen 3 confirmaciones y ningún "no" como listas para verificar. Con 2 "no" y más "no" que "sí" se descarta sola.
- Cada marca que se va encontrando le sirve a todos los clientes siguientes. Para llenar la tabla antes: `python -m admin.fabricantes buscar-pendientes`.
- `LINE_FINDER=off` apaga la búsqueda; `LINE_FINDER_MODEL` cambia el modelo. La herramienta de búsqueda web de Claude (`web_search_20250305`) no está verificada contra el servicio real: el CLI debe probarla con una marca conocida.

## Apify para las líneas, y contactos de la persona (2026-11-27)
- **La búsqueda de la línea de servicio usa Apify primero** (`apify~google-search-scraper`, el mismo actor de los manuales): solo toma un teléfono mexicano que aparezca en una página OFICIAL de la marca (dominio con el nombre de la marca; se ignoran tiendas, marketplaces y directorios). Si Apify no encuentra nada, cae a Claude con búsqueda web. `LINE_FINDER=auto|apify|claude|off`, `APIFY_SEARCH_ACTOR`. Los nombres de campos del actor los confirma el CLI con una corrida real.
- **La persona guarda en el perfil del equipo (pestaña Documentos → "Servicio y garantía")**: nombre y teléfono del fabricante, y de la tienda donde lo compró, con la fecha hasta la que la tienda cubre la garantía (ej. Liverpool el primer año y después el fabricante). Se guarda en `extra.servicio` (sin migración). Mientras la tienda cubra la garantía, "agendar con el fabricante" no llama: la app dice que se agenda primero con la tienda y muestra su teléfono.
- **El asistente de voz NO llama a números que la persona escribe**: se le muestran a ella para que llame. Solo se llama a líneas verificadas por NidoGuard (evita usar el asistente para llamar a un tercero).
- Las pruebas fuerzan `line_finder=off`: nunca gastan Apify ni Claude.

## Voz: fallo y dictado de la dirección
- El agente presenta el fallo como "el cliente reporta que…" (equipo, fallo con las palabras del cliente, qué se necesita), confirma que se entendió y nunca inventa causas. Bloque "CÓMO PRESENTAR EL FALLO" en todos los agentes.
- En la confirmación de la cita avisa "le voy a dictar la dirección… ¿tiene dónde anotar o lo espero?", espera, dicta despacio en partes y pregunta si lo anotó completo. La llamada `agendar` ahora lleva `sintoma`.
- Aplicar con `python -m admin.agentes ajustar --aplicar`.

## Calendario de Apple en iPhone
- El enlace de datos (`data:text/calendar`) no abre en Safari del iPhone. Ahora el botón Apple pide `POST /calendar/link` (con sesión) y abre `GET /calendar/<token>.ics` (sin sesión, firmado con HMAC, caduca a los 30 min, no guarda nada) con `Content-Type: text/calendar` y `inline`; así iOS muestra "Agregar a Calendario". Secreto: `CALENDAR_SECRET` (si falta, usa `CLERK_SECRET_KEY`).
- Nota: el evento (con la dirección) viaja dentro del enlace firmado y puede verse en los registros del servidor; si molesta, se quita la dirección del evento.


## Ajustes de agosto-noviembre 2026 (cotizar)
- Línea de fabricante: el dominio es oficial solo si su nombre registrable es la marca (samsung.com, mabe.com.mx). Un sitio que solo contiene la marca (centrodeservicio.mx, pissedconsumer.com) o un directorio no cuenta. Las líneas encontradas quedan por verificar.
- Agente: la cita sigue un orden fijo (confirmar, pedir hora y nombre, preguntar si puede anotar y esperar, luego la dirección). El fallo siempre se presenta como "el cliente reporta que…".

## Confirmación que volvía a cotizar
- Causa probable: si `RETELL_AGENT_ID_AGENDA` está vacío o igual al cotizador, `retell.dial` usa el agente cotizador también para agendar/recordatorio/cancelar, y las reglas de la cita no se aplicaban a ese agente.
- `admin.agentes ajustar` ahora pone al inicio de TODOS los agentes (menos fabricante) un bloque "TIPO DE LLAMADA" (si `{{tipo}}` es agendar/recordatorio/cancelar: nunca cotizar) y aplica las reglas de la cita condicionadas a `{{tipo}}`; avisa si falta el agente de agenda.
- Pendiente de fondo: duplicar el agente en Retell como "NidoGuard Agenda" con saludo de cita y poner su id en `RETELL_AGENT_ID_AGENDA` (el saludo del cotizador pide cotizar y no se cambia por prompt).

## Saludo propio para las llamadas de cita
- El saludo del agente se dice antes de leer el prompt, así que un bloque de reglas no basta: la confirmación abría con las preguntas de cotizar. Ahora la llamada trae la variable `saludo` (agendar, recordatorio, cancelar) y el agente de agenda abre con `{{saludo}}`.
- `python -m admin.agentes crear-agenda [--aplicar]` clona el cotizador como "NidoGuard Agenda" (mismo modelo y voz) con ese saludo. Después, poner su id en `RETELL_AGENT_ID_AGENDA` y correr `ajustar --aplicar`.

## Tres agentes de voz: cotizar, cita y cancelación
- Cancelar una cita llamó a confirmarla: un solo agente de agenda hacía confirmar, recordar y cancelar, y su guion y saludo eran de confirmación. Ahora hay un agente por propósito, cada uno con guion corto propio y saludo `{{saludo}}`: cotizador (RETELL_AGENT_ID), cita = confirmar y recordar (RETELL_AGENT_ID_AGENDA), cancelación (RETELL_AGENT_ID_CANCELAR); el de fabricante sigue aparte.
- `python -m admin.agentes crear-cita|crear-cancelacion [--aplicar]` los crea con el modelo y la voz del cotizador pero SIN heredar su guion; `ajustar --aplicar` pone a cada uno solo sus reglas. Si falta alguno, el cotizador lleva todo como respaldo.
- Prompts más cortos: menos riesgo de mezclarse y menos costo por minuto de modelo.

## Pase de visita (enlace de un solo uso para el técnico)
- Con la visita a domicilio confirmada, la persona crea un enlace `/v/<token>` (con QR) desde la visita y lo comparte como URL (compartir, copiar o WhatsApp). Crear uno nuevo anula el anterior.
- Solo lo abre una persona, una vez: abrir es un POST (`/visit-pass/<token>/claim`), nunca un GET, para que la vista previa de WhatsApp y los robots no lo gasten. Quien lo abre recibe una clave que el navegador guarda (para recargar); sin ella nadie más lo ve ("ya fue abierto"). En la base solo hay hashes.
- El técnico ve equipo, marca y modelo, el fallo ("el cliente reporta…"), el acceso, el horario y hasta 3 servicios anteriores; NUNCA dirección, teléfono ni nombre de la persona. "Iniciar trabajo" guarda `started_at`, el evento `visita_iniciada` en el historial y la persona lo ve en la visita.
- Caduca 12 h después de la ventana de la visita y deja de servir si se cancela o se cierra la cita. Migración 0018.
- Pendiente: aviso push a la persona al iniciar (hoy lo ve al abrir la visita), reporte del técnico al terminar desde el mismo enlace, y la etiqueta física permanente como mejora opcional.

## Fechas y horas con palabras en voz
- El agente leía "03/12" como "cero tres barra doce" porque la variable `franja_elegida` iba como `03/12 a las 10:00`. Ahora todo lo que va a un agente sale con palabras (`app/services/spoken.py`): "el jueves 3 de diciembre, a las diez de la mañana" o "el jueves 3 de diciembre por la tarde". Cualquier variable `fecha*` en ISO se convierte igual ("3 de diciembre de 2026").
- Regla de voz nueva en todos los agentes: fechas y horas siempre con palabras, nunca números sueltos, barras ni guiones. Se aplica con `python -m admin.agentes ajustar --aplicar`.

## Correos transaccionales (2026-11-28)
- Se envían con Cloudflare Email Service por SMTP (Workers Paid), detrás de `EmailSender` (`fake` por defecto). Remitente `hola@holaporfa.app`.
- Patrón outbox: el flujo registra el correo con clave única y `tick` lo envía; un fallo del proveedor no rompe un servicio y un reintento no duplica el aviso.
- Tres olas: (1) ciclo de servicio, (2) cuenta y equipos, (3) comercial e interno. Las plantillas comerciales (etiquetas, plan, comprobante) están listas pero sin conectar hasta que existan las compras y los planes.
- Servicio y cuenta no se pueden apagar; recordatorios y comercial llevan baja de un toque. El correo nunca lleva la dirección exacta ni datos del técnico; la dirección solo va en el `.ics` adjunto.
- Catálogo completo y operación en `docs/CORREOS.md`.

## Webhook de WhatsApp (2026-11-29)
- WhatsApp con tecnicos va por WasenderAPI (no es la API oficial de Meta) y solo para el MVP; el canal oficial queda para despues. Linea aparte, no el WhatsApp principal.
- Los webhooks de terceros siguen un patron: `/webhooks/<proveedor>`, autenticados con la firma que manda el proveedor en una cabecera (Retell: HMAC; WasenderAPI: `X-Webhook-Signature`). Sin firma valida responde 404. Nunca va un secreto en la ruta: queda en los registros de acceso. En el servidor: `https://api.holaporfa.app/webhooks/whatsapp`.
- WasenderAPI manda `X-Webhook-Signature` con el Webhook Secret del panel (comparacion directa, no HMAC); probado de punta a punta (2026-11-29). El numero del remitente viene en `data.messages.key.cleanedSenderPn`; `remoteJid` es un identificador interno (LID), no el telefono. La ruta con token se quito.
- Etapa actual: el webhook solo recibe, lee y registra (sin el texto). La forma real del aviso de WasenderAPI se verifica con una captura (WHATSAPP_CAPTURE_FILE, solo pruebas).

## WhatsApp con técnicos (2026-11-29)
- Solo MVP/piloto con WasenderAPI (no oficial); producción: API oficial de Meta. Apagado por defecto (`WHATSAPP_ENABLED=false`, proveedor `fake`).
- Regla de canal: se escribe por WhatsApp solo si el propio sitio del técnico publica su WhatsApp; si no, se llama. Hay una sola meta de cotizaciones; la persona no ve el canal.
- Permiso del usuario: "llame o escriba por WhatsApp de mi parte" (CONSENT_VERSION v2).
- Cola `whatsapp_messages` con pausa global entre mensajes, tope por minuto, rampa diaria para desconocidos, horario de llamadas, reintento si el proveedor pide esperar y lista de permitidos. Si el canal cae (3 fallos en 30 min), todo pasa a llamadas y se avisa por correo.
- Sin respuesta en `WHATSAPP_REPLY_WAIT_MIN` minutos, o si el mensaje no sale, se llama (nueva llamada por teléfono). BAJA marca `do_not_call` y cancela lo pendiente.
- Al juntar la meta, las conversaciones que esperan se cierran con un mensaje de cortesía (una vez).
- Primer mensaje solo con la zona; dirección y datos de la visita salen cuando el técnico confirma.
- Piloto: `python -m admin.proveedores prueba --telefono <numero> --whatsapp` (técnico de prueba por WhatsApp) y sin `--whatsapp` (por llamada); poner los números en `CALLS_ALLOWLIST` y `WHATSAPP_ALLOWLIST`.
- Se corrigió el orden de marcado: "Técnico 10" ya no se marca antes que "Técnico 2".
- Pendiente: agente de conversación con Claude (hoy se lee con el mismo extractor de las llamadas), estadísticas y puntaje por técnico, descubrimiento de números a escala.

## Pase de visita sin señal (2026-11-29)
- El pase se abre con señal ANTES de llegar (el mensaje y la pantalla lo piden). Al abrirlo la pantalla queda guardada en el teléfono (service worker + copia local) y se puede recargar sin señal.
- "Iniciar trabajo" sin señal guarda la hora del toque y la envía sola al volver la conexión (`started_at`, nunca futura ni anterior a la apertura; si tarda más de 2 min se anota `sin_conexion`).
- La persona puede iniciar la visita a mano ("Ya llegó el técnico") si el técnico no pudo abrir el pase; queda anotado como inicio manual.
- Para pruebas, `APP_URL` debe ser un dominio público de pruebas (app-dev.holaporfa.app), no el de producción que aún no existe.
- Pendiente: código corto de 6 dígitos como alternativa sin QR; Serwist completo.

## Cuántas cotizaciones y a quién se le marca (2026-11-29)
- La persona elige 3, 5 o 10 cotizaciones (por defecto 5). Después se les pondrá tarifa.
- Criterios de selección (cada uno hasta 25 de 100): cercanía (gradual), perfil de Google en los mapas con teléfono, página web y WhatsApp publicado en su propio sitio. El que cumple los 4 es el mejor.
- Los que tienen WhatsApp van PRIMERO (menos riesgoso que llamar en frío); dentro de cada grupo, por puntos; historial de contestar y calificación solo desempatan. Código: `services/provider_ranking.py`.
- Fila: 12 técnicos para meta 3, 20 para 5 y 40 para 10. Se habla con los necesarios para llegar a la meta (WhatsApp hasta 10 a la vez, llamadas hasta 3).
- Quien no contesta (llamada sin respuesta o WhatsApp sin respuesta en `WHATSAPP_REPLY_WAIT_MIN`) se descarta y se sigue con el siguiente de la fila. Solo si la fila se acaba y faltan cotizaciones se les vuelve a intentar, por llamada (último recurso).
- Si el WhatsApp ni siquiera puede salir (canal caído), ese técnico sí pasa a llamada de inmediato: no es que no contestara.
- Pendiente: estadísticas por técnico y canal que alimenten el puntaje; tarifas por cantidad de cotizaciones.


## Verificación de identidad del técnico (2026-11-30)
- Decisión: la dirección de la persona no se comparte hasta que el técnico tenga un sello de identidad vigente. Proveedor: Didit (INE + selfie con prueba de vida, por un enlace; el técnico no instala nada). Apagado por defecto (`VERIFICATION_REQUIRED=false`); con el proveedor `fake` el flujo se prueba completo sin gastar verificaciones.
- Cuándo: la primera vez que se usa un técnico (o con el sello vencido). Se le pide al técnico un número de WhatsApp o celular para mandarle el enlace: si ya nos contesta por WhatsApp, ese mismo número; si fue por llamada, el que dicte (el extractor lo registra en `verify_contact`); si no hay forma, la persona puede mandárselo desde su WhatsApp ("Mandarle el enlace por WhatsApp").
- Flujo: el técnico acepta la visita → queda "por confirmar" y en espera de verificación (`provider_verifications`) → al aprobar se confirma la visita y se comparte la dirección. Si lo rechazan o no se verifica en `VERIFICATION_WAIT_HOURS` (48), se cancela y se ofrece otra cotización.
- A la persona se le avisa antes de elegir: "Primera vez en NidoGuard" (con la explicación) o "Identidad verificada". Mientras espera ve "Esperando que el técnico verifique su identidad".
- El sello es del técnico, no del número de teléfono; dura `DIDIT_VALID_MONTHS` (12). Se guarda solo el resultado, la fecha y el nombre de pila; nunca fotos ni documento ni apellidos. El texto dice "Identidad verificada": no es revisión de antecedentes y no se promete más.
- Aviso de Didit: `POST /webhooks/didit`, firma HMAC (X-Signature-V2 o X-Signature, secreto `DIDIT_WEBHOOK_SECRET`), tolerancia de 5 minutos, idempotente por `event_id`; un aviso viejo no quita un sello ya dado.
- Variables nuevas (solo nombres): `VERIFICATION_REQUIRED`, `DIDIT_PROVIDER` (fake | didit), `DIDIT_API_KEY`, `DIDIT_WORKFLOW_ID`, `DIDIT_WEBHOOK_SECRET`, `DIDIT_BASE_URL`, `DIDIT_VALID_MONTHS`, `DIDIT_FAKE_AUTO_APPROVE`, `VERIFICATION_WAIT_HOURS`.
- Confirmado con la llave de pruebas (`DIDIT_API_KEY_SANDBOX`, 2026-11-30): crear sesión (`workflow_id`, `vendor_data`, `language`) responde 201 con `session_id` y `url`. Flujo elegido: "Basic KYC" (INE + prueba de vida + comparación de cara, sin AML). Documentos de México aceptados (según la documentación de Didit, decisión 2026-11-30): credencial INE (las tres generaciones), pasaporte mexicano, licencia de conducir (32 estatales), cédula profesional (solo complementaria), CURP (se contrasta con RENAPO) y FMM (visitantes extranjeros). A la gente se le dice "INE, pasaporte o licencia". Pendiente: confirmar en la consola de Didit que el flujo Basic KYC tenga esos documentos activos, y el aviso real (falta el secreto del webhook).
- Pendiente: mensaje de texto (SMS) real (hoy no hay proveedor); que el asistente de voz pida el número en la llamada (hay que agregarlo a su guion en Retell); plantilla aprobada de Meta para el mensaje cuando pasemos a la API oficial de WhatsApp.
- Pruebas: con un solo técnico de prueba (tú), `python -m admin.proveedores sello --telefono <n>` muestra si tiene sello y `quitar-sello` se lo quita para repetir el proceso normal (el sello queda como vencido; las visitas ya confirmadas no cambian).

- Webhook de pruebas: wa-dev.holaporfa.app (túnel nidoguard-dev) hacia el Mac; en producción: api.holaporfa.app.

## Planes y precios v1 (2026-12-01)
- Free $0 (3 equipos), Plus $249/año o $32/mes (20 equipos, 6 créditos/año), Concierge $795/año o $99/mes (50 equipos, 10 créditos/año). Mensual ≈50% más caro que anual. Crédito extra: Free $35, Plus $32, Concierge $30; recarga mínima 3, máxima 50, sin paquetes. Detalle y pendientes en `docs/PLANES_Y_PRECIOS.md`.
- Stripe (modo de prueba) ya tiene 3 productos y 7 precios; Checkout probado para recarga y ambos planes. Webhook, saldo de créditos en BD y pantallas ya implementados (ver docs/PLANES_Y_PRECIOS.md).

## Cotizaciones: mejor esfuerzo y tiempo de espera (2026-11-30)
- La persona elige cuánto espera (2, 4, 8 h, 1 o 2 días; por defecto 24 h; el servidor acepta 1 a 72). Es solo el límite de la búsqueda: no se le dice al agente ni al WhatsApp del técnico. Al cumplirse, se cierra con las cotizaciones que lleguen y los créditos de las que faltaron regresan.
- Si responden menos de las pedidas se le dice "Respondieron X de N" y se muestra el aviso de mejor esfuerzo: los técnicos son independientes, no empleados de NidoGuard; si no cotizan o no hay en la zona no es falla de NidoGuard. El aviso se ve antes de empezar, al comparar y en "Hoy nadie cotizó". Texto único en `DISCLAIMER_MEJOR_ESFUERZO` (apps/web/lib/servicios.ts). Pendiente: que un abogado revise el texto antes de lanzar y lo repita en los términos.
- Cobro: se paga por cotización recibida (1 crédito cada una), no por la búsqueda ni por cuántas llamadas se hicieron. Se aparta la meta al empezar y al cerrar se devuelve lo que no llegó; con cero cotizaciones no se cobra nada. Una cotización recibida no se devuelve aunque el técnico después no pueda ir. Una cotización que llega tarde se cobra si todavía hay saldo; si no, queda gratis. Agendar no cuesta créditos: el crédito de la cotización ya cubre el agendamiento (decidido 2026-11-30).

## Notificaciones push (2026-12-01)
- Web Push con service worker propio solo para avisos (`/notificaciones/sw.js`, alcance `/notificaciones/`; no guarda copias ni toca peticiones, así no choca con el `sw.js` de retiro). Llaves VAPID (una sola vez; si se cambian, todos deben volver a aceptar). Variables: `PUSH_PROVIDER` (fake|webpush), `VAPID_PUBLIC_KEY`, `VAPID_PRIVATE_KEY`, `VAPID_SUBJECT`.
- Avisan: cotizaciones listas, visita confirmada, recordatorio de visita, garantía por vencer. Salen del mismo registro que los correos (requiere `EMAILS_ENABLED=true`): si hay dispositivo suscrito se avisa por push y el correo se omite; sin dispositivo, el correo sale. La visita confirmada siempre manda correo (lleva el evento de calendario).
- La tarjeta "¿Te avisamos…?" sale en la pantalla de búsqueda y en Avisos; el permiso se pide solo al tocar el botón. iPhone: solo con la app agregada a la pantalla de inicio (iOS 16.4+).
- Pendiente: el manifiesto no tiene íconos todavía (`icons: []`); iPhone y Android los necesitan para instalar la app.

- Inicio sin QR (2026-12-01): ya no se muestra "Activar otro kit" ni la leyenda de la etiqueta. "Agregar un equipo" usa cámara/foto. Capu (perrito guardián) abre la solicitud de servicio con "¿Ayuda con un equipo?". "Por revisar" vive en Equipos como dona (por revisar / leyéndose / al día). Las rutas /k/... y el escáner siguen existiendo; solo se quitaron de la pantalla de inicio.

- Instalar la app (2026-12-01): ícono oficial IconV1 en `apps/web/public/icons` (192, 512, maskable, apple-touch, favicon) y en el manifiesto. Tarjeta "Instala NidoGuard" en Inicio: en Android/PC usa el botón nativo del navegador; en iPhone (solo Safari) muestra los pasos de Compartir → Agregar a pantalla de inicio. Se oculta si ya está instalada o se descartó hace menos de 14 días. Siempre abre la última versión porque no hay copias guardadas (service worker de retiro) y `Providers` recarga si `/version` cambia.

- Página pública (2026-12-01): `holaporfa.app` muestra la landing (ruta `/landing`, sin Clerk ni TanStack Query) desde el mismo servidor y el mismo contenedor web; `www.holaporfa.app` redirige (301) a `nidoguard.com`; cualquier otra ruta de `nidoguard.com` redirige a `app.holaporfa.app`. El ruteo por dominio está en `apps/web/proxy.ts`. La web se divide en grupos de rutas: `(app)` (Clerk, Providers, PWA) y `(landing)` (pública). El manifiesto pasó a `/app.webmanifest` (ruta normal, `/manifest.webmanifest` lo reenvía) para que la landing no ofrezca instalar la app. Los botones de la landing llevan a `app.holaporfa.app/sign-up`. `/privacidad` y `/terminos` son páginas provisionales hasta la revisión legal. `robots.txt` deja indexar solo `nidoguard.com`.

- Primer equipo sin kit (2026-12-01): ya no se vende kit. El estado vacío de Inicio dice "Agregar mi primer equipo" y lleva a `/alta/nuevo` (foto de la placa + ubicación + nombre). `POST /assets` acepta `tag_token` opcional; sin etiqueta el equipo queda con `tag_id` nulo. Las etiquetas siguen siendo compra opcional. Mockup `Vacio.dc.html` actualizado.

- Cámara de la placa (2026-12-01): "Agregar equipo" abre `/escanear` como cámara abierta, sin recuadro de QR, que espera la placa; la foto pasa directo a `/alta/nuevo` (módulo `lib/plateDraft.ts`). Si en la foto sale un QR de etiqueta (`/t/...`), abre esa etiqueta. Ya no hay pantalla de kit ni "Aún no tengo etiquetas". Falta actualizar el mockup `Escanear.dc.html`.

- Sin Prefect dentro de la API (2026-12-01): la búsqueda de manuales corre directo en el proceso (`manuales.run_search` → `buscar_y_registrar`). Antes arrancaba un servidor temporal de Prefect por cada equipo guardado, con timeouts y mucha carga en el servidor de 2 núcleos. Si falla, `next_try_at` permite reintentar. Prefect queda solo en `apps/worker` para cuando haya servidor dedicado.

- Aviso de carga (2026-12-01): `CargandoBarra` muestra barra y "Cargando…" al tocar un enlace (hasta que cambia la pantalla) o mientras hay consultas a la API (`lib/busy.ts`, contado en `useApi`). Desarrollo y producción siempre salen del mismo commit de `fase-produccion`.

- Ícono de la PWA (2026-12-02): nuevo ícono (escudo 3D azul/naranja) en `apps/web/public/icons` (192, 512, maskable con zona segura, apple-touch 180, favicon 32). Rutas con `?v=2` para que los teléfonos descarguen el nuevo; fondo de arranque blanco. El logo plano dentro de la app (`Logo`) no cambió. Para reinstalar en el teléfono: quitar la app de la pantalla de inicio y volver a agregarla.

- Túnel con HTTP/2 (2026-12-02): `cloudflared` corre con `--protocol http2`. Con QUIC el servidor no da el buffer UDP que pide (208 kB vs 7 MB) y las conexiones se caían cada pocas horas; las páginas dinámicas llegaban a tardar ~3 s (`cfOrigin` de Cloudflare). Los archivos estáticos no se veían afectados.

- "Sin cotizaciones" honesto (2026-12-02): las llamadas `omitida` (seguro de lista permitida, técnico con "no llamar") ya no cuentan como llamadas hechas. Si ninguna se hizo, la pantalla dice "Aún no pudimos cotizar … No se llamó a nadie". Producción sigue con CALLS_ENABLED/WHATSAPP_ENABLED apagados y listas permitidas hasta la prueba controlada.

- **Canal según el origen de los créditos.** Una solicitud pagada solo con el regalo (plan Free, sin saldo comprado ni de plan) busca técnicos únicamente por WhatsApp: no se hacen llamadas. Con créditos comprados o de un plan se usa WhatsApp y también llamada. Los topes por solicitud (3/5/10) y de solicitudes activas (1/2/3) siguen igual; solo aplica con el cobro activo.

- **Ciclo de cotizaciones con Prefect, cada minuto (2026-12-02).** Producción no tenía quién ejecutara `call_results.tick`: los mensajes de WhatsApp se quedaban en cola. Ahora `docker-compose.prod.yml` tiene `prefect` (servidor propio, solo red interna, datos en volumen) y `worker` (`apps/worker/serve.py`, cron `* * * * *`, una corrida a la vez). Antes Prefect solo existía como servidor temporal dentro de la API (quitado el 2026-12-01); este es un servidor fijo aparte. Desarrollo: `bash apps/worker/run_dev.sh` (Prefect local + el mismo ciclo). Cierra Q-010 por ahora: Prefect propio.

- **Verificación del técnico encendida en producción (2026-12-02).** Estaba apagada (`VERIFICATION_REQUIRED=false`, `DIDIT_PROVIDER=fake`): el técnico recibía la dirección sin verificar. Ahora `VERIFICATION_REQUIRED=true` y `DIDIT_PROVIDER=didit`. Además `didit_fake_auto_approve` ahora es `False` por defecto: el proveedor falso ya no aprueba solo (en desarrollo se enciende con `DIDIT_FAKE_AUTO_APPROVE=true`).

- **Correos en producción (2026-12-02).** No llegaban por dos causas: `EMAILS_ENABLED=false` y la API no podía leer el correo de la persona en Clerk (401; la llave del `.env` llegaba con comillas o espacios). El correo no se guarda en la base: el token de Clerk no lo trae, se pide a Clerk al enviar. Ahora la API limpia comillas y espacios de las llaves de Clerk, y los correos están encendidos con lista de permitidos (`EMAILS_ALLOWLIST`) mientras dura el piloto.

- **El correo se guarda en `users.email` (2026-12-02).** Sale del reclamo `email` del token de Clerk (firmado) en cada inicio de sesión y se mantiene al día; ya no se le pregunta a Clerk al enviar. Si no hay correo guardado, la consulta a Clerk queda solo como respaldo y si falla no detiene los demás envíos. Requiere en Clerk (Sessions → Customize session token): `{"email": "{{user.primary_email_address}}"}`.

- **Correos por HTTPS (2026-12-02).** El servidor (DigitalOcean) no puede abrir el puerto 465 de `smtp.mx.cloudflare.net` (agota el tiempo), así que el SMTP no sirve ahí. Nuevo proveedor `EMAIL_PROVIDER=cloudflare_api`: envía por la API REST de Cloudflare Email Service (`POST /accounts/{CLOUDFLARE_ACCOUNT_ID}/email/sending/send`, token con permiso Email Sending). `smtp` y `fake` siguen disponibles.

- **Sin resumen diario por correo (2026-12-02).** Se quitó el correo `resumen_diario` al administrador. Siguen los avisos urgentes (`tope_gasto`, `whatsapp_caido`).

- **Arranque rápido de la app (2 dic 2026).** Medido: la API responde en 20 a 90 ms; la espera venía de la cascada Clerk, luego `/me`, luego `/assets` y `/spaces`, más ~300 ms de ida y vuelta por petición (servidor en Nueva Jersey). Cambios: (1) pantalla de arranque en el primer HTML, degradado azul con logotipo en versión oscura (`Logo tone="dark"`, escudo marfil); (2) lo último visto (`me`, `assets`, `spaces`) se guarda en el teléfono (`lib/arranque.ts`) y se pinta al abrir; se borra al cerrar sesión, sin sesión o si es de otra persona, y caduca a los 30 días; (3) `/me`, `/assets` y `/spaces` salen en paralelo; (4) verificación anti-bots de Clerk desactivada. El fondo del manifiesto de la PWA pasa a #183b56.
- **Arranque en iPhone: imagen propia (2 dic 2026).** El blanco inicial lo pone iOS antes de que llegue nuestro HTML; se cubre con `startupImage` (10 medidas de iPhone, `public/splash/*.png`, generadas con `apps/web/scripts/generar_splash_ios.py`, mismo diseño que `SplashArranque`). iOS solo las toma al agregar la app a la pantalla de inicio: hay que quitarla y volver a agregarla. Mientras dura el splash, `<html>` va en azul para que la franja de la barra de estado no se vea clara.
- **No borrar a mano nodos que React renderiza (2 dic 2026).** El splash se quitaba con `el.remove()`; la siguiente navegación fallaba con `removeChild/insertBefore` y mostraba "This page couldn't load" (p. ej. "Ya tengo cuenta" desde la bienvenida). Ahora se oculta (`lib/splashDom.ts`, con prueba) y el fondo azul de `<html>` se apaga con `disabled`, sin tocar el árbol.
- **Imágenes de arranque en PNG y etiqueta de Apple (2 dic 2026).** En el iPhone seguían 1 a 2 s de blanco. Next solo emite `mobile-web-app-capable`; se agregó `apple-mobile-web-app-capable` (en `other` del metadata) y las imágenes pasaron de JPEG a PNG de 256 colores (~220 KB cada una). iOS solo las lee al agregar la app a la pantalla de inicio.
- **Avisos: no usar `serviceWorker.ready` (2 dic 2026).** "Activar avisos" se quedaba en "Activando…": `ready` solo se cumple para un service worker que controle la página y el de avisos vive en `/notificaciones/`. Desde que se retiró el service worker general ya no había ninguno que lo cumpliera. Ahora se espera al propio service worker de avisos (`esperarActivo`, con límite de 10 s y con pruebas).
- **Sin tope de solicitudes activas (2 dic 2026).** Ningún plan limita cuántas solicitudes pueden estar en curso a la vez: mientras haya créditos para pagarlas, no hay restricción; lo único que frena es no tener saldo. Se quitó el campo `active_requests` de los planes, la validación en `hold_to_target`, la línea "N solicitudes a la vez" de Plan y saldo y la metadata de Stripe. Se mantiene el máximo de cotizaciones por solicitud (3 / 5 / 10), que es lo que separa los planes.

- 2026-12-02 · Topes por solicitud y canal invisible. Máximo de cotizaciones por solicitud: Free 1 (la cotización de regalo, solo por WhatsApp), Plus 5, Concierge 10; sin tope de solicitudes activas, así que con más créditos se pueden hacer más solicitudes. El cliente nunca ve si al técnico se le llama, se le escribe por WhatsApp o si interviene IA: pantallas, avisos y correos dicen "contactamos". Solo los correos internos al equipo hablan de llamadas (hay prueba que lo vigila).
- 2026-12-02 (noche) · Cobro por servicio, no por cotización recibida. 1 crédito = servicio de 1 cotización, 2 créditos = hasta 3 cotizaciones, 3 créditos = hasta 10. Igual en todos los planes (cambia el precio del crédito y los créditos incluidos). Ya no hay tope de cotizaciones por plan ni de solicitudes activas. Se cobra completo si llega al menos una cotización; si no llega ninguna, se devuelve todo. Free: 1 crédito de regalo (un servicio de 1 cotización, solo WhatsApp). Sustituye la entrada anterior de topes 1/5/10. Pendiente de vigilar: un servicio de 10 cotizaciones cuesta ~MXN 120 en llamadas/mensajes contra $30 a $35 de ingreso.
- 2026-12-02 (noche, 2) · Servicios de 1, hasta 3 y hasta 5 cotizaciones (se quita la de 10) por 1, 2 y 3 créditos. Precio de Free por grupo: 1 crédito $35, 2 $69, 3 $98 (grupos de 3 a $98 y lo que sobre); Plus y Concierge por unidad ($32 y $30). Stripe cobra el total exacto (price_data), no el precio por unidad. Al cliente se le dice que las cotizaciones son de los primeros técnicos que responden y que para comparar elige más de una. Reemplaza la entrada anterior de 1/3/10.
- 2026-12-03 · Llegada verificada al iniciar el trabajo. En el pase de visita, el técnico debe (1) estar a menos de 500 m del domicilio (ubicación del teléfono contra la dirección; se perdona hasta 300 m de imprecisión del GPS; si la dirección no se pudo ubicar en el mapa no bloquea y se anota) y (2) pasar una selfie con prueba de vida que Didit (Biometric Authentication) compara con la cara guardada de su verificación (vendor_data = la verificación original); si nunca se verificó con nosotros, la verificación completa cuenta como selfie. 3 intentos; después solo la persona puede confirmar la llegada (`start-manual`). Sin señal no se puede iniciar con estas revisiones encendidas. Cada parte se apaga/enciende con VISIT_PROXIMITY_REQUIRED y VISIT_FACE_REQUIRED (apagadas por defecto). La persona ve "estaba en el domicilio y verificó su identidad". Pendiente: confirmar con una prueba real la sesión de Didit (workflow de autenticación y `callback`).
- 2026-12-03 (noche) · PIN de la visita. Para iniciar el trabajo, el técnico siempre escribe el PIN de 6 dígitos de la visita, sea que llegue por el enlace o escaneando el QR de la persona. La persona lo ve en su pantalla de la visita ("Mostrar PIN de la visita") y se lo da en persona; sin PIN no se abre la selfie ni se activa "Iniciar trabajo". Un enlace nuevo trae otro PIN y anula el anterior; 5 PIN malos bloquean ese enlace (hay que crear otro). El PIN se guarda en claro en `visit_passes` (dura lo que el pase) y nunca viaja en el enlace del técnico. Si la persona comparte el PIN o el QR con quien no está ahí, el riesgo es suyo: NidoGuard ya dio el mecanismo. Se enciende y apaga con VISIT_PIN_REQUIRED (encendido por defecto). Sustituye la idea de usar la ubicación como prueba principal de llegada: VISIT_PROXIMITY_REQUIRED sigue apagado y GEOCODER=fake no afecta a este flujo. Ya no se usan etiquetas en los equipos (decisión de Juan): D-001 a D-004 y D-010 quedan como historia hasta que se limpien.

## 2026-12-04 — WhatsApp obligatorio para el tecnico que llega por llamada
- En la llamada de agenda, si el tecnico no tiene sello vigente, el agente le pide su WhatsApp (lo repite y lo confirma) y NO dicta la direccion. Sin WhatsApp no toma el trabajo.
- El numero dictado se guarda como `whatsapp_e164` del tecnico (el telefono de llamadas no se toca): desde ahi es tecnico de WhatsApp y recordatorios, avisos y la verificacion salen por ahi. Las llamadas quedan solo de respaldo (`pick_channel`).
- Al aprobar la verificacion se le confirma la visita por WhatsApp.
- Cambio en Retell solo en el agente de agenda (`python -m admin.agentes ajustar --solo cita --aplicar`); cotizador y cancelacion no se tocaron. Respaldo del guion anterior en el servidor (`~/agenda_prompt_antes_*.txt`).
- Pendiente (no construido): llamada de respaldo que pida el WhatsApp si la cita queda en `esperando_contacto`.
- 2026-12-04: si el tecnico no da WhatsApp en la llamada de agenda (`sin_whatsapp`), la cita cae al instante. Si la verificacion se rechaza o vence la espera, tambien. En esos casos, y solo si ya no quedan cotizaciones por elegir, se devuelven los creditos de la solicitud (`billing.refund_unverified`); que el tecnico diga "no puedo ir" sigue sin devolver (el credito paga la cotizacion). Al buscar otro tecnico se usan y, si nadie cotiza, regresan; las cotizaciones anteriores a la devolucion ya no cuentan como recibidas.

## 2026-12-04 · Una sola llamada de agenda para todos los técnicos
- La llamada de confirmación es la misma para técnicos nuevos y verificados: avisar que el cliente aceptó su propuesta, pedir (o confirmar) su WhatsApp y despedirse. Sin dirección, hora, nombre ni "¿tiene dónde anotar?" por teléfono.
- La dirección y el acceso salen solo por WhatsApp: al aprobarse la verificación (técnico nuevo) o al confirmar la cita (técnico ya verificado).
- Sin WhatsApp no hay trabajo: la cita se cancela y se devuelven los créditos al cliente.

## 2026-12-04 · Salida a producción real
- Búsqueda de técnicos real (Google Maps vía Apify): `PROVIDER_SOURCE=apify`. Con la búsqueda real nunca se llama a técnicos inventados (`source = fake`).
- Se quitan las listas de números permitidos (llamadas, WhatsApp y correos): vacío = todos.
- Horario de llamadas con `CALLS_WINDOW_ENABLED=true`: lunes a viernes 9:00–19:00, sábado 9:00–17:00, domingo 9:00–14:00 (hora de México).

## Técnicos de confianza (dic 2026)
- "Mi casa": la pantalla "Quién ve mis datos" pasa a ser solo un icono de info (modal corto). Nueva pantalla `/hogar/tecnicos`: hasta 10 técnicos con nombre, teléfono, WhatsApp o línea normal y equipos que atiende (sin equipos = todos).
- Al cotizar, la persona puede elegir a su técnico: se le pide 1 cotización (1 crédito) y luego se agenda igual que siempre, en nombre del cliente.
- A los técnicos de confianza NO se les verifica identidad ni se les pide selfie de llegada (`source = "confianza"`). Si es línea normal, para confirmar la visita se les pide WhatsApp; si no lo dan, se cancela y se devuelven los créditos.
- Migración 0027 (`trusted_providers`, `service_requests.trusted_provider_id`).

## Versión visible (dic 2026)
- La versión que ve la persona es `VERSION_APP` en `apps/web/lib/release.ts` (hoy 1.0), solo al final de "Mi casa". Se sube a mano al publicar algo importante. GitHub aún no tiene tags ni releases.
- El commit sigue por dentro (`NEXT_PUBLIC_APP_VERSION`, ruta `/version`) solo para detectar versiones nuevas; ya no se muestra.

## D-porfa (2026-12-16) Cambio de marca a Porfa
- La app pasa a llamarse Porfa: nombre, logo, colores, letras, iconos, landing y textos. Estilo plano (sin vidrio). Fuente: MARCA_PORFA/MARCA.md.
- Sin cambios: autenticacion (Clerk), claves, base de datos, nombres internos, remitente de correo, Stripe, Retell y numeros de WhatsApp.
- La landing solo anuncia servicios en casa (lo que ya funciona); citas, compras y planes van como "Pronto". Sin precios hasta aprobarlos.
- Se quito la frase "mas de 5 mil clientes" de los mensajes y saludos del codigo; el asistente se presenta como Porfa, asistente virtual. Falta sincronizar los agentes en Retell (pide OK).
- Capu y el escudo retirados.

- D-dominio (2026-12-16): nidoguard.com se retira por completo. Cloudflare: rutas holaporfa.app, www, app y api en el tunel nidoguard-prod. Clerk: mismo entorno de produccion, dominio cambiado a holaporfa.app (clave publica nueva, clave secreta igual). Stripe: webhooks apuntan a api.holaporfa.app (mismo secreto de firma).

## D-creditos-mitades (2026-12-21) Créditos en mitades y tipo de número
- El crédito se guarda en piezas (1 crédito = 2 piezas); la persona ve 0.5, 1, 1.5... Lo ya comprado no cambia (3 créditos por $98 siguen siendo 3).
- Precios: encargo por WhatsApp = medio crédito; llamada = 1 crédito; buscar el número de un lugar = medio crédito (solo se cobra si lo encuentra). Plan gratis: 1 crédito de regalo al año (2 citas por WhatsApp).
- Si Porfa no logra hablar con el lugar, se devuelve lo cobrado. Cancelar antes de que contesten también lo devuelve.
- El cobro siempre está encendido (`billing_enforced` por defecto en verdadero; en el servidor `BILLING_ENFORCED=true`).
- Todo número que se da de alta dice si es WhatsApp o teléfono normal (Porfa lo verifica con el chequeo de WhatsApp y lo deja preseleccionado). Ya no se prueba WhatsApp y luego llamada: se usa solo el canal del número.
- Buscar número: Google Maps vía Apify (sin modelo), hasta 3 lugares para confirmar; al elegir se guarda en contactos con su categoría.
- Migración 0032 (créditos x2, `encargos.destino_canal`, `credit_movements.encargo_id`).

## D-asistente-y-preguntas (2026-12-21) Se presenta como asistente y pregunta antes de pedir
- Llamadas y WhatsApp de los encargos: Porfa se presenta como "la asistente de <cliente>" (ya no "asistente virtual"). Si le preguntan directo si es persona o robot, dice la verdad: es un asistente virtual de Porfa.
- La llamada abre directo con la pregunta de la persona, sin "¿tiene un momento?"; para reservaciones pide la fecha disponible más cercana.
- Preguntas previas: antes de pedir, Porfa (Claude Haiku, con respaldo fijo por tipo) pregunta lo que el negocio va a necesitar (personas, horarios, etc.). Son opcionales y se guardan en `encargos.detalles` (migración 0033); van en los prompts de voz y en el primer WhatsApp.
- Si una llamada falla (no contestan o cuelgan), se avisa al cliente con push y en la pantalla del encargo: qué pasó, cuándo se reintenta y botón para cancelar.

## D-modelo-chico-sin-pensamiento (21 dic 2026)
- Las llamadas cortas a Haiku (clasificar, detectar lugar nombrado, pregunta de la llamada, preguntas previas) pasan por `services/llm.py`: sin "pensamiento" y con margen de tokens. Con el pensamiento prendido el modelo gastaba los 80 tokens razonando y el JSON salia cortado; la app caia en silencio al respaldo. Si una respuesta sale cortada o no se puede leer, ahora queda en el log.
- Lugar nombrado: la consulta a Apify es solo el nombre, con tope de 3 resultados de Maps (`maxCrawledPlacesPerSearch: 3`). El nombre del resultado debe incluir todas las palabras del lugar (menos articulos y "restaurante"): "Tiffany & Co." no es "Tiffany Cafe".

## D-horario-por-negocio (21 dic 2026)
- El horario de contacto (WhatsApp y llamadas de los encargos) depende del negocio: restaurantes, bares y cafeterías, todos los días de 10:00 a 22:00 (hora de México); lo demás sigue lunes a viernes 9–19, sábado 9–17, domingo 9–14. Cada mensaje de WhatsApp guarda su ventana (`whatsapp_messages.ventana`, migración 0034).
- Siguiente paso posible: usar el horario real de Google Maps (Apify lo trae) cuando se conozca.

## D-reservar-en-linea (21 dic 2026)
Si el lugar encontrado tiene reservación en línea (Google Maps `reserveTableUrl`), la persona escoge: reservar ella en la página, o que Porfa pregunte por WhatsApp/teléfono. Si elige la página, el encargo queda "listo" con el enlace y no se cobra de más. Con un solo lugar sin enlace, se sigue eligiendo solo. Después de encontrar un número, Porfa ofrece guardarlo en Contactos (una sola vez, con "No, gracias" recordado en el celular).

## D-cancelar-avisa-y-respuestas-tardias (21 dic 2026)
Cancelar ya avisa al negocio: si el mensaje aún no salía, se retira; si ya salió por WhatsApp, se le manda un "ya no será necesario". Si el negocio contesta tarde (hasta 48 h) después de que Porfa se rindió, el encargo se reabre y se le avisa a la persona; si ya estaba cancelado, no pasa nada. En la app se muestra "Respondieron hace X" y un aviso cuando la respuesta tiene más de 3 horas.

## D-primer-mensaje-relajado (21 dic 2026)
El primer mensaje a un restaurante o bar solo pide lugar y la fecha/hora disponible más cercana; consumo mínimo, anticipo y políticas de cancelación se ven después, cuando la persona decide apartar. El saludo va según la hora de México (buenos días / buenas tardes / buenas noches) y Porfa se presenta como "la asistente de <cliente>". Cambió el guion de voz de planes: hay que volver a aplicar los agentes de Retell al desplegar.

## D-nombre-completo-y-preguntas-al-apartar (21 dic 2026)
Cuando el negocio pide el nombre para la reservación o la cita, Porfa da el nombre completo con apellidos (antes solo el nombre de pila). En un plan, la charla de exploración solo pide lugar y fecha/hora; el consumo mínimo, anticipo, tolerancia y política de cancelación se preguntan en la segunda vuelta, cuando la persona ya decidió apartar (mensaje y llamada). Cambió el guion de voz: reaplicar agentes de Retell al desplegar.

## D-lugar-pide-opciones (21 dic 2026)
Caso real (Cuerno Masaryk): el restaurante no da lista de disponibilidad, pide que el cliente proponga día y hora, y su mensaje automático se repite. Porfa ya no insiste con "¿qué lugar tienen?": le pide a la persona 2 o 3 opciones de día y hora (tarjeta "Porfa necesita un dato"), le avisa al lugar que en un momento se las pasa, y al recibirlas se las manda. Si el lugar repite el mismo mensaje, se aplica lo mismo sin gastar más turnos.

## D-opciones-por-adelantado (21 dic 2026)
Las preguntas previas de un plan o cita siempre incluyen "¿Qué día y hora quieres? Si tienes 2 o 3 opciones, dímelas todas", para que Porfa lleve las opciones desde el primer mensaje y no tenga que volver a preguntarle a la persona cuando el lugar las pida.

## D-telefono-de-la-persona-al-apartar (21 dic 2026)
Muchos lugares piden el teléfono de quien reserva para mandarle la información. Porfa lo da (el de la cuenta de la persona) SOLO en la segunda vuelta, cuando la persona ya decidió apartar y el lugar lo pide para la reservación; antes les dice que se lo da al apartar. La app avisa antes de apartar que esto puede pasar, y al darlo manda una notificación y deja una tarjeta ("Le di tu número a X… desde aquí la reservación es tuya"). Si la persona no tiene teléfono en su cuenta, Porfa se lo pregunta. Nunca se dan otros teléfonos ni correos. Cambió el guion de voz: reaplicar agentes de Retell al desplegar.

## D-datos-para-reservar (21 dic 2026)
Antes de reservar hace falta que la persona tenga guardados su nombre con apellidos y su teléfono (los lugares los piden). En la app, esos datos se piden en una hoja emergente sin salirse de la reservación (nombre, apellidos y celular, "Guardar y seguir" continúa solo): sale al abrir el pedido de un plan, al tocar "Sí, encárgate tú" y al apartar un plan o una cita. "Ahora no" la cierra, pero no deja seguir sin los datos. La API lo exige igual (422 con el mensaje): al crear un plan que Porfa contacta y al apartar un plan o una cita. "Mejor yo lo mando" no lo exige.

## D-apartar-sin-datos-internos (22 dic 2026)
Caso real (Cuerno): al cerrarse la espera sin que el lugar diera horarios, la app dejó un resumen interno ("no terminó de darme lo que necesitaba… lo último que hablamos") con el botón de apartar, y ese texto se le mandó al lugar en el mensaje. Ahora: (1) esa respuesta queda marcada "incompleta" y la app pide "¿Qué día y hora le propongo?" con opciones de proponerlo, buscar otro lugar o "Ya no lo quiero"; (2) la API no deja apartar sin día y hora cuando no hay horarios o hay varios por escoger; (3) el mensaje de apartar al lugar es corto y solo lleva lo que la persona decidió (nunca el resumen que Porfa escribe para la persona); (4) las preguntas largas (consumo mínimo, anticipo, tolerancia, cancelación) ya no van en ese mensaje: se piden UNA vez, breve, hasta que la persona aceptó y el lugar ya confirmó la mesa (y se espera su respuesta antes de dar el encargo por listo). Si el lugar pregunta algo que Porfa no sabe, se lo pregunta a la persona. Cambió el guion de voz: reaplicar agentes de Retell.

## D-sin-direccion-a-lugares-que-se-visitan (22 dic 2026)
A un restaurante, bar, cita o cualquier lugar al que la persona VA, Porfa no le da la dirección, colonia ni zona de su casa (antes solo iba la ciudad, ahora ni eso). La zona solo se usa en servicios a domicilio, y nunca la dirección exacta. Aplica a WhatsApp y llamada; cambió el guion de voz: reaplicar agentes de Retell.

## D-lugar-contesta-tarde-y-pide-dia-hora (22 dic 2026)
- Si el lugar escribe después de que Porfa dejó la respuesta en "sin datos" (vuelta `incompleta` o `sin_respuesta`), el encargo se reabre (hasta 48 h) y se recupera la charla anterior desde la vuelta, para que Porfa entienda la pregunta del lugar (p. ej. "¿en qué horario y para qué día?") y se la pase a la persona como dato pendiente.
- La app muestra lo que el lugar escribió (`negocio_dijo`) y el mismo flujo "¿Qué día y hora le propongo?" para `incompleta` y `sin_respuesta`; "Apartar" sin día y hora se rechaza (422).
- Si el lugar sí contestó pero no confirmó nada, el texto ya no dice "No pude hablar con…" sino "contestó, pero no confirmó nada. Dime qué día y a qué hora le propongo".
