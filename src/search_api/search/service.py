"""Search use case: retrieval channels find candidates, the pure ranker orders them (D-014)."""

import asyncio
import logging
from dataclasses import dataclass
from uuid import UUID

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
from search_api.search.citations import citation
from search_api.search.concept_map import expand
from search_api.search.normalizer import explicit_years, is_searchable
from search_api.search.ranker import merge, rank_clients, rank_documents

# Keep fusion ranks independent of the requested page size.
CANDIDATE_POOL = 120
SEARCH_WINDOW = 200

logger = logging.getLogger(__name__)


def _owner_phrases(query: str) -> dict[str, str]:
    """Try whole names first to leave plain name searches unchanged, then longest edges."""
    words = query.split()
    if len(words) < 2:
        return {}
    phrases = {query: query}
    for size in range(min(4, len(words) - 1), 0, -1):
        for name, rest in ((words[:size], words[size:]), (words[-size:], words[:-size])):
            if not any(char.isalpha() for word in name for char in word):
                continue
            if rest[-1].lower() == "for":
                rest = rest[:-1]
            purpose = " ".join(rest)
            if is_searchable(purpose):
                phrases.setdefault(" ".join(name), purpose)
    return phrases if len(phrases) > 1 else {}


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
        *,
        semantic: bool = True,
        client_id: UUID | None = None,
    ) -> SearchPage:
        """Hits for an already validated query (`domain.search.SearchText`), best first; only
        the channel of `type` is queried when one is given. Documents are also searched for the
        evidence a purpose in the query stands for (concept map, D-005). When the embedding
        model fails, documents are ranked on keywords alone and the page says so (D-065)."""
        if not is_searchable(query):
            if cursor is not None:
                raise InvalidCursor
            return SearchPage([])
        hits, degraded = await self._ranked_window(query, type, semantic, client_id)
        # Recompute a fixed window and restart if its membership or order changed, or if it was
        # ranked with the semantic channel on one page and without it on another (D-065).
        ids = [str(h.client.id if h.type == "client" else h.document.id) for h in hits]
        channels = "+keywords-only" if degraded else ""  # `type` holds no "+" nor "/"
        if not semantic:
            channels = "+keyword-mode"
        if client_id is not None:
            channels += f"+owner={client_id}"
        scope = f"search/{type}{channels}/{query}:" + ",".join(ids)
        start = WindowPosition.parse(cursor, scope).offset if cursor is not None else 0
        if start and start >= len(hits):
            raise InvalidCursor
        window = hits[start : start + limit]
        pdfs = {
            hit.document.id: hit
            for hit in window
            if hit.type == "document" and hit.document.is_pdf and "content" in hit.matched_fields
        }
        if pdfs:
            async for key, text, starts in self._documents.pdf_texts(list(pdfs)):
                hit = pdfs[key]
                hit.source = await asyncio.to_thread(
                    citation, text, starts, hit.matched_terms, hit.highlight, hit.ordinal
                )
        items = fit(window, limit)
        end = start + len(items)
        next_cursor = WindowPosition(offset=end).token(scope) if end < len(hits) else None
        return SearchPage(items, next_cursor, degraded)

    async def _ranked_window(
        self, query: str, type: SearchType | None, use_semantic: bool, client_id: UUID | None
    ) -> tuple[list[SearchHit], bool]:
        """The ranked hits, and whether the semantic channel was unavailable."""
        if type == "client":  # no document channel, so no embedding call
            clients = await self._clients.find(query, SEARCH_WINDOW)
            return list(rank_clients(query, clients, SEARCH_WINDOW)), False
        if client_id is not None:
            # Explicit scope wins. A name in the query is now part of the document text.
            type = "document"
            purpose, owners = query, [client_id]
        else:
            purpose, owners = await self._scope(query)
        expansions = expand(purpose)
        clients, documents, semantic = await self._channels(
            query, type, purpose, owners, expansions, use_semantic
        )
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

    async def _scope(self, query: str) -> tuple[str, list[UUID] | None]:
        if any(not e.context for e in expand(query)):
            return query, None
        phrases = _owner_phrases(query)
        match = await self._clients.owners(list(phrases)) if phrases else None
        if not match or match[0] == query:
            return query, None
        return phrases[match[0]], match[1]

    async def _channels(
        self,
        query: str,
        type: SearchType | None,
        purpose: str,
        owners: list[UUID] | None,
        expansions: list[QueryExpansion],
        use_semantic: bool,
    ) -> tuple[list[ClientCandidate], list[DocumentCandidate], list[DocumentCandidate] | None]:
        """The client, keyword and semantic channels at once, each on its own pooled connection
        (D-066). A failure cancels the others and is raised as itself, not as a group."""
        try:
            async with asyncio.TaskGroup() as group:
                clients = group.create_task(self._client_candidates(query, type))
                documents = group.create_task(
                    self._documents.find(purpose, CANDIDATE_POOL, expansions, owners=owners)
                )
                semantic = (
                    group.create_task(self._semantic(purpose, owners)) if use_semantic else None
                )
        except ExceptionGroup as failed:
            raise failed.exceptions[0]  # noqa: B904 - its own __cause__ stays
        return clients.result(), documents.result(), semantic.result() if semantic else []

    async def _client_candidates(
        self, query: str, type: SearchType | None
    ) -> list[ClientCandidate]:
        return [] if type == "document" else await self._clients.find(query, SEARCH_WINDOW)

    async def _semantic(
        self, query: str, owners: list[UUID] | None
    ) -> list[DocumentCandidate] | None:
        """Passages closest in meaning, or None when the embedding model is unavailable: search
        then degrades to clients and keywords (D-065). Database errors still propagate."""
        try:
            vector = await self._embedder.query(query)
        except EmbeddingUnavailable as exc:
            # Never the query or the model's message: either may hold client data.
            cause = type(exc.__cause__).__name__ if exc.__cause__ else "invalid output"
            logger.warning("search degraded to keywords: embeddings unavailable: %s", cause)
            return None
        return await self._documents.nearest(
            vector, CANDIDATE_POOL, owners=owners, years=explicit_years(query)
        )
