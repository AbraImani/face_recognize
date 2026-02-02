"""
Pydantic schemas for request/response validation.
Firebase/Firestore architecture - simplified schemas.
"""

from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field, field_validator


# =============================================================================
# Patient Schemas
# =============================================================================

class PatientCreate(BaseModel):
    """Schema for patient registration."""
    patient_id: str = Field(
        ..., 
        min_length=1, 
        max_length=255,
        description="External patient identifier from medical system"
    )
    metadata: Optional[dict] = Field(
        None, 
        description="Optional additional patient metadata"
    )


class PatientResponse(BaseModel):
    """Schema for patient response from Firestore."""
    patient_id: str
    created_at: Optional[str] = None
    updated_at: Optional[str] = None
    metadata: Optional[dict] = None
    embedding_dimension: Optional[int] = 128


class PatientListResponse(BaseModel):
    """Schema for listing multiple patients."""
    total: int
    patients: List[PatientResponse]


# =============================================================================
# Identification Schemas
# =============================================================================

class IdentifyResponse(BaseModel):
    """Schema for identification response."""
    found: bool = Field(..., description="Whether a matching patient was found")
    patient_id: Optional[str] = Field(
        None, 
        description="Matched patient ID if found"
    )
    confidence: Optional[float] = Field(
        None, 
        ge=0.0, 
        le=1.0,
        description="Confidence score (1 - distance)"
    )
    distance: Optional[float] = Field(
        None,
        description="Distance to closest match (lower is better)"
    )
    message: str = Field(..., description="Human-readable result message")
    matches: Optional[List[dict]] = Field(
        None,
        description="All matches within threshold (for top_k > 1)"
    )
    
    @field_validator('confidence', mode='before')
    @classmethod
    def round_confidence(cls, v):
        if v is not None:
            return round(v, 4)
        return v


# =============================================================================
# Registration Schemas
# =============================================================================

class RegisterResponse(BaseModel):
    """Schema for registration response."""
    success: bool
    patient_id: str
    message: str
    embedding_dimension: int = Field(
        default=128,
        description="Dimension of stored facial embedding"
    )


# =============================================================================
# Health Check Schemas
# =============================================================================

class HealthResponse(BaseModel):
    """Schema for health check response."""
    status: str = Field(..., description="Overall service status")
    version: str = Field(..., description="API version")
    firestore: str = Field(..., description="Firestore connection status")
    face_recognition: str = Field(..., description="Face recognition service status")
    timestamp: datetime = Field(default_factory=datetime.utcnow)


# =============================================================================
# Error Schemas
# =============================================================================

class ErrorResponse(BaseModel):
    """Schema for error responses."""
    error: bool = True
    code: str
    message: str
    details: Optional[Any] = None


# =============================================================================
# Authentication Schemas
# =============================================================================

class TokenRequest(BaseModel):
    """Schema for token request."""
    api_key: str = Field(..., description="API key for authentication")


class TokenResponse(BaseModel):
    """Schema for token response."""
    access_token: str
    token_type: str = "bearer"
    expires_in: int = Field(..., description="Token expiration in seconds")
