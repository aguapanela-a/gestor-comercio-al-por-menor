from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Request, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import get_current_user
from app.shared.clients import request_service
from app.shared.exceptions import RemoteServiceError
from app.services.identidad.dependencies import get_identity_db
from app.services.identidad.repositories import (
    create_employee,
    get_employee,
    list_job_titles,
    list_employees,
    update_employee,
)
from app.services.identidad.schemas import (
    EmployeeCreate,
    EmployeeResponse,
    EmployeeUpdate,
    IdentityState,
    JobTitleResponse,
)
from app.shared.audit import set_audit_details
from app.shared.authorization import (
    authorize_site_access,
    claimed_site_id,
    is_general_admin,
    require_identity_resource_access,
)

router = APIRouter(
    prefix="/employees",
    tags=["Empleados"],
    dependencies=[Depends(require_identity_resource_access())],
)


def _commit_or_conflict(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La operación entra en conflicto con datos existentes",
        ) from None


def _validate_site_reference(request: Request, id_sede: int) -> None:
    authorization = request.headers.get("authorization", "")
    scheme, _, bearer_token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not bearer_token:
        raise HTTPException(status_code=401, detail="Credenciales de autenticación no válidas")
    try:
        site = request_service(
            "organizacion",
            "GET",
            f"/sedes/{id_sede}",
            bearer_token=bearer_token,
        )
    except RemoteServiceError as error:
        if error.status_code == 404:
            raise HTTPException(status_code=422, detail="La sede indicada no existe") from None
        raise HTTPException(
            status_code=503 if error.status_code == 503 else 502,
            detail="No fue posible validar la sede en Organización",
        ) from None
    if not isinstance(site, dict) or site.get("id_sede") != id_sede:
        raise HTTPException(
            status_code=502,
            detail="Organización devolvió una respuesta inválida",
        )


def _validate_job_title(db: Session, cargo: str) -> None:
    if not any(row["cargo"] == cargo for row in list_job_titles(db)):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Seleccione un cargo laboral válido.",
        )


@router.get("/job-titles", response_model=list[JobTitleResponse])
def read_job_titles(
    db: Session = Depends(get_identity_db, scope="function"),
) -> list[JobTitleResponse]:
    return [
        JobTitleResponse.model_validate(row)
        for row in list_job_titles(db)
    ]


@router.get("", response_model=list[EmployeeResponse])
def read_employees(
    current_user: dict = Depends(get_current_user),
    id_sede: Annotated[int | None, Query(gt=0)] = None,
    num_documento: Annotated[
        str | None,
        Query(min_length=8, max_length=10, pattern=r"^[0-9]{8,10}$"),
    ] = None,
    estado: Annotated[IdentityState | None, Query()] = None,
    q: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
    db: Session = Depends(get_identity_db, scope="function"),
) -> list[EmployeeResponse]:
    if id_sede is not None:
        authorize_site_access(current_user, id_sede)
    else:
        if not is_general_admin(current_user):
            id_sede = claimed_site_id(current_user)
            if id_sede is None:
                raise HTTPException(status_code=403, detail="No tiene una sede asignada")
    rows = list_employees(
        db,
        id_sede=id_sede,
        num_documento=num_documento,
        estado=estado,
        search=q,
        limit=limit,
        offset=offset,
    )
    return [EmployeeResponse.model_validate(row) for row in rows]


@router.get("/{id_empleado}", response_model=EmployeeResponse)
def read_employee(
    id_empleado: Annotated[int, Path(gt=0)],
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> EmployeeResponse:
    row = get_employee(db, id_empleado)
    if row is None:
        raise HTTPException(status_code=404, detail="Empleado no encontrado")
    authorize_site_access(current_user, row["id_sede"])
    return EmployeeResponse.model_validate(row)


@router.post("", response_model=EmployeeResponse, status_code=status.HTTP_201_CREATED)
def add_employee(
    data: EmployeeCreate,
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> EmployeeResponse:
    authorize_site_access(current_user, data.id_sede)
    _validate_site_reference(request, data.id_sede)
    _validate_job_title(db, data.cargo)
    try:
        row = create_employee(db, data.model_dump())
        _commit_or_conflict(db)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="El documento del empleado ya existe o hay una referencia inválida",
        ) from None
    set_audit_details(
        request,
        object_type="identidad.empleados",
        object_id=row["id_empleado"],
        after=row,
    )
    return EmployeeResponse.model_validate(row)


@router.patch("/{id_empleado}", response_model=EmployeeResponse)
def edit_employee(
    id_empleado: Annotated[int, Path(gt=0)],
    data: EmployeeUpdate,
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> EmployeeResponse:
    before = get_employee(db, id_empleado)
    if before is not None:
        authorize_site_access(current_user, before["id_sede"])
    values = data.model_dump(exclude_unset=True)
    if any(value is None and key != "correo" for key, value in values.items()):
        raise HTTPException(status_code=422, detail="Los campos requeridos no aceptan null")
    if "id_sede" in values:
        authorize_site_access(current_user, values["id_sede"])
        db.rollback()
        _validate_site_reference(request, values["id_sede"])
        before = get_employee(db, id_empleado)
        if before is None:
            db.rollback()
            raise HTTPException(status_code=404, detail="Empleado no encontrado")
        authorize_site_access(current_user, before["id_sede"])
    if values.get("cargo") is not None:
        _validate_job_title(db, values["cargo"])
    try:
        row = update_employee(db, id_empleado, values)
        if row is None:
            db.rollback()
            raise HTTPException(status_code=404, detail="Empleado no encontrado")
        _commit_or_conflict(db)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="La actualización entra en conflicto con datos existentes",
        ) from None
    set_audit_details(
        request,
        object_type="identidad.empleados",
        object_id=id_empleado,
        before=before,
        after=row,
    )
    return EmployeeResponse.model_validate(row)


@router.delete("/{id_empleado}", status_code=status.HTTP_204_NO_CONTENT)
def deactivate_employee(
    id_empleado: Annotated[int, Path(gt=0)],
    request: Request,
    current_user: dict = Depends(get_current_user),
    db: Session = Depends(get_identity_db, scope="function"),
) -> None:
    before = get_employee(db, id_empleado)
    if before is not None:
        authorize_site_access(current_user, before["id_sede"])
    try:
        row = update_employee(db, id_empleado, {"estado": "inactivo"})
        if row is None:
            db.rollback()
            raise HTTPException(status_code=404, detail="Empleado no encontrado")
        _commit_or_conflict(db)
    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="No fue posible inactivar el empleado",
        ) from None
    set_audit_details(
        request,
        object_type="identidad.empleados",
        object_id=id_empleado,
        before=before,
        after=row,
    )


__all__ = ["router"]
