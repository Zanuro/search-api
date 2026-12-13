"""One local ONNX model per application, loaded and run off the event loop."""

from __future__ import annotations

import asyncio
from collections import OrderedDict
from collections.abc import Callable, Iterable
from hashlib import sha256
from pathlib import Path
from threading import Lock
from typing import Protocol

import numpy as np

# Native exception classes in the ONNX extension have no Python stubs.
import onnxruntime.capi.onnxruntime_pybind11_state as ort  # ty: ignore[import-not-found]

from search_api.domain.errors import EmbeddingUnavailable
from search_api.embeddings import Vector

MODEL = "BAAI/bge-small-en-v1.5"


class _Model(Protocol):
    def query_embed(self, query: str, /) -> Iterable[object]: ...
    def passage_embed(self, texts: list[str], /) -> Iterable[object]: ...


class ModelLoader(Protocol):
    def __call__(self, model_dir: Path | None, *, threads: int) -> _Model: ...


def load_model(model_dir: Path | None = None, *, threads: int) -> _Model:
    from fastembed import TextEmbedding

    if model_dir is not None:
        return TextEmbedding(
            model_name=MODEL,
            threads=threads,
            local_files_only=True,
            specific_model_path=str(model_dir),
            cache_dir="/tmp/fastembed_cache",
        )
    return TextEmbedding(model_name=MODEL, threads=threads)


class FastEmbedder:
    def __init__(self, load: Callable[[], _Model], *, query_cache_size: int = 0) -> None:
        self._load = load
        self._model: _Model | None = None
        self._lock = Lock()
        self._capacity = query_cache_size
        self._queries: OrderedDict[bytes, tuple[float, ...]] = OrderedDict()

    async def query(self, text: str) -> Vector:
        # Cache only validated inference, keyed by the exact model input. Keep raw text out.
        key = sha256(text.encode()).digest()
        if key in self._queries:
            self._queries.move_to_end(key)
            return list(self._queries[key])
        [vector] = await asyncio.to_thread(self._embed, [text], True)
        if self._capacity:
            self._queries[key] = tuple(vector)
            self._queries.move_to_end(key)
            if len(self._queries) > self._capacity:
                self._queries.popitem(last=False)
        return vector

    async def passages(self, texts: list[str]) -> list[Vector]:
        return await asyncio.to_thread(self._embed, texts, False)

    def _embed(self, texts: list[str], query: bool) -> list[Vector]:
        try:
            return self._vectors(texts, query)
        except (
            OSError,
            RuntimeError,
            ValueError,
            TypeError,
            KeyError,
            ort.Fail,
            ort.InvalidArgument,
            ort.InvalidGraph,
            ort.InvalidProtobuf,
            ort.NoSuchFile,
            ort.NoModel,
            ort.EPFail,
            ort.EngineError,
            ort.RuntimeException,
            ort.NotImplemented,
        ) as exc:
            raise EmbeddingUnavailable from exc

    def _vectors(self, texts: list[str], query: bool) -> list[Vector]:
        with self._lock:
            if self._model is None:
                self._model = self._load()
            model = self._model
        rows = model.query_embed(texts[0]) if query else model.passage_embed(texts)
        vectors: list[Vector] = []
        for row in rows:
            if (
                not isinstance(row, np.ndarray)
                or row.shape != (384,)
                or row.dtype.kind != "f"
                or not np.isfinite(row).all()
                or not np.isclose(np.linalg.norm(row), 1.0, atol=1e-3)
            ):
                raise EmbeddingUnavailable
            vectors.append(row.tolist())
        if len(vectors) != len(texts):
            raise EmbeddingUnavailable
        return vectors
