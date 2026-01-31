"""
Configuration settings for the facial recognition service.
Uses Pydantic Settings for environment variable management.
"""

from pydantic_settings import BaseSettings
from typing import Optional
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    APP_NAME: str = "Medical Facial Recognition API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    
    # API Security
    API_KEY: str = "your-secure-api-key-change-in-production"
    API_KEY_HEADER: str = "X-API-Key"
    JWT_SECRET_KEY: str = "your-jwt-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24
    
    # Database
    DATABASE_URL: str = "postgresql://postgres:postgres@db:5432/facial_recognition"
    DATABASE_POOL_SIZE: int = 10
    DATABASE_MAX_OVERFLOW: int = 20
    
    # Face Recognition
    FACE_RECOGNITION_MODEL: str = "hog"  # "hog" for CPU, "cnn" for GPU
    FACE_ENCODING_NUM_JITTERS: int = 1  # Higher = more accurate but slower
    SIMILARITY_THRESHOLD: float = 0.6  # Distance threshold for face matching
    EMBEDDING_DIMENSION: int = 128  # face_recognition uses 128D embeddings
    
    # File Upload
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_IMAGE_TYPES: list = ["image/jpeg", "image/png", "image/jpg"]
    
    # Performance
    MAX_CONCURRENT_COMPARISONS: int = 100
    USE_NUMPY_OPTIMIZATION: bool = True
    
    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    """
    Get cached settings instance.
    Uses lru_cache to avoid reading .env file on every request.
    """
    return Settings()


# Global settings instance
settings = get_settings()
