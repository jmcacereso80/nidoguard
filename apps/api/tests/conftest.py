import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

TEST_URL = os.environ.get("TEST_DATABASE_URL", "postgresql+psycopg://nido:pw@127.0.0.1:55434/nidoguard_test")
os.environ["DATABASE_URL"] = TEST_URL
os.environ.setdefault("EMAIL_TEMPLATES_ON", "*")  # las pruebas del flujo siguen viendo todos los correos; la lista real se prueba en test_billing
os.environ.setdefault("PROVIDER_SOURCE", "fake")  # las pruebas usan tecnicos inventados; la regla de produccion se prueba en test_directorio
os.environ.setdefault("BILLING_ENFORCED", "false")  # en produccion el cobro SIEMPRE esta encendido (default de config); las pruebas del flujo viejo no cobran y las de cobro lo encienden ellas

from app.db import Base, get_db  # noqa: E402
from app import models  # noqa: E402,F401
from app.main import app  # noqa: E402
from app.security import optional_user  # noqa: E402

engine = create_engine(TEST_URL)
Session = sessionmaker(bind=engine, expire_on_commit=False)


@pytest.fixture(scope="session", autouse=True)
def schema():
    with engine.begin() as c:
        c.execute(text("drop schema public cascade"))
        c.execute(text("create schema public"))
        c.execute(text("create extension if not exists pgcrypto"))
    Base.metadata.create_all(engine)
    yield


@pytest.fixture(autouse=True)
def sin_busquedas_reales(monkeypatch):
    """Las pruebas nunca gastan Apify ni Claude buscando lineas de servicio, aunque el .env de quien las corre tenga las llaves."""
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "line_finder", "off")


@pytest.fixture()
def db():
    s = Session()
    yield s
    s.close()


@pytest.fixture()
def make_client(db):
    """Devuelve una funcion que crea un cliente autenticado como un usuario de Clerk concreto."""
    from app.models import User
    from sqlalchemy import select

    def _make(clerk_id: str | None):
        def _user():
            if clerk_id is None:
                return None
            u = db.scalar(select(User).where(User.clerk_id == clerk_id))
            if not u:
                u = User(clerk_id=clerk_id, email=f"{clerk_id}@test.mx", name=clerk_id)
                db.add(u); db.commit()
            return u
        app.dependency_overrides[get_db] = lambda: db
        app.dependency_overrides[optional_user] = _user
        import random
        ip = ".".join(str(random.randint(1, 250)) for _ in range(4))
        return TestClient(app, headers={"x-forwarded-for": ip})
    yield _make
    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def no_background_reading(monkeypatch):
    from app.services import readings
    monkeypatch.setattr(readings, "enqueue_reading", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def no_manual_search(monkeypatch):
    """Las pruebas nunca llaman a Apify ni a Claude para buscar manuales; cada prueba lo activa si lo necesita."""
    from app.services import manuales
    monkeypatch.setattr(manuales, "run_search", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def no_background_care(monkeypatch):
    """Las pruebas nunca preparan cuidados con Claude al confirmar un equipo; cada prueba lo activa si lo necesita."""
    from app.services import care
    monkeypatch.setattr(care, "prepare_in_background", lambda *a, **k: None)


@pytest.fixture(autouse=True)
def verificacion_apagada(monkeypatch):
    """Las pruebas no dependen del VERIFICATION_REQUIRED del .env de quien las corre; las de verificacion la encienden ellas mismas."""
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "verification_required", False)


@pytest.fixture(autouse=True)
def pin_de_visita_apagado(monkeypatch):
    """Las pruebas viejas de la visita inician el trabajo sin PIN; las del PIN lo encienden ellas mismas."""
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "visit_pin_required", False)


@pytest.fixture(autouse=True)
def cobros_de_prueba(monkeypatch):
    """Las pruebas usan el cobro de prueba aunque el .env apunte a Stripe real."""
    from app.config import get_settings
    monkeypatch.setattr(get_settings(), "stripe_provider", "fake")


@pytest.fixture(autouse=True)
def lectura_como_la_pantalla(monkeypatch):
    """La app ya no avanza al leer la solicitud: avanza en segundo plano y la pantalla vuelve a pedirla cada pocos segundos.
    Las pruebas imitan esa segunda consulta: cada lectura de solicitud se hace dos veces y se devuelve la segunda."""
    import re
    from starlette.testclient import TestClient
    original = TestClient.get
    patron = re.compile(r"^/service-requests/[^/?]+(/quotes/[^/?]+)?/?$")

    def get_con_segunda_lectura(self, url, *args, **kwargs):
        if isinstance(url, str) and patron.match(url.split("?")[0]):
            original(self, url, *args, **kwargs)
        return original(self, url, *args, **kwargs)

    monkeypatch.setattr(TestClient, "get", get_con_segunda_lectura)
