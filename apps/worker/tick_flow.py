"""El ciclo de cotizaciones como flujo de Prefect. Sin importar nada de la app al cargar el modulo: Prefect lo corre en otro
proceso y necesita poder copiarlo; la base y los servicios se abren dentro del paso."""
from prefect import flow, task


@task(retries=1, retry_delay_seconds=15)
def avanzar_llamadas() -> dict:
    from app.db import SessionLocal
    from app.services.call_results import tick
    from app.services.voice import get_voice
    with SessionLocal() as db:
        return tick(db, get_voice())


@flow(name="cotizar-agendar-tick")
def cotizar_agendar_tick():
    """Un paso: avanza busquedas de cotizaciones (oleadas, horario, reintentos, topes), WhatsApp en cola, citas por confirmar y recordatorios.
    Se programa cada minuto con serve.py. Postgres es la verdad; este flujo solo empuja y es idempotente."""
    return avanzar_llamadas()
