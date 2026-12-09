"""Datos de ejemplo de cada plantilla: sirven para ver cómo queda cada correo (`python -m admin.correos ver`) y para probar que todas se arman."""
from datetime import datetime, timedelta, timezone

_T = (datetime.now(timezone.utc) + timedelta(days=2)).replace(hour=16, minute=0, second=0, microsecond=0)
_R = {"rid": "00000000-0000-0000-0000-000000000001", "equipo": "Refrigerador Samsung"}

SAMPLES: dict[str, dict] = {
    "solicitud_recibida": {**_R, "ruta": "tecnico", "zona": "Roma Norte, Ciudad de México"},
    "cotizaciones_listas": {**_R, "n": 4, "target": 5},
    "sin_cotizaciones": {**_R, "puede_ampliar": True},
    "fabricante_sin_cita": _R,
    "visita_confirmada": {**_R, "starts_at": _T.isoformat(), "ends_at": (_T + timedelta(hours=2)).isoformat(), "quien": "Luis", "colonia": "Roma Norte"},
    "visita_reprogramar": {**_R, "propuesta": {"date": (_T + timedelta(days=1)).date().isoformat(), "start_hour": 10, "end_hour": 13}},
    "visita_rechazada": {**_R, "quedan": 2},
    "cita_fabricante": {**_R, "starts_at": _T.isoformat(), "ends_at": (_T + timedelta(hours=3)).isoformat(), "centro": "Centro de servicio Samsung",
                        "direccion": "Av. Ejemplo 456, Col. Centro", "folio": "OS-00123", "llevar": ["El equipo con sus accesorios", "Tu garantía o factura"]},
    "recordatorio_visita": {**_R, "starts_at": _T.isoformat(), "ends_at": (_T + timedelta(hours=2)).isoformat(), "quien": "Luis"},
    "post_visita": _R,
    "garantia_tienda": {**_R, "tienda": "Liverpool", "telefono": "55 5555 5555", "hasta": (_T + timedelta(days=60)).date().isoformat()},
    "bienvenida": {},
    "kit_activado": {"n_tags": 20},
    "por_confirmar": {"n": 3, "dias": 3},
    "garantia_por_vencer": {"asset_id": "00000000-0000-0000-0000-000000000002", "equipo": "Lavadora LG", "ends_on": (_T + timedelta(days=20)).date().isoformat(), "dias": 20},
    "resumen_cuidado": {"total": 3, "atrasadas": 1, "items": [
        {"equipo": "Aire acondicionado", "titulo": "Limpiar el filtro", "vence": _T.date().isoformat(), "tecnico": False},
        {"equipo": "Refrigerador", "titulo": "Limpiar el condensador", "vence": (_T + timedelta(days=3)).date().isoformat(), "tecnico": True},
        {"equipo": "Lavadora", "titulo": "Limpiar el filtro de pelusa", "vence": (_T - timedelta(days=2)).date().isoformat(), "tecnico": False}]},
    "recarga_lista": {"n": 5, "total": 9},
    "recarga_oxxo": {"n": 5, "ficha": "https://payments.stripe.test/voucher", "vence": (_T + timedelta(days=1)).isoformat()},
    "plan_activo": {"plan": "Plus", "intervalo": "year", "n": 6, "renueva": (_T + timedelta(days=365)).isoformat()},
    "pago_fallido": {"concepto": "Tu plan Plus"},
    "creditos_devueltos": {**_R, "n": 2},
    "etiquetas_compra": {"pedido": "NG-1001", "detalle": "1 kit de 20 etiquetas", "total": 250},
    "etiquetas_envio": {"paqueteria": "Estafeta", "guia": "123456789", "rastreo_url": "https://example.com/rastreo"},
    "etiquetas_listas": {"ruta": "/hogar"},
    "limite_plan": {"que": "equipos", "limite": 1},
    "comprobante": {"concepto": "Plan básico, mensual", "monto": 99, "referencia": "NG-PAY-1"},
    "resumen_diario": {"dia": _T.date().isoformat(), "filas": [["Solicitudes nuevas", 4], ["Cotizaciones recibidas", 9], ["Llamadas", 31], ["Costo de llamadas", "US$6.40"]],
                       "avisos": ["2 líneas de fabricante por verificar"]},
    "nuevo_cliente": {"nombre": "Ana Pérez", "correo": "ana@example.com", "cuando": "09/12/2026 12:34", "total": 12},
    "tope_gasto": {"gastado": 15.2, "tope": 15.0},
    "whatsapp_caido": {"fallos": 3, "minutos": 30},
    "prueba": {},
}
