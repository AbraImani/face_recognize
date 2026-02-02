"""
Patient API endpoints for Firebase/Firestore architecture.
Handles registration, identification, update, and deletion of patient facial data.
All vector similarity search is performed by Firestore, not locally.
"""

import logging
import json
from typing import Optional
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Query

from app.core.dependencies import get_authenticated_user, validate_image_file
from app.core.config import settings
from app.services.face_recognition_service import face_recognition_service
from app.services.firestore_service import firestore_service
from app.models.schemas import (
    RegisterResponse,
    IdentifyResponse,
    PatientResponse,
    ErrorResponse
)


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1", tags=["Patients"])


# =============================================================================
# POST /register/{patient_id} - Register patient face
# =============================================================================

@router.post(
    "/register/{patient_id}",
    response_model=RegisterResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid image or no face detected"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        409: {"model": ErrorResponse, "description": "Patient already exists"},
        413: {"model": ErrorResponse, "description": "File too large"},
    },
    summary="Register patient face",
    description="""
    Register a new patient by extracting and storing their facial embedding in Firestore.
    
    **Important:**
    - Only the facial embedding (128D vector) is stored in Firestore, NOT the image
    - Image is processed in memory and immediately discarded
    - Only one face should be present in the image
    - Embedding is stored as a Firestore Vector for native vector search
    
    **Input:**
    - patient_id: Unique patient identifier from medical system
    - image: JPEG or PNG image file containing one face
    
    **Process:**
    1. Validate image format and size
    2. Detect face in image
    3. Extract 128D facial embedding
    4. Store embedding as Vector in Firestore
    5. Discard image (never saved to disk or cloud storage)
    """
)
async def register_patient(
    patient_id: str,
    image: UploadFile = File(..., description="Patient face image (JPEG/PNG)"),
    metadata: Optional[str] = Query(None, description="Optional JSON metadata"),
    auth: dict = Depends(get_authenticated_user)
):
    """Register a new patient's facial embedding in Firestore."""
    
    # Validate image file
    await validate_image_file(image)
    
    # Read image data
    image_data = await image.read()
    
    try:
        # Extract facial embedding
        embedding = await face_recognition_service.extract_embedding(image_data)
        
        if embedding is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to extract facial features from image"
            )
        
        # Parse optional metadata
        patient_metadata = None
        if metadata:
            try:
                patient_metadata = json.loads(metadata)
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid JSON in metadata parameter"
                )
        
        # Store in Firestore
        result = await firestore_service.save_patient(
            patient_id=patient_id,
            embedding=embedding,
            metadata=patient_metadata
        )
        
        logger.info(f"Successfully registered patient: {patient_id}")
        
        return RegisterResponse(
            success=True,
            patient_id=patient_id,
            message="Patient registered successfully in Firestore",
            embedding_dimension=len(embedding)
        )
        
    except ValueError as e:
        logger.warning(f"Registration failed for {patient_id}: {str(e)}")
        
        if "already exists" in str(e).lower():
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=str(e)
            )
        
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    finally:
        # Ensure image data is cleared from memory
        del image_data


# =============================================================================
# POST /identify - Identify patient from face (Firestore Vector Search)
# =============================================================================

@router.post(
    "/identify",
    response_model=IdentifyResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid image or no face detected"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
    },
    summary="Identify patient from face",
    description="""
    Identify a patient by comparing their face against all registered embeddings
    using Firestore Vector Search (KNN).
    
    **1:N Identification Process:**
    1. Extract facial embedding from uploaded image
    2. Send embedding to Firestore Vector Search
    3. Firestore performs KNN similarity search
    4. Return best match if within similarity threshold
    
    **Important:**
    - Vector similarity is computed by Firestore, NOT locally
    - Uses cosine or euclidean distance (configurable)
    - Returns top_k matches (default: 3)
    
    **Use Case:**
    Emergency medical personnel photograph an unconscious patient,
    the API identifies them via Firestore Vector Search and returns their patient_id.
    """
)
async def identify_patient(
    image: UploadFile = File(..., description="Face image to identify"),
    top_k: int = Query(
        default=1,
        ge=1,
        le=10,
        description="Number of nearest neighbors to return"
    ),
    threshold: Optional[float] = Query(
        None, 
        ge=0.0, 
        le=1.0,
        description="Custom distance threshold (lower = stricter)"
    ),
    auth: dict = Depends(get_authenticated_user)
):
    """Identify a patient using Firestore Vector Search."""
    
    # Validate image file
    await validate_image_file(image)
    
    # Read image data
    image_data = await image.read()
    
    try:
        # Extract facial embedding from query image
        query_embedding = await face_recognition_service.extract_embedding(image_data)
        
        if query_embedding is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to extract facial features from image"
            )
        
        # Use Firestore Vector Search for KNN matching
        # This is the key difference - no local numpy comparison!
        matches = await firestore_service.find_similar_faces(
            query_embedding=query_embedding,
            top_k=top_k,
            distance_threshold=threshold
        )
        
        if matches:
            best_match = matches[0]
            logger.info(
                f"Identified patient: {best_match['patient_id']} "
                f"with confidence: {best_match['confidence']:.4f}"
            )
            
            return IdentifyResponse(
                found=True,
                patient_id=best_match["patient_id"],
                confidence=best_match["confidence"],
                distance=best_match["distance"],
                message=f"Patient identified with {best_match['confidence']*100:.1f}% confidence",
                matches=matches if top_k > 1 else None
            )
        else:
            logger.info("No matching patient found in Firestore")
            return IdentifyResponse(
                found=False,
                patient_id=None,
                confidence=None,
                distance=None,
                message="No matching patient found within similarity threshold",
                matches=[]
            )
        
    except ValueError as e:
        logger.warning(f"Identification failed: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    finally:
        # Ensure image data is cleared from memory
        del image_data


# =============================================================================
# PUT /patient/{patient_id} - Update patient embedding
# =============================================================================

@router.put(
    "/patient/{patient_id}",
    response_model=RegisterResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid image or no face detected"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Patient not found"},
    },
    summary="Update patient face",
    description="Update an existing patient's facial embedding with a new image."
)
async def update_patient(
    patient_id: str,
    image: UploadFile = File(..., description="New face image"),
    metadata: Optional[str] = Query(None, description="Optional JSON metadata to update"),
    auth: dict = Depends(get_authenticated_user)
):
    """Update a patient's facial embedding in Firestore."""
    
    # Check if patient exists
    existing = await firestore_service.get_patient(patient_id)
    if not existing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID {patient_id} not found"
        )
    
    # Validate image file
    await validate_image_file(image)
    
    # Read image data
    image_data = await image.read()
    
    try:
        # Extract new facial embedding
        embedding = await face_recognition_service.extract_embedding(image_data)
        
        if embedding is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to extract facial features from image"
            )
        
        # Parse optional metadata
        patient_metadata = None
        if metadata:
            try:
                patient_metadata = json.loads(metadata)
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid JSON in metadata parameter"
                )
        
        # Update in Firestore
        await firestore_service.update_patient(
            patient_id=patient_id,
            embedding=embedding,
            metadata=patient_metadata
        )
        
        logger.info(f"Successfully updated patient: {patient_id}")
        
        return RegisterResponse(
            success=True,
            patient_id=patient_id,
            message="Patient embedding updated successfully",
            embedding_dimension=len(embedding)
        )
        
    except ValueError as e:
        logger.warning(f"Update failed for {patient_id}: {str(e)}")
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=str(e)
        )
    
    finally:
        del image_data


# =============================================================================
# DELETE /patient/{patient_id} - Delete patient
# =============================================================================

@router.delete(
    "/patient/{patient_id}",
    responses={
        200: {"description": "Patient deleted successfully"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Patient not found"},
    },
    summary="Delete patient",
    description="Delete a patient's facial data from Firestore."
)
async def delete_patient(
    patient_id: str,
    auth: dict = Depends(get_authenticated_user)
):
    """Delete a patient's record from Firestore."""
    
    deleted = await firestore_service.delete_patient(patient_id)
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID {patient_id} not found"
        )
    
    logger.info(f"Deleted patient: {patient_id}")
    
    return {
        "success": True,
        "patient_id": patient_id,
        "message": "Patient deleted successfully from Firestore"
    }


# =============================================================================
# GET /patient/{patient_id} - Get patient info
# =============================================================================

@router.get(
    "/patient/{patient_id}",
    response_model=PatientResponse,
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": ErrorResponse, "description": "Patient not found"},
    },
    summary="Get patient info",
    description="Get patient information (without embedding for security)."
)
async def get_patient(
    patient_id: str,
    auth: dict = Depends(get_authenticated_user)
):
    """Get patient information by ID from Firestore."""
    
    patient = await firestore_service.get_patient(patient_id)
    
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID {patient_id} not found"
        )
    
    return PatientResponse(
        patient_id=patient.get("patient_id"),
        created_at=patient.get("created_at"),
        updated_at=patient.get("updated_at"),
        metadata=patient.get("metadata"),
        embedding_dimension=len(patient.get("embedding_raw", [])) or 128
    )


# =============================================================================
# GET /patients - List all patients
# =============================================================================

@router.get(
    "/patients",
    responses={
        401: {"model": ErrorResponse, "description": "Unauthorized"},
    },
    summary="List patients",
    description="List all registered patients from Firestore with pagination."
)
async def list_patients(
    limit: int = Query(100, ge=1, le=1000, description="Maximum records to return"),
    offset: int = Query(0, ge=0, description="Number of records to skip"),
    auth: dict = Depends(get_authenticated_user)
):
    """List all registered patients from Firestore."""
    
    patients = await firestore_service.list_patients(limit=limit, offset=offset)
    total = await firestore_service.count_patients()
    
    return {
        "total": total,
        "limit": limit,
        "offset": offset,
        "patients": [
            PatientResponse(
                patient_id=p.get("patient_id"),
                created_at=p.get("created_at"),
                updated_at=p.get("updated_at"),
                metadata=p.get("metadata")
            ) for p in patients
        ]
    }


# =============================================================================
# GET /stats - Get system statistics
# =============================================================================

@router.get(
    "/stats",
    summary="System statistics",
    description="Get statistics about registered patients and configuration."
)
async def get_stats(
    auth: dict = Depends(get_authenticated_user)
):
    """Get system statistics."""
    
    total_patients = await firestore_service.count_patients()
    
    return {
        "total_patients": total_patients,
        "embedding_dimension": settings.EMBEDDING_DIMENSION,
        "similarity_threshold": settings.SIMILARITY_THRESHOLD,
        "distance_measure": settings.DISTANCE_MEASURE,
        "vector_search_top_k": settings.VECTOR_SEARCH_TOP_K,
        "face_model": settings.FACE_RECOGNITION_MODEL,
        "storage": "Google Cloud Firestore",
        "search_engine": "Firestore Vector Search (KNN)"
    }
