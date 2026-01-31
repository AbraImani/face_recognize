"""
Authentication endpoints.
Handles JWT token generation for API access.
"""

import logging
from datetime import timedelta
from fastapi import APIRouter, HTTPException, status

from app.core.config import settings
from app.core.security import create_jwt_token
from app.models.schemas import TokenRequest, TokenResponse


logger = logging.getLogger(__name__)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post(
    "/token",
    response_model=TokenResponse,
    summary="Get JWT token",
    description="""
    Exchange API key for a JWT token.
    
    **Usage:**
    1. Send your API key in the request body
    2. Receive a JWT token valid for the configured duration
    3. Use the token in the Authorization header: `Bearer <token>`
    
    **Alternative:**
    You can also use the API key directly in the X-API-Key header
    for simpler authentication.
    """
)
async def get_token(request: TokenRequest):
    """
    Generate JWT token from API key.
    
    This endpoint allows clients to exchange their API key for a JWT token,
    which can be more convenient for session-based usage.
    """
    # Validate API key
    if request.api_key != settings.API_KEY:
        logger.warning("Invalid API key attempt for token generation")
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid API key"
        )
    
    # Create JWT token
    expires_delta = timedelta(hours=settings.JWT_EXPIRATION_HOURS)
    token = create_jwt_token(
        data={"sub": "api_client", "type": "access"},
        expires_delta=expires_delta
    )
    
    expires_in_seconds = int(expires_delta.total_seconds())
    
    logger.info("JWT token generated successfully")
    
    return TokenResponse(
        access_token=token,
        token_type="bearer",
        expires_in=expires_in_seconds
    )


@router.post(
    "/verify",
    summary="Verify token",
    description="Verify if a JWT token is valid."
)
async def verify_token(token: str):
    """Verify JWT token validity."""
    from app.core.security import decode_jwt_token
    
    try:
        payload = decode_jwt_token(token)
        return {
            "valid": True,
            "payload": payload
        }
    except HTTPException as e:
        return {
            "valid": False,
            "error": e.detail
        }
