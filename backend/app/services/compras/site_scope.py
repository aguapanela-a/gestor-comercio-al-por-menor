from typing import Any

from fastapi import HTTPException, Request

from app.shared.authorization import (
    authorize_site_access,
    claimed_site_id,
    is_general_admin,
)
from app.shared.clients import request_service
from app.shared.exceptions import RemoteServiceError


def bearer_token(request: Request) -> str:
    scheme, _, token = request.headers.get("authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Credenciales no válidas")
    return token


def validate_warehouse(
    request: Request,
    id_almacen: int,
    *,
    require_active: bool = False,
) -> dict[str, Any]:
    try:
        warehouse = request_service(
            "organizacion",
            "GET",
            f"/warehouses/{id_almacen}",
            bearer_token=bearer_token(request),
        )
    except RemoteServiceError as error:
        if error.status_code == 404:
            raise HTTPException(status_code=404, detail="Almacén no encontrado") from None
        raise HTTPException(
            status_code=503 if error.status_code >= 500 else 502,
            detail="No fue posible validar el almacén en Organización",
        ) from None
    if (
        not isinstance(warehouse, dict)
        or warehouse.get("id_almacen") != id_almacen
        or not isinstance(warehouse.get("id_sede"), int)
        or (require_active and warehouse.get("estado") != "activo")
    ):
        raise HTTPException(status_code=502, detail="Respuesta inválida de Organización")
    return warehouse


def authorize_warehouse(
    request: Request,
    current_user: dict[str, Any],
    id_almacen: int,
    *,
    require_active: bool = False,
) -> dict[str, Any]:
    warehouse = validate_warehouse(
        request,
        id_almacen,
        require_active=require_active,
    )
    authorize_site_access(current_user, warehouse["id_sede"])
    return warehouse


def authorized_warehouse_ids(
    request: Request,
    current_user: dict[str, Any],
) -> list[int] | None:
    if is_general_admin(current_user):
        return None
    id_sede = claimed_site_id(current_user)
    if id_sede is None:
        raise HTTPException(status_code=403, detail="No tiene una sede asignada")
    token = bearer_token(request)
    warehouse_ids: set[int] = set()
    offset = 0
    while True:
        try:
            rows = request_service(
                "organizacion",
                "GET",
                "/warehouses",
                bearer_token=token,
                params={"id_sede": id_sede, "limit": 100, "offset": offset},
            )
        except RemoteServiceError as error:
            raise HTTPException(
                status_code=503 if error.status_code >= 500 else 502,
                detail="No fue posible consultar los almacenes autorizados",
            ) from None
        if not isinstance(rows, list) or any(
            not isinstance(row, dict)
            or not isinstance(row.get("id_almacen"), int)
            or row.get("id_sede") != id_sede
            for row in rows
        ):
            raise HTTPException(
                status_code=502,
                detail="Respuesta inválida de Organización",
            )
        warehouse_ids.update(row["id_almacen"] for row in rows)
        if len(rows) < 100:
            return sorted(warehouse_ids)
        offset += len(rows)


__all__ = [
    "authorize_warehouse",
    "authorized_warehouse_ids",
    "bearer_token",
    "validate_warehouse",
]
