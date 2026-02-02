"""
Medical Facial Recognition API - Firebase/Firestore Edition
Main application entry point.

This FastAPI application provides a secure REST API for:
- Registering patient facial embeddings in Firestore
- Identifying patients using Firestore Vector Search (KNN)
- Managing patient facial data in the cloud

All vector similarity search is performed by Firestore, not locally.

Author: Medical Tech Team
Version: 2.0.0
"""

import logging
import sys
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from app.core.config import settings
from app.routers import patients_router, health_router, auth_router


# =============================================================================
# Logging Configuration
# =============================================================================

logging.basicConfig(
    level=logging.DEBUG if settings.DEBUG else logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout)
    ]
)

logger = logging.getLogger(__name__)


# =============================================================================
# Application Lifespan
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan context manager."""
    # Startup
    logger.info("=" * 60)
    logger.info(f"Starting {settings.APP_NAME} v{settings.APP_VERSION}")
    logger.info("=" * 60)
    
    # Initialize Firestore connection
    try:
        from app.services.firestore_service import firestore_service
        if firestore_service.is_available():
            logger.info("Firestore connection established successfully")
        else:
            logger.warning("Firestore connection not available")
    except Exception as e:
        logger.error(f"Failed to initialize Firestore: {str(e)}")
    
    logger.info(f"Firebase Project: {settings.FIREBASE_PROJECT_ID}")
    logger.info(f"Firestore Collection: {settings.FIRESTORE_COLLECTION}")
    logger.info(f"Face recognition model: {settings.FACE_RECOGNITION_MODEL}")
    logger.info(f"Similarity threshold: {settings.SIMILARITY_THRESHOLD}")
    logger.info(f"Distance measure: {settings.DISTANCE_MEASURE}")
    logger.info("Application started successfully")
    
    yield
    
    # Shutdown
    logger.info("Shutting down application...")
    logger.info("Application shutdown complete")


# =============================================================================
# FastAPI Application
# =============================================================================

app = FastAPI(
    title=settings.APP_NAME,
    description="""
## Medical Facial Recognition API - Firebase/Firestore Edition

A secure, cloud-native REST API for patient identification using facial recognition 
with Google Cloud Firestore as the backend and Firestore Vector Search for similarity matching.

### Features

- **Patient Registration**: Register patient faces by extracting and storing facial embeddings in Firestore
- **1:N Identification**: Identify patients using Firestore Vector Search (KNN) - no local computation
- **Secure Cloud Storage**: Only facial embeddings are stored in Firestore, never images
- **High Performance**: Native vector similarity search powered by Google Cloud

### Architecture

- **Face Embedding**: face_recognition library (128D vectors)
- **Storage**: Google Cloud Firestore
- **Vector Search**: Firestore Vector Search (KNN with cosine/euclidean distance)
- **Authentication**: API Key or JWT

### Key Difference from v1

All vector similarity computations are performed by Firestore, not locally.
No numpy comparisons, no local database - everything is cloud-native.
    """,
    version=settings.APP_VERSION,
    docs_url="/docs",
    redoc_url="/redoc",
    openapi_url="/openapi.json",
    lifespan=lifespan
)


# =============================================================================
# Middleware
# =============================================================================

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests."""
    logger.debug(f"Request: {request.method} {request.url.path}")
    response = await call_next(request)
    logger.debug(f"Response: {response.status_code}")
    return response


# =============================================================================
# Exception Handlers
# =============================================================================

@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Handle request validation errors with detailed messages."""
    errors = []
    for error in exc.errors():
        errors.append({
            "field": ".".join(str(loc) for loc in error["loc"]),
            "message": error["msg"],
            "type": error["type"]
        })
    
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": True,
            "code": "VALIDATION_ERROR",
            "message": "Request validation failed",
            "details": errors
        }
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler for unhandled errors."""
    logger.exception(f"Unhandled exception: {str(exc)}")
    
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": True,
            "code": "INTERNAL_ERROR",
            "message": "An unexpected error occurred",
            "details": str(exc) if settings.DEBUG else None
        }
    )


# =============================================================================
# Include Routers
# =============================================================================

app.include_router(health_router)
app.include_router(auth_router)
app.include_router(patients_router)


# =============================================================================
# Development Entry Point
# =============================================================================

if __name__ == "__main__":
    import uvicorn
    
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.DEBUG,
        workers=1 if settings.DEBUG else 4,
        log_level="debug" if settings.DEBUG else "info"
    )
