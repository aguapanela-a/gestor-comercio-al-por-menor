from concurrent.futures import ThreadPoolExecutor
from threading import Barrier, Lock
from time import sleep

import pytest

import app.core.database as database
from app.core.config import settings


@pytest.mark.parametrize(
    ("service", "database_name"),
    [
        ("identidad", "identidad_db"),
        ("catalogo", "catalogo_db"),
        ("organizacion", "organizacion_db"),
        ("compras", "compras_db"),
        ("inventarios", "inventarios_db"),
        ("ventas", "ventas_db"),
        ("reportes", "reportes_db"),
    ],
)
def test_engine_is_created_only_for_requested_service(
    monkeypatch: pytest.MonkeyPatch,
    service: str,
    database_name: str,
) -> None:
    monkeypatch.setattr(database, "ENGINES", {})
    monkeypatch.setattr(database, "SESSION_FACTORIES", {})

    for configured_service, setting_names in database.SERVICE_DATABASE_SETTINGS.items():
        if configured_service == service:
            configured_values = (
                "localhost",
                database_name,
                "test_user",
                "test_password",
            )
            for name, value in zip(
                setting_names,
                configured_values,
                strict=True,
            ):
                monkeypatch.setattr(settings, name, value)
        else:
            for name in setting_names:
                monkeypatch.setattr(settings, name, None)

    engine = database.get_engine(service)

    assert engine.url.database == database_name
    assert set(database.ENGINES) == {service}
    engine.dispose()


def test_concurrent_engine_initialization_creates_one_engine(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(database, "ENGINES", {})
    monkeypatch.setattr(database, "SESSION_FACTORIES", {})
    for name, value in zip(
        database.SERVICE_DATABASE_SETTINGS["identidad"],
        ("localhost", "identidad_db", "test_user", "test_password"),
        strict=True,
    ):
        monkeypatch.setattr(settings, name, value)

    original_create_engine = database.create_engine
    start = Barrier(8)
    count_lock = Lock()
    creations = 0

    def counted_create_engine(*args, **kwargs):
        nonlocal creations
        with count_lock:
            creations += 1
        sleep(0.05)
        return original_create_engine(*args, **kwargs)

    monkeypatch.setattr(database, "create_engine", counted_create_engine)

    def get_identity_engine():
        start.wait()
        return database.get_engine("identidad")

    with ThreadPoolExecutor(max_workers=8) as executor:
        engines = list(executor.map(lambda _: get_identity_engine(), range(8)))

    assert creations == 1
    assert all(engine is engines[0] for engine in engines)
    assert set(database.ENGINES) == {"identidad"}
    engines[0].dispose()
