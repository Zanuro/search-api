"""Benchmark adapters composed around the production search (no production code changes).

- `PrefixedEmbedder`: any fastembed model behind the `Embedder` port, with the model's own query
  and passage prefixes, a query cache (the floor sweep repeats every query) and timings.
- `FlooredDocuments`: moves the ranker's semantic floor (`SEMANTIC_FLOOR`, 0.67, tuned for
  bge-small in D-036) to another value by shifting every similarity by the difference. The
  shift keeps the order and the ties that the RRF positions depend on, so the production ranker
  runs unchanged with the floor the model needs.
"""

import asyncio
import time
from collections.abc import AsyncIterator, Callable, Iterable, Sequence
from dataclasses import dataclass, field
from typing import Protocol
from uuid import UUID

import numpy as np

from search_api.domain.errors import EmbeddingUnavailable
from search_api.domain.search import DocumentCandidate, QueryExpansion
from search_api.embeddings import Vector
from search_api.search.candidates import DocumentCandidateRepository
from search_api.search.ranker import SEMANTIC_FLOOR


class EmbeddingModel(Protocol):
    """The part of `fastembed.TextEmbedding` the benchmark uses."""

    def query_embed(self, query: str, /) -> Iterable[object]: ...
    def passage_embed(self, texts: list[str], /) -> Iterable[object]: ...


@dataclass
class EmbeddingTimings:
    """Wall time of uncached query embeddings and of every passage batch (ingest)."""

    query_seconds: list[float] = field(default_factory=list)
    passage_seconds: float = 0.0
    chunks: int = 0


class PrefixedEmbedder:
    def __init__(
        self,
        model: EmbeddingModel,
        dimension: int,
        *,
        query_prefix: str = "",
        passage_prefix: str = "",
        clock: Callable[[], float] = time.perf_counter,
    ) -> None:
        self._model = model
        self._dimension = dimension
        self._query_prefix = query_prefix
        self._passage_prefix = passage_prefix
        self._clock = clock
        self._queries: dict[str, Vector] = {}
        self.timings = EmbeddingTimings()

    async def query(self, text: str) -> Vector:
        if text not in self._queries:
            start = self._clock()
            [vector] = await asyncio.to_thread(self.embed_query, text)
            self.timings.query_seconds.append(self._clock() - start)
            self._queries[text] = vector
        return self._queries[text]

    async def passages(self, texts: list[str]) -> list[Vector]:
        start = self._clock()
        vectors = await asyncio.to_thread(self._embed_passages, texts)
        self.timings.passage_seconds += self._clock() - start
        self.timings.chunks += len(texts)
        return vectors

    def embed_query(self, text: str) -> list[Vector]:
        """Blocking, uncached and untimed: also the worker's warm-up and dimension probe."""
        return self._checked(self._model.query_embed(self._query_prefix + text), 1)

    def _embed_passages(self, texts: list[str]) -> list[Vector]:
        prefixed = [self._passage_prefix + text for text in texts]
        return self._checked(self._model.passage_embed(prefixed), len(texts))

    def _checked(self, rows: Iterable[object], count: int) -> list[Vector]:
        vectors = []
        for row in rows:
            if (
                not isinstance(row, np.ndarray)
                or row.shape != (self._dimension,)
                or not np.isfinite(row).all()
            ):
                raise EmbeddingUnavailable
            vectors.append(row.tolist())
        if len(vectors) != count:
            raise EmbeddingUnavailable
        return vectors


class FlooredDocuments:
    """`DocumentCandidateRepository` whose semantic candidates pass the ranker at `floor`."""

    def __init__(self, inner: DocumentCandidateRepository, floor: float) -> None:
        self._inner = inner
        self._shift = SEMANTIC_FLOOR - floor

    def pdf_texts(self, ids: list[UUID]) -> AsyncIterator[tuple[UUID, str, list[int]]]:
        return self._inner.pdf_texts(ids)

    async def nearest(
        self,
        vector: Vector,
        limit: int,
        *,
        owners: list[UUID] | None = None,
        years: tuple[str, ...] = (),
    ) -> list[DocumentCandidate]:
        candidates = await self._inner.nearest(vector, limit, owners=owners, years=years)
        # Ranks stay nonnegative (a field constraint); anything clamped is below the floor.
        return [c.model_copy(update={"rank": max(c.rank + self._shift, 0.0)}) for c in candidates]

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        return await self._inner.find(query, limit, expansions, owners=owners)


def semantic_ranking(candidates: Sequence[DocumentCandidate], floor: float) -> list[UUID]:
    """The semantic channel alone: documents at or above `floor`, nearest first."""
    return [candidate.document.id for candidate in candidates if candidate.rank >= floor]
