"""Search use case: retrieval channels find candidates, the pure ranker orders them (D-014)."""

from search_api.domain.paging import ClientPosition, InvalidCursor, Page, WindowPosition, fit
from search_api.domain.search import LIMIT_DEFAULT, SearchHit, SearchType
from search_api.embeddings import Embedder
from search_api.search.candidates import ClientCandidateRepository, DocumentCandidateRepository
from search_api.search.concept_map import expand
from search_api.search.normalizer import is_searchable
from search_api.search.ranker import merge, rank_clients, rank_documents

# Keep fusion ranks independent of the requested page size.
CANDIDATE_POOL = 120
SEARCH_WINDOW = 200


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
        self,
        query: str,
        type: SearchType | None = None,
        limit: int = LIMIT_DEFAULT,
        cursor: str | None = None,
    ) -> Page[SearchHit]:
        """Hits for an already validated query (`domain.search.SearchText`), best first; only
        the channel of `type` is queried when one is given. Documents are also searched for the
        evidence a purpose in the query stands for (concept map, D-005)."""
        scope = f"search/{type}/{query}"
        if not is_searchable(query):
            if cursor is not None:
                raise InvalidCursor
            return Page([])
        if type == "client":
            after = ClientPosition.parse(cursor, scope) if cursor is not None else None
            candidates = await self._clients.find(query, limit + 1, after)
            items: list[SearchHit] = list(fit(rank_clients(query, candidates, limit), limit))
            if len(items) == len(candidates):
                return Page(items)
            return Page(
                items, ClientPosition.from_candidate(candidates[len(items) - 1]).token(scope)
            )

        hits = await self._ranked_window(query, type)
        # Recompute a fixed window and restart if its membership or order changed.
        ids = [str(h.client.id if h.type == "client" else h.document.id) for h in hits]
        scope += ":" + ",".join(ids)
        start = WindowPosition.parse(cursor, scope).offset if cursor is not None else 0
        if start and start >= len(hits):
            raise InvalidCursor
        items = fit(hits[start:], limit)
        end = start + len(items)
        return Page(items, WindowPosition(offset=end).token(scope) if end < len(hits) else None)

    async def _ranked_window(self, query: str, type: SearchType | None) -> list[SearchHit]:
        clients = [] if type == "document" else await self._clients.find(query, CANDIDATE_POOL)
        expansions = expand(query)
        documents = await self._documents.find(query, CANDIDATE_POOL, expansions)
        vector = await self._embedder.query(query)
        semantic = await self._documents.nearest(vector, CANDIDATE_POOL)
        if any(expansion.context for expansion in expansions):
            # A purpose narrowed by a name/year still requires that lexical context (D-035).
            eligible = {candidate.document.id for candidate in documents}
            semantic = [candidate for candidate in semantic if candidate.document.id in eligible]
        return merge(
            rank_clients(query, clients, CANDIDATE_POOL),
            rank_documents(documents, semantic),
            SEARCH_WINDOW,
        )
