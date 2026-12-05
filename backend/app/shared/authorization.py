from collections.abc import Callable
from typing import Any

from fastapi import Depends, HTTPException, Request, status

from app.core.security import get_current_user


SITE_ADMIN_PERMISSIONS = frozenset({
    "catalogo.consultar",
    "organizacion.consultar",
    "usuarios.consultar_sede",
    "usuarios.administrar",
    "empleados.consultar_sede",
    "empleados.administrar_sede",
    "almacenes.administrar_sede",
    "inventarios.consultar_sede",
    "compras.consultar_sede",
    "compras.gestionar_sede",
    "ventas.consultar_sede",
    "ventas.gestionar_sede",
    "reportes.sede",
})

ROLE_PERMISSIONS = {
    "administrador_general": frozenset({"*"}),
    "administrador_sede": SITE_ADMIN_PERMISSIONS,
    "encargado_almacen": frozenset({
        "catalogo.consultar",
        "organizacion.consultar",
        "inventarios.consultar_sede",
        "inventarios.operar_almacen",
        "reportes.sede",
    }),
    "empleado_compras": frozenset({
        "catalogo.consultar",
        "organizacion.consultar",
        "empleados.consultar_sede",
        "compras.consultar_sede",
        "compras.gestionar_sede",
        "reportes.sede",
    }),
    "empleado_ventas": frozenset({
        "catalogo.consultar",
        "organizacion.consultar",
        "empleados.consultar_sede",
        "inventarios.consultar_sede",
        "ventas.consultar_sede",
        "ventas.gestionar_sede",
        "reportes.sede",
    }),
    "empleado_consulta": frozenset({
        "catalogo.consultar",
        "organizacion.consultar",
        "usuarios.consultar_sede",
        "empleados.consultar_sede",
        "inventarios.consultar_sede",
        "compras.consultar_sede",
        "ventas.consultar_sede",
        "reportes.sede",
    }),
    "auditor": frozenset({
        "catalogo.consultar",
        "organizacion.consultar",
        "usuarios.consultar_sede",
        "empleados.consultar_sede",
        "inventarios.consultar_sede",
        "compras.consultar_sede",
        "ventas.consultar_sede",
        "auditoria.consultar",
        "reportes.sede",
    }),
}

SERVICE_PERMISSIONS = {
    "catalogo": ("catalogo.consultar", "catalogo.administrar"),
    "organizacion": ("organizacion.consultar", "organizacion.administrar"),
    "compras": ("compras.consultar_sede", "compras.gestionar_sede"),
    "inventarios": ("inventarios.consultar_sede", "inventarios.operar_almacen"),
    "ventas": ("ventas.consultar_sede", "ventas.gestionar_sede"),
    "reportes": ("reportes.sede", "reportes.sede"),
}


def get_roles(claims: dict[str, Any]) -> set[str]:
    raw_roles = claims.get("roles")
    if isinstance(raw_roles, list):
        return {role for role in raw_roles if isinstance(role, str)}
    return set()


def is_general_admin(claims: dict[str, Any]) -> bool:
    return "administrador_general" in get_roles(claims)


def effective_permissions(claims: dict[str, Any]) -> set[str]:
    if is_general_admin(claims):
        return {"*"}

    token_permissions = claims.get("permissions")
    if isinstance(token_permissions, list):
        return {
            permission
            for permission in token_permissions
            if isinstance(permission, str)
        }

    roles = get_roles(claims)
    if roles:
        return set().union(*(ROLE_PERMISSIONS.get(role, frozenset()) for role in roles))

    # Legacy JWTs contain a signed site claim but no role list. Keep them
    # limited to site-scoped reads while they expire; never infer privilege
    # from the free-form job-title claim.
    if claimed_site_id(claims) is None:
        return set()

    known_permissions = set().union(*ROLE_PERMISSIONS.values())
    known_permissions.update(
        permission
        for service_permissions in SERVICE_PERMISSIONS.values()
        for permission in service_permissions
    )
    return {
        permission
        for permission in known_permissions
        if permission.endswith((".consultar_sede", ".consultar"))
        or permission == "reportes.sede"
    }


def has_permission(claims: dict[str, Any], permission: str) -> bool:
    permissions = effective_permissions(claims)
    return "*" in permissions or permission in permissions


def claimed_site_id(claims: dict[str, Any]) -> int | None:
    value = claims.get("id_sede")
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value if value > 0 else None
    if isinstance(value, str) and value.isdecimal():
        site_id = int(value)
        return site_id if site_id > 0 else None
    return None


def authorize_site_access(
    claims: dict[str, Any],
    id_sede: int | None,
) -> None:
    if id_sede is None:
        return
    if is_general_admin(claims):
        return
    if claimed_site_id(claims) != id_sede:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No tiene autorización para acceder a esta sede",
        )


def require_permission(permission: str) -> Callable[..., dict[str, Any]]:
    def dependency(
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if not has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para realizar esta operación",
            )
        return current_user

    return dependency


def require_service_access(service: str) -> Callable[..., dict[str, Any]]:
    if service not in SERVICE_PERMISSIONS:
        raise ValueError(f"Servicio sin permisos configurados: {service}")

    def dependency(
        request: Request,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        read_permission, write_permission = SERVICE_PERMISSIONS[service]
        if (
            service == "inventarios"
            and request.url.path in {"/stock/sales-dispatches", "/stock/sales-returns"}
        ):
            read_permission = "ventas.consultar_sede"
            write_permission = "ventas.gestionar_sede"
        if (
            service == "inventarios"
            and request.url.path == "/stock/purchase-receipts"
        ):
            read_permission = "compras.consultar_sede"
            write_permission = "compras.gestionar_sede"
        permission = (
            read_permission
            if request.method.upper() in {"GET", "HEAD", "OPTIONS"}
            else write_permission
        )
        if service == "organizacion" and request.url.path.startswith("/warehouses"):
            if request.method.upper() not in {"GET", "HEAD", "OPTIONS"} and has_permission(
                current_user, "almacenes.administrar_sede"
            ):
                return current_user
        if not has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para realizar esta operación",
            )
        return current_user

    return dependency


def require_identity_resource_access() -> Callable[..., dict[str, Any]]:
    def dependency(
        request: Request,
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        is_employee_route = request.url.path.startswith("/employees")
        permission = (
            "empleados.consultar_sede"
            if request.method.upper() in {"GET", "HEAD", "OPTIONS"}
            else "empleados.administrar_sede"
        ) if is_employee_route else (
            "usuarios.consultar_sede"
            if request.method.upper() in {"GET", "HEAD", "OPTIONS"}
            else "usuarios.administrar"
        )
        if not has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para realizar esta operación",
            )
        return current_user

    return dependency


def require_roles(*allowed_roles: str) -> Callable[..., dict[str, Any]]:
    def dependency(
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> dict[str, Any]:
        if not (get_roles(current_user) & set(allowed_roles)):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para realizar esta operación",
            )
        return current_user

    return dependency

