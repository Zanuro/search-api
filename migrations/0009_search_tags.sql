-- array_to_string(anyarray, text) is STABLE because some element types depend on
-- session settings. Joining text[] only is immutable, as required for a generated column.
-- An English stop word takes a position without adding a lexeme. This keeps
-- adjacent-word concept phrases from spanning a field or two separate tags.
CREATE FUNCTION public.search_tag_vector(text[]) RETURNS tsvector
    LANGUAGE sql IMMUTABLE STRICT PARALLEL SAFE
    RETURN to_tsvector('public.search_english'::regconfig, 'the ' || array_to_string($1, ' the '));

-- Postgres 17 rebuilds stored vectors and the existing GIN index. Empty tags
-- append an empty vector, preserving the positions of title and content.
ALTER TABLE documents ALTER COLUMN search_tsv SET EXPRESSION AS (
    setweight(to_tsvector('public.search_english'::regconfig, title), 'A')
    || setweight(to_tsvector('public.search_english'::regconfig, content), 'C')
    || setweight(public.search_tag_vector(tags), 'B')
);
