"""In-memory document candidates: the Fake for the unit lane and `SEARCH_API_USE_FAKES` (D-063).

`nearest` scores the stored chunks by cosine similarity. For `find`, tests script the candidates
a query returns, as Postgres would match them; an unscripted query (or an expansion phrase whose
context is present) gets a plain case-insensitive substring match, so fakes mode still finds
documents in a demo. Real matching (FTS, stemming, ranks, snippets) is Postgres-only, tested in
`tests/db`.
"""

from collections.abc import AsyncIterator, Sequence
from datetime import datetime
from uuid import UUID

from search_api.documents.in_memory import InMemoryDocumentRepository
from search_api.domain.documents import Document
from search_api.domain.search import (
    CONTENT_PREVIEW_CHARS,
    DocumentCandidate,
    DocumentField,
    DocumentSummary,
    QueryExpansion,
)
from search_api.embeddings import Vector
from search_api.search.candidates import EXPANSION_WEIGHT, semantic_candidate
from search_api.search.normalizer import explicit_years, fold


class InMemoryDocumentCandidates:
    def __init__(self, documents: InMemoryDocumentRepository) -> None:
        self._documents = documents
        self._scripted: dict[str, list[DocumentCandidate]] = {}

    def script(self, query: str, *candidates: DocumentCandidate) -> None:
        """`find(query)` returns these candidates, ordered and capped like Postgres."""
        self._scripted[query] = [
            c.model_copy(
                update={
                    "document": c.document.model_copy(
                        update={"owner_name": self._documents.owner_name(c.document.id)}
                    )
                }
            )
            for c in candidates
        ]

    async def pdf_texts(self, ids: list[UUID]) -> AsyncIterator[tuple[UUID, str, list[int]]]:
        for key in ids:
            doc = await self._documents.get(key)
            if doc and doc.pdf_page_starts:
                yield key, doc.content, doc.pdf_page_starts

    async def nearest(
        self,
        vector: Vector,
        limit: int,
        *,
        owners: list[UUID] | None = None,
        years: tuple[str, ...] = (),
    ) -> list[DocumentCandidate]:
        # Both inputs are unit vectors, so their dot product is cosine similarity.
        matches = [
            semantic_candidate(
                _summary(doc, self._documents.owner_name(doc.id)),
                text,
                sum(a * b for a, b in zip(vector, row, strict=True)),
                ordinal,
            )
            for doc in self._documents.list_all()
            if owners is None or doc.client_id in owners
            if _has_years(doc, years)
            for ordinal, (text, row) in enumerate(self._documents.chunks(doc.id))
        ]
        matches.sort(key=_rank_key, reverse=True)
        best = {}
        for match in matches[:limit]:
            best.setdefault(match.document.id, match)
        return list(best.values())

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        found = self._scripted.get(query)
        if found is None:
            years = explicit_years(query)
            docs = self._documents.list_all()
            found = [
                c
                for doc in docs
                if _has_years(doc, years)
                if (c := _substring(doc, query, expansions, self._documents.owner_name(doc.id)))
            ]
        if owners is not None:
            found = [c for c in found if c.document.client_id in owners]
        return sorted(found, key=_rank_key, reverse=True)[:limit]


def _has_years(document: Document, years: tuple[str, ...]) -> bool:
    return not years or set(years).issubset(explicit_years(document.title + " " + document.content))


def _rank_key(candidate: DocumentCandidate) -> tuple[float, datetime, UUID]:
    """The ORDER BY of `postgres_documents.py`: best rank, then newest."""
    return candidate.rank, candidate.document.created_at, candidate.document.id


def _summary(document: Document, owner_name: str) -> DocumentSummary:
    return DocumentSummary(
        owner_name=owner_name,
        is_pdf=bool(document.pdf_page_starts),
        content_preview=document.content[:CONTENT_PREVIEW_CHARS],
        **document.model_dump(),
    )


def _substring(
    document: Document, query: str, expansions: Sequence[QueryExpansion], owner_name: str
) -> DocumentCandidate | None:
    text: dict[DocumentField, str] = {
        "title": fold(document.title),
        "content": fold(document.content),
        "tags": fold(" ".join(document.tags)),
    }
    phrases = [e.phrase for e in expansions if fold(e.context) in " ".join(text.values())]
    terms = [t for t in [query, *phrases] if any(fold(t) in value for value in text.values())]
    if not terms:
        return None
    return DocumentCandidate(
        document=_summary(document, owner_name),
        matched_fields=[f for f, value in text.items() if any(fold(t) in value for t in terms)],
        matched_terms=terms,
        rank=sum(1.0 if term == query else EXPANSION_WEIGHT for term in terms),
        highlight=f"{document.title} — {document.content}"[:CONTENT_PREVIEW_CHARS],
    )
