from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password, verify_password
from app.services.identidad.dependencies import get_identity_db
from app.services.identidad.schemas import LoginRequest, LoginResponse, UserResponse
from app.shared.audit import set_audit_details

router = APIRouter(prefix="/auth", tags=["Autenticación"])


@router.post("/login", response_model=LoginResponse)
def login(
    data: LoginRequest,
    request: Request,
    db: Session = Depends(get_identity_db, scope="function"),
) -> LoginResponse:
    query = text("""
        SELECT u.id_usuario, u.id_empleado, u.nombre_usuario, u.password_hash,
               u.estado AS estado_usuario, e.estado AS estado_empleado,
               e.nombre_completo, e.cargo, e.id_sede
        FROM identidad.usuarios u
        INNER JOIN identidad.empleados e ON e.id_empleado = u.id_empleado
        WHERE u.nombre_usuario = :nombre_usuario
    """)
    user = db.execute(
        query,
        {"nombre_usuario": data.nombre_usuario},
    ).mappings().first()
    db.rollback()
    audit_context = getattr(request.state, "audit_context", None)
    if user is not None and audit_context is not None:
        set_audit_details(
            request,
            action="POST /auth/login",
            object_type="identidad.usuario",
            object_id=user["id_usuario"],
            details={"authentication": "login"},
        )
        audit_context.actor_id = int(user["id_usuario"])

    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Usuario o contraseña incorrectos",
    )
    if not user:
        raise credentials_error

    if user["estado_usuario"] != "activo" or user["estado_empleado"] != "activo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta se encuentra inactiva",
        )

    valid, needs_upgrade = verify_password(
        data.password,
        user["password_hash"],
        user["nombre_usuario"],
    )
    if not valid:
        raise credentials_error

    if needs_upgrade:
        result = db.execute(
            text("""
                UPDATE identidad.usuarios
                SET password_hash = :password_hash
                WHERE id_usuario = :id_usuario
                  AND estado = 'activo'
                  AND password_hash = :current_password_hash
            """),
            {
                "password_hash": hash_password(data.password),
                "id_usuario": user["id_usuario"],
                "current_password_hash": user["password_hash"],
            },
        )
        if result.rowcount != 1:
            db.rollback()
            raise credentials_error

    role_permissions = list(
        db.execute(
            text("""
                SELECT role.codigo AS role_code,
                       permission.codigo AS permission_code
                FROM identidad.usuarios_roles AS user_role
                JOIN identidad.roles_aplicacion AS role
                  ON role.id_rol = user_role.id_rol
                LEFT JOIN identidad.roles_permisos AS role_permission
                  ON role_permission.id_rol = role.id_rol
                LEFT JOIN identidad.permisos_aplicacion AS permission
                  ON permission.id_permiso = role_permission.id_permiso
                WHERE user_role.id_usuario = :id_usuario
                ORDER BY role.codigo, permission.codigo
            """),
            {"id_usuario": user["id_usuario"]},
        ).mappings()
    )
    roles = sorted({row["role_code"] for row in role_permissions})
    permissions = sorted({
        row["permission_code"]
        for row in role_permissions
        if row["permission_code"] is not None
    })

    token = create_access_token(
        {
            "sub": str(user["id_usuario"]),
            "id_usuario": user["id_usuario"],
            "id_empleado": user["id_empleado"],
            "cargo": user["cargo"],
            "id_sede": user["id_sede"],
            "roles": roles,
            "permissions": permissions,
        }
    )
    db.commit()

    return LoginResponse(
        access_token=token,
        user=UserResponse(
            id_usuario=user["id_usuario"],
            id_empleado=user["id_empleado"],
            nombre_usuario=user["nombre_usuario"],
            nombre_completo=user["nombre_completo"],
            cargo=user["cargo"],
            id_sede=user["id_sede"],
        ),
    )

__all__ = ["router"]
