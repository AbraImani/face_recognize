# Routers module
from app.routers.patients import router as patients_router
from app.routers.health import router as health_router
from app.routers.auth import router as auth_router

__all__ = ["patients_router", "health_router", "auth_router"]
