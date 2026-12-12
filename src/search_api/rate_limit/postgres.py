"""Postgres request counter: one statement per request, shared by every app instance (D-069)."""

from datetime import datetime

from psycopg_pool import AsyncConnectionPool

from search_api.db.pool import pooled_connection
from search_api.rate_limit import Bucket

# One atomic statement: drop this key's older windows for the bucket, then count the request.
# The table holds at most a row or two per accepted key and bucket (migrations/0010).
_HIT = """
WITH expired AS (
    DELETE FROM rate_limit_windows
    WHERE key_fingerprint = %(key)s AND bucket = %(bucket)s AND window_start < %(start)s
)
INSERT INTO rate_limit_windows (key_fingerprint, bucket, window_start, hits)
VALUES (%(key)s, %(bucket)s, %(start)s, 1)
ON CONFLICT (key_fingerprint, bucket, window_start)
DO UPDATE SET hits = rate_limit_windows.hits + 1
RETURNING hits
"""


class PostgresRequestCounter:
    def __init__(self, pool: AsyncConnectionPool) -> None:
        self._pool = pool

    async def hit(self, key: str, bucket: Bucket, window_start: datetime) -> int:
        async with pooled_connection(self._pool) as conn:
            result = await conn.execute(_HIT, {"key": key, "bucket": bucket, "start": window_start})
            [(hits,)] = await result.fetchall()  # The upsert returns exactly one row.
        return int(hits)
