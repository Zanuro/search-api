"""Re-embed every stored document. Run after a model or chunking change."""

import asyncio
import sys
from collections.abc import Callable, Coroutine

import psycopg

from search_api.config import Settings
from search_api.domain.errors import DatabaseUnavailable, EmbeddingUnavailable
from search_api.factory import rebuild_index


def main(
    settings: Settings, rebuild: Callable[[Settings], Coroutine[None, None, int]] = rebuild_index
) -> int:
    if settings.use_fakes:
        print("reindex failed: in-memory mode has no persistent documents", file=sys.stderr)
        return 1
    try:
        count = asyncio.run(rebuild(settings))
    except EmbeddingUnavailable:
        print("reindex failed: document embeddings unavailable", file=sys.stderr)
        return 1
    except (DatabaseUnavailable, psycopg.Error):
        print("reindex failed: database unavailable or not migrated", file=sys.stderr)
        return 1
    print(f"reindex: rebuilt {count} documents")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(Settings()))
