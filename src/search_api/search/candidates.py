"""Port for retrieval channels (D-014): they find candidates; the ranker orders them.

Adapters: `in_memory` (tests, offline) and `postgres`.
"""

from typing import Protocol

from search_api.domain.search import ClientCandidate, DocumentCandidate

# Highlight snippets: at most this many fragments of at most this many words (`ts_headline`).
HIGHLIGHT_MAX_FRAGMENTS = 2
HIGHLIGHT_MAX_WORDS = 35
# Between the title and the content in the text a snippet is cut from.
HIGHLIGHT_SEPARATOR = " — "


class ClientCandidateRepository(Protocol):
    async def find(self, query: str, limit: int) -> list[ClientCandidate]:
        """Clients the query matches, each with its tier (`domain.search.MatchTier`), the
        fields that matched and its trigram similarity; strongest tier first, then closest typo,
        then newest; at most `limit`.

        `query` is normalised text (`search/normalizer.py`), matched literally, ignoring letter
        case and accents. Rules: `search/matching.py`.
        """
        ...


class DocumentCandidateRepository(Protocol):
    async def find(self, query: str, limit: int) -> list[DocumentCandidate]:
        """Documents holding every word of the query in their title or content (English
        full-text search, D-033), each with the fields holding a query word, its channel rank
        (title words weigh more than content words) and a highlight snippet; best rank first,
        then newest; at most `limit`.

        `query` is normalised text (`search/normalizer.py`), read as plain words: search
        operators are never interpreted; letter case and accents are ignored.
        """
        ...
