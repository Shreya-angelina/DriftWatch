from fastapi import APIRouter, Depends

from app.api.deps import authorize
from app.api.routes import admin, auth, inbox, models, monitoring, public, resources, system

api_router = APIRouter()
api_router.include_router(system.router)  # liveness/readiness stay open for load balancers
api_router.include_router(auth.router)  # login is public; the other auth routes check themselves
api_router.include_router(public.router)  # signed-token endpoints
api_router.include_router(admin.router)  # admin role only

protected = APIRouter(dependencies=[Depends(authorize)])
protected.include_router(system.summary_router)
protected.include_router(models.router)
protected.include_router(monitoring.router)
protected.include_router(resources.router)
protected.include_router(inbox.router)
api_router.include_router(protected)
