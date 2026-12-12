"""In-memory document candidates: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`.

Mirrors `postgres_documents.py` closely enough for the shared contract suite: every query word in
the title, tags or content, in decreasing weight, a `<mark>`ed snippet. Known gaps against
Postgres: words match exactly (no English stemming, no stop words), ranks are word counts rather
than `ts_rank`, and the snippet is one window from the first match rather than `ts_headline`'s
best fragments.
"""

import re
from collections.abc import Sequence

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
from search_api.search.candidates import (
    EXPANSION_WEIGHT,
    HIGHLIGHT_MAX_WORDS,
    HIGHLIGHT_SEPARATOR,
    semantic_candidate,
)
from search_api.search.normalizer import fold

# Postgres's default `ts_rank` weights for A (title), B (tags) and C (content).
TITLE_WEIGHT = 1.0
TAG_WEIGHT = 0.4
CONTENT_WEIGHT = 0.2
# Words of context kept before the first match in a snippet.
LEAD_WORDS = 5

_WORD = re.compile(r"[^\W_]+")


class InMemoryDocumentCandidates:
    def __init__(self, documents: InMemoryDocumentRepository) -> None:
        self._documents = documents

    async def nearest(self, vector: Vector, limit: int) -> list[DocumentCandidate]:
        # Both inputs are unit vectors, so their dot product is cosine similarity.
        matches = [
            semantic_candidate(
                _summary(document), text, sum(a * b for a, b in zip(vector, row, strict=True))
            )
            for document in self._documents.list_all()
            for text, row in self._documents.chunks(document.id)
        ]
        matches.sort(key=lambda c: (c.rank, c.document.created_at, c.document.id), reverse=True)
        best = {}
        for match in matches[:limit]:
            best.setdefault(match.document.id, match)
        return list(best.values())

    async def find(
        self, query: str, limit: int, expansions: Sequence[QueryExpansion] = ()
    ) -> list[DocumentCandidate]:
        wanted = set(_words(query))
        if not wanted:  # no words: `set() <= anything` would match every document
            return []
        found = [
            candidate
            for document in self._documents.list_all()
            if (candidate := _match(document, query, wanted, expansions))
        ]
        found.sort(key=lambda c: (c.document.created_at, c.document.id.bytes), reverse=True)
        found.sort(key=lambda c: c.rank, reverse=True)  # stable: equal ranks stay newest first
        return found[:limit]


def _field_words(document: Document) -> dict[DocumentField, list[str]]:
    # Keep phrases within a tag. A blank token cannot match a query word.
    return {
        "title": _words(document.title),
        "content": _words(document.content),
        "tags": [word for tag in document.tags for word in ("", *_words(tag))],
    }


def _match(
    document: Document, query: str, wanted: set[str], expansions: Sequence[QueryExpansion]
) -> DocumentCandidate | None:
    words = _field_words(document)
    present = set().union(*words.values())
    query_hit = wanted <= present
    hits = [
        e
        for e in expansions
        if set(_words(e.context)) <= present
        and any(_has_phrase(tokens, _words(e.phrase)) for tokens in words.values())
    ]
    if not query_hit and not hits:
        return None
    evidence = [_words(e.phrase) for e in hits]
    fields = [
        field
        for field, tokens in words.items()
        if wanted & set(tokens) or any(_has_phrase(tokens, phrase) for phrase in evidence)
    ]
    rank = _rank(words, wanted) if query_hit else 0.0
    rank += EXPANSION_WEIGHT * sum(_rank(words, set(phrase)) for phrase in evidence)
    text = f"{document.title}{HIGHLIGHT_SEPARATOR}{document.content}"
    if "tags" in fields:
        text += HIGHLIGHT_SEPARATOR + ", ".join(document.tags)
    return DocumentCandidate(
        document=_summary(document),
        matched_fields=fields,
        matched_terms=([query] if query_hit else []) + [e.phrase for e in hits],
        rank=rank,
        highlight=_highlight(text, wanted.union(*evidence)),
    )


def _summary(document: Document) -> DocumentSummary:
    return DocumentSummary(
        id=document.id,
        client_id=document.client_id,
        title=document.title,
        content_preview=document.content[:CONTENT_PREVIEW_CHARS],
        summary=document.summary,
        created_at=document.created_at,
    )


def _has_phrase(words: list[str], phrase: list[str]) -> bool:
    width = len(phrase)
    return any(words[i : i + width] == phrase for i in range(len(words) - width + 1))


def _rank(words: dict[DocumentField, list[str]], wanted: set[str]) -> float:
    return (
        TITLE_WEIGHT * _count(words["title"], wanted)
        + TAG_WEIGHT * _count(words["tags"], wanted)
        + CONTENT_WEIGHT * _count(words["content"], wanted)
    )


def _highlight(text: str, wanted: set[str]) -> str:
    """Up to HIGHLIGHT_MAX_WORDS words around the first match, matched words in `<mark>`."""
    tokens = text.split()
    first = next((i for i, token in enumerate(tokens) if wanted & set(_words(token))), 0)
    start = max(0, first - LEAD_WORDS)
    window = tokens[start : start + HIGHLIGHT_MAX_WORDS]
    return " ".join(_WORD.sub(lambda m: _mark(m[0], wanted), token) for token in window)


def _mark(word: str, wanted: set[str]) -> str:
    return f"<mark>{word}</mark>" if fold(word) in wanted else word


def _words(text: str) -> list[str]:
    return _WORD.findall(fold(text))


def _count(words: list[str], wanted: set[str]) -> int:
    return sum(word in wanted for word in words)
