"""Postgres client candidates: parameterised substring SQL over the async pool (D-006, D-013).

The query is bound as an escaped `ILIKE` pattern, never spliced into the SQL text.
"""

from collections.abc import Mapping

from psycopg.rows import dict_row
from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection
from search_api.domain.clients import Client
from search_api.domain.search import ClientCandidate, ClientField

# Email words: `a.tanaka@tanaka-family-office.jp` → local `a tanaka`, domain `tanaka family office
# jp`, so a company name typed with spaces still matches.
_SELECT_CANDIDATES = """
WITH matched AS (
    SELECT c.*,
           c.first_name ILIKE %(pattern)s AS first_name_hit,
           c.last_name ILIKE %(pattern)s AS last_name_hit,
           (c.first_name || ' ' || c.last_name) ILIKE %(pattern)s AS full_name_hit,
           (c.email ILIKE %(pattern)s
            OR btrim(regexp_replace(split_part(c.email, '@', 1), '[^[:alnum:]]+', ' ', 'g'))
               ILIKE %(pattern)s
            OR btrim(regexp_replace(split_part(c.email, '@', 2), '[^[:alnum:]]+', ' ', 'g'))
               ILIKE %(pattern)s) AS email_hit,
           coalesce(c.description, '') ILIKE %(pattern)s AS description_hit
    FROM clients AS c
)
SELECT id, first_name, last_name, email, description, social_links, created_at,
       first_name_hit, last_name_hit, full_name_hit, email_hit, description_hit
FROM matched
WHERE first_name_hit OR last_name_hit OR full_name_hit OR email_hit OR description_hit
ORDER BY created_at DESC, id DESC
LIMIT %(limit)s
"""


class PostgresClientCandidates:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        params = {"pattern": _like_pattern(query), "limit": limit}
        async with pooled_connection(self._pool) as conn:
            cursor = conn.cursor(row_factory=dict_row)
            rows = await (await cursor.execute(_SELECT_CANDIDATES, params)).fetchall()
        return [
            ClientCandidate(client=Client.model_validate(row), matched_fields=_fields(row))
            for row in rows
        ]


def _like_pattern(query: str) -> str:
    """`100%` → `%100\\%%`: the query matched literally, anywhere in the text."""
    escaped = query.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def _fields(row: Mapping[str, object]) -> list[ClientField]:
    first, last = bool(row["first_name_hit"]), bool(row["last_name_hit"])
    if row["full_name_hit"] and not (first or last):  # `sofia rossi` matched both names
        first = last = True
    hits: dict[ClientField, bool] = {
        "first_name": first,
        "last_name": last,
        "email": bool(row["email_hit"]),
        "description": bool(row["description_hit"]),
    }
    return [field for field, hit in hits.items() if hit]
