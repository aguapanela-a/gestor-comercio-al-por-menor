from datetime import datetime, timezone
from typing import Any, Literal

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import get_current_user, hash_password, verify_password
from app.services.identidad.dependencies import get_identity_db
from app.services.identidad.repositories import (
    change_user_password,
    create_user,
    get_employee,
    get_user,
    get_user_profile,
    get_user_with_hash,
    list_application_roles,
    list_access_audit,
    list_users,
    update_user,
)
from app.services.identidad.schemas import (
    AccessAuditResponse,
    CurrentUserResponse,
    IdentityState,
    IdentityUserResponse,
    PasswordChangeRequest,
    UserCreate,
    UserRoleResponse,
    UserRoleOption,
    UserRoleUpdate,
    UserUpdate,
)
from app.shared.audit import set_audit_details
from app.shared.authorization import (
    authorize_site_access,
    claimed_site_id,
    effective_permissions,
    get_roles,
    is_general_admin,
    has_permission,
    require_identity_resource_access,
    require_permission,
)

router = APIRouter(
    prefix="/auth",
    tags=["Autenticación"],
    dependencies=[Depends(get_current_user)],
)

accounts_router = APIRouter(
    prefix="/users",
    tags=["Usuarios"],
    dependencies=[Depends(require_identity_resource_access())],
)


def _current_user_id(current_user: dict[str, Any]) -> int:
    subject = current_user.get("sub", "")
    if not isinstance(subject, str) or not subject.isdecimal() or int(subject) < 1:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales de autenticación no válidas",
        )
    return int(subject)


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La operación entra en conflicto con datos existentes",
        ) from None


@router.get("/me", response_model=CurrentUserResponse)
def read_current_user(
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> CurrentUserResponse:
    subject = current_user["sub"]
    if not subject.isdecimal() or int(subject) < 1:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales de autenticación no válidas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    profile = get_user_profile(db, int(subject))
    if profile is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Credenciales de autenticación no válidas",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if profile["estado_usuario"] != "activo" or profile["estado_empleado"] != "activo":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La cuenta se encuentra inactiva",
        )

    return CurrentUserResponse.model_validate({
        **profile,
        "roles": sorted(get_roles(current_user)),
        "permissions": sorted(effective_permissions(current_user)),
    })


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    data: PasswordChangeRequest,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> None:
    id_usuario = _current_user_id(current_user)
    user = get_user_with_hash(db, id_usuario)
    if user is None or user["estado"] != "activo":
        raise HTTPException(status_code=401, detail="Credenciales no válidas")
    db.rollback()
    valid, _ = verify_password(
        data.current_password,
        user["password_hash"],
        user["nombre_usuario"],
    )
    if not valid:
        raise HTTPException(status_code=400, detail="La contraseña actual no es válida")
    if not change_user_password(
        db,
        id_usuario,
        hash_password(data.new_password),
        expected_password_hash=user["password_hash"],
    ):
        db.rollback()
        raise HTTPException(status_code=409, detail="No fue posible cambiar la contraseña")
    _commit_or_conflict(db)
    set_audit_details(
        request,
        action="POST /auth/password",
        object_type="identidad.usuarios",
        object_id=id_usuario,
        details={"change_type": "password_rotation"},
    )


@router.get("/audit", response_model=list[AccessAuditResponse])
def read_access_audit(
    current_user: dict[str, Any] = Depends(get_current_user),
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    id_usuario: Annotated[int | None, Query(gt=0)] = None,
    microservicio: Annotated[str | None, Query(max_length=40)] = None,
    modulo: Annotated[str | None, Query(max_length=80)] = None,
    accion: Annotated[str | None, Query(max_length=120)] = None,
    resultado: Literal["SUCCESS", "FAILURE", "DENIED"] | None = None,
    fecha_desde: datetime | None = None,
    fecha_hasta: datetime | None = None,
    texto: Annotated[str | None, Query(max_length=120)] = None,
    db: Session = Depends(get_identity_db, scope="function"),
) -> list[AccessAuditResponse]:
    if (
        fecha_desde is not None
        and fecha_hasta is not None
        and _as_utc(fecha_desde) > _as_utc(fecha_hasta)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="fecha_desde debe ser anterior o igual a fecha_hasta",
        )
    rows = list_access_audit(
        db,
        id_usuario=_current_user_id(current_user),
        limit=limit,
        offset=offset,
        id_usuario_filtro=id_usuario,
        microservicio=microservicio,
        modulo=modulo,
        accion=accion,
        resultado=resultado,
        fecha_desde=fecha_desde,
        fecha_hasta=fecha_hasta,
        texto=texto,
    )
    return [AccessAuditResponse.model_validate(row) for row in rows]


@accounts_router.get("", response_model=list[IdentityUserResponse])
def read_users(
    current_user: dict[str, Any] = Depends(get_current_user),
    id_empleado: Annotated[int | None, Query(gt=0)] = None,
    estado: Annotated[IdentityState | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    db: Session = Depends(get_identity_db, scope="function"),
) -> list[IdentityUserResponse]:
    authorized_site = None
    if not is_general_admin(current_user):
        site_id = claimed_site_id(current_user)
        if site_id is None:
            raise HTTPException(status_code=403, detail="No tiene una sede asignada")
        authorized_site = site_id
        if id_empleado is not None:
            employee = get_employee(db, id_empleado)
            if employee is None:
                raise HTTPException(status_code=404, detail="Empleado no encontrado")
            authorize_site_access(current_user, employee["id_sede"])
    rows = list_users(
        db,
        id_empleado=id_empleado,
        id_sede=authorized_site,
        estado=estado,
        limit=limit,
        offset=offset,
    )
    return [IdentityUserResponse.model_validate(row) for row in rows]


@accounts_router.get(
    "/roles",
    response_model=list[UserRoleOption],
    dependencies=[Depends(require_permission("roles.modificar"))],
)
def read_application_roles(
    db: Session = Depends(get_identity_db, scope="function"),
) -> list[UserRoleOption]:
    return [
        UserRoleOption.model_validate(row)
        for row in list_application_roles(db)
    ]


@accounts_router.get("/{id_usuario}", response_model=IdentityUserResponse)
def read_user(
    id_usuario: Annotated[int, Path(gt=0)],
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> IdentityUserResponse:
    row = get_user(db, id_usuario)
    if row is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    profile = get_user_profile(db, id_usuario)
    if profile is not None:
        authorize_site_access(current_user, profile["id_sede"])
    return IdentityUserResponse.model_validate(row)


@accounts_router.post(
    "",
    response_model=IdentityUserResponse,
    status_code=status.HTTP_201_CREATED,
)
def add_user(
    data: UserCreate,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> IdentityUserResponse:
    if data.role_code is not None:
        if not has_permission(current_user, "roles.modificar"):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tiene permisos para realizar esta operación",
            )

    employee = get_employee(db, data.id_empleado)
    if employee is None:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    authorize_site_access(current_user, employee["id_sede"])
    if employee["estado"] != "activo":
        raise HTTPException(status_code=409, detail="El empleado está inactivo")
    role = _get_application_role(db, data.role_code) if data.role_code is not None else None
    db.rollback()
    password_hash = hash_password(data.password)
    employee = get_employee(db, data.id_empleado)
    if employee is None:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    authorize_site_access(current_user, employee["id_sede"])
    if employee["estado"] != "activo":
        raise HTTPException(status_code=409, detail="El empleado está inactivo")
    role = _get_application_role(db, data.role_code) if data.role_code is not None else None
    try:
        row = create_user(
            db,
            id_empleado=data.id_empleado,
            nombre_usuario=data.nombre_usuario,
            password_hash=password_hash,
        )
        roles: list[str] = []
        if role is not None:
            _, roles = _replace_user_role(
                db,
                row["id_usuario"],
                role,
                before_roles=[],
            )
        _commit_or_conflict(db)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="El empleado ya tiene un usuario o el nombre de usuario existe",
        ) from None
    row["roles"] = roles
    set_audit_details(
        request,
        object_type="identidad.usuarios",
        object_id=row["id_usuario"],
        after=row,
    )
    return IdentityUserResponse.model_validate(row)


@accounts_router.patch("/{id_usuario}", response_model=IdentityUserResponse)
def edit_user(
    id_usuario: Annotated[int, Path(gt=0)],
    data: UserUpdate,
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> IdentityUserResponse:
    if _current_user_id(current_user) == id_usuario:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puede modificar su propia cuenta",
        )
    before = get_user(db, id_usuario)
    profile = get_user_profile(db, id_usuario)
    if profile is not None:
        authorize_site_access(current_user, profile["id_sede"])
    values = data.model_dump(exclude_unset=True)
    if any(value is None for value in values.values()):
        raise HTTPException(status_code=422, detail="Los campos no aceptan null")
    try:
        row = update_user(db, id_usuario, values)
        if row is None:
            db.rollback()
            raise HTTPException(status_code=404, detail="Usuario no encontrado")
        _commit_or_conflict(db)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=409, detail="El nombre de usuario ya existe") from None
    set_audit_details(
        request,
        object_type="identidad.usuarios",
        object_id=id_usuario,
        before=before,
        after=row,
    )
    return IdentityUserResponse.model_validate(row)


@accounts_router.delete("/{id_usuario}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_user(
    id_usuario: Annotated[int, Path(gt=0)],
    request: Request,
    current_user: dict[str, Any] = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> None:
    if _current_user_id(current_user) == id_usuario:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="No puede modificar su propia cuenta",
        )
    before = get_user(db, id_usuario)
    profile = get_user_profile(db, id_usuario)
    if profile is not None:
        authorize_site_access(current_user, profile["id_sede"])
    row = update_user(db, id_usuario, {"estado": "inactivo"})
    if row is None:
        db.rollback()
        raise HTTPException(status_code=404, detail="Usuario no encontrado")
    _commit_or_conflict(db)
    set_audit_details(
        request,
        object_type="identidad.usuarios",
        object_id=id_usuario,
        before=before,
        after=row,
    )


@accounts_router.put(
    "/{id_usuario}/role",
    response_model=UserRoleResponse,
    dependencies=[Depends(require_permission("roles.modificar"))],
)
def set_user_role(
    id_usuario: Annotated[int, Path(gt=0)],
    data: UserRoleUpdate,
    request: Request,
    db: Session = Depends(get_identity_db, scope="function"),
) -> UserRoleResponse:
    lock_clause = " FOR UPDATE" if db.get_bind().dialect.name == "postgresql" else ""
    user = db.execute(
        text(
            "SELECT id_usuario FROM identidad.usuarios "
            f"WHERE id_usuario = :id_usuario{lock_clause}"
        ),
        {"id_usuario": id_usuario},
    ).first()
    if user is None:
        raise HTTPException(status_code=404, detail="Usuario no encontrado")

    role = _get_application_role(db, data.role_code)
    before_roles, after_roles = _replace_user_role(
        db,
        id_usuario,
        role,
    )
    if before_roles != after_roles:
        _commit_or_conflict(db)
        set_audit_details(
            request,
            object_type="identidad.usuarios_roles",
            object_id=id_usuario,
            before={"roles": before_roles},
            after={"roles": after_roles},
        )
    else:
        db.rollback()

    return UserRoleResponse(id_usuario=id_usuario, role_code=role["codigo"])


def _get_application_role(db: Session, role_code: str) -> Any:
    role = db.execute(
        text("""
            SELECT id_rol, codigo
            FROM identidad.roles_aplicacion
            WHERE codigo = :role_code
        """),
        {"role_code": role_code},
    ).mappings().first()
    if role is None:
        raise HTTPException(status_code=404, detail="Rol no encontrado")
    return role


def _replace_user_role(
    db: Session,
    id_usuario: int,
    role: Any,
    *,
    before_roles: list[str] | None = None,
) -> tuple[list[str], list[str]]:
    if before_roles is None:
        before_roles = list(
            db.execute(
                text("""
                    SELECT role.codigo
                    FROM identidad.usuarios_roles AS user_role
                    JOIN identidad.roles_aplicacion AS role
                      ON role.id_rol = user_role.id_rol
                    WHERE user_role.id_usuario = :id_usuario
                    ORDER BY role.codigo
                """),
                {"id_usuario": id_usuario},
            ).scalars()
        )
    after_roles = [role["codigo"]]
    if before_roles != after_roles:
        if before_roles:
            db.execute(
                text("DELETE FROM identidad.usuarios_roles WHERE id_usuario = :id_usuario"),
                {"id_usuario": id_usuario},
            )
        db.execute(
            text("""
                INSERT INTO identidad.usuarios_roles (id_usuario, id_rol)
                VALUES (:id_usuario, :id_rol)
            """),
            {"id_usuario": id_usuario, "id_rol": role["id_rol"]},
        )
    return before_roles, after_roles


__all__ = ["accounts_router", "router"]
