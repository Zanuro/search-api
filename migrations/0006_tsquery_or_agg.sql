-- Concept-map expansion (PRD 002, D-005): one search can carry several evidence phrases
-- (`utility bill`, `bank statement`, …). OR-ing them into a single tsquery keeps the search
-- `search_tsv @@ <one query>`, which the GIN index serves; `@@ ANY(array)` cannot use it.
-- tsquery_or is the function behind the tsquery `||` operator; being strict, the first input
-- becomes the state, and no inputs give NULL (which matches nothing).
CREATE AGGREGATE public.tsquery_or_agg(tsquery) (
    SFUNC = pg_catalog.tsquery_or,
    STYPE = tsquery
);
