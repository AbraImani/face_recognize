"""
Health check endpoints.
Provides system health and status information.
"""

import logging
from datetime import datetime
from fastapi import APIRouter

from app.core.config import settings
from app.database import get_db_health
from app.services.face_recognition_service import face_recognition_service
from app.models.schemas import HealthResponse


logger = logging.getLogger(__name__)

router = APIRouter(tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health check",
    description="""
    Check the health status of all system components.
    
    **Components checked:**
    - API service status
    - Database connection
    - Face recognition service availability
    
    **Use Case:**
    - Load balancer health checks
    - Monitoring systems
    - Deployment verification
    """
)
async def health_check():
    """
    Comprehensive health check endpoint.
    Returns status of all system components.
    """
    # Check database
    db_health = get_db_health()
    
    # Check face recognition service
    face_service_available = face_recognition_service.is_available()
    
    # Determine overall status
    all_healthy = (
        db_health["status"] == "healthy" and 
        face_service_available
    )
    
    return HealthResponse(
        status="healthy" if all_healthy else "degraded",
        version=settings.APP_VERSION,
        database=db_health["status"],
        face_recognition="available" if face_service_available else "unavailable",
        timestamp=datetime.utcnow()
    )


@router.get(
    "/health/live",
    summary="Liveness probe",
    description="Simple liveness check for Kubernetes probes."
)
async def liveness():
    """
    Simple liveness probe.
    Returns 200 if the service is running.
    """
    return {"status": "alive", "timestamp": datetime.utcnow().isoformat()}


@router.get(
    "/health/ready",
    summary="Readiness probe",
    description="Readiness check verifying all dependencies are available."
)
async def readiness():
    """
    Readiness probe checking all dependencies.
    Returns 200 only if service is ready to accept requests.
    """
    # Check database
    db_health = get_db_health()
    
    # Check face recognition
    face_service_available = face_recognition_service.is_available()
    
    is_ready = (
        db_health["status"] == "healthy" and 
        face_service_available
    )
    
    if is_ready:
        return {
            "status": "ready",
            "database": "connected",
            "face_recognition": "available",
            "timestamp": datetime.utcnow().isoformat()
        }
    else:
        # Return 503 if not ready
        from fastapi import HTTPException, status
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "not_ready",
                "database": db_health["status"],
                "face_recognition": "available" if face_service_available else "unavailable"
            }
        )


@router.get(
    "/",
    summary="Root endpoint",
    description="API welcome message and basic info."
)
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "description": "Medical Facial Recognition API for patient identification",
        "docs": "/docs",
        "health": "/health"
    }
