"""Correos transaccionales: ver, probar y operar la cola.

  python -m admin.correos plantillas                      lista las plantillas y su categoria
  python -m admin.correos ver [plantilla] [--out ./salida] guarda el HTML de ejemplo (todas si no se da una) para abrirlo en el navegador
  python -m admin.correos estado                          cuantos correos hay por estado y los ultimos fallos
  python -m admin.correos enviar-pendientes               envia lo que este en cola (lo mismo que hace tick)
  python -m admin.correos probar --a tu@correo.com [--plantilla prueba]   manda UN correo real con la configuracion actual
  python -m admin.correos bloquear correo@dominio.com [--motivo rebote|queja|baja]
Nunca imprime valores del .env."""
import argparse
import sys
import time
from pathlib import Path

from sqlalchemy import func, select

from app.config import get_settings
from app.db import SessionLocal
from app.models import EmailOutbox
from app.services import email_templates as T
from app.services import emails
from app.services.email_samples import SAMPLES


def cmd_plantillas(_):
    for k, cat in T.CATEGORY.items():
        print(f"{k:22s} {cat}")


def cmd_ver(a):
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    for k in ([a.plantilla] if a.plantilla else list(T.CATEGORY)):
        r = T.render(k, SAMPLES[k], "Juan", "https://api.nidoguard.com/email/baja/ejemplo")
        (out / f"correo_{k}.html").write_text(r.html, encoding="utf-8")
        print(f"{out / f'correo_{k}.html'}  |  {r.subject}")


def cmd_estado(_):
    s = get_settings()
    print(f"proveedor={s.email_provider} habilitados={s.emails_enabled} lista_de_pruebas={'si' if s.emails_allowlist else 'no'} remitente={s.email_from}")
    with SessionLocal() as db:
        for st, n in db.execute(select(EmailOutbox.status, func.count()).group_by(EmailOutbox.status)):
            print(f"  {st}: {n}")
        for r in db.scalars(select(EmailOutbox).where(EmailOutbox.status.in_(("fallido", "omitido"))).order_by(EmailOutbox.created_at.desc()).limit(10)):
            print(f"  {r.status:9s} {r.template:22s} {r.reason}")


def cmd_enviar(_):
    with SessionLocal() as db:
        print(emails.flush(db, limit=200))


def cmd_probar(a):
    s = get_settings()
    if not s.emails_enabled:
        sys.exit("EMAILS_ENABLED esta apagado. Para probar: EMAILS_ENABLED=true, EMAIL_PROVIDER=smtp y EMAILS_ALLOWLIST con tu correo.")
    if a.plantilla not in SAMPLES:
        sys.exit(f"No existe la plantilla {a.plantilla}")
    with SessionLocal() as db:
        row = emails.queue(db, a.plantilla, f"prueba:{a.plantilla}:{int(time.time())}", to_email=a.a, context=SAMPLES[a.plantilla])
        db.commit()
        print(emails.flush(db, limit=1))
        db.refresh(row)
        print(f"estado={row.status} {row.reason or ''}")


def cmd_bloquear(a):
    with SessionLocal() as db:
        emails.suppress(db, a.correo, a.motivo)
        db.commit()
        print(f"No se vuelve a escribir a {a.correo.lower()}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sp = p.add_subparsers(dest="cmd", required=True)
    sp.add_parser("plantillas").set_defaults(f=cmd_plantillas)
    v = sp.add_parser("ver"); v.add_argument("plantilla", nargs="?"); v.add_argument("--out", default="./salida"); v.set_defaults(f=cmd_ver)
    sp.add_parser("estado").set_defaults(f=cmd_estado)
    sp.add_parser("enviar-pendientes").set_defaults(f=cmd_enviar)
    t = sp.add_parser("probar"); t.add_argument("--a", required=True); t.add_argument("--plantilla", default="prueba"); t.set_defaults(f=cmd_probar)
    b = sp.add_parser("bloquear"); b.add_argument("correo"); b.add_argument("--motivo", default="baja", choices=["rebote", "queja", "baja"]); b.set_defaults(f=cmd_bloquear)
    a = p.parse_args()
    a.f(a)
