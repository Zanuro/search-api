"""The benchmark's adapters: any fastembed model behind the `Embedder` port with its own prefixes,
and the semantic floor moved per model without editing the production ranker. Fake models only:
nothing here loads or downloads a model."""

from collections.abc import Iterable, Sequence
from datetime import UTC, datetime
from uuid import UUID, uuid4

import numpy as np
import pytest

from evals.embeddings.adapters import FlooredDocuments, PrefixedEmbedder, semantic_ranking
from search_api.domain.errors import EmbeddingUnavailable
from search_api.domain.search import DocumentCandidate, DocumentSummary, QueryExpansion
from search_api.embeddings import Vector
from search_api.search.ranker import rank_documents


class FakeModel:
    """Records what it was asked to embed; every text maps to the same unit vector."""

    def __init__(self, dimension: int = 3) -> None:
        self.dimension = dimension
        self.queries: list[str] = []
        self.passages: list[str] = []

    def query_embed(self, query: str, /) -> Iterable[object]:
        self.queries.append(query)
        yield self._row()

    def passage_embed(self, texts: list[str], /) -> Iterable[object]:
        self.passages.extend(texts)
        return [self._row() for _ in texts]

    def _row(self) -> np.ndarray:
        row = np.zeros(self.dimension, dtype=np.float32)
        row[0] = 1.0
        return row


def ticking_clock(step: float = 0.5):
    now = [0.0]

    def clock() -> float:
        now[0] += step
        return now[0]

    return clock


async def test_queries_and_passages_carry_the_model_prefixes():
    model = FakeModel()
    embedder = PrefixedEmbedder(model, 3, query_prefix="query: ", passage_prefix="passage: ")

    await embedder.query("proof of address")
    await embedder.passages(["Utility bill", "Lease"])

    assert model.queries == ["query: proof of address"]
    assert model.passages == ["passage: Utility bill", "passage: Lease"]


async def test_a_repeated_query_is_embedded_once_and_timed_once():
    model = FakeModel()
    embedder = PrefixedEmbedder(model, 3, clock=ticking_clock())

    first = await embedder.query("estate planning")
    second = await embedder.query("estate planning")
    await embedder.passages(["a", "b", "c", "d"])

    assert first == second
    assert len(model.queries) == 1
    timings = embedder.timings
    assert timings.query_seconds == [0.5]
    assert (timings.passage_seconds, timings.chunks) == (0.5, 4)


async def test_a_vector_of_the_wrong_size_is_refused():
    embedder = PrefixedEmbedder(FakeModel(dimension=4), 3)

    with pytest.raises(EmbeddingUnavailable):
        await embedder.query("trust deed")


class FixedDocuments:
    def __init__(self, semantic: Sequence[DocumentCandidate], lexical: Sequence[DocumentCandidate]):
        self.semantic, self.lexical = list(semantic), list(lexical)

    def pdf_texts(self, ids):
        raise AssertionError("No PDF matches expected")

    async def nearest(
        self,
        vector: Vector,
        limit: int,
        *,
        owners: list[UUID] | None = None,
        years: tuple[str, ...] = (),
    ) -> list[DocumentCandidate]:
        return self.semantic[:limit]

    async def find(
        self,
        query: str,
        limit: int,
        expansions: Sequence[QueryExpansion] = (),
        *,
        owners: list[UUID] | None = None,
    ) -> list[DocumentCandidate]:
        return self.lexical[:limit]


def document(similarity: float, title: str) -> DocumentCandidate:
    summary = DocumentSummary(
        owner_name="Noah Wealthy",
        id=uuid4(),
        client_id=uuid4(),
        title=title,
        summary="A document.",
        content_preview="",
        created_at=datetime(2026, 12, 12, tzinfo=UTC),
    )
    return DocumentCandidate(
        document=summary,
        matched_fields=["content"],
        matched_terms=[],
        rank=similarity,
        highlight="",
    )


async def test_the_floor_moves_without_reordering_the_semantic_channel():
    # Similarities typical of a model that scores lower than bge-small (production floor 0.67).
    close, near, far = document(0.62, "close"), document(0.55, "near"), document(0.41, "far")
    inner = FixedDocuments([close, near, far], [])

    semantic = await FlooredDocuments(inner, floor=0.5).nearest([1.0], 10)
    hits = rank_documents([], semantic)

    assert [hit.document.title for hit in hits] == ["close", "near"]
    assert [round(c.rank, 2) for c in semantic] == [0.79, 0.72, 0.58]


async def test_a_floor_above_production_drops_what_production_keeps():
    inner = FixedDocuments([document(0.75, "kept"), document(0.70, "dropped")], [])

    semantic = await FlooredDocuments(inner, floor=0.72).nearest([1.0], 10)

    assert [hit.document.title for hit in rank_documents([], semantic)] == ["kept"]
    assert min(c.rank for c in semantic) >= 0


async def test_the_lexical_channel_passes_through_untouched():
    lexical = [document(0.3, "bill")]

    found = await FlooredDocuments(FixedDocuments([], lexical), floor=0.4).find("bill", 10)

    assert found == lexical


def test_the_semantic_ranking_keeps_the_order_of_documents_at_or_above_the_floor():
    candidates = [document(0.8, "a"), document(0.6, "b"), document(0.59, "c")]

    ranked = semantic_ranking(candidates, 0.6)

    assert ranked == [candidates[0].document.id, candidates[1].document.id]
