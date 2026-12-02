from collections.abc import Callable
from typing import Any, TypeVar

from fastapi import APIRouter, Depends, HTTPException, status
from psycopg import Connection
from collections.abc import Mapping

from app.core.security import get_current_user
from app.shared.authorization import (
    authorize_site_access,
    claimed_site_id,
    has_permission,
    is_general_admin,
)
from app.services.reportes.aplicacion.puertos_entrada import InPortViews
from app.services.reportes.infraestructura.adaptadores_entrada.dependencies import (
    get_use_case_views,
)
from app.services.reportes.infraestructura.adaptadores_salida.report_view_catalog import (
    ReportViewCatalog,
    ReportViewNotFound,
    ReportSiteFilterNotSupported,
)
from app.services.reportes.infraestructura.configuracion import get_connection
from app.services.reportes.nucleo.modelos import (
    VistaAlertasReabastecimiento,
    VistaComprasPendientes,
    VistaDevolucionesPorProducto,
    VistaInventarioPorSede,
    VistaPedidosPendientes,
    VistaProductosSinInventario,
    VistaReporteCorporativo,
    VistaSaldosPendientes,
    VistaTransferenciasEnTransito,
    VistaVentasMensualesPorSede,
)

T = TypeVar("T")


class GetViewInAdapter:
    def __init__(self) -> None:
        self.router = APIRouter(
            tags=["Reportes"],
            dependencies=[Depends(get_current_user)],
        )
        self.router.add_api_route(
            "/vistas",
            self.get_vistas,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vistas/{view_name:path}",
            self.get_vista_dinamica,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_inventario_por_sede",
            self.get_vista_inventario_por_sede,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_alertas_reabastecimiento",
            self.get_vista_alertas_reabastecimiento,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_productos_sin_inventario",
            self.get_vista_productos_sin_inventario,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_ventas_mensuales_por_sede",
            self.get_vista_ventas_mensuales_por_sede,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_pedidos_pendientes",
            self.get_vista_pedidos_pendientes,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_saldos_pendientes",
            self.get_vista_saldos_pendientes,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_compras_pendientes",
            self.get_vista_compras_pendientes,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_transferencias_en_transito",
            self.get_vista_transferencias_en_transito,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_devoluciones_por_producto",
            self.get_vista_devoluciones_por_producto,
            methods=["GET"],
            response_model=None,
        )
        self.router.add_api_route(
            "/vista_reporte_corporativo",
            self.get_vista_reporte_corporativo,
            methods=["GET"],
            response_model=None,
        )

    def get_vistas(
        self, connection: Connection[Any] = Depends(get_connection)
    ) -> list[dict[str, Any]]:
        return ReportViewCatalog(connection).list_views()

    def get_vista_dinamica(
        self,
        view_name: str,
        id_sede: int | None = None,
        current_user: dict[str, Any] = Depends(get_current_user),
        connection: Connection[Any] = Depends(get_connection),
    ) -> list[dict[str, Any]]:
        can_read_global = is_general_admin(current_user) or has_permission(
            current_user,
            "reportes.global",
        )
        if not (
            can_read_global
            or has_permission(current_user, "reportes.sede")
        ):
            raise HTTPException(
                status_code=403,
                detail="No tiene permisos para consultar reportes",
            )
        if id_sede is None and not can_read_global:
            id_sede = claimed_site_id(current_user)
        if id_sede is None and not can_read_global:
            raise HTTPException(status_code=403, detail="No tiene una sede asignada")
        if id_sede is not None and not can_read_global:
            authorize_site_access(current_user, id_sede)
        try:
            rows = ReportViewCatalog(connection).get_view_rows(
                view_name,
                id_sede=id_sede,
            )
        except ReportViewNotFound as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="La vista no existe o no está autorizada para consulta.",
            ) from error
        except ReportSiteFilterNotSupported as error:
            raise HTTPException(
                status_code=403,
                detail="La vista no permite aplicar un filtro seguro por sede.",
            ) from error
        return rows

    @staticmethod
    def _execute(
        operation: Callable[[], list[T]],
        current_user: dict[str, Any],
    ) -> list[T]:
        try:
            rows = operation()
        except NotImplementedError as error:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail=str(error),
            ) from error
        if is_general_admin(current_user) or has_permission(
            current_user,
            "reportes.global",
        ):
            return rows
        if not has_permission(current_user, "reportes.sede"):
            raise HTTPException(
                status_code=403,
                detail="No tiene permisos para consultar reportes",
            )
        id_sede = claimed_site_id(current_user)
        if id_sede is None:
            raise HTTPException(status_code=403, detail="No tiene una sede asignada")

        def belongs_to_site(row: T) -> bool:
            if isinstance(row, Mapping):
                row_site = row.get("id_sede")
                origin = row.get("id_sede_origen")
                destination = row.get("id_sede_destino")
            else:
                row_site = getattr(row, "id_sede", None)
                origin = getattr(row, "id_sede_origen", None)
                destination = getattr(row, "id_sede_destino", None)
            if row_site is not None:
                return row_site == id_sede
            if origin is not None or destination is not None:
                return origin == id_sede or destination == id_sede
            raise HTTPException(
                status_code=403,
                detail="El reporte no permite aplicar un filtro seguro por sede.",
            )

        return [row for row in rows if belongs_to_site(row)]

    def get_vista_inventario_por_sede(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaInventarioPorSede]:
        return self._execute(use_case.get_vista_inventario_por_sede, current_user)

    def get_vista_alertas_reabastecimiento(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaAlertasReabastecimiento]:
        return self._execute(use_case.get_vista_alertas_reabastecimiento, current_user)

    def get_vista_productos_sin_inventario(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaProductosSinInventario]:
        return self._execute(use_case.get_vista_productos_sin_inventario, current_user)

    def get_vista_ventas_mensuales_por_sede(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaVentasMensualesPorSede]:
        return self._execute(use_case.get_vista_ventas_mensuales_por_sede, current_user)

    def get_vista_pedidos_pendientes(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaPedidosPendientes]:
        return self._execute(use_case.get_vista_pedidos_pendientes, current_user)

    def get_vista_saldos_pendientes(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaSaldosPendientes]:
        return self._execute(use_case.get_vista_saldos_pendientes, current_user)

    def get_vista_compras_pendientes(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaComprasPendientes]:
        return self._execute(use_case.get_vista_compras_pendientes, current_user)

    def get_vista_transferencias_en_transito(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaTransferenciasEnTransito]:
        return self._execute(use_case.get_vista_transferencias_en_transito, current_user)

    def get_vista_devoluciones_por_producto(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaDevolucionesPorProducto]:
        return self._execute(use_case.get_vista_devoluciones_por_producto, current_user)

    def get_vista_reporte_corporativo(
        self,
        use_case: InPortViews = Depends(get_use_case_views),
        current_user: dict[str, Any] = Depends(get_current_user),
    ) -> list[VistaReporteCorporativo]:
        return self._execute(use_case.get_vista_reporte_corporativo, current_user)
