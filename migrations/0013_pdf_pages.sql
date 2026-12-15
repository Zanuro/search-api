-- Zero-based character offsets into the extracted content, in physical page order.
-- Existing documents have no recoverable page boundaries.
ALTER TABLE documents ADD COLUMN pdf_page_starts integer[] NOT NULL DEFAULT '{}';
ALTER TABLE import_jobs ADD COLUMN pdf_page_starts integer[] NOT NULL DEFAULT '{}';
