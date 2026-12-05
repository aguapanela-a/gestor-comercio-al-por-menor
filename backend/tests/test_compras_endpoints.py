import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token
from app.services.compras.dependencies import get_compras_db
from app.services.compras.main import app


class FakeResult:
    def __init__(self, rows=None) -> None:
        self.rows = rows or []

    def mappings(self):
        return self

    def all(self):
        return self.rows

    def first(self):
        return self.rows[0] if self.rows else None

    def one(self):
        return self.rows[0]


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
    monkeypatch.setattr(settings, "jwt_secret_key", "purchase-test-signing-key")
    return create_access_token({"sub": "1", "roles": ["administrador_general"]})


def test_purchase_endpoints_require_jwt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db = FakeDatabaseSession()
    monkeypatch.setitem(app.dependency_overrides, get_compras_db, lambda: db)

    with TestClient(app) as client:
        response = client.get("/suppliers")

    assert response.status_code == 401
    assert db.statements == []


def test_supplier_create_returns_only_supplier_fields(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    supplier = {
        "id_proveedor": 8,
        "identificacion": "SUP-8",
        "razon_social": "Proveedor Uno",
        "ciudad": None,
        "correo": None,
        "telefono": None,
        "estado": "activo",
    }
    db = FakeDatabaseSession(FakeResult([supplier]))
    monkeypatch.setitem(app.dependency_overrides, get_compras_db, lambda: db)

    with TestClient(app) as client:
        response = client.post(
            "/suppliers",
            json={
                "identificacion": "SUP-8",
                "razon_social": "Proveedor Uno",
                "estado": "activo",
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 201, response.text
    assert response.json() == supplier
    assert db.statements[0][1]["identificacion"] == "SUP-8"
    assert db.commits == 1


def test_order_detail_404_when_missing(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    db = FakeDatabaseSession(FakeResult())
    monkeypatch.setitem(app.dependency_overrides, get_compras_db, lambda: db)

    with TestClient(app) as client:
        response = client.get(
            "/purchase-orders/404/details",
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 404
    assert len(db.statements) == 1


def test_product_supplier_write_checks_catalog_service(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    supplier = {
        "id_proveedor": 8,
        "identificacion": "SUP-8",
        "razon_social": "Proveedor Uno",
        "ciudad": None,
        "correo": None,
        "telefono": None,
        "estado": "activo",
    }
    relation = {
        "id_producto": 4,
        "id_proveedor": 8,
        "costo_referencia": "25.50",
        "plazo_entrega_dias": 3,
        "estado": "activo",
    }
    db = FakeDatabaseSession(FakeResult(), FakeResult([supplier]), FakeResult([relation]))
    monkeypatch.setitem(app.dependency_overrides, get_compras_db, lambda: db)
    calls = []

    def fake_request(service, method, path, **kwargs):
        calls.append((service, method, path))
        return {"id_producto": 4, "estado": "activo"}

    monkeypatch.setattr("app.services.compras.suppliers.request_service", fake_request)

    with TestClient(app) as client:
        response = client.put(
            "/product-suppliers/4/8",
            json={
                "id_producto": 4,
                "id_proveedor": 8,
                "costo_referencia": "25.50",
                "plazo_entrega_dias": 3,
                "estado": "activo",
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 200, response.text
    assert calls == [("catalogo", "GET", "/products/4")]
    assert "ON CONFLICT (id_producto, id_proveedor)" in db.statements[2][0]
    assert db.statements[2][1]["id_producto"] == 4
    assert db.statements[2][1]["id_proveedor"] == 8
    assert db.commits == 1


def test_purchase_order_listing_is_scoped_to_claimed_site(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "jwt_secret_key", "purchase-test-signing-key")
    token = create_access_token(
        {"sub": "1", "id_sede": 7, "roles": ["empleado_compras"]}
    )
    order = {
        "id_orden_compra": 10,
        "id_proveedor": 8,
        "id_almacen_destino": 70,
        "id_empleado_creador": 3,
        "fecha_orden": "2026-01-01T10:00:00",
        "fecha_estimada": "2026-01-05",
        "estado": "pendiente",
    }
    db = FakeDatabaseSession(FakeResult([order]))
    monkeypatch.setitem(app.dependency_overrides, get_compras_db, lambda: db)
    monkeypatch.setattr(
        "app.services.compras.site_scope.request_service",
        lambda *_args, **_kwargs: [
            {"id_almacen": 70, "id_sede": 7, "estado": "activo"}
        ],
    )

    with TestClient(app) as client:
        response = client.get(
            "/purchase-orders",
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 200
    assert response.json()[0]["id_almacen_destino"] == 70
    query, parameters = db.statements[0]
    assert "id_almacen_destino IN (:warehouse_0)" in query
    assert parameters["warehouse_0"] == 70


def test_purchase_receipt_calls_inventory_with_destination_and_delta(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    order = {
        "id_orden_compra": 10,
        "id_proveedor": 8,
        "id_almacen_destino": 70,
        "id_empleado_creador": 3,
        "fecha_orden": "2026-01-01T10:00:00",
        "fecha_estimada": "2026-01-05",
        "estado": "pendiente",
    }
    detail_before = {
        "id_orden_compra": 10,
        "id_producto": 101,
        "cantidad_solicitada": 5,
        "cantidad_recibida": 0,
        "cantidad_pendiente": 5,
    }
    receipt = {
        "id_recepcion": 44,
        "id_orden_compra": 10,
        "fecha_recepcion": "2026-01-02T10:00:00",
        "estado": "procesada",
    }
    db = FakeDatabaseSession(
        FakeResult(),
        FakeResult(),
        FakeResult([order]),
        FakeResult([detail_before]),
        FakeResult([order]),
        FakeResult([detail_before]),
        FakeResult([receipt]),
        FakeResult(),
        FakeResult(),
    )
    monkeypatch.setitem(app.dependency_overrides, get_compras_db, lambda: db)
    monkeypatch.setattr(
        "app.services.compras.site_scope.request_service",
        lambda *_args, **_kwargs: {
            "id_almacen": 70,
            "id_sede": 7,
            "estado": "activo",
        },
    )
    inventory_calls = []

    def fake_inventory(service, method, path, **kwargs):
        inventory_calls.append((service, method, path, kwargs))
        return {
            "id_recepcion": 44,
            "id_orden_compra": 10,
            "id_sede": 7,
            "id_almacen": 70,
        }

    monkeypatch.setattr(
        "app.services.compras.receipts.request_service",
        fake_inventory,
    )

    with TestClient(app) as client:
        response = client.post(
            "/receipts/purchase-orders/10",
            json={"productos": [{"id_producto": 101, "cantidad_total_recibida": 2}]},
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 201
    assert len(inventory_calls) == 1
    assert inventory_calls[0][:3] == (
        "inventarios",
        "POST",
        "/stock/purchase-receipts",
    )
    payload = inventory_calls[0][3]["json_body"]
    assert payload["id_almacen"] == 70
    assert payload["id_sede"] == 7
    assert payload["productos"] == [
        {
            "id_producto": 101,
            "cantidad_delta": 2,
            "cantidad_acumulada": 2,
        }
    ]
    assert db.commits == 1


def test_purchase_receipt_retry_does_not_call_inventory(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    order = {
        "id_orden_compra": 10,
        "id_almacen_destino": 70,
        "estado": "recibida_parcial",
    }
    detail = {
        "id_orden_compra": 10,
        "id_producto": 101,
        "cantidad_solicitada": 5,
        "cantidad_recibida": 2,
        "cantidad_pendiente": 3,
    }
    db = FakeDatabaseSession(
        FakeResult(),
        FakeResult(),
        FakeResult([order]),
        FakeResult([detail]),
        FakeResult([order]),
        FakeResult([detail]),
    )
    monkeypatch.setitem(app.dependency_overrides, get_compras_db, lambda: db)
    monkeypatch.setattr(
        "app.services.compras.site_scope.request_service",
        lambda *_args, **_kwargs: {
            "id_almacen": 70,
            "id_sede": 7,
            "estado": "activo",
        },
    )
    inventory_calls = []
    monkeypatch.setattr(
        "app.services.compras.receipts.request_service",
        lambda *args, **kwargs: inventory_calls.append((args, kwargs)),
    )

    with TestClient(app) as client:
        response = client.post(
            "/receipts/purchase-orders/10",
            json={"productos": [{"id_producto": 101, "cantidad_total_recibida": 2}]},
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 200
    assert inventory_calls == []
    assert db.commits == 1


def test_purchase_order_creation_rejects_another_site_warehouse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "jwt_secret_key", "purchase-test-signing-key")
    token = create_access_token(
        {"sub": "1", "id_sede": 7, "roles": ["empleado_compras"]}
    )
    supplier = {
        "id_proveedor": 8,
        "estado": "activo",
    }
    db = FakeDatabaseSession(FakeResult(), FakeResult(), FakeResult([supplier]))
    monkeypatch.setitem(app.dependency_overrides, get_compras_db, lambda: db)
    remote_calls = []

    def fake_request(service, _method, path, **_kwargs):
        remote_calls.append((service, path))
        return {
            "id_almacen": 60,
            "id_sede": 6,
            "estado": "activo",
        }

    monkeypatch.setattr(
        "app.services.compras.purchase_orders.request_service",
        fake_request,
    )

    with TestClient(app) as client:
        response = client.post(
            "/purchase-orders",
            json={
                "id_proveedor": 8,
                "id_almacen_destino": 60,
                "id_empleado_creador": 3,
                "fecha_estimada": "2026-01-05",
                "productos": [{"id_producto": 4, "cantidad_solicitada": 1}],
            },
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 403
    assert remote_calls == [("organizacion", "/warehouses/60")]
    assert not any(
        "INSERT INTO compras.ordenes_compra" in statement
        for statement, _ in db.statements
    )
