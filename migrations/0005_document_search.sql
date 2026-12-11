-- Document full-text search (PRD 002, D-033): every query word in the title or the content, title
-- words weighing more. A generated column keeps the vector in step with every insert, so a
-- document is searchable as soon as POST returns.

-- English stemming and stop words, with accents removed first (`garcia` finds `García`). A text
-- search configuration instead of search_fold() on the column: ts_headline() parses the original
-- text with the same configuration, so it can mark `García` in the snippet it shows.
CREATE TEXT SEARCH CONFIGURATION search_english (COPY = pg_catalog.english);
ALTER TEXT SEARCH CONFIGURATION search_english
    ALTER MAPPING FOR hword, hword_part, word WITH public.unaccent, english_stem;

ALTER TABLE documents
    -- Title weight A, content weight C (ts_rank's defaults: 1.0 and 0.2).
    ADD COLUMN search_tsv tsvector GENERATED ALWAYS AS (
        setweight(to_tsvector('public.search_english'::regconfig, title), 'A')
        || setweight(to_tsvector('public.search_english'::regconfig, content), 'C')
    ) STORED;

CREATE INDEX documents_search_tsv_idx ON documents USING gin (search_tsv);
