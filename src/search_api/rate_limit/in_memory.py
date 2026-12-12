"""In-memory request counter: the Fake for the unit lane and `SEARCH_API_USE_FAKES`."""

from datetime import datetime

from search_api.rate_limit import Bucket

type Window = tuple[str, Bucket, datetime]


class InMemoryRequestCounter:
    def __init__(self) -> None:
        self._hits: dict[Window, int] = {}

    async def hit(self, key: str, bucket: Bucket, window_start: datetime) -> int:
        """Mirrors the Postgres upsert, including dropping the key's older windows."""
        for stale in [w for w in self._hits if w[:2] == (key, bucket) and w[2] < window_start]:
            del self._hits[stale]
        window = (key, bucket, window_start)
        self._hits[window] = self._hits.get(window, 0) + 1
        return self._hits[window]

    def windows(self) -> list[Window]:
        """Every stored window (Fake-only: lets tests check that old windows are dropped)."""
        return sorted(self._hits)
