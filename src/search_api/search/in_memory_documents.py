"""In-memory document candidates: the Fake used by the unit lane and `SEARCH_API_USE_FAKES`.

Mirrors `postgres_documents.py` closely enough for the shared contract suite: every query word in
the title or content, title words weighing more, a `<mark>`ed snippet. Known gaps against
Postgres: words match exactly (no English stemming, no stop words), ranks are word counts rather
than `ts_rank`, and the snippet is one window from the first match rather than `ts_headline`'s
best fragments.
"""

import re

from search_api.documents.in_memory import InMemoryDocumentRepository
from search_api.domain.documents import Document
from search_api.domain.search import (
    CONTENT_PREVIEW_CHARS,
    DocumentCandidate,
    DocumentField,
    DocumentSummary,
)
from search_api.search.candidates import HIGHLIGHT_MAX_WORDS, HIGHLIGHT_SEPARATOR
from search_api.search.normalizer import fold

# Postgres's default `ts_rank` weights for A (title) and C (content).
TITLE_WEIGHT = 1.0
CONTENT_WEIGHT = 0.2
# Words of context kept before the first match in a snippet.
LEAD_WORDS = 5

_WORD = re.compile(r"[^\W_]+")


class InMemoryDocumentCandidates:
    def __init__(self, documents: InMemoryDocumentRepository) -> None:
        self._documents = documents

    async def find(self, query: str, limit: int) -> list[DocumentCandidate]:
        wanted = set(_words(query))
        if not wanted:  # no words: `set() <= anything` would match every document
            return []
        found = [
            candidate
            for document in self._documents.list_all()
            if (candidate := _match(document, wanted))
        ]
        found.sort(key=lambda c: (c.document.created_at, c.document.id.bytes), reverse=True)
        found.sort(key=lambda c: c.rank, reverse=True)  # stable: equal ranks stay newest first
        return found[:limit]


def _match(document: Document, wanted: set[str]) -> DocumentCandidate | None:
    title, content = _words(document.title), _words(document.content)
    if not wanted <= set(title) | set(content):
        return None
    fields: list[DocumentField] = [
        field for field, words in (("title", title), ("content", content)) if wanted & set(words)
    ]
    rank = TITLE_WEIGHT * _count(title, wanted) + CONTENT_WEIGHT * _count(content, wanted)
    return DocumentCandidate(
        document=DocumentSummary(
            id=document.id,
            client_id=document.client_id,
            title=document.title,
            content_preview=document.content[:CONTENT_PREVIEW_CHARS],
            created_at=document.created_at,
        ),
        matched_fields=fields,
        rank=rank,
        highlight=_highlight(f"{document.title}{HIGHLIGHT_SEPARATOR}{document.content}", wanted),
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
