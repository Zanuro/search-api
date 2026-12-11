-- Documents belong to one client (PRD 001). The foreign key keeps documents from becoming orphans;
-- the repository recognises its violation by this constraint name and answers 404.
CREATE TABLE documents (
    id         uuid PRIMARY KEY,
    client_id  uuid NOT NULL
               CONSTRAINT documents_client_id_fkey REFERENCES clients (id) ON DELETE CASCADE,
    title      text NOT NULL,
    content    text NOT NULL,
    created_at timestamptz NOT NULL
);

-- Serves GET /clients/{id}/documents (newest first, ties by id) and the FK's cascade lookups.
CREATE INDEX documents_client_created_idx ON documents (client_id, created_at DESC, id DESC);
