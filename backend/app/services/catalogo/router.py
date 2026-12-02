from fastapi import APIRouter, Depends

from app.shared.authorization import require_service_access
from app.services.catalogo.categories import router as categories_router
from app.services.catalogo.products import router as products_router

router = APIRouter(dependencies=[Depends(require_service_access("catalogo"))])
router.include_router(categories_router)
router.include_router(products_router)
