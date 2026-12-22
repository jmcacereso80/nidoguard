import base64
from functools import lru_cache
from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str | None = None
    database_host: str = "localhost"
    database_port: int = 5432
    database_name: str = "nidoguard"
    database_user: str = "postgres"
    database_password: str = ""

    clerk_api_key: str = ""  # clave publicable pk_...
    clerk_secret_key: str = ""

    @field_validator("clerk_api_key", "clerk_secret_key", mode="before")
    @classmethod
    def _sin_comillas(cls, v):
        """Docker pasa el .env tal cual: unas comillas o espacios alrededor de la llave la vuelven invalida (Clerk responde 401)."""
        return v.strip().strip("\"'").strip() if isinstance(v, str) else v

    claude_key: str = ""
    apify_token: str = ""  # busqueda de Google con el actor apify/google-search-scraper
    cloudflare_account_id: str = ""
    cloudflare_api_token: str = ""

    r2_bucket: str = "nidoguard-private"
    r2_knowledge_bucket: str = "nidoguard-knowledge"
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    app_url: str = "https://app.holaporfa.app"
    cors_origins: str = "http://localhost:3000"

    line_finder: str = "auto"  # auto (Apify y, si no sale, Claude) | apify | claude | off: busca por internet la linea de servicio de cada marca (queda por verificar)
    apify_search_actor: str = "apify~google-search-scraper"
    line_finder_model: str = "claude-sonnet-5-5"
    care_model: str = "claude-haiku-5-5"  # genera los cuidados de cada equipo
    plate_model: str = "claude-haiku-5-5"
    plate_fallback_model: str = "claude-sonnet-5-5"
    plate_min_confidence: float = 0.7

    apify_maps_actor: str = "compass~crawler-google-places"  # el CLI confirma el actor y su costo antes del piloto
    provider_source: str = "apify"  # apify | fake
    provider_ttl_days: int = 90
    voice: str = "fake"  # fake | retell. Con 'fake' nunca se llama a nadie
    calls_enabled: bool = False  # interruptor general de llamadas reales
    calls_allowlist: str = ""  # telefonos E.164 permitidos mientras dure el piloto, separados por coma
    retell_api_key: str = ""  # tambien firma los webhooks de Retell
    retell_agent_id: str = ""  # agente cotizador
    retell_agent_id_fabricante: str = ""  # agente para el centro de atencion del fabricante (opcional: usa el cotizador si falta)
    retell_from_number: str = ""  # numero E.164 desde el que se llama
    retell_agent_id_cancelar: str = ""  # agente que avisa una cancelacion (usa el de agenda o el cotizador si falta)
    # Agentes de los encargos de Porfa: uno por caso, mas uno compartido para confirmar o preguntar algo mas (se crean con admin.agentes crear-encargo)
    retell_agent_id_citas: str = ""
    retell_agent_id_servicios: str = ""
    retell_agent_id_planes: str = ""
    retell_agent_id_empresas: str = ""
    retell_agent_id_confirmar: str = ""
    retell_agent_id_agenda: str = ""  # agente que agenda la visita y hace el recordatorio (usa el cotizador si falta)
    calls_window_enabled: bool = False  # PRUEBAS: 24 horas. ANTES DE PRODUCCION poner True (lunes a viernes 9:00-19:00, sabado 9:00-17:00, domingo 9:00-14:00, hora de Mexico)
    calls_window_start: int = 9
    calls_window_end: int = 19  # lunes a viernes
    calls_window_end_sat: int = 17  # sabados de 9:00 a 17:00
    calls_window_end_sun: int = 14  # domingos de 9:00 a 14:00
    calls_window_start_food: int = 10  # restaurantes, bares y cafeterias: todos los dias de 10:00 a 22:00 (atienden de noche y en fin de semana)
    calls_window_end_food: int = 22
    calls_retry_after_min: int = 120  # segundo intento a quien no contesto
    request_ttl_hours: int = 24  # la busqueda se cierra con lo que haya
    max_cost_per_request_usd: float = 3.0
    max_cost_per_day_usd: float = 15.0
    calls_wave: int = 3  # llamadas simultaneas por solicitud
    quote_model: str = "claude-sonnet-5-5"  # extrae la cotizacion de la transcripcion
    fake_voice_step_seconds: int = 4  # cada cuanto "termina" una llamada falsa
    geocoder: str = "nominatim"  # nominatim | fake
    geocoder_user_agent: str = "Porfa/1.0 (contacto@holaporfa.app)"

    claim_max_failures_per_hour: int = 10

    # Correos transaccionales (Cloudflare Email Service por SMTP). Todo apagado por defecto: con EMAIL_PROVIDER=fake nunca sale un correo.
    email_provider: str = "fake"  # fake | smtp | cloudflare_api
    # Correos que si se mandan al usuario (los demas se quedan como aviso dentro de la app). Cambia la lista sin tocar codigo.
    email_templates_on: str = "bienvenida,cotizaciones_listas,visita_confirmada,recordatorio_visita,comprobante,garantia_por_vencer,resumen_cuidado"
    # Notificaciones push (Web Push). Las llaves se generan una vez con py-vapid; la privada nunca sale del servidor.
    push_provider: str = "fake"  # fake | webpush
    vapid_public_key: str = ""
    vapid_private_key: str = ""
    vapid_subject: str = ""  # mailto:...
    emails_enabled: bool = False  # interruptor general; apagado, no se registra ni se envia nada
    emails_allowlist: str = ""  # PRUEBAS: correos permitidos, separados por coma. Vacio = todos (produccion)
    email_from: str = "Porfa <hola@holaporfa.app>"
    email_reply_to: str = "hola@holaporfa.app"
    email_smtp_host: str = "smtp.mx.cloudflare.net"
    email_smtp_port: int = 465
    email_smtp_user: str = "api_token"  # la contrasena es CLOUDFLARE_API_TOKEN (necesita permiso de Email Sending)
    email_secret: str = ""  # firma los enlaces de baja; si falta se usa CLERK_SECRET_KEY
    admin_email: str = ""  # recibe el resumen diario y las alertas internas
    new_client_email: str = ""  # recibe el aviso de cada persona nueva que se registra (si va vacio, usa ADMIN_EMAIL)
    api_url: str = "https://api.holaporfa.app"  # para el enlace de baja de los correos

    # WhatsApp (WasenderAPI). El webhook va en /webhooks/whatsapp y se autentica con la firma de la cabecera.
    whatsapp_webhook_secret: str = Field("", validation_alias=AliasChoices("whatsapp_webhook_secret", "whatsapp_webhook_token_given"))  # el "Webhook Secret" que da WasenderAPI; llega en la cabecera X-Webhook-Signature
    whatsapp_capture_file: str = ""  # SOLO PRUEBAS: ruta de un archivo donde se guarda cada aviso recibido, tal cual
    # WhatsApp con tecnicos que publican su WhatsApp en su propio sitio. Todo apagado por defecto: con WHATSAPP_PROVIDER=fake nunca sale un mensaje.
    # WasenderAPI NO es la API oficial de Meta: usar una linea aparte (no el WhatsApp principal) y volumen bajo.
    whatsapp_enabled: bool = False  # interruptor general; apagado, todos los tecnicos se llaman
    whatsapp_provider: str = "fake"  # fake | wasender
    whatsapp_allowlist: str = ""  # PRUEBAS: numeros E.164 permitidos, separados por coma. Vacio = todos (produccion)
    wasender_api_key: str = Field("", validation_alias=AliasChoices("wasender_api_key", "wasender_api"))  # llave de la sesion de WasenderAPI (Bearer); en el .env se llama WASENDER_API
    wasender_base_url: str = "https://www.wasenderapi.com"
    whatsapp_reply_wait_min: int = 15  # sin respuesta en este tiempo, se llama
    whatsapp_queue_max_min: int = 120  # un primer mensaje que no pudo salir en este tiempo se cancela y se llama
    whatsapp_daily_start: int = 5  # primeros mensajes a desconocidos por dia, al empezar con una linea nueva
    whatsapp_daily_max: int = 30  # tope diario despues del calentamiento
    whatsapp_ramp_days: int = 14  # dias que tarda en subir del inicio al tope
    whatsapp_gap_min_s: int = 20  # pausa minima entre dos primeros mensajes
    whatsapp_gap_max_s: int = 70
    whatsapp_require_check: bool = True  # solo escribir a numeros que WhatsApp confirma que existen
    whatsapp_site_ttl_days: int = 90  # cada cuanto se vuelve a revisar el sitio de un tecnico
    # Verificacion de identidad del tecnico (Didit). Apagada por defecto: sin ella el flujo sigue como antes.
    verification_required: bool = False  # si esta encendida, un tecnico sin verificar no recibe la direccion hasta verificarse
    didit_provider: str = "fake"  # fake | didit
    didit_api_key: str = Field("", validation_alias=AliasChoices("didit_api_key", "didit_api_key_sandbox"))  # en el .env de pruebas se llama DIDIT_API_KEY_SANDBOX
    didit_workflow_id: str = Field("", validation_alias=AliasChoices("didit_workflow_id", "didit_workflow_id_sandbox"))
    didit_webhook_secret: str = Field("", validation_alias=AliasChoices("didit_webhook_secret", "didit_webhook_secret_sandbox"))  # el "secret_shared_key" del webhook en la consola de Didit
    didit_base_url: str = "https://verification.didit.me"
    didit_valid_months: int = 12  # cuanto dura el sello antes de pedir otra verificacion
    didit_fake_auto_approve: bool = False  # SOLO con el proveedor falso: aprueba al instante para armar y probar el flujo. Apagado por defecto: nunca debe aprobar solo en produccion
    didit_auth_workflow_id: str = ""  # flujo "Biometric Authentication" de Didit (se crea en su consola): compara una selfie nueva con la cara guardada
    visit_proximity_required: bool = False  # el tecnico debe estar cerca del domicilio para iniciar el trabajo
    visit_face_required: bool = False  # el tecnico debe pasar una selfie (Didit) al llegar para iniciar el trabajo
    visit_max_distance_m: int = 500  # que tan cerca del domicilio cuenta como "en el sitio" (la direccion se ubica por mapa y no es exacta)
    visit_face_max_attempts: int = 3
    visit_pin_required: bool = True  # el tecnico debe escribir el PIN de la visita (el que la persona ve en su pantalla) para iniciar el trabajo
    visit_pin_max_attempts: int = 5
    visit_near_valid_min: int = 90  # la ubicacion confirmada sirve para iniciar durante este tiempo
    verification_wait_hours: int = 48  # si el tecnico no se verifica en este tiempo, se ofrece la siguiente cotizacion
    # Cobros (Stripe). Apagados por defecto: con STRIPE_PROVIDER=fake nunca se llama a Stripe y las pruebas simulan los avisos.
    stripe_provider: str = "fake"  # fake | stripe
    stripe_secret_key: str = ""  # sk_test_... o sk_live_...; nunca se imprime
    stripe_webhook_secret: str = ""  # whsec_..., el "secreto de firma" del webhook en Stripe
    billing_enforced: bool = True  # (desde 2026-12-21 siempre encendida) si esta encendida, pedir cotizaciones gasta creditos y los planes ponen limites
    sms_provider: str = "none"  # none | fake (el envio real por mensaje de texto aun no esta contratado)

    @property
    def sqlalchemy_url(self) -> str:
        if self.database_url:
            return self.database_url
        from urllib.parse import quote_plus
        return (
            f"postgresql+psycopg://{quote_plus(self.database_user)}:{quote_plus(self.database_password)}"
            f"@{self.database_host}:{self.database_port}/{self.database_name}"
        )

    @property
    def clerk_jwks_url(self) -> str | None:
        """El dominio de Clerk va codificado en la clave publicable."""
        key = self.clerk_api_key
        if not key.startswith(("pk_test_", "pk_live_")):
            return None
        raw = key.split("_", 2)[2]
        raw += "=" * (-len(raw) % 4)
        try:
            domain = base64.b64decode(raw).decode().rstrip("$")
        except Exception:
            return None
        return f"https://{domain}/.well-known/jwks.json"


@lru_cache
def get_settings() -> Settings:
    return Settings()
