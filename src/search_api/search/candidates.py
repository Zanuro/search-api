"""Port for retrieval channels (D-014): they find candidates; the ranker orders them.

Adapters: `in_memory` (tests, offline) and `postgres`.
"""

from typing import Protocol

from search_api.domain.search import ClientCandidate


class ClientCandidateRepository(Protocol):
    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        """Clients whose name, full name, email (or its local/domain words) or description
        contain `query`, ignoring letter case; newest first, at most `limit`.

        `query` is normalised text (`search/normalizer.py`) and is matched literally.
        """
        ...
