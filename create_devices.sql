CREATE TABLE devices (
    id SERIAL PRIMARY KEY,
    user_id VARCHAR NOT NULL,
    user_type VARCHAR NOT NULL,
    platform VARCHAR NOT NULL,
    fcm_token TEXT NOT NULL,
    created_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    updated_at TIMESTAMPTZ DEFAULT NOW() NOT NULL,
    created_by INTEGER NOT NULL,
    updated_by INTEGER NOT NULL,
    UNIQUE (user_type, platform, user_id)
);
