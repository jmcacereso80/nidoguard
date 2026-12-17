import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import get_settings
from .routers import assets, billing, calendar, push, care, didit_webhook, visit_pass, documents, emails, encargos, kits, me, service_requests, tags, trusted, webhooks, whatsapp_webhook

_h = logging.StreamHandler()
_h.setFormatter(logging.Formatter("%(levelname)s %(name)s: %(message)s"))
_l = logging.getLogger("nidoguard")
_l.setLevel(logging.INFO)
if not _l.handlers:
    _l.addHandler(_h)

if get_settings().calls_enabled and not get_settings().calls_window_enabled:
    _l.warning("Llamadas habilitadas SIN horario (24 horas). Es solo para pruebas: antes de produccion CALLS_WINDOW_ENABLED=true.")

if get_settings().emails_enabled and get_settings().email_provider == "fake":
    _l.warning("Correos habilitados con EMAIL_PROVIDER=fake: se registran pero NO se envian. Para enviar de verdad: EMAIL_PROVIDER=smtp.")
if get_settings().emails_enabled and get_settings().email_provider == "smtp" and not get_settings().emails_allowlist:
    _l.warning("Correos habilitados SIN lista de pruebas: se escribe a cualquier persona usuaria. Es lo esperado en produccion.")

app = FastAPI(title="Porfa API", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()],
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)
app.include_router(me.router)
app.include_router(kits.router)
app.include_router(tags.router)
app.include_router(assets.router)
app.include_router(documents.router)
app.include_router(care.router)
app.include_router(service_requests.router)
app.include_router(trusted.router)
app.include_router(webhooks.router)
app.include_router(whatsapp_webhook.router)
app.include_router(didit_webhook.router)
app.include_router(calendar.router)
app.include_router(visit_pass.router)
app.include_router(emails.router)
app.include_router(billing.router)
app.include_router(push.router)
app.include_router(encargos.router)


@app.get("/health")
def health():
    return {"ok": True}
