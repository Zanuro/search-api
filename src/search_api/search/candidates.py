"""Port for retrieval channels (D-014): they find candidates; the ranker orders them.

Adapters: `in_memory` (tests, offline) and `postgres`.
"""

from typing import Protocol

from search_api.domain.search import ClientCandidate


class ClientCandidateRepository(Protocol):
    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        """Clients the query matches, each with its tier (`domain.search.MatchTier`), the
        fields that matched and its trigram similarity; strongest tier first, then closest typo,
        then newest; at most `limit`.

        `query` is normalised text (`search/normalizer.py`), matched literally, ignoring letter
        case and accents. Rules: `search/matching.py`.
        """
        ...
