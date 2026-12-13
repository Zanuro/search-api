-- Only incomplete multipart transfers contain binary data. Completed files retain text only.
CREATE TABLE import_parts (
    id uuid NOT NULL,
    client_id uuid NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    name text NOT NULL,
    part int NOT NULL CHECK (part BETWEEN 1 AND 6),
    parts int NOT NULL CHECK (parts BETWEEN 2 AND 7),
    data bytea NOT NULL CHECK (octet_length(data) <= 4194304),
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (id, part)
);

-- A lease can be reclaimed after an interrupted invocation. Checkpoints never enter search.
CREATE TABLE import_jobs (
    id uuid PRIMARY KEY,
    client_id uuid NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    title text NOT NULL,
    content text NOT NULL,
    total int NOT NULL CHECK (total > 0),
    completed int NOT NULL DEFAULT 0 CHECK (completed BETWEEN 0 AND total),
    lease uuid,
    lease_until timestamptz,
    failures int NOT NULL DEFAULT 0,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- Inherit the active embedding dimension, including in the model evaluation database.
CREATE TABLE import_chunks (LIKE document_chunks);
ALTER TABLE import_chunks RENAME COLUMN document_id TO job_id;
ALTER TABLE import_chunks ADD PRIMARY KEY (job_id, ordinal);
ALTER TABLE import_chunks ADD FOREIGN KEY (job_id) REFERENCES import_jobs(id) ON DELETE CASCADE;
