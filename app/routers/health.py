"""
Health check endpoints for Firebase/Firestore architecture.
Provides system health and status information.
"""

import logging
from datetime import datetime
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.services.face_recognition_service import face_recognition_service
from app.services.firestore_service import firestore_service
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
    - Firestore connection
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
    # Check Firestore connection
    firestore_available = firestore_service.is_available()
    
    # Check face recognition service
    face_service_available = face_recognition_service.is_available()
    
    # Determine overall status
    all_healthy = firestore_available and face_service_available
    
    return HealthResponse(
        status="healthy" if all_healthy else "degraded",
        version=settings.APP_VERSION,
        firestore="connected" if firestore_available else "disconnected",
        face_recognition="available" if face_service_available else "unavailable",
        timestamp=datetime.utcnow()
    )


@router.get(
    "/health/live",
    summary="Liveness probe",
    description="Simple liveness check for Kubernetes/Cloud Run probes."
)
async def liveness():
    """
    Simple liveness probe.
    Returns 200 if the service is running.
    """
    return {
        "status": "alive", 
        "timestamp": datetime.utcnow().isoformat(),
        "service": settings.APP_NAME
    }


@router.get(
    "/health/ready",
    summary="Readiness probe",
    description="Readiness check verifying Firestore and face recognition are available."
)
async def readiness():
    """
    Readiness probe checking all dependencies.
    Returns 200 only if service is ready to accept requests.
    """
    # Check Firestore
    firestore_available = firestore_service.is_available()
    
    # Check face recognition
    face_service_available = face_recognition_service.is_available()
    
    is_ready = firestore_available and face_service_available
    
    if is_ready:
        return {
            "status": "ready",
            "firestore": "connected",
            "face_recognition": "available",
            "timestamp": datetime.utcnow().isoformat()
        }
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={
                "status": "not_ready",
                "firestore": "connected" if firestore_available else "disconnected",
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
        "description": "Medical Facial Recognition API with Firebase/Firestore",
        "architecture": "Cloud-native with Firestore Vector Search",
        "docs": "/docs",
        "health": "/health"
    }
