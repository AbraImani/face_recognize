"""
FastAPI dependency injection utilities.
Provides database sessions, authentication, and file validation.
"""

from typing import Generator
from fastapi import Depends, HTTPException, UploadFile, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.security import verify_jwt_or_api_key
from app.database import SessionLocal


def get_db() -> Generator[Session, None, None]:
    """
    Database session dependency.
    Yields a database session and ensures proper cleanup.
    
    Yields:
        SQLAlchemy Session instance
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


async def get_authenticated_user(
    auth_info: dict = Depends(verify_jwt_or_api_key)
) -> dict:
    """
    Get authenticated user/client information.
    
    Args:
        auth_info: Authentication info from security verification
        
    Returns:
        Authentication details
    """
    return auth_info


async def validate_image_file(file: UploadFile) -> UploadFile:
    """
    Validate uploaded image file.
    Checks content type, size, and basic format.
    
    Args:
        file: Uploaded file from request
        
    Returns:
        Validated UploadFile
        
    Raises:
        HTTPException: If file validation fails
    """
    # Check content type
    if file.content_type not in settings.ALLOWED_IMAGE_TYPES:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid file type: {file.content_type}. "
                   f"Allowed types: {settings.ALLOWED_IMAGE_TYPES}"
        )
    
    # Check file size (read content to memory)
    content = await file.read()
    file_size_mb = len(content) / (1024 * 1024)
    
    if file_size_mb > settings.MAX_UPLOAD_SIZE_MB:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=f"File too large: {file_size_mb:.2f}MB. "
                   f"Maximum allowed: {settings.MAX_UPLOAD_SIZE_MB}MB"
        )
    
    # Reset file pointer for subsequent reads
    await file.seek(0)
    
    # Validate image magic bytes
    if not _is_valid_image_header(content):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid image file format"
        )
    
    return file


def _is_valid_image_header(content: bytes) -> bool:
    """
    Check image magic bytes to validate format.
    
    Args:
        content: File content bytes
        
    Returns:
        True if valid image header, False otherwise
    """
    if len(content) < 8:
        return False
    
    # JPEG magic bytes
    if content[:2] == b'\xff\xd8':
        return True
    
    # PNG magic bytes
    if content[:8] == b'\x89PNG\r\n\x1a\n':
        return True
    
    return False


class RateLimiter:
    """
    Simple in-memory rate limiter.
    For production, use Redis-based rate limiting.
    """
    
    def __init__(self, requests_per_minute: int = 60):
        self.requests_per_minute = requests_per_minute
        self._requests: dict = {}
    
    async def check_rate_limit(self, client_id: str) -> bool:
        """
        Check if client has exceeded rate limit.
        
        Args:
            client_id: Unique client identifier
            
        Returns:
            True if within limit, raises exception otherwise
        """
        import time
        current_time = time.time()
        minute_ago = current_time - 60
        
        # Clean old entries
        if client_id in self._requests:
            self._requests[client_id] = [
                t for t in self._requests[client_id] if t > minute_ago
            ]
        else:
            self._requests[client_id] = []
        
        # Check limit
        if len(self._requests[client_id]) >= self.requests_per_minute:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please try again later."
            )
        
        # Record request
        self._requests[client_id].append(current_time)
        
        return True


# Global rate limiter instance
rate_limiter = RateLimiter(requests_per_minute=60)
