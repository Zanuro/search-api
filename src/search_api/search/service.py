"""Search use case: retrieval channels find candidates, the pure ranker orders them (D-014)."""

import asyncio
import logging
from dataclasses import dataclass

from search_api.domain.errors import EmbeddingUnavailable
from search_api.domain.paging import InvalidCursor, Page, WindowPosition, fit
from search_api.domain.search import (
    LIMIT_DEFAULT,
    ClientCandidate,
    DocumentCandidate,
    QueryExpansion,
    SearchHit,
    SearchType,
)
from search_api.embeddings import Embedder
from search_api.search.candidates import ClientCandidateRepository, DocumentCandidateRepository
from search_api.search.concept_map import expand
from search_api.search.normalizer import is_searchable
from search_api.search.ranker import merge, rank_clients, rank_documents

# Keep fusion ranks independent of the requested page size.
CANDIDATE_POOL = 120
SEARCH_WINDOW = 200

logger = logging.getLogger(__name__)


@dataclass
class SearchPage(Page[SearchHit]):
    # True when the embedding model failed and documents were ranked on keywords only (D-065).
    degraded: bool = False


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
    ) -> SearchPage:
        """Hits for an already validated query (`domain.search.SearchText`), best first; only
        the channel of `type` is queried when one is given. Documents are also searched for the
        evidence a purpose in the query stands for (concept map, D-005). When the embedding
        model fails, documents are ranked on keywords alone and the page says so (D-065)."""
        if not is_searchable(query):
            if cursor is not None:
                raise InvalidCursor
            return SearchPage([])
        hits, degraded = await self._ranked_window(query, type)
        # Recompute a fixed window and restart if its membership or order changed, or if it was
        # ranked with the semantic channel on one page and without it on another (D-065).
        ids = [str(h.client.id if h.type == "client" else h.document.id) for h in hits]
        channels = "+keywords-only" if degraded else ""  # `type` holds no "+" nor "/"
        scope = f"search/{type}{channels}/{query}:" + ",".join(ids)
        start = WindowPosition.parse(cursor, scope).offset if cursor is not None else 0
        if start and start >= len(hits):
            raise InvalidCursor
        items = fit(hits[start:], limit)
        end = start + len(items)
        next_cursor = WindowPosition(offset=end).token(scope) if end < len(hits) else None
        return SearchPage(items, next_cursor, degraded)

    async def _ranked_window(
        self, query: str, type: SearchType | None
    ) -> tuple[list[SearchHit], bool]:
        """The ranked hits, and whether the semantic channel was unavailable."""
        if type == "client":  # no document channel, so no embedding call
            clients = await self._clients.find(query, SEARCH_WINDOW)
            return list(rank_clients(query, clients, SEARCH_WINDOW)), False
        expansions = expand(query)
        clients, documents, semantic = await self._channels(query, type, expansions)
        nearest = semantic or []
        if any(expansion.context for expansion in expansions):
            # A purpose narrowed by a name/year still requires that lexical context (D-035).
            eligible = {candidate.document.id for candidate in documents}
            nearest = [candidate for candidate in nearest if candidate.document.id in eligible]
        hits = merge(
            rank_clients(query, clients, SEARCH_WINDOW),
            rank_documents(documents, nearest),
            SEARCH_WINDOW,
        )
        return hits, semantic is None

    async def _channels(
        self, query: str, type: SearchType | None, expansions: list[QueryExpansion]
    ) -> tuple[list[ClientCandidate], list[DocumentCandidate], list[DocumentCandidate] | None]:
        """The client, keyword and semantic channels at once, each on its own pooled connection
        (D-066). A failure cancels the others and is raised as itself, not as a group."""
        try:
            async with asyncio.TaskGroup() as group:
                clients = group.create_task(self._client_candidates(query, type))
                documents = group.create_task(
                    self._documents.find(query, CANDIDATE_POOL, expansions)
                )
                semantic = group.create_task(self._semantic(query))
        except ExceptionGroup as failed:
            raise failed.exceptions[0]  # noqa: B904 - its own __cause__ stays
        return clients.result(), documents.result(), semantic.result()

    async def _client_candidates(
        self, query: str, type: SearchType | None
    ) -> list[ClientCandidate]:
        return [] if type == "document" else await self._clients.find(query, SEARCH_WINDOW)

    async def _semantic(self, query: str) -> list[DocumentCandidate] | None:
        """Passages closest in meaning, or None when the embedding model is unavailable: search
        then degrades to clients and keywords (D-065). Database errors still propagate."""
        try:
            vector = await self._embedder.query(query)
        except EmbeddingUnavailable as exc:
            # Never the query or the model's message: either may hold client data.
            cause = type(exc.__cause__).__name__ if exc.__cause__ else "invalid output"
            logger.warning("search degraded to keywords: embeddings unavailable: %s", cause)
            return None
        return await self._documents.nearest(vector, CANDIDATE_POOL)
