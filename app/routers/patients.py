"""
Patient API endpoints.
Handles registration, identification, update, and deletion of patient facial data.
"""

import logging
from typing import Optional
from fastapi import APIRouter, Depends, File, UploadFile, HTTPException, status, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_db, get_authenticated_user, validate_image_file
from app.core.config import settings
from app.services.face_recognition_service import face_recognition_service
from app.services.patient_service import PatientService
from app.models.schemas import (
    RegisterResponse,
    IdentifyResponse,
    PatientResponse,
    PatientUpdate,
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
    Register a new patient by extracting and storing their facial embedding.
    
    **Important:**
    - Only the facial embedding (128D vector) is stored, NOT the image
    - Image is processed in memory and immediately discarded
    - Only one face should be present in the image
    
    **Input:**
    - patient_id: Unique patient identifier from medical system
    - image: JPEG or PNG image file containing one face
    
    **Process:**
    1. Validate image format and size
    2. Detect face in image
    3. Extract 128D facial embedding
    4. Store embedding in database
    5. Discard image (never saved to disk)
    """
)
async def register_patient(
    patient_id: str,
    image: UploadFile = File(..., description="Patient face image (JPEG/PNG)"),
    metadata: Optional[str] = Query(None, description="Optional JSON metadata"),
    db: Session = Depends(get_db),
    auth: dict = Depends(get_authenticated_user)
):
    """Register a new patient's facial embedding."""
    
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
            import json
            try:
                patient_metadata = json.loads(metadata)
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid JSON in metadata parameter"
                )
        
        # Store in database
        patient_service = PatientService(db)
        patient = patient_service.create_patient(
            patient_id=patient_id,
            embedding=embedding,
            metadata=patient_metadata
        )
        
        logger.info(f"Successfully registered patient: {patient_id}")
        
        return RegisterResponse(
            success=True,
            patient_id=patient_id,
            message="Patient registered successfully",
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
# POST /identify - Identify patient from face
# =============================================================================

@router.post(
    "/identify",
    response_model=IdentifyResponse,
    responses={
        400: {"model": ErrorResponse, "description": "Invalid image or no face detected"},
        401: {"model": ErrorResponse, "description": "Unauthorized"},
        404: {"model": IdentifyResponse, "description": "No matching patient found"},
    },
    summary="Identify patient from face",
    description="""
    Identify a patient by comparing their face against all registered embeddings.
    
    **1:N Identification Process:**
    1. Extract facial embedding from uploaded image
    2. Compare against ALL stored patient embeddings
    3. Find the closest match using Euclidean distance
    4. Return match if within similarity threshold
    
    **Threshold:**
    - Default threshold: 0.6 (configurable)
    - Lower distance = higher confidence
    - Confidence = 1 - distance
    
    **Use Case:**
    Emergency medical personnel photograph an unconscious patient,
    the API identifies them and returns their patient_id for medical record lookup.
    """
)
async def identify_patient(
    image: UploadFile = File(..., description="Face image to identify"),
    threshold: Optional[float] = Query(
        None, 
        ge=0.1, 
        le=1.0,
        description="Custom similarity threshold (default from config)"
    ),
    db: Session = Depends(get_db),
    auth: dict = Depends(get_authenticated_user)
):
    """Identify a patient from their face image."""
    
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
        
        # Get all stored embeddings
        patient_service = PatientService(db)
        stored_embeddings = patient_service.get_all_embeddings()
        
        if not stored_embeddings:
            logger.info("No patients registered in database")
            return IdentifyResponse(
                found=False,
                patient_id=None,
                confidence=None,
                distance=None,
                message="No patients registered in the system"
            )
        
        # Override threshold if provided
        if threshold:
            original_threshold = face_recognition_service.threshold
            face_recognition_service.threshold = threshold
        
        # Compare against all embeddings
        match = face_recognition_service.compare_embeddings(
            query_embedding, 
            stored_embeddings
        )
        
        # Restore original threshold
        if threshold:
            face_recognition_service.threshold = original_threshold
        
        if match:
            patient_id, confidence, distance = match
            logger.info(f"Identified patient: {patient_id} with confidence: {confidence:.4f}")
            
            return IdentifyResponse(
                found=True,
                patient_id=patient_id,
                confidence=confidence,
                distance=round(distance, 4),
                message=f"Patient identified with {confidence*100:.1f}% confidence"
            )
        else:
            logger.info("No matching patient found")
            return IdentifyResponse(
                found=False,
                patient_id=None,
                confidence=None,
                distance=None,
                message="No matching patient found within similarity threshold"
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
    description="""
    Update an existing patient's facial embedding with a new image.
    
    **Use Cases:**
    - Patient's appearance has changed significantly
    - Original image quality was poor
    - Re-enrollment for improved accuracy
    """
)
async def update_patient(
    patient_id: str,
    image: UploadFile = File(..., description="New face image"),
    metadata: Optional[str] = Query(None, description="Optional JSON metadata to update"),
    db: Session = Depends(get_db),
    auth: dict = Depends(get_authenticated_user)
):
    """Update a patient's facial embedding."""
    
    # Check if patient exists
    patient_service = PatientService(db)
    if not patient_service.patient_exists(patient_id):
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
            import json
            try:
                patient_metadata = json.loads(metadata)
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid JSON in metadata parameter"
                )
        
        # Update in database
        patient = patient_service.update_patient_embedding(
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
    description="Delete a patient's facial data from the system."
)
async def delete_patient(
    patient_id: str,
    db: Session = Depends(get_db),
    auth: dict = Depends(get_authenticated_user)
):
    """Delete a patient's record and facial embedding."""
    
    patient_service = PatientService(db)
    deleted = patient_service.delete_patient(patient_id)
    
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID {patient_id} not found"
        )
    
    logger.info(f"Deleted patient: {patient_id}")
    
    return {
        "success": True,
        "patient_id": patient_id,
        "message": "Patient deleted successfully"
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
    db: Session = Depends(get_db),
    auth: dict = Depends(get_authenticated_user)
):
    """Get patient information by ID."""
    
    patient_service = PatientService(db)
    patient = patient_service.get_patient_by_id(patient_id)
    
    if not patient:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Patient with ID {patient_id} not found"
        )
    
    return PatientResponse(
        id=patient.id,
        patient_id=patient.patient_id,
        created_at=patient.created_at,
        updated_at=patient.updated_at,
        metadata=patient.metadata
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
    description="List all registered patients with pagination."
)
async def list_patients(
    skip: int = Query(0, ge=0, description="Number of records to skip"),
    limit: int = Query(100, ge=1, le=1000, description="Maximum records to return"),
    db: Session = Depends(get_db),
    auth: dict = Depends(get_authenticated_user)
):
    """List all registered patients."""
    
    patient_service = PatientService(db)
    patients = patient_service.get_all_patients(skip=skip, limit=limit)
    total = patient_service.count_patients()
    
    return {
        "total": total,
        "skip": skip,
        "limit": limit,
        "patients": [
            PatientResponse(
                id=p.id,
                patient_id=p.patient_id,
                created_at=p.created_at,
                updated_at=p.updated_at,
                metadata=p.metadata
            ) for p in patients
        ]
    }


# =============================================================================
# GET /stats - Get system statistics
# =============================================================================

@router.get(
    "/stats",
    summary="System statistics",
    description="Get statistics about registered patients."
)
async def get_stats(
    db: Session = Depends(get_db),
    auth: dict = Depends(get_authenticated_user)
):
    """Get system statistics."""
    
    patient_service = PatientService(db)
    total_patients = patient_service.count_patients()
    
    return {
        "total_patients": total_patients,
        "embedding_dimension": settings.EMBEDDING_DIMENSION,
        "similarity_threshold": settings.SIMILARITY_THRESHOLD,
        "model": settings.FACE_RECOGNITION_MODEL
    }
