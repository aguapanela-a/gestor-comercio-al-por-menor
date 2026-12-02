from fastapi import APIRouter, Depends

from app.shared.authorization import require_service_access
from app.services.inventarios.alerts import router as alerts_router
from app.services.inventarios.stock import router as stock_router
from app.services.inventarios.transfers import router as transfers_router

router = APIRouter(dependencies=[Depends(require_service_access("inventarios"))])
router.include_router(alerts_router)
router.include_router(stock_router)
router.include_router(transfers_router)
