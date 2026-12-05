from fastapi import HTTPException
import pytest

from app.shared.authorization import (
    authorize_site_access,
    claimed_site_id,
    effective_permissions,
    get_roles,
    has_permission,
    is_general_admin,
)


def test_claimed_site_is_read_from_identity():
    assert claimed_site_id({"id_sede": 1}) == 1
    assert claimed_site_id({"id_sede": "2"}) == 2
    assert claimed_site_id({"id_sede": None}) is None


def test_general_admin_can_cross_sites():
    assert is_general_admin({"roles": ["administrador_general"]})
    authorize_site_access({"roles": ["administrador_general"], "id_sede": 1}, 7)


def test_removed_generic_administrator_is_not_authorized():
    claims = {"roles": ["administrador"], "id_sede": 1}

    assert not is_general_admin(claims)
    assert not has_permission(claims, "ventas.gestionar_sede")


def test_site_employee_cannot_cross_sites():
    claims = {"roles": ["empleado_ventas"], "id_sede": 1}
    try:
        authorize_site_access(claims, 2)
        assert False, "Debe rechazar el acceso a otra sede"
    except HTTPException as error:
        assert error.status_code == 403


def test_purchasing_and_sales_employees_can_read_site_employee_references():
    for role in ("empleado_compras", "empleado_ventas"):
        claims = {"roles": [role], "id_sede": 1}
        assert has_permission(claims, "empleados.consultar_sede")


def test_token_permissions_override_static_role_fallback():
    claims = {
        "id_sede": 7,
        "roles": ["administrador_sede"],
        "permissions": [],
    }

    assert not has_permission(claims, "ventas.gestionar_sede")


@pytest.mark.parametrize(
    ("claims", "expected"),
    [
        (
            {"roles": ["administrador_general"], "permissions": []},
            {"*"},
        ),
        (
            {
                "roles": ["empleado_ventas"],
                "permissions": ["ventas.consultar_sede"],
            },
            {"ventas.consultar_sede"},
        ),
        (
            {
                "roles": ["empleado_ventas", "empleado_compras"],
                "id_sede": 3,
            },
            {
                "catalogo.consultar",
                "organizacion.consultar",
                "empleados.consultar_sede",
                "inventarios.consultar_sede",
                "ventas.consultar_sede",
                "ventas.gestionar_sede",
                "reportes.sede",
                "compras.consultar_sede",
                "compras.gestionar_sede",
            },
        ),
        (
            {"roles": [], "permissions": [], "id_sede": 3},
            set(),
        ),
        (
            {
                "roles": ["empleado_ventas"],
                "permissions": [],
                "id_sede": 3,
            },
            set(),
        ),
    ],
    ids=[
        "general-administrator",
        "specific-permissions",
        "multiple-roles-with-legacy-token",
        "no-roles",
        "role-without-permissions",
    ],
)
def test_effective_permissions_match_role_and_token_rules(
    claims: dict,
    expected: set[str],
) -> None:
    assert effective_permissions(claims) == expected


def test_legacy_roleless_site_token_keeps_only_read_permissions() -> None:
    permissions = effective_permissions({"roles": [], "id_sede": 3})

    assert "ventas.consultar_sede" in permissions
    assert "ventas.gestionar_sede" not in permissions


def test_roles_support_new_and_legacy_names():
    assert "administrador_sede" in get_roles({"roles": ["administrador_sede"]})
    assert "administrador" not in get_roles({"cargo": "administrador"})
