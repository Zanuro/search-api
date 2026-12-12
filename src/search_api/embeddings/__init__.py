"""Embedding port for document indexing and semantic retrieval."""

from typing import Protocol

type Vector = list[float]


class Embedder(Protocol):
    async def query(self, text: str) -> Vector: ...
    async def passages(self, texts: list[str]) -> list[Vector]: ...
