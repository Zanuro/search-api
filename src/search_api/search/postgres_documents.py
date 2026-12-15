"""Postgres document candidates: English full-text search over `documents.search_tsv` (D-033).

`migrations/0009_search_tags.sql` builds the vector (title A, tags B, content C) with
the `search_english` configuration: English stemming and stop words, accents ignored. The query
is bound as a parameter and read by `plainto_tsquery` as plain words, so tsquery operators in it
(`&`, `|`, `!`, `:*`) are never interpreted. Concept-map expansions (D-005) arrive as arrays of
phrases and contexts, read by `phraseto_tsquery` / `plainto_tsquery` the same way, and OR-ed into
one query (`tsquery_or_agg`, `migrations/0006_tsquery_or_agg.sql`) so the GIN index still serves.
"""

from collections.abc import AsyncIterator, Mapping, Sequence
from uuid import UUID

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection
from search_api.domain.search import (
    CONTENT_PREVIEW_CHARS,
    DocumentCandidate,
    DocumentField,
    DocumentSummary,
    QueryExpansion,
)
from search_api.embeddings import Vector
from search_api.search.candidates import (
    EXPANSION_WEIGHT,
    HIGHLIGHT_MAX_FRAGMENTS,
    HIGHLIGHT_MAX_WORDS,
    HIGHLIGHT_SEPARATOR,
    semantic_candidate,
)
from search_api.search.normalizer import explicit_years
from search_api.search.ranker import SEMANTIC_FLOOR

# ts_headline options: a constant of this module, never built from input.
HEADLINE_OPTIONS = (
    f"StartSel=<mark>, StopSel=</mark>, MaxWords={HIGHLIGHT_MAX_WORDS}, MinWords=15, "
    f'MaxFragments={HIGHLIGHT_MAX_FRAGMENTS}, FragmentDelimiter=" … "'
)

# Full-text weights A and C are the original title and content. A generated tag
# alone cannot supply a missing year. Keep the unfiltered vector for the GIN lookup.
_YEAR_FILTER = """
    AND (%(years)s::text = '' OR (
        d.search_tsv @@ plainto_tsquery('public.search_english', %(years)s)
        AND ts_filter(d.search_tsv, '{a,c}') @@ plainto_tsquery('public.search_english', %(years)s)
    ))
"""

# `ranked` keeps the pool: documents matching the whole query or any expansion (GIN index on
# search_tsv for each), ranked by ts_rank of the query plus EXPANSION_WEIGHT times the sum of the
# expansions' ts_rank, so a document holding more evidence ranks higher (ts_rank of one OR-ed
# query does not: it averages over every phrase, and a short title can beat two matches). Only
# the pool gets the per-expansion and per-field checks and ts_headline, the costly part. An
# expansion matched when the document holds its phrase and its context; a field matched when it
# holds a query term or a matched expansion's phrase. The snippet is cut from the title and
# content, plus the tags when they matched (HIGHLIGHT_SEPARATOR between fields).
_SELECT_CANDIDATES = (
    """
WITH query AS (
    SELECT plainto_tsquery('public.search_english', %(query)s) AS whole,
           ARRAY(SELECT plainto_tsquery('public.search_english', term)
                 FROM unnest(%(terms)s::text[]) AS term) AS terms
), expansion AS (
    SELECT e.ordinal, e.phrase, p.phrase_query,
           CASE WHEN e.context = '' THEN p.phrase_query
                ELSE p.phrase_query && plainto_tsquery('public.search_english', e.context)
           END AS match_query
    FROM unnest(%(phrases)s::text[], %(contexts)s::text[])
             WITH ORDINALITY AS e(phrase, context, ordinal),
         LATERAL (SELECT phraseto_tsquery('public.search_english', e.phrase) AS phrase_query) AS p
), expanded AS (
    SELECT public.tsquery_or_agg(match_query ORDER BY ordinal) AS evidence FROM expansion
), ranked AS (
    SELECT d.id, d.client_id, d.title, d.content, d.tags, d.summary, d.created_at, d.search_tsv,
           cardinality(d.pdf_page_starts) > 0 AS is_pdf,
           d.search_tsv @@ query.whole AS query_hit,
           CASE WHEN d.search_tsv @@ query.whole
                THEN ts_rank(d.search_tsv, query.whole) ELSE 0 END
           + %(expansion_weight)s * COALESCE((SELECT sum(ts_rank(d.search_tsv, e.match_query))
                                              FROM expansion AS e
                                              WHERE d.search_tsv @@ e.match_query), 0)
           AS rank
    FROM documents AS d, query, expanded
    WHERE (%(owners)s::uuid[] IS NULL OR d.client_id = ANY(%(owners)s::uuid[]))
      AND (d.search_tsv @@ query.whole OR d.search_tsv @@ expanded.evidence)
"""
    + _YEAR_FILTER
    + """
    ORDER BY rank DESC, d.created_at DESC, d.id DESC
    LIMIT %(limit)s
), hits AS (
    SELECT ranked.*,
           ARRAY(SELECT expansion.phrase FROM expansion
                 WHERE ranked.search_tsv @@ expansion.match_query
                 ORDER BY expansion.ordinal) AS phrases,
           ARRAY(SELECT expansion.phrase_query FROM expansion
                 WHERE ranked.search_tsv @@ expansion.match_query) AS phrase_queries
    FROM ranked
), fields AS (
    SELECT hits.*,
           ts_filter(hits.search_tsv, '{a}') @@ ANY (query.terms || hits.phrase_queries)
               AS title_hit,
           ts_filter(hits.search_tsv, '{c}') @@ ANY (query.terms || hits.phrase_queries)
               AS content_hit,
           ts_filter(hits.search_tsv, '{b}') @@ ANY (query.terms || hits.phrase_queries)
               AS tags_hit
    FROM hits, query
)
SELECT owner.first_name || ' ' || owner.last_name AS owner_name,
       fields.id, fields.client_id, fields.title, fields.summary, fields.created_at, fields.rank,
       fields.is_pdf,
       CASE WHEN fields.query_hit THEN ARRAY[%(query)s] ELSE '{}' END || fields.phrases
           AS matched_terms,
       fields.title_hit, fields.content_hit, fields.tags_hit,
       left(fields.content, %(preview_chars)s) AS content_preview,
       ts_headline('public.search_english',
                   fields.title || %(separator)s || fields.content
                   || CASE WHEN fields.tags_hit
                           THEN %(separator)s || array_to_string(fields.tags, ', ')
                           ELSE '' END,
                   CASE WHEN expanded.evidence IS NULL THEN query.whole
                        ELSE query.whole || expanded.evidence END,
                   %(headline_options)s) AS highlight
FROM fields JOIN clients owner ON owner.id = fields.client_id, query, expanded
ORDER BY fields.rank DESC, fields.created_at DESC, fields.id DESC
"""
)


# ORDER BY the bare cosine distance operator before deduplication so HNSW can serve it.
_BEST = """
), best AS (
    SELECT DISTINCT ON (document_id) document_id, text, distance, ordinal
    FROM nearest ORDER BY document_id, distance, ordinal
)
SELECT owner.first_name || ' ' || owner.last_name AS owner_name,
       d.id, d.client_id, d.title, d.summary, d.created_at,
       left(d.content, %(preview)s) AS content_preview,
       cardinality(d.pdf_page_starts) > 0 AS is_pdf, best.ordinal,
       best.text, 1 - best.distance AS similarity
FROM best JOIN documents d ON d.id = best.document_id
JOIN clients owner ON owner.id = d.client_id
ORDER BY best.distance, d.created_at DESC, d.id DESC
"""


_NEAREST = (
    """
WITH nearest AS (
    SELECT document_id, ordinal, text, embedding <=> %(vector)s::vector AS distance
    FROM document_chunks
    ORDER BY distance LIMIT %(limit)s
"""
    + _BEST
)

# A dense cluster can hide an isolated match from HNSW (TASK-064). Retry only
# an empty semantic channel. The independent existence check stops at cap + 1
# and prevents partial scans from returning a biased subset. Adding zero keeps
# the distance identical but makes the ordering ineligible for the ANN index.
EXACT_RETRY_MAX_CHUNKS = 25_000
_EXACT_RETRY = (
    """
WITH nearest AS (
    SELECT document_id, ordinal, text, (embedding <=> %(vector)s::vector) + 0 AS distance
    FROM document_chunks
    WHERE NOT EXISTS (SELECT 1 FROM document_chunks LIMIT 1 OFFSET %(cap)s)
    ORDER BY distance, document_id, ordinal LIMIT %(limit)s
"""
    + _BEST
)

# Compute exact distances within the owner/year filter before taking the limit.
# As in the retry, + 0 prevents the global HNSW scan from losing scoped matches.
# A top-N sort avoids materializing every matching embedding for a common year.
_SCOPED_NEAREST = (
    """
WITH nearest AS (
    SELECT document_id, ordinal, text, (embedding <=> %(vector)s::vector) + 0 AS distance
    FROM document_chunks
    JOIN documents d ON d.id = document_id
    WHERE (%(owners)s::uuid[] IS NULL OR d.client_id = ANY(%(owners)s::uuid[]))
"""
    + _YEAR_FILTER
    + """
    ORDER BY distance, document_id, ordinal LIMIT %(limit)s
"""
    + _BEST
)


class PostgresDocumentCandidates:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def pdf_texts(self, ids: list[UUID]) -> AsyncIterator[tuple[UUID, str, list[int]]]:
        async with pooled_connection(self._pool) as conn, conn.cursor() as cursor:
            async for key, text, starts in cursor.stream(
                "SELECT id, content, pdf_page_starts FROM documents WHERE id = ANY(%s)", (ids,)
            ):
                yield key, text, starts

    async def nearest(
        self,
        vector: Vector,
        limit: int,
        *,
        owners: list[UUID] | None = None,
        years: tuple[str, ...] = (),
    ) -> list[DocumentCandidate]:
        params = {
            "owners": owners,
            "years": " ".join(years),
            "vector": str(vector),
            "preview": CONTENT_PREVIEW_CHARS,
            "limit": limit,
        }
        async with pooled_connection(self._pool) as conn:
            cursor = conn.cursor(row_factory=dict_row)
            await cursor.execute(
                "SELECT set_config('hnsw.ef_search', %s, true)", (str(min(1000, max(40, limit))),)
            )
            scoped = owners is not None or bool(years)
            rows = await (
                await cursor.execute(_SCOPED_NEAREST if scoped else _NEAREST, params)
            ).fetchall()
            if not scoped and (not rows or rows[0]["similarity"] < SEMANTIC_FLOOR):
                await cursor.execute(_EXACT_RETRY, {**params, "cap": EXACT_RETRY_MAX_CHUNKS})
                rows = await cursor.fetchall() or rows
        return [
            semantic_candidate(
                DocumentSummary.model_validate(row), row["text"], row["similarity"], row["ordinal"]
            )
            for row in rows
        ]

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        terms = query.split()
        if not terms:  # no words: nothing to match
            return []
        params = {
            "owners": owners,
            "years": " ".join(explicit_years(query)),
            "query": query,
            "terms": terms,
            "phrases": [expansion.phrase for expansion in expansions],
            "contexts": [expansion.context for expansion in expansions],
            "expansion_weight": EXPANSION_WEIGHT,
            "limit": limit,
            "preview_chars": CONTENT_PREVIEW_CHARS,
            "headline_options": HEADLINE_OPTIONS,
            "separator": HIGHLIGHT_SEPARATOR,
        }
        async with pooled_connection(self._pool) as conn:
            cursor = conn.cursor(row_factory=dict_row)
            rows = await (await cursor.execute(_SELECT_CANDIDATES, params)).fetchall()
        return [_candidate(row) for row in rows]


def _candidate(row: Mapping[str, object]) -> DocumentCandidate:
    hits: dict[DocumentField, object] = {
        "title": row["title_hit"],
        "content": row["content_hit"],
        "tags": row["tags_hit"],
    }
    return DocumentCandidate.model_validate(
        {
            "document": row,
            "matched_fields": [field for field, hit in hits.items() if hit],
            "matched_terms": row["matched_terms"],
            "rank": row["rank"],
            "highlight": row["highlight"],
        }
    )
