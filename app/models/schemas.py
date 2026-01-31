"""
Pydantic schemas for request/response validation.
"""

from datetime import datetime
from typing import Optional, List, Any
from pydantic import BaseModel, Field, validator


# =============================================================================
# Patient Schemas
# =============================================================================

class PatientBase(BaseModel):
    """Base schema for patient data."""
    patient_id: str = Field(
        ..., 
        min_length=1, 
        max_length=255,
        description="External patient identifier from medical system"
    )


class PatientCreate(PatientBase):
    """Schema for patient registration (embedding added by service)."""
    metadata: Optional[dict] = Field(
        None, 
        description="Optional additional patient metadata"
    )


class PatientUpdate(BaseModel):
    """Schema for updating patient embedding."""
    metadata: Optional[dict] = Field(
        None, 
        description="Optional additional patient metadata"
    )


class PatientResponse(BaseModel):
    """Schema for patient response."""
    id: int
    patient_id: str
    created_at: datetime
    updated_at: datetime
    metadata: Optional[dict] = None
    
    class Config:
        from_attributes = True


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
        description="Euclidean distance to closest match"
    )
    message: str = Field(..., description="Human-readable result message")
    
    @validator('confidence', pre=True, always=True)
    def round_confidence(cls, v):
        if v is not None:
            return round(v, 4)
        return v


class IdentifyMultipleResponse(BaseModel):
    """Schema for returning multiple potential matches."""
    found: bool
    matches: List[dict] = Field(
        default_factory=list,
        description="List of potential matches with patient_id and confidence"
    )
    best_match: Optional[dict] = None
    message: str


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
    database: str = Field(..., description="Database connection status")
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


class ValidationErrorResponse(BaseModel):
    """Schema for validation error responses."""
    error: bool = True
    code: str = "VALIDATION_ERROR"
    message: str = "Request validation failed"
    details: List[dict]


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
