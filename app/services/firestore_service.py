"""
Firestore Service.
Handles Firebase initialization and Firestore Vector Search operations.
"""

import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
import firebase_admin
from firebase_admin import credentials, firestore
from google.cloud.firestore_v1.base_vector_query import DistanceMeasure
from google.cloud.firestore_v1.vector import Vector

from app.core.config import settings


logger = logging.getLogger(__name__)


class FirestoreService:
    """
    Service for Firestore database operations including Vector Search.
    Handles all patient data storage and similarity search.
    """
    
    _instance = None
    _initialized = False
    
    def __new__(cls):
        """Singleton pattern to ensure single Firebase initialization."""
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    def __init__(self):
        """Initialize Firebase and Firestore client."""
        if FirestoreService._initialized:
            return
            
        try:
            # Initialize Firebase Admin SDK
            cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
            firebase_admin.initialize_app(cred, {
                'projectId': settings.FIREBASE_PROJECT_ID
            })
            
            # Get Firestore client
            self.db = firestore.client()
            self.collection = self.db.collection(settings.FIRESTORE_COLLECTION)
            
            FirestoreService._initialized = True
            logger.info(f"Firebase initialized successfully for project: {settings.FIREBASE_PROJECT_ID}")
            logger.info(f"Using collection: {settings.FIRESTORE_COLLECTION}")
            
        except Exception as e:
            logger.error(f"Failed to initialize Firebase: {str(e)}")
            raise
    
    async def save_patient(
        self, 
        patient_id: str, 
        embedding: List[float],
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        Save a patient's facial embedding to Firestore.
        
        Args:
            patient_id: Unique patient identifier
            embedding: 128D facial embedding vector
            metadata: Optional additional patient data
            
        Returns:
            Created document data
            
        Raises:
            ValueError: If patient already exists
        """
        # Check if patient already exists
        existing = await self.get_patient(patient_id)
        if existing:
            raise ValueError(f"Patient with ID {patient_id} already exists")
        
        # Prepare document data
        doc_data = {
            "patient_id": patient_id,
            "embedding": Vector(embedding),  # Firestore Vector type for vector search
            "embedding_raw": embedding,  # Keep raw list for backup/debugging
            "created_at": firestore.SERVER_TIMESTAMP,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        if metadata:
            doc_data["metadata"] = metadata
        
        # Save to Firestore using patient_id as document ID
        doc_ref = self.collection.document(patient_id)
        doc_ref.set(doc_data)
        
        logger.info(f"Saved patient {patient_id} with {len(embedding)}D embedding")
        
        return {
            "patient_id": patient_id,
            "embedding_dimension": len(embedding),
            "created_at": datetime.utcnow().isoformat()
        }
    
    async def get_patient(self, patient_id: str) -> Optional[Dict[str, Any]]:
        """
        Get a patient by ID.
        
        Args:
            patient_id: Patient identifier
            
        Returns:
            Patient data or None if not found
        """
        doc_ref = self.collection.document(patient_id)
        doc = doc_ref.get()
        
        if doc.exists:
            data = doc.to_dict()
            # Convert timestamp to string
            if data.get("created_at"):
                data["created_at"] = data["created_at"].isoformat() if hasattr(data["created_at"], 'isoformat') else str(data["created_at"])
            if data.get("updated_at"):
                data["updated_at"] = data["updated_at"].isoformat() if hasattr(data["updated_at"], 'isoformat') else str(data["updated_at"])
            # Remove Vector object from response (not JSON serializable)
            if "embedding" in data:
                del data["embedding"]
            return data
        
        return None
    
    async def update_patient(
        self, 
        patient_id: str, 
        embedding: List[float],
        metadata: Optional[Dict[str, Any]] = None
    ) -> Optional[Dict[str, Any]]:
        """
        Update a patient's facial embedding.
        
        Args:
            patient_id: Patient identifier
            embedding: New 128D facial embedding
            metadata: Optional metadata to update
            
        Returns:
            Updated document data or None if not found
        """
        doc_ref = self.collection.document(patient_id)
        doc = doc_ref.get()
        
        if not doc.exists:
            return None
        
        update_data = {
            "embedding": Vector(embedding),
            "embedding_raw": embedding,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        
        if metadata:
            update_data["metadata"] = metadata
        
        doc_ref.update(update_data)
        
        logger.info(f"Updated patient {patient_id} embedding")
        
        return await self.get_patient(patient_id)
    
    async def delete_patient(self, patient_id: str) -> bool:
        """
        Delete a patient.
        
        Args:
            patient_id: Patient identifier
            
        Returns:
            True if deleted, False if not found
        """
        doc_ref = self.collection.document(patient_id)
        doc = doc_ref.get()
        
        if not doc.exists:
            return False
        
        doc_ref.delete()
        logger.info(f"Deleted patient {patient_id}")
        
        return True
    
    async def find_similar_faces(
        self, 
        query_embedding: List[float],
        top_k: int = None,
        distance_threshold: float = None
    ) -> List[Dict[str, Any]]:
        """
        Find similar faces using Firestore Vector Search (KNN).
        
        This is the core identification function that uses Firestore's
        native vector similarity search instead of local numpy operations.
        
        Args:
            query_embedding: Query facial embedding vector
            top_k: Number of nearest neighbors to return
            distance_threshold: Maximum distance for a match
            
        Returns:
            List of matches with patient_id, distance, and confidence
        """
        top_k = top_k or settings.VECTOR_SEARCH_TOP_K
        distance_threshold = distance_threshold or settings.SIMILARITY_THRESHOLD
        
        # Determine distance measure
        if settings.DISTANCE_MEASURE.upper() == "COSINE":
            distance_measure = DistanceMeasure.COSINE
        else:
            distance_measure = DistanceMeasure.EUCLIDEAN
        
        # Create query vector
        query_vector = Vector(query_embedding)
        
        # Execute vector search query
        # This is handled entirely by Firestore - no local numpy!
        vector_query = self.collection.find_nearest(
            vector_field="embedding",
            query_vector=query_vector,
            distance_measure=distance_measure,
            limit=top_k,
            distance_result_field="distance"
        )
        
        # Get results
        results = []
        docs = vector_query.get()
        
        for doc in docs:
            data = doc.to_dict()
            distance = data.get("distance", 1.0)
            
            # Filter by distance threshold
            if distance <= distance_threshold:
                # Calculate confidence (1 - distance for cosine, varies for euclidean)
                if settings.DISTANCE_MEASURE.upper() == "COSINE":
                    confidence = 1.0 - distance
                else:
                    # For euclidean, use exponential decay
                    confidence = max(0, 1.0 - (distance / 2.0))
                
                results.append({
                    "patient_id": data.get("patient_id"),
                    "distance": round(distance, 4),
                    "confidence": round(confidence, 4)
                })
        
        logger.info(f"Vector search found {len(results)} matches within threshold {distance_threshold}")
        
        return results
    
    async def list_patients(
        self, 
        limit: int = 100, 
        offset: int = 0
    ) -> List[Dict[str, Any]]:
        """
        List all patients with pagination.
        
        Args:
            limit: Maximum number of results
            offset: Number of documents to skip
            
        Returns:
            List of patient data
        """
        query = self.collection.order_by("created_at").limit(limit).offset(offset)
        docs = query.get()
        
        patients = []
        for doc in docs:
            data = doc.to_dict()
            # Clean up non-serializable fields
            if "embedding" in data:
                del data["embedding"]
            if data.get("created_at"):
                data["created_at"] = str(data["created_at"])
            if data.get("updated_at"):
                data["updated_at"] = str(data["updated_at"])
            patients.append(data)
        
        return patients
    
    async def count_patients(self) -> int:
        """
        Count total patients in the collection.
        
        Returns:
            Total count
        """
        # Use aggregation query for efficient counting
        from google.cloud.firestore_v1.aggregation import CountAggregation
        
        aggregate_query = self.collection.count()
        results = aggregate_query.get()
        
        for result in results:
            return result[0].value
        
        return 0
    
    def is_available(self) -> bool:
        """
        Check if Firestore connection is available.
        
        Returns:
            True if connected
        """
        try:
            # Simple test query
            self.collection.limit(1).get()
            return True
        except Exception as e:
            logger.error(f"Firestore health check failed: {str(e)}")
            return False


# Singleton instance
firestore_service = FirestoreService()
