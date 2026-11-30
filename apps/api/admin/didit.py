"""Prueba de Didit con TU llave de pruebas (sandbox). Nunca imprime llaves ni secretos.

Uso (desde apps/api, con DIDIT_PROVIDER=didit y las variables en el .env):
  python -m admin.didit revisar            dice que variables faltan (solo nombres) y si la llave abre la API
  python -m admin.didit sesion             crea una sesion de prueba y muestra el enlace: abrelo en tu telefono y verificate con tu INE
  python -m admin.didit estado <sesion>    consulta como va esa sesion (estado y primer nombre; nada mas)
La respuesta real de Didit se compara con lo que espera el codigo; si algo no coincide lo dice, para corregirlo antes de usarlo con tecnicos.
"""
import argparse

from app.config import get_settings
from app.services import didit


def _estado(d: dict) -> str:
    return str(d.get("status") or "?")


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("revisar")
    sub.add_parser("sesion")
    e = sub.add_parser("estado"); e.add_argument("sesion")
    a = ap.parse_args()
    s = get_settings()
    falta = didit.missing_config()
    print(f"DIDIT_PROVIDER={s.didit_provider}; faltan: {', '.join(falta) if falta else 'nada'}; DIDIT_WEBHOOK_SECRET: {'puesto' if s.didit_webhook_secret else 'FALTA (sin el, los avisos se rechazan)'}")
    if s.didit_provider != "didit":
        print("Pon DIDIT_PROVIDER=didit para probar con Didit de verdad.")
        return
    if falta:
        return
    cli = didit.RealDidit()
    if a.cmd == "revisar":
        print("Variables completas. Falta crear una sesion: python -m admin.didit sesion")
    elif a.cmd == "sesion":
        try:
            sess = cli.create_session("prueba-manual")
        except Exception as ex:  # el cuerpo de la respuesta de Didit no trae secretos; se muestra para corregir el formato
            import httpx
            if isinstance(ex, httpx.HTTPStatusError):
                print(f"Didit contesto {ex.response.status_code}: {ex.response.text[:500]}")
            else:
                print(f"No se pudo crear la sesion: {type(ex).__name__}: {ex}")
            return
        print(f"Sesion creada: {sess.id}\nEnlace (abrelo en tu telefono): {sess.url}\nDespues: python -m admin.didit estado {sess.id}")
    else:
        try:
            d = cli.get_decision(a.sesion)
        except Exception as ex:
            print(f"No se pudo consultar: {type(ex).__name__}: {ex}")
            return
        print(f"Estado: {_estado(d)}; nombre de pila leido: {didit.first_name(d) or '(ninguno)'}; campos de la respuesta: {', '.join(sorted(d))}")


if __name__ == "__main__":
    main()
