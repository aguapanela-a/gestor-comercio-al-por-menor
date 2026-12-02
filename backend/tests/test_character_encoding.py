from typing import Any

import pytest
from pydantic import ValidationError
from starlette.responses import JSONResponse

from app.services.identidad.schemas import AccessAuditResponse
from app.services.ventas import repositories as sales_repositories


class FakeResult:
    def __init__(self, rows: list[dict[str, Any]]) -> None:
        self.rows = rows

    def mappings(self) -> "FakeResult":
        return self

    def all(self) -> list[dict[str, Any]]:
        return self.rows

    def first(self) -> dict[str, Any] | None:
        return self.rows[0] if self.rows else None


class FakeDatabaseSession:
    def __init__(self, *results: FakeResult) -> None:
        self.results = list(results)

    def execute(self, *_args: Any, **_kwargs: Any) -> FakeResult:
        return self.results.pop(0) if self.results else FakeResult([])


def test_audit_schema_error_preserves_spanish_accents() -> None:
    with pytest.raises(ValidationError) as error:
        AccessAuditResponse.model_validate({
            "id_auditoria": 1,
            "id_usuario": None,
            "fecha_hora": "2026-01-01T00:00:00Z",
            "accion": "consulta",
            "objeto_consultado": "prueba",
            "microservicio": "identidad",
            "modulo": "auth",
            "resultado": "SUCCESS",
            "detalles": [],
        })

    assert "Los detalles de auditoría deben ser un objeto JSON" in str(error.value)


def test_sales_return_errors_preserve_devolucion_and_aprobacion_accents(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        sales_repositories,
        "list_order_details",
        lambda *_args, **_kwargs: [{"id_producto": 10, "cantidad": 1}],
    )
    with pytest.raises(ValueError) as return_error:
        sales_repositories.create_return(
            FakeDatabaseSession(FakeResult([])),  # type: ignore[arg-type]
            id_pedido=20,
            id_sede=4,
            motivo="Prueba",
            products=[{"id_producto": 10, "cantidad": 2}],
        )
    assert str(return_error.value) == (
        "La cantidad solicitada supera la cantidad vendida pendiente de devolución"
    )

    monkeypatch.setattr(
        sales_repositories,
        "get_return",
        lambda *_args, **_kwargs: {"id_devolucion": 3, "id_pedido": 20, "estado": "pendiente"},
    )
    monkeypatch.setattr(
        sales_repositories,
        "lock_order",
        lambda *_args, **_kwargs: {"id_pedido": 20, "estado": "pendiente"},
    )
    with pytest.raises(ValueError) as approval_error:
        sales_repositories.resolve_return(
            FakeDatabaseSession(FakeResult([{"id_devolucion": 3, "id_pedido": 20, "estado": "pendiente"}])),  # type: ignore[arg-type]
            id_devolucion=3,
            approve=True,
        )
    assert str(approval_error.value) == (
        "El pedido no admite la aprobación de devoluciones"
    )


def test_fastapi_json_response_body_is_utf8() -> None:
    message = "La sesión y la contraseña de devolución se verificaron: ¿correcto?"
    response = JSONResponse({"detail": message})

    assert response.headers["content-type"] == "application/json"
    assert message in response.body.decode("utf-8")
