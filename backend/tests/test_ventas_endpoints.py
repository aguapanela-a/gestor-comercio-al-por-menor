from datetime import datetime

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.security import create_access_token
from app.services.ventas.dependencies import get_ventas_db
from app.services.ventas.main import app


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

    def execute(self, statement, parameters=None):
        self.statements.append((str(statement), parameters))
        return self.results.pop(0) if self.results else FakeResult()

    def commit(self):
        self.commits += 1

    def rollback(self):
        pass


@pytest.fixture
def auth_token(monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setattr(settings, "jwt_secret_key", "sales-test-signing-key")
    return create_access_token({"sub": "1", "roles": ["administrador_general"]})


def test_customer_create_is_local_to_sales_database(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    customer = {
        "id_cliente": 15,
        "tipo_documento": "CC",
        "num_documento": "10015",
        "nombre_completo": "Cliente",
        "correo": None,
        "telefono": None,
        "estado": "activo",
    }
    db = FakeDatabaseSession(FakeResult([customer]))
    monkeypatch.setitem(app.dependency_overrides, get_ventas_db, lambda: db)

    with TestClient(app) as client:
        response = client.post(
            "/customers",
            json={
                "tipo_documento": "CC",
                "num_documento": "10015",
                "nombre_completo": "Cliente",
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 201, response.json()
    assert response.json() == customer
    assert "ventas.clientes" in db.statements[0][0]
    assert db.commits == 1


def test_order_listing_queries_parent_table_for_any_site(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    order = {
        "id_pedido": 21,
        "id_sede": 7,
        "id_almacen": 7,
        "id_cliente": 15,
        "id_empleado": 5,
        "fecha_pedido": datetime(2026, 1, 2),
        "estado": "pendiente",
        "total_registrado": "30.00",
    }
    db = FakeDatabaseSession(FakeResult([order]))
    monkeypatch.setitem(app.dependency_overrides, get_ventas_db, lambda: db)

    with TestClient(app) as client:
        response = client.get(
            "/orders",
            params={"id_sede": 7, "id_cliente": 15, "estado": "pendiente"},
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 200
    assert response.json()[0]["id_pedido"] == 21
    query = db.statements[0][0]
    assert "FROM ventas.pedidos_venta" in query
    assert "pedidos_venta_sede_norte" not in query
    assert "pedidos_venta_sede_sur" not in query
    assert "pedidos_venta_sede_centro" not in query
    assert "pedidos_venta_sede_distribucion" not in query
    assert db.statements[0][1]["id_sede"] == 7


def test_new_site_order_is_inserted_through_parent_table(
    monkeypatch: pytest.MonkeyPatch,
    auth_token: str,
) -> None:
    customer = {
        "id_cliente": 15,
        "tipo_documento": "CC",
        "num_documento": "10015",
        "nombre_completo": "Cliente",
        "correo": None,
        "telefono": None,
        "estado": "activo",
    }
    order = {
        "id_pedido": 21,
        "id_sede": 7,
        "id_almacen": 70,
        "id_cliente": 15,
        "id_empleado": 5,
        "fecha_pedido": datetime(2026, 1, 2),
        "estado": "pendiente",
        "total_registrado": "30.00",
    }
    db = FakeDatabaseSession(
        FakeResult(),
        FakeResult(),
        FakeResult([customer]),
        FakeResult([order]),
    )
    remote_responses = {
        ("organizacion", "/sedes/7"): {
            "id_sede": 7,
            "estado": "activo",
        },
        ("organizacion", "/warehouses/70"): {
            "id_almacen": 70,
            "id_sede": 7,
            "estado": "activo",
        },
        ("identidad", "/employees/5"): {
            "id_empleado": 5,
            "id_sede": 7,
            "estado": "activo",
        },
        ("catalogo", "/products/12"): {
            "id_producto": 12,
            "estado": "activo",
            "precio_lista": "30.00",
        },
    }
    def request_inventory(service, _method, path, **_kwargs):
        assert service == "inventarios"
        assert path == "/stock"
        return [
            {
                "id_almacen": 70,
                "id_producto": 12,
                "existencia_actual": 10,
            }
        ]

    monkeypatch.setattr(
        "app.services.ventas.orders.request_service",
        lambda service, method, path, **kwargs: (
            request_inventory(service, method, path, **kwargs)
            if service == "inventarios"
            else remote_responses[(service, path)]
        ),
    )
    monkeypatch.setitem(app.dependency_overrides, get_ventas_db, lambda: db)

    with TestClient(app) as client:
        response = client.post(
            "/orders",
            json={
                "id_sede": 7,
                "id_almacen": 70,
                "id_cliente": 15,
                "id_empleado": 5,
                "productos": [{"id_producto": 12, "cantidad": 1}],
            },
            headers={"Authorization": f"Bearer {auth_token}"},
        )

    assert response.status_code == 201, response.json()
    assert response.json()["id_sede"] == 7
    order_insert = next(
        statement for statement in db.statements
        if "INSERT INTO ventas.pedidos_venta" in statement[0]
    )
    detail_insert = next(
        statement for statement in db.statements
        if "INSERT INTO ventas.detalle_pedido" in statement[0]
    )
    assert order_insert[1]["id_sede"] == 7
    assert detail_insert[1]["id_sede"] == 7


def test_sales_user_cannot_create_order_in_another_site(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "jwt_secret_key", "sales-test-signing-key")
    token = create_access_token(
        {
            "sub": "1",
            "id_sede": 7,
            "roles": ["empleado_ventas"],
        }
    )
    db = FakeDatabaseSession()
    remote_call = False

    def fail_if_called(*_args, **_kwargs):
        nonlocal remote_call
        remote_call = True
        raise AssertionError("No debe consultar referencias de otra sede")

    monkeypatch.setattr("app.services.ventas.orders.request_service", fail_if_called)
    monkeypatch.setitem(app.dependency_overrides, get_ventas_db, lambda: db)

    with TestClient(app) as client:
        response = client.post(
            "/orders",
            json={
                "id_sede": 6,
                "id_almacen": 60,
                "id_cliente": 15,
                "id_empleado": 5,
                "productos": [{"id_producto": 12, "cantidad": 1}],
            },
            headers={"Authorization": f"Bearer {token}"},
        )

    assert response.status_code == 403
    assert remote_call is False
    assert db.statements == []


