"""Crea (o revisa) las ofertas de NidoGuard en Stripe: planes anual y mensual, y el crédito de cotización.

Es idempotente: cada producto tiene un id fijo y cada precio un `lookup_key`, así que se puede correr varias veces.
Por seguridad solo trabaja en modo de PRUEBA; con una llave real se detiene (usa --real solo cuando
ya se haya decidido salir a producción).

Uso (desde la raíz del repo, no necesita instalar nada):
    python3 apps/api/admin/stripe_ofertas.py              # solo revisa y dice qué haría
    python3 apps/api/admin/stripe_ofertas.py --ejecutar   # crea lo que falte

Lee STRIPE_SECRET_KEY de .env o del entorno. NUNCA imprime la llave.
Los precios incluyen IVA (tax_behavior=inclusive). Montos en centavos de MXN.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[3]

# --- Decisión de planes v1 (docs/PLANES_Y_PRECIOS.md) ---------------------------------------------
# Mensual ~50% más caro que el anual: Plus 249*1.5/12 = 31.1 -> 32; Concierge 795*1.5/12 = 99.4 -> 99.
PRODUCTOS = {
    "nidoguard_plus": {
        "name": "NidoGuard Plus",
        "description": "Hasta 20 equipos, recordatorios por WhatsApp, garantías leídas por IA y cotizaciones incluidas.",
        "metadata": {
            "plan": "plus",
            "equipos": 20,
            "creditos_incluidos_anio": 6,
            "max_cotizaciones_por_solicitud": 5,
            "solicitudes_activas": 2,
            "precio_credito_mxn": 32,
        },
    },
    "nidoguard_concierge": {
        "name": "NidoGuard Concierge",
        "description": "Hasta 50 equipos, concierge con IA que agenda y da seguimiento, historial traspasable y reporte de valor.",
        "metadata": {
            "plan": "concierge",
            "equipos": 50,
            "creditos_incluidos_anio": 15,
            "max_cotizaciones_por_solicitud": 10,
            "solicitudes_activas": 3,
            "precio_credito_mxn": 30,
        },
    },
    "nidoguard_credito": {
        "name": "Crédito de cotización",
        "description": "Una cotización recibida de un técnico. Si el técnico no responde, el crédito se devuelve.",
        "metadata": {"tipo": "credito"},
    },
}

# (lookup_key, producto, centavos, intervalo o None, nombre visible, metadata)
PRECIOS = [
    ("nidoguard_plus_anual", "nidoguard_plus", 24900, "year", "Plus anual", {"plan": "plus", "periodo": "anual"}),
    ("nidoguard_plus_mensual", "nidoguard_plus", 3200, "month", "Plus mensual", {"plan": "plus", "periodo": "mensual"}),
    ("nidoguard_concierge_anual", "nidoguard_concierge", 79500, "year", "Concierge anual", {"plan": "concierge", "periodo": "anual"}),
    ("nidoguard_concierge_mensual", "nidoguard_concierge", 9900, "month", "Concierge mensual", {"plan": "concierge", "periodo": "mensual"}),
    # Crédito: pago único, se compra por cantidad (mínimo 3, sin paquetes) con el precio del plan de quien compra.
    ("nidoguard_credito_free", "nidoguard_credito", 3500, None, "Crédito (Free)", {"plan": "free"}),
    ("nidoguard_credito_plus", "nidoguard_credito", 3200, None, "Crédito (Plus)", {"plan": "plus"}),
    ("nidoguard_credito_concierge", "nidoguard_credito", 3000, None, "Crédito (Concierge)", {"plan": "concierge"}),
]
RECARGA_MINIMA_CREDITOS = 3
RECARGA_MAXIMA_CREDITOS = 50


def leer_env() -> dict[str, str]:
    env: dict[str, str] = {}
    ruta = RAIZ / ".env"
    if ruta.exists():
        for linea in ruta.read_text().splitlines():
            linea = linea.strip()
            if linea and not linea.startswith("#") and "=" in linea:
                k, v = linea.split("=", 1)
                env[k.strip()] = v.strip().strip('"').strip("'")
    for k, v in os.environ.items():
        if k.startswith("STRIPE_"):
            env[k] = v
    return env


def aplanar(datos: dict, prefijo: str = "") -> list[tuple[str, str]]:
    salida: list[tuple[str, str]] = []
    for k, v in datos.items():
        clave = f"{prefijo}[{k}]" if prefijo else k
        if isinstance(v, dict):
            salida += aplanar(v, clave)
        elif isinstance(v, list):
            for i, x in enumerate(v):
                if isinstance(x, dict):
                    salida += aplanar(x, f"{clave}[{i}]")
                else:
                    salida.append((f"{clave}[]", str(x)))
        elif isinstance(v, bool):
            salida.append((clave, "true" if v else "false"))
        else:
            salida.append((clave, str(v)))
    return salida


def api(llave: str, metodo: str, ruta: str, datos: dict | None = None) -> dict:
    url = "https://api.stripe.com/v1/" + ruta
    cuerpo = None
    if datos and metodo == "GET":
        url += "?" + urllib.parse.urlencode(aplanar(datos))
    elif datos:
        cuerpo = urllib.parse.urlencode(aplanar(datos)).encode()
    req = urllib.request.Request(url, data=cuerpo, method=metodo, headers={"Authorization": "Bearer " + llave})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            err = json.loads(e.read() or b"{}").get("error", {})
        except Exception:
            err = {}
        return {"error": err or {"message": str(e)}, "status": e.code}


def probar_checkout(llave: str) -> bool:
    """Abre (sin cobrar) un Checkout de recarga y uno de cada plan para comprobar que Stripe los acepta."""
    def precio(lookup: str) -> str:
        return api(llave, "GET", "prices", {"lookup_keys": [lookup], "active": True})["data"][0]["id"]

    base = {"success_url": "https://app.nidoguard.com/saldo?ok=1", "cancel_url": "https://app.nidoguard.com/saldo", "locale": "es-419"}
    casos = [
        ("Recarga de 3 créditos (Plus)", {"mode": "payment", "payment_method_types": ["card", "oxxo"],
            "line_items": [{"price": precio("nidoguard_credito_plus"), "quantity": RECARGA_MINIMA_CREDITOS,
                            "adjustable_quantity": {"enabled": True, "minimum": RECARGA_MINIMA_CREDITOS, "maximum": RECARGA_MAXIMA_CREDITOS}}],
            "metadata": {"tipo": "recarga", "plan": "plus"}}),
        ("Plus anual", {"mode": "subscription", "line_items": [{"price": precio("nidoguard_plus_anual"), "quantity": 1}],
                        "metadata": {"plan": "plus", "periodo": "anual"}}),
        ("Concierge mensual", {"mode": "subscription", "line_items": [{"price": precio("nidoguard_concierge_mensual"), "quantity": 1}],
                               "metadata": {"plan": "concierge", "periodo": "mensual"}}),
    ]
    todo_bien = True
    for nombre, datos in casos:
        r = api(llave, "POST", "checkout/sessions", {**base, **datos})
        if "error" in r:
            print(f"Checkout {nombre}: ERROR {r['error'].get('message')}")
            todo_bien = False
        else:
            print(f"Checkout {nombre}: OK · ${r.get('amount_total', 0) / 100:.0f} {str(r.get('currency')).upper()}")
    return todo_bien


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--ejecutar", action="store_true", help="crea lo que falte (sin esto solo revisa)")
    ap.add_argument("--probar-checkout", action="store_true", help="abre un Checkout de prueba por recarga y por plan (sin cobrar)")
    ap.add_argument("--real", action="store_true", help="permite llaves de producción (no usar en pruebas)")
    args = ap.parse_args()

    env = leer_env()
    llave = env.get("STRIPE_SECRET_KEY", "")
    if not llave:
        print("Falta la variable STRIPE_SECRET_KEY en .env.")
        return 2
    es_prueba = llave.startswith(("sk_test_", "rk_test_"))
    es_real = llave.startswith(("sk_live_", "rk_live_"))
    if not es_prueba and not (es_real and args.real):
        print("La llave no es de prueba; me detengo. Para producción hay que decidirlo y pasar --real.")
        return 2
    print("Modo:", "PRUEBA" if es_prueba else "REAL")

    cuenta = api(llave, "GET", "account")
    if "error" in cuenta:
        print("No conecta con Stripe:", cuenta["error"].get("message", "error"))
        return 1
    print(f"Conecta: sí · país {cuenta.get('country')} · moneda {cuenta.get('default_currency')} · cobros {'activos' if cuenta.get('charges_enabled') else 'NO activos'}")

    accion = "Creado" if args.ejecutar else "Faltaría crear"
    for pid, p in PRODUCTOS.items():
        existe = api(llave, "GET", f"products/{pid}")
        if "error" not in existe:
            print(f"Producto {pid}: ya existe")
            continue
        if args.ejecutar:
            r = api(llave, "POST", "products", {"id": pid, "name": p["name"], "description": p["description"], "metadata": p["metadata"]})
            if "error" in r:
                print(f"Producto {pid}: ERROR {r['error'].get('message')}")
                return 1
        print(f"Producto {pid}: {accion}")

    for lookup, producto, centavos, intervalo, nombre, meta in PRECIOS:
        r = api(llave, "GET", "prices", {"lookup_keys": [lookup], "active": True})
        actual = (r.get("data") or [None])[0]
        if actual and actual.get("unit_amount") == centavos:
            print(f"Precio {lookup}: ya existe (${centavos / 100:.0f} MXN, {actual['id']})")
            continue
        datos = {
            "product": producto, "currency": "mxn", "unit_amount": centavos, "nickname": nombre,
            "lookup_key": lookup, "transfer_lookup_key": True, "tax_behavior": "inclusive",
            "metadata": meta,
        }
        if intervalo:
            datos["recurring"] = {"interval": intervalo}
        motivo = "cambió el monto" if actual else "nuevo"
        if args.ejecutar:
            nuevo = api(llave, "POST", "prices", datos)
            if "error" in nuevo:
                print(f"Precio {lookup}: ERROR {nuevo['error'].get('message')}")
                return 1
            print(f"Precio {lookup}: {accion} (${centavos / 100:.0f} MXN, {nuevo['id']}, {motivo})")
        else:
            print(f"Precio {lookup}: {accion} (${centavos / 100:.0f} MXN, {motivo})")

    print(f"Recarga de créditos: cantidad libre, mínimo {RECARGA_MINIMA_CREDITOS} y máximo {RECARGA_MAXIMA_CREDITOS} por compra (se define al crear el Checkout).")
    if args.probar_checkout and not probar_checkout(llave):
        return 1
    if not args.ejecutar:
        print("Solo revisé. Para crear lo que falta: --ejecutar")
    return 0


if __name__ == "__main__":
    sys.exit(main())
