"""
Patient Service.
Handles CRUD operations for patient records and embeddings.
"""

import logging
from typing import Optional, List, Tuple
from datetime import datetime
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.models.db_models import Patient, AuditLog
from app.models.schemas import PatientCreate, PatientUpdate


logger = logging.getLogger(__name__)


class PatientService:
    """
    Service for patient data management.
    Handles all database operations related to patients.
    """
    
    def __init__(self, db: Session):
        """
        Initialize patient service with database session.
        
        Args:
            db: SQLAlchemy database session
        """
        self.db = db
    
    def create_patient(
        self, 
        patient_id: str, 
        embedding: List[float],
        metadata: Optional[dict] = None
    ) -> Patient:
        """
        Create a new patient record with facial embedding.
        
        Args:
            patient_id: External patient identifier
            embedding: 128D facial embedding vector
            metadata: Optional additional metadata
            
        Returns:
            Created Patient object
            
        Raises:
            ValueError: If patient_id already exists
        """
        # Check for existing patient
        existing = self.get_patient_by_id(patient_id)
        if existing:
            raise ValueError(f"Patient with ID {patient_id} already exists")
        
        try:
            patient = Patient(
                patient_id=patient_id,
                embedding=embedding,
                metadata=metadata,
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow()
            )
            
            self.db.add(patient)
            self.db.commit()
            self.db.refresh(patient)
            
            logger.info(f"Created patient record for patient_id={patient_id}")
            
            # Log audit
            self._log_audit("register", patient_id, "success")
            
            return patient
            
        except IntegrityError as e:
            self.db.rollback()
            logger.error(f"Integrity error creating patient: {str(e)}")
            raise ValueError(f"Patient with ID {patient_id} already exists")
    
    def get_patient_by_id(self, patient_id: str) -> Optional[Patient]:
        """
        Get patient by external patient_id.
        
        Args:
            patient_id: External patient identifier
            
        Returns:
            Patient object or None if not found
        """
        return self.db.query(Patient).filter(
            Patient.patient_id == patient_id
        ).first()
    
    def get_patient_by_internal_id(self, internal_id: int) -> Optional[Patient]:
        """
        Get patient by internal database ID.
        
        Args:
            internal_id: Internal database ID
            
        Returns:
            Patient object or None if not found
        """
        return self.db.query(Patient).filter(Patient.id == internal_id).first()
    
    def update_patient_embedding(
        self, 
        patient_id: str, 
        embedding: List[float],
        metadata: Optional[dict] = None
    ) -> Optional[Patient]:
        """
        Update patient's facial embedding.
        
        Args:
            patient_id: External patient identifier
            embedding: New 128D facial embedding vector
            metadata: Optional new metadata (updates existing)
            
        Returns:
            Updated Patient object or None if not found
        """
        patient = self.get_patient_by_id(patient_id)
        
        if not patient:
            logger.warning(f"Patient not found for update: {patient_id}")
            return None
        
        patient.embedding = embedding
        patient.updated_at = datetime.utcnow()
        
        if metadata is not None:
            # Merge metadata
            existing_metadata = patient.metadata or {}
            existing_metadata.update(metadata)
            patient.metadata = existing_metadata
        
        self.db.commit()
        self.db.refresh(patient)
        
        logger.info(f"Updated embedding for patient_id={patient_id}")
        self._log_audit("update", patient_id, "success")
        
        return patient
    
    def delete_patient(self, patient_id: str) -> bool:
        """
        Delete patient record.
        
        Args:
            patient_id: External patient identifier
            
        Returns:
            True if deleted, False if not found
        """
        patient = self.get_patient_by_id(patient_id)
        
        if not patient:
            logger.warning(f"Patient not found for deletion: {patient_id}")
            self._log_audit("delete", patient_id, "failure", "Patient not found")
            return False
        
        self.db.delete(patient)
        self.db.commit()
        
        logger.info(f"Deleted patient record for patient_id={patient_id}")
        self._log_audit("delete", patient_id, "success")
        
        return True
    
    def get_all_embeddings(self) -> List[Tuple[str, List[float]]]:
        """
        Get all patient embeddings for identification matching.
        Optimized query that only fetches required fields.
        
        Returns:
            List of (patient_id, embedding) tuples
        """
        results = self.db.query(
            Patient.patient_id, 
            Patient.embedding
        ).all()
        
        logger.debug(f"Retrieved {len(results)} embeddings for matching")
        
        return [(r.patient_id, r.embedding) for r in results]
    
    def get_all_patients(
        self, 
        skip: int = 0, 
        limit: int = 100
    ) -> List[Patient]:
        """
        Get all patients with pagination.
        
        Args:
            skip: Number of records to skip
            limit: Maximum number of records to return
            
        Returns:
            List of Patient objects
        """
        return self.db.query(Patient).offset(skip).limit(limit).all()
    
    def count_patients(self) -> int:
        """
        Get total count of registered patients.
        
        Returns:
            Total number of patients
        """
        return self.db.query(Patient).count()
    
    def patient_exists(self, patient_id: str) -> bool:
        """
        Check if patient exists.
        
        Args:
            patient_id: External patient identifier
            
        Returns:
            True if exists, False otherwise
        """
        return self.db.query(Patient).filter(
            Patient.patient_id == patient_id
        ).count() > 0
    
    def _log_audit(
        self, 
        action: str, 
        patient_id: str, 
        status: str,
        details: Optional[str] = None
    ) -> None:
        """
        Log an audit entry for the operation.
        
        Args:
            action: Operation type (register, identify, delete, update)
            patient_id: Patient identifier
            status: Operation status (success, failure)
            details: Optional additional details
        """
        try:
            audit = AuditLog(
                action=action,
                patient_id=patient_id,
                status=status,
                details=details,
                created_at=datetime.utcnow()
            )
            self.db.add(audit)
            self.db.commit()
        except Exception as e:
            logger.error(f"Failed to log audit: {str(e)}")
            # Don't raise - audit failures shouldn't break main operations
