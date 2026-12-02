from fastapi import HTTPException

from app.shared.authorization import (
    authorize_site_access,
    claimed_site_id,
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


def test_legacy_administrator_is_limited_to_its_claimed_site():
    claims = {"roles": ["administrador"], "id_sede": 1}

    assert not is_general_admin(claims)
    assert has_permission(claims, "ventas.gestionar_sede")
    try:
        authorize_site_access(claims, 2)
        assert False, "Un administrador legacy no debe acceder a otra sede"
    except HTTPException as error:
        assert error.status_code == 403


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


def test_roles_support_new_and_legacy_names():
    assert "administrador_sede" in get_roles({"roles": ["administrador_sede"]})
    assert "administrador" not in get_roles({"cargo": "administrador"})
