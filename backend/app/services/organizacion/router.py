from fastapi import APIRouter, Depends

from app.shared.authorization import require_service_access
from app.services.organizacion.branches import router as branches_router
from app.services.organizacion.warehouses import router as warehouses_router

router = APIRouter(dependencies=[Depends(require_service_access("organizacion"))])
router.include_router(branches_router)
router.include_router(warehouses_router)
