-- Client search columns and indexes (PRD 002, D-006). Every column is folded with search_fold
-- (lower case, accents removed) so `maria garcia` finds María García; the query is folded the same
-- way before matching. Generated columns keep them in step with every insert.

-- unaccent() is STABLE (it reads a dictionary), so generated columns and indexes need an IMMUTABLE
-- wrapper with the dictionary named explicitly; the SQL-standard body binds it at creation.
-- Accents go first: lower() of `Í` depends on the database collation (a `C` collation leaves it),
-- lower() of the plain `I` does not.
CREATE FUNCTION search_fold(text) RETURNS text
    LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
    RETURN lower(public.unaccent('public.unaccent'::regdictionary, $1));

ALTER TABLE clients
    -- `john doe`: trigram (typo-tolerant) matching of the full name.
    ADD COLUMN search_name text
        GENERATED ALWAYS AS (search_fold(first_name || ' ' || last_name)) STORED,
    -- `john doe john.doe@neviswealth.com`: every query term must occur here (substring tier).
    ADD COLUMN search_identity text
        GENERATED ALWAYS AS (search_fold(first_name || ' ' || last_name || ' ' || email)) STORED,
    -- `john doe neviswealth com`: trigram matching of the email's words (a misspelt company).
    ADD COLUMN search_email_words text
        GENERATED ALWAYS AS (btrim(regexp_replace(search_fold(email), '[^[:alnum:]]+', ' ', 'g')))
        STORED,
    -- English full-text search over the description (stemmed, stop words dropped).
    ADD COLUMN search_description tsvector
        GENERATED ALWAYS AS (to_tsvector('english'::regconfig, search_fold(coalesce(description, ''))))
        STORED;

CREATE INDEX clients_search_name_trgm_idx ON clients USING gin (search_name gin_trgm_ops);
CREATE INDEX clients_search_identity_trgm_idx ON clients USING gin (search_identity gin_trgm_ops);
CREATE INDEX clients_search_email_words_trgm_idx
    ON clients USING gin (search_email_words gin_trgm_ops);
CREATE INDEX clients_search_description_idx ON clients USING gin (search_description);
