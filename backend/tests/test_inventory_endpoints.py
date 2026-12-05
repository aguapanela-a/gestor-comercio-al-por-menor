from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token
from app.shared.exceptions import RemoteServiceError
from app.services.inventarios.dependencies import get_inventarios_db
from app.services.inventarios.main import app


class FakeResult:
    def __init__(self, rows=None) -> None:
        self.rows = rows or []

    def mappings(self):
        return self

    def all(self):
        return self.rows

    def first(self):
        return self.rows[0] if self.rows else None


class FakeDatabaseSession:
    def __init__(self, *results) -> None:
        self.results = list(results)
        self.statements = []
        self.commits = 0
        self.rollbacks = 0

    def execute(self, statement, parameters=None):
        self.statements.append((str(statement), parameters))
        return self.results.pop(0) if self.results else FakeResult()

    def commit(self):
        self.commits += 1

    def rollback(self):
        self.rollbacks += 1


@pytest.fixture
def auth_token(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(settings, "jwt_secret_key", "inventory-test-signing-key")
    return create_access_token({"sub": "1", "roles": ["administrador_general"]})


def test_inventory_router_registers_all_subrouters_and_requires_auth(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "audit_capture_enabled", False)
    paths = set(app.openapi()["paths"])

    assert {"/stock", "/stock/alerts", "/transfers"}.issubset(paths)
    with TestClient(app) as client:
        response = client.get("/stock")

    assert response.status_code == 401


def test_purchase_receipt_accepts_purchases_permission_and_rejects_missing_credentials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "jwt_secret_key", "inventory-test-signing-key")
    monkeypatch.setattr(settings, "audit_capture_enabled", False)
    token = create_access_token(
        {
            "sub": "1",
            "id_sede": 1,
            "roles": ["empleado_compras"],
            "permissions": [
                "compras.consultar_sede",
                "compras.gestionar_sede",
            ],
        }
    )
    db = FakeDatabaseSession()
    monkeypatch.setitem(app.dependency_overrides, get_inventarios_db, lambda: db)
    monkeypatch.setattr(
        "app.services.inventarios.stock._validate_remote_resource",
        lambda *_args, **_kwargs: {
            "id_almacen": 7,
            "id_sede": 1,
            "estado": "activo",
        },
    )
    monkeypatch.setattr(
        "app.services.inventarios.stock.register_purchase_receipt_stock",
        lambda *_args, **_kwargs: {
            "id_recepcion": 44,
            "id_orden_compra": 11,
            "id_sede": 1,
            "id_almacen": 7,
            "productos_aplicados": [],
            "productos_ya_aplicados": [],
        },
    )
    payload = {
        "id_recepcion": 44,
        "id_orden_compra": 11,
        "id_sede": 1,
        "id_almacen": 7,
        "productos": [
            {
                "id_producto": 101,
                "cantidad_delta": 2,
                "cantidad_acumulada": 2,
            }
        ],
    }

    with TestClient(app) as client:
        authenticated = client.post(
            "/stock/purchase-receipts",
            json=payload,
            headers={"Authorization": f"Bearer {token}"},
        )
        unauthenticated = client.post(
            "/stock/purchase-receipts",
            json=payload,
        )

    assert authenticated.status_code == 200
    assert authenticated.json()["id_orden_compra"] == 11
    assert unauthenticated.status_code == 401


def test_stock_list_uses_filters_and_limits(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    db = FakeDatabaseSession(
        FakeResult(
            [
                {
                    "id_almacen": 7,
                    "id_producto": 4,
                    "id_sede": 1,
                    "existencia_actual": 2,
                    "stock_minimo": 5,
                    "fecha_actualizacion": datetime(2026, 1, 1),
                }
            ]
        )
    )
    monkeypatch.setitem(app.dependency_overrides, get_inventarios_db, lambda: db)

    with TestClient(app) as client:
        response = client.get(
            "/stock",
            params={"id_producto": 4, "id_sede": 1, "bajo_minimo": "true"},
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 200
    assert response.json()[0]["existencia_actual"] == 2
    query, parameters = db.statements[0]
    assert "existencia_actual <= stock_minimo" in query
    assert parameters == {
        "id_producto": 4,
        "id_sede": 1,
        "limit": 50,
        "offset": 0,
    }


def test_set_stock_minimum_validates_remote_references(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    row = {
        "id_almacen": 7,
        "id_producto": 4,
        "id_sede": 1,
        "existencia_actual": 9,
        "stock_minimo": 12,
        "fecha_actualizacion": datetime(2026, 1, 1),
    }
    db = FakeDatabaseSession(FakeResult([row]), FakeResult([row]))
    monkeypatch.setitem(app.dependency_overrides, get_inventarios_db, lambda: db)
    calls = []

    def fake_request(service, method, path, **kwargs):
        calls.append((service, method, path))
        return (
            {"id_producto": 4}
            if service == "catalogo"
            else {"id_almacen": 7, "id_sede": 1}
        )

    monkeypatch.setattr("app.services.inventarios.stock.request_service", fake_request)

    with TestClient(app) as client:
        response = client.patch(
            "/stock/minimum",
            json={"id_almacen": 7, "id_producto": 4, "stock_minimo": 12},
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 200
    assert calls == [
        ("catalogo", "GET", "/products/4"),
        ("organizacion", "GET", "/warehouses/7"),
    ]
    assert "id_almacen = :id_almacen" in db.statements[0][0]
    assert "UPDATE inventarios.inventarios" in db.statements[1][0]
    assert db.commits == 1


def test_set_stock_minimum_preserves_remote_site_scope_denial(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    db = FakeDatabaseSession()
    monkeypatch.setitem(app.dependency_overrides, get_inventarios_db, lambda: db)

    def fake_request(service, method, path, **kwargs):
        if service == "catalogo":
            return {"id_producto": 4}
        raise RemoteServiceError(service, 403, "forbidden")

    monkeypatch.setattr("app.services.inventarios.stock.request_service", fake_request)

    with TestClient(app) as client:
        response = client.patch(
            "/stock/minimum",
            json={"id_almacen": 7, "id_producto": 4, "stock_minimo": 12},
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 403
    assert db.statements == []


def test_create_transfer_preserves_remote_site_scope_denial(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    db = FakeDatabaseSession()
    monkeypatch.setitem(app.dependency_overrides, get_inventarios_db, lambda: db)

    def fake_request(service, method, path, **kwargs):
        if path == "/warehouses/1":
            return {"id_almacen": 1, "id_sede": 1, "estado": "activo"}
        raise RemoteServiceError(service, 403, "forbidden")

    monkeypatch.setattr("app.services.inventarios.transfers.request_service", fake_request)

    with TestClient(app) as client:
        response = client.post(
            "/transfers",
            json={
                "id_almacen_origen": 1,
                "id_almacen_destino": 2,
                "productos": [{"id_producto": 4, "cantidad_enviada": 1}],
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 403
    assert db.statements == []


def test_transfer_details_return_404_for_missing_transfer(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    db = FakeDatabaseSession(FakeResult())
    monkeypatch.setitem(app.dependency_overrides, get_inventarios_db, lambda: db)

    with TestClient(app) as client:
        response = client.get(
            "/transfers/88/details",
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 404
    assert len(db.statements) == 1
