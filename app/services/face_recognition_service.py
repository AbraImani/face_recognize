"""
Face Recognition Service.
Handles facial embedding extraction and comparison using face_recognition library.
"""

import io
import logging
from typing import Optional, List, Tuple
import numpy as np
from PIL import Image
import face_recognition

from app.core.config import settings


logger = logging.getLogger(__name__)


class FaceRecognitionService:
    """
    Service for facial recognition operations.
    Uses face_recognition library (dlib-based) for embedding extraction.
    """
    
    def __init__(self):
        """Initialize the face recognition service."""
        self.model = settings.FACE_RECOGNITION_MODEL  # "hog" or "cnn"
        self.num_jitters = settings.FACE_ENCODING_NUM_JITTERS
        self.threshold = settings.SIMILARITY_THRESHOLD
        self.embedding_dim = settings.EMBEDDING_DIMENSION
        
        logger.info(
            f"FaceRecognitionService initialized with model={self.model}, "
            f"threshold={self.threshold}"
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
    
    def compare_embeddings(
        self, 
        query_embedding: List[float], 
        stored_embeddings: List[Tuple[str, List[float]]]
    ) -> Optional[Tuple[str, float, float]]:
        """
        Compare query embedding against all stored embeddings.
        Uses vectorized numpy operations for performance.
        
        Args:
            query_embedding: 128D query embedding
            stored_embeddings: List of (patient_id, embedding) tuples
            
        Returns:
            Tuple of (patient_id, confidence, distance) for best match,
            or None if no match within threshold
        """
        if not stored_embeddings:
            return None
        
        # Convert to numpy arrays for vectorized operations
        query = np.array(query_embedding)
        
        # Build matrix of stored embeddings
        patient_ids = [item[0] for item in stored_embeddings]
        embeddings_matrix = np.array([item[1] for item in stored_embeddings])
        
        # Compute Euclidean distances using vectorized operations
        # This is much faster than loop-based comparison
        distances = np.linalg.norm(embeddings_matrix - query, axis=1)
        
        # Find best match
        min_idx = np.argmin(distances)
        min_distance = distances[min_idx]
        
        logger.info(f"Best match distance: {min_distance:.4f}, threshold: {self.threshold}")
        
        # Check if within threshold
        if min_distance <= self.threshold:
            confidence = 1.0 - min_distance  # Convert distance to confidence
            confidence = max(0.0, min(1.0, confidence))  # Clamp to [0, 1]
            
            return (patient_ids[min_idx], confidence, min_distance)
        
        return None
    
    def find_top_matches(
        self,
        query_embedding: List[float],
        stored_embeddings: List[Tuple[str, List[float]]],
        top_k: int = 5
    ) -> List[Tuple[str, float, float]]:
        """
        Find top K matching faces.
        
        Args:
            query_embedding: 128D query embedding
            stored_embeddings: List of (patient_id, embedding) tuples
            top_k: Number of top matches to return
            
        Returns:
            List of (patient_id, confidence, distance) tuples sorted by distance
        """
        if not stored_embeddings:
            return []
        
        query = np.array(query_embedding)
        patient_ids = [item[0] for item in stored_embeddings]
        embeddings_matrix = np.array([item[1] for item in stored_embeddings])
        
        # Compute all distances
        distances = np.linalg.norm(embeddings_matrix - query, axis=1)
        
        # Get top K indices
        top_indices = np.argsort(distances)[:top_k]
        
        results = []
        for idx in top_indices:
            distance = distances[idx]
            if distance <= self.threshold:
                confidence = max(0.0, min(1.0, 1.0 - distance))
                results.append((patient_ids[idx], confidence, distance))
        
        return results
    
    def compute_cosine_similarity(
        self,
        embedding1: List[float],
        embedding2: List[float]
    ) -> float:
        """
        Compute cosine similarity between two embeddings.
        
        Args:
            embedding1: First embedding
            embedding2: Second embedding
            
        Returns:
            Cosine similarity score (0 to 1)
        """
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)
        
        dot_product = np.dot(vec1, vec2)
        norm1 = np.linalg.norm(vec1)
        norm2 = np.linalg.norm(vec2)
        
        if norm1 == 0 or norm2 == 0:
            return 0.0
        
        similarity = dot_product / (norm1 * norm2)
        return float(similarity)
    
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
            # Simple test to verify library is working
            import face_recognition
            return True
        except Exception:
            return False


# Singleton instance
face_recognition_service = FaceRecognitionService()
