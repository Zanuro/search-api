"""Search use case: retrieval channels find candidates, the pure ranker orders them (D-014)."""

from search_api.domain.search import ClientHit
from search_api.search.candidates import ClientCandidateRepository
from search_api.search.normalizer import is_searchable
from search_api.search.ranker import rank_clients

# Candidates fetched per channel before ranking (PRD 002: top-50 per channel).
CANDIDATE_POOL = 50


class SearchService:
    def __init__(self, clients: ClientCandidateRepository) -> None:
        self._clients = clients

    async def search(self, query: str) -> list[ClientHit]:
        """Hits for an already validated query (`domain.search.SearchText`), best first."""
        if not is_searchable(query):
            return []
        candidates = await self._clients.find(query, limit=CANDIDATE_POOL)
        return rank_clients(query, candidates)
