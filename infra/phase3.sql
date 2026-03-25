ALTER TABLE auth_requests ADD COLUMN payer_id VARCHAR(50);
ALTER TABLE auth_requests ADD COLUMN submission_method VARCHAR(50);

CREATE TABLE service_accounts (
    id UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    agent_name VARCHAR(50) NOT NULL,
    current_token VARCHAR(255),
    token_expires_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);
