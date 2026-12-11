"""Postgres document candidates: English full-text search over `documents.search_tsv` (D-033).

`migrations/0005_document_search.sql` builds the vector (title weight A, content weight C) with
the `search_english` configuration: English stemming and stop words, accents ignored. The query
is bound as a parameter and read by `plainto_tsquery` as plain words, so tsquery operators in it
(`&`, `|`, `!`, `:*`) are never interpreted.
"""

from collections.abc import Mapping

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection
from search_api.domain.search import CONTENT_PREVIEW_CHARS, DocumentCandidate, DocumentField
from search_api.search.candidates import (
    HIGHLIGHT_MAX_FRAGMENTS,
    HIGHLIGHT_MAX_WORDS,
    HIGHLIGHT_SEPARATOR,
)

# ts_headline options: a constant of this module, never built from input.
HEADLINE_OPTIONS = (
    f"StartSel=<mark>, StopSel=</mark>, MaxWords={HIGHLIGHT_MAX_WORDS}, MinWords=15, "
    f'MaxFragments={HIGHLIGHT_MAX_FRAGMENTS}, FragmentDelimiter=" … "'
)

# `ranked` keeps the pool (GIN index on search_tsv, then ts_rank); only the pool gets the per-field
# checks and ts_headline, the costly part. A field matched when it holds any query term
# (`@@ ANY` of one tsquery per term). The snippet is cut from the title and content together
# (HIGHLIGHT_SEPARATOR between them), so it shows the best-matching passage wherever it is.
_SELECT_CANDIDATES = """
WITH query AS (
    SELECT plainto_tsquery('public.search_english', %(query)s) AS whole,
           ARRAY(SELECT plainto_tsquery('public.search_english', term)
                 FROM unnest(%(terms)s::text[]) AS term) AS terms
), ranked AS (
    SELECT d.id, d.client_id, d.title, d.content, d.created_at, d.search_tsv,
           ts_rank(d.search_tsv, query.whole) AS rank
    FROM documents AS d, query
    WHERE d.search_tsv @@ query.whole
    ORDER BY rank DESC, d.created_at DESC, d.id DESC
    LIMIT %(limit)s
), fields AS (
    SELECT ranked.*,
           ts_filter(ranked.search_tsv, '{a}') @@ ANY (query.terms) AS title_hit,
           ts_filter(ranked.search_tsv, '{c}') @@ ANY (query.terms) AS content_hit
    FROM ranked, query
)
SELECT fields.id, fields.client_id, fields.title, fields.created_at, fields.rank,
       fields.title_hit, fields.content_hit,
       left(fields.content, %(preview_chars)s) AS content_preview,
       ts_headline('public.search_english',
                   fields.title || %(separator)s || fields.content,
                   query.whole, %(headline_options)s) AS highlight
FROM fields, query
ORDER BY fields.rank DESC, fields.created_at DESC, fields.id DESC
"""


class PostgresDocumentCandidates:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def find(self, query: str, limit: int) -> list[DocumentCandidate]:
        terms = query.split()
        if not terms:  # no words: nothing to match
            return []
        params = {
            "query": query,
            "terms": terms,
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
    hits: dict[DocumentField, object] = {"title": row["title_hit"], "content": row["content_hit"]}
    return DocumentCandidate.model_validate(
        {
            "document": row,
            "matched_fields": [field for field, hit in hits.items() if hit],
            "rank": row["rank"],
            "highlight": row["highlight"],
        }
    )
