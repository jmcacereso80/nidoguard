"""Pone a Prefect a ejecutar el ciclo de cotizaciones cada minuto (mensajes de WhatsApp en cola, oleadas, cierres por tiempo, recordatorios).
Uso: PREFECT_API_URL=http://prefect:4200/api python /srv/apps/worker/serve.py
Si el proceso se cae, Docker lo reinicia; los pasos son idempotentes (Postgres es la verdad)."""
import os
import sys

AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
os.environ["PYTHONPATH"] = AQUI + os.pathsep + os.environ.get("PYTHONPATH", "")  # el proceso que Prefect abre por cada corrida
from tick_flow import cotizar_agendar_tick  # noqa: E402

if __name__ == "__main__":
    cotizar_agendar_tick.serve(name="cada-minuto", cron="* * * * *", limit=1, pause_on_shutdown=False,
                               description="Avanza cotizaciones, WhatsApp en cola, citas y recordatorios")
