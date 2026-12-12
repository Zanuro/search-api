"""Search use case: retrieval channels find candidates, the pure ranker orders them (D-014)."""

from search_api.domain.search import LIMIT_DEFAULT, SearchHit, SearchType
from search_api.embeddings import Embedder
from search_api.search.candidates import ClientCandidateRepository, DocumentCandidateRepository
from search_api.search.concept_map import expand
from search_api.search.normalizer import is_searchable
from search_api.search.ranker import merge, rank_clients, rank_documents

# Candidates fetched per channel before ranking (PRD 002: top-50 per channel).
CANDIDATE_POOL = 50


class SearchService:
    def __init__(
        self,
        clients: ClientCandidateRepository,
        documents: DocumentCandidateRepository,
        embedder: Embedder,
    ) -> None:
        self._clients = clients
        self._documents = documents
        self._embedder = embedder

    async def search(
        self, query: str, type: SearchType | None = None, limit: int = LIMIT_DEFAULT
    ) -> list[SearchHit]:
        """Hits for an already validated query (`domain.search.SearchText`), best first; only
        the channel of `type` is queried when one is given. Documents are also searched for the
        evidence a purpose in the query stands for (concept map, D-005)."""
        if not is_searchable(query):
            return []
        clients = [] if type == "document" else await self._clients.find(query, CANDIDATE_POOL)
        if type == "client":
            return list(rank_clients(query, clients, limit))
        expansions = expand(query)
        documents = await self._documents.find(query, CANDIDATE_POOL, expansions)
        vector = await self._embedder.query(query)
        semantic = await self._documents.nearest(vector, CANDIDATE_POOL)
        if any(expansion.context for expansion in expansions):
            # A purpose narrowed by a name/year still requires that lexical context (D-035).
            eligible = {candidate.document.id for candidate in documents}
            semantic = [candidate for candidate in semantic if candidate.document.id in eligible]
        return merge(
            rank_clients(query, clients, limit), rank_documents(documents, semantic), limit
        )
