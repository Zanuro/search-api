"""Postgres client candidates: parameterised SQL over the async pool (D-006, D-013).

Measures `MatchSignals` over the folded search columns of `migrations/0004_client_search.sql`;
`search/matching.py` turns them into tiers. Every query value is bound as a parameter (LIKE
patterns escaped), never spliced into the SQL text.
"""

from collections.abc import Mapping

from psycopg import AsyncCursor
from psycopg.rows import DictRow, dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection
from search_api.domain.clients import Client
from search_api.domain.paging import ClientPosition
from search_api.domain.search import ClientCandidate, ClientField
from search_api.search.matching import FUZZY_THRESHOLD, MatchSignals, to_candidate

# The query folded exactly like the columns; the trigram threshold for `%` in this transaction.
_PREPARE = """
SELECT search_fold(%(query)s) AS folded,
       set_config('pg_trgm.similarity_threshold', %(threshold)s, true)
"""

# Each WHERE branch is served by a GIN index: the longest term's pattern (`anchor`) narrows
# `search_identity` before the rest of the terms are checked; `%%` is pg_trgm's similarity
# operator; `@@` full-text search. ORDER BY follows the tiers (`matching.TIER_ORDER`) so a capped
# pool keeps the strongest matches.
_SELECT_CANDIDATES = """
WITH matched AS (
    SELECT c.id, c.first_name, c.last_name, c.email, c.description, c.social_links, c.created_at,
           %(query)s IN (search_fold(c.email), search_fold(c.first_name),
                         search_fold(c.last_name), c.search_name,
                         search_fold(c.last_name || ' ' || c.first_name)) AS exact,
           search_fold(c.first_name) LIKE ANY (%(patterns)s) AS first_name_term,
           search_fold(c.last_name) LIKE ANY (%(patterns)s) AS last_name_term,
           search_fold(c.email) LIKE ANY (%(patterns)s) AS email_term,
           c.search_identity LIKE ALL (%(patterns)s) AS all_terms,
           c.search_name %% %(query)s AS name_fuzzy,
           c.search_email_words %% %(query)s AS email_fuzzy,
           greatest(similarity(c.search_name, %(query)s),
                    similarity(c.search_email_words, %(query)s)) AS similarity,
           c.search_description @@ plainto_tsquery('english', %(query)s) AS description_hit
    FROM clients AS c
    WHERE (c.search_identity LIKE %(anchor)s AND c.search_identity LIKE ALL (%(patterns)s))
       OR c.search_name %% %(query)s
       OR c.search_email_words %% %(query)s
       OR c.search_description @@ plainto_tsquery('english', %(query)s)
), ranked AS (
    SELECT *, CASE WHEN exact THEN 4 WHEN all_terms THEN 3
                   WHEN name_fuzzy OR email_fuzzy THEN 2 ELSE 1 END AS priority,
           CASE WHEN NOT exact AND NOT all_terms AND (name_fuzzy OR email_fuzzy)
                THEN similarity ELSE 0::real END AS closeness
    FROM matched
)
SELECT * FROM ranked
WHERE (priority, closeness, created_at, id) <
      (%(priority)s, %(closeness)s::real, %(stamp)s::timestamptz, %(id)s::uuid)
ORDER BY priority DESC, closeness DESC, created_at DESC, id DESC
LIMIT %(limit)s
"""


class PostgresClientCandidates:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def find(
        self, query: str, limit: int, after: ClientPosition | None = None
    ) -> list[ClientCandidate]:
        if not query.split():  # no terms: nothing to match, and no LIKE anchor
            return []
        async with pooled_connection(self._pool) as conn, conn.transaction():
            cursor = conn.cursor(row_factory=dict_row)
            folded = await _prepare(cursor, query)
            patterns = [_like_pattern(term) for term in folded.split()]
            params = {
                "query": folded,
                "patterns": patterns,
                "anchor": max(patterns, key=len),
                "limit": limit,
                "priority": after.priority if after else 5,
                "closeness": after.similarity if after else 0,
                "stamp": after.created_at if after else None,
                "id": after.id if after else None,
            }
            rows = await (await cursor.execute(_SELECT_CANDIDATES, params)).fetchall()
        return [
            candidate
            for row in rows
            if (candidate := to_candidate(Client.model_validate(row), _signals(row)))
        ]


async def _prepare(cursor: AsyncCursor[DictRow], query: str) -> str:
    """Sets this transaction's trigram threshold; returns the query folded like the columns."""
    params = {"query": query, "threshold": str(FUZZY_THRESHOLD)}
    row = await (await cursor.execute(_PREPARE, params)).fetchone()
    return query if row is None else str(row["folded"])  # a bare SELECT always returns one row


def _like_pattern(term: str) -> str:
    """`100%` → `%100\\%%`: the term matched literally, anywhere in the text."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _signals(row: Mapping[str, object]) -> MatchSignals:
    term_hits: dict[ClientField, object] = {
        "first_name": row["first_name_term"],
        "last_name": row["last_name_term"],
        "email": row["email_term"],
    }
    return MatchSignals.model_validate(
        {
            "exact": row["exact"],
            "term_fields": [field for field, hit in term_hits.items() if hit],
            "all_terms": row["all_terms"],
            "name_fuzzy": row["name_fuzzy"],
            "email_fuzzy": row["email_fuzzy"],
            "similarity": row["similarity"],
            "description": row["description_hit"],
        }
    )
