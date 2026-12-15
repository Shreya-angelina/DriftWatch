from fastapi import APIRouter, Depends

from app.api.deps import require_api_key
from app.api.routes import admin, auth, inbox, models, monitoring, resources, system

api_router = APIRouter()
api_router.include_router(system.router)  # health stays open for load balancers / compose
api_router.include_router(auth.router)

protected = APIRouter(dependencies=[Depends(require_api_key)])
protected.include_router(models.router)
protected.include_router(monitoring.router)
protected.include_router(resources.router)
protected.include_router(inbox.router)
protected.include_router(admin.router)
api_router.include_router(protected)
