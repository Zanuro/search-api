"""Search use case: retrieval channels find candidates, the pure ranker orders them (D-014)."""

from search_api.domain.search import LIMIT_DEFAULT, SearchHit, SearchType
from search_api.search.candidates import ClientCandidateRepository, DocumentCandidateRepository
from search_api.search.normalizer import is_searchable
from search_api.search.ranker import merge, rank_clients, rank_documents

# Candidates fetched per channel before ranking (PRD 002: top-50 per channel).
CANDIDATE_POOL = 50


class SearchService:
    def __init__(
        self, clients: ClientCandidateRepository, documents: DocumentCandidateRepository
    ) -> None:
        self._clients = clients
        self._documents = documents

    async def search(
        self, query: str, type: SearchType | None = None, limit: int = LIMIT_DEFAULT
    ) -> list[SearchHit]:
        """Hits for an already validated query (`domain.search.SearchText`), best first; only
        the channel of `type` is queried when one is given."""
        if not is_searchable(query):
            return []
        clients = [] if type == "document" else await self._clients.find(query, CANDIDATE_POOL)
        documents = [] if type == "client" else await self._documents.find(query, CANDIDATE_POOL)
        return merge(rank_clients(query, clients, limit), rank_documents(query, documents), limit)
