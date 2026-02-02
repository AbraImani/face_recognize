"""
Face Recognition Service.
Handles facial embedding extraction using face_recognition library.
Comparison is delegated to Firestore Vector Search.
"""

import io
import logging
from typing import Optional, List
import numpy as np
from PIL import Image
import face_recognition

from app.core.config import settings


logger = logging.getLogger(__name__)


class FaceRecognitionService:
    """
    Service for facial recognition operations.
    Uses face_recognition library (dlib-based) for embedding extraction.
    
    NOTE: This service ONLY handles embedding extraction.
    Vector similarity search is handled by Firestore.
    """
    
    def __init__(self):
        """Initialize the face recognition service."""
        self.model = settings.FACE_RECOGNITION_MODEL  # "hog" or "cnn"
        self.num_jitters = settings.FACE_ENCODING_NUM_JITTERS
        self.embedding_dim = settings.EMBEDDING_DIMENSION
        
        logger.info(
            f"FaceRecognitionService initialized with model={self.model}"
        )
    
    async def extract_embedding(self, image_data: bytes) -> Optional[List[float]]:
        """
        Extract facial embedding from image data.
        
        Args:
            image_data: Raw image bytes
            
        Returns:
            128-dimensional embedding as list of floats, or None if no face found
            
        Raises:
            ValueError: If multiple faces detected or other issues
        """
        try:
            # Load image from bytes
            image = self._load_image(image_data)
            
            # Detect face locations
            face_locations = face_recognition.face_locations(
                image, 
                model=self.model
            )
            
            # Validate face detection
            if len(face_locations) == 0:
                logger.warning("No face detected in image")
                raise ValueError("No face detected in the image")
            
            if len(face_locations) > 1:
                logger.warning(f"Multiple faces detected: {len(face_locations)}")
                raise ValueError(
                    f"Multiple faces detected ({len(face_locations)}). "
                    "Please provide an image with exactly one face."
                )
            
            # Extract 128D facial embedding
            embeddings = face_recognition.face_encodings(
                image,
                known_face_locations=face_locations,
                num_jitters=self.num_jitters
            )
            
            if len(embeddings) == 0:
                logger.error("Failed to extract embedding despite face detection")
                raise ValueError("Failed to extract facial features")
            
            embedding = embeddings[0].tolist()
            
            logger.info(f"Successfully extracted {len(embedding)}D embedding")
            return embedding
            
        except ValueError:
            raise
        except Exception as e:
            logger.error(f"Embedding extraction error: {str(e)}")
            raise ValueError(f"Failed to process image: {str(e)}")
    
    def _load_image(self, image_data: bytes) -> np.ndarray:
        """
        Load image from bytes into numpy array.
        
        Args:
            image_data: Raw image bytes
            
        Returns:
            Numpy array in RGB format
        """
        # Use PIL to load and convert image
        pil_image = Image.open(io.BytesIO(image_data))
        
        # Convert to RGB if necessary (handles RGBA, grayscale, etc.)
        if pil_image.mode != 'RGB':
            pil_image = pil_image.convert('RGB')
        
        # Convert to numpy array
        return np.array(pil_image)
    
    @staticmethod
    def validate_embedding(embedding: List[float]) -> bool:
        """
        Validate embedding format and dimension.
        
        Args:
            embedding: Embedding to validate
            
        Returns:
            True if valid, False otherwise
        """
        if not isinstance(embedding, list):
            return False
        
        if len(embedding) != 128:  # face_recognition uses 128D embeddings
            return False
        
        # Check all values are numeric
        try:
            np.array(embedding, dtype=np.float64)
            return True
        except (ValueError, TypeError):
            return False
    
    def is_available(self) -> bool:
        """
        Check if face recognition service is available.
        
        Returns:
            True if service is ready
        """
        try:
            import face_recognition
            return True
        except Exception:
            return False


# Singleton instance
face_recognition_service = FaceRecognitionService()
