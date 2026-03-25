CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

DROP TABLE IF EXISTS audit_logs, clinical_documents, auth_requests, clinics CASCADE;

CREATE TABLE clinics (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name VARCHAR(255) NOT NULL,
    npi_number VARCHAR(10) UNIQUE NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE auth_requests (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    clinic_id UUID REFERENCES clinics(id),
    patient_id_hashed VARCHAR(255) NOT NULL, -- HIPAA: De-identify in main table
    status VARCHAR(50) DEFAULT 'draft',
    cpt_code VARCHAR(10),
    is_urgent BOOLEAN DEFAULT FALSE,
    raw_payload JSONB, -- For debug/audit
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE clinical_documents (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    auth_request_id UUID REFERENCES auth_requests(id),
    doc_type VARCHAR(50),
    storage_url TEXT NOT NULL, -- Encrypted S3 path
    vision_output JSONB, -- AI transcription results
    embedding vector(1536), -- Retaining from earlier step for future RAG
    processed_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE TABLE audit_logs (
    id SERIAL PRIMARY KEY,
    auth_request_id UUID REFERENCES auth_requests(id),
    actor_id VARCHAR(255), -- "System" or "User_Email"
    action VARCHAR(255),
    snapshot_before JSONB,
    snapshot_after JSONB,
    timestamp TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
