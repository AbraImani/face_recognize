"""
SQLAlchemy database models for the facial recognition service.
"""

from datetime import datetime
from sqlalchemy import Column, Integer, String, DateTime, Text, Index
from sqlalchemy.dialects.postgresql import JSONB

from app.database import Base


class Patient(Base):
    """
    Patient model storing facial embeddings.
    
    Attributes:
        id: Auto-generated primary key
        patient_id: External patient identifier (from medical system)
        embedding: Facial embedding vector stored as JSON array
        metadata: Optional additional patient metadata
        created_at: Timestamp of record creation
        updated_at: Timestamp of last update
    """
    
    __tablename__ = "patients"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    patient_id = Column(String(255), unique=True, nullable=False, index=True)
    embedding = Column(JSONB, nullable=False)  # 128D facial embedding vector
    metadata = Column(JSONB, nullable=True)    # Optional additional data
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    
    # Create index on patient_id for fast lookups
    __table_args__ = (
        Index('ix_patients_patient_id', 'patient_id'),
    )
    
    def __repr__(self) -> str:
        return f"<Patient(id={self.id}, patient_id={self.patient_id})>"
    
    def to_dict(self) -> dict:
        """Convert model to dictionary."""
        return {
            "id": self.id,
            "patient_id": self.patient_id,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None
        }


class AuditLog(Base):
    """
    Audit log for tracking API operations.
    Useful for security and compliance.
    """
    
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    action = Column(String(50), nullable=False)  # register, identify, delete, update
    patient_id = Column(String(255), nullable=True)
    client_ip = Column(String(45), nullable=True)  # IPv6 compatible
    user_agent = Column(String(500), nullable=True)
    status = Column(String(20), nullable=False)  # success, failure
    details = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    
    __table_args__ = (
        Index('ix_audit_logs_created_at', 'created_at'),
        Index('ix_audit_logs_action', 'action'),
    )
