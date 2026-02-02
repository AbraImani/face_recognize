"""
Configuration settings for the facial recognition service with Firebase.
Uses Pydantic Settings for environment variable management.
"""

from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # Application
    APP_NAME: str = "Medical Facial Recognition API (Firebase)"
    APP_VERSION: str = "2.0.0"
    DEBUG: bool = False
    
    # API Security
    API_KEY: str = "your-secure-api-key-change-in-production"
    API_KEY_HEADER: str = "X-API-Key"
    JWT_SECRET_KEY: str = "your-jwt-secret-key-change-in-production"
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRATION_HOURS: int = 24
    
    # Firebase Configuration
    FIREBASE_PROJECT_ID: str = "your-firebase-project-id"
    FIREBASE_CREDENTIALS_PATH: str = "/app/serviceAccount.json"
    
    # Firestore Configuration
    FIRESTORE_COLLECTION: str = "patients"
    
    # Face Recognition
    FACE_RECOGNITION_MODEL: str = "hog"  # "hog" for CPU, "cnn" for GPU
    FACE_ENCODING_NUM_JITTERS: int = 1  # Higher = more accurate but slower
    EMBEDDING_DIMENSION: int = 128  # face_recognition uses 128D embeddings
    
    # Vector Search Configuration
    VECTOR_SEARCH_TOP_K: int = 3  # Number of nearest neighbors to return
    SIMILARITY_THRESHOLD: float = 0.4  # Maximum distance for a match
    DISTANCE_MEASURE: str = "COSINE"  # COSINE or EUCLIDEAN
    
    # File Upload
    MAX_UPLOAD_SIZE_MB: int = 10
    ALLOWED_IMAGE_TYPES: list = ["image/jpeg", "image/png", "image/jpg"]
    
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
