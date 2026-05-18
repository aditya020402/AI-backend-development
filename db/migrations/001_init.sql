CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE IF NOT EXISTS troubleshooting_knowledge_base (
    id          SERIAL PRIMARY KEY,
    title       VARCHAR(500)  NOT NULL,
    content     TEXT          NOT NULL,
    alert_type  VARCHAR(200)  NOT NULL,
    embedding   vector(1536),
    created_at  TIMESTAMP     DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS tkb_embedding_idx
    ON troubleshooting_knowledge_base
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

CREATE TABLE IF NOT EXISTS operator_registry (
    id                SERIAL PRIMARY KEY,
    operator_name     VARCHAR(200) UNIQUE NOT NULL,
    operator_class    VARCHAR(500)        NOT NULL,
    capabilities      JSONB               NOT NULL DEFAULT '[]',
    parameters_schema JSONB               NOT NULL DEFAULT '{}',
    is_destructive    BOOLEAN             DEFAULT FALSE,
    description       TEXT,
    embedding         vector(1536)
);

CREATE INDEX IF NOT EXISTS or_embedding_idx
    ON operator_registry
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

CREATE TABLE IF NOT EXISTS incident_patterns (
    id            SERIAL PRIMARY KEY,
    pattern_name  VARCHAR(200) NOT NULL,
    alert_type    VARCHAR(200) NOT NULL,
    yaml_blueprint TEXT        NOT NULL,
    description   TEXT,
    embedding     vector(1536)
);

CREATE INDEX IF NOT EXISTS ip_embedding_idx
    ON incident_patterns
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);

CREATE TABLE IF NOT EXISTS lessons_learned (
    id                SERIAL PRIMARY KEY,
    incident_type     VARCHAR(200) NOT NULL,
    failure_mode      TEXT         NOT NULL,
    corrective_action TEXT         NOT NULL,
    embedding         vector(1536),
    created_at        TIMESTAMP    DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS ll_embedding_idx
    ON lessons_learned
    USING ivfflat (embedding vector_cosine_ops)
    WITH (lists = 100);
