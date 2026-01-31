-- Medical Facial Recognition Database Initialization
-- This script runs automatically when the PostgreSQL container starts for the first time

-- Create extension for UUID support (optional, for future use)
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Create patients table
CREATE TABLE IF NOT EXISTS patients (
    id SERIAL PRIMARY KEY,
    patient_id VARCHAR(255) UNIQUE NOT NULL,
    embedding JSONB NOT NULL,
    metadata JSONB,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL,
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Create audit_logs table
CREATE TABLE IF NOT EXISTS audit_logs (
    id SERIAL PRIMARY KEY,
    action VARCHAR(50) NOT NULL,
    patient_id VARCHAR(255),
    client_ip VARCHAR(45),
    user_agent VARCHAR(500),
    status VARCHAR(20) NOT NULL,
    details TEXT,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP NOT NULL
);

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS ix_patients_patient_id ON patients(patient_id);
CREATE INDEX IF NOT EXISTS ix_audit_logs_created_at ON audit_logs(created_at);
CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON audit_logs(action);

-- Grant permissions (optional, adjust for your security requirements)
-- GRANT ALL PRIVILEGES ON ALL TABLES IN SCHEMA public TO your_app_user;

-- Insert a comment for documentation
COMMENT ON TABLE patients IS 'Stores patient facial embeddings for recognition';
COMMENT ON COLUMN patients.embedding IS '128-dimensional facial embedding vector (JSON array)';
COMMENT ON TABLE audit_logs IS 'Audit trail for all facial recognition operations';
