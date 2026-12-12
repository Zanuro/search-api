"""Orthogonal unit vectors by default. Script shared dimensions for semantic matches."""

from search_api.embeddings import Vector


class FakeEmbedder:
    def __init__(self, dimensions: dict[str, int] | None = None) -> None:
        self._dimensions = dimensions or {}

    async def query(self, text: str) -> Vector:
        return self._vector(text, 0)

    async def passages(self, texts: list[str]) -> list[Vector]:
        return [self._vector(text, 1) for text in texts]

    def _vector(self, text: str, default: int) -> Vector:
        vector = [0.0] * 384
        vector[self._dimensions.get(text, default)] = 1.0
        return vector
