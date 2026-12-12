"""ONNX threads per embedding call come from settings (D-071).

More threads than the CPUs a process may use make embedding slower, not faster, so the default
follows the CPU count but stops at a measured ceiling.
"""

from pathlib import Path

import numpy as np
import pytest

from search_api.config import Settings, default_embedding_threads
from search_api.factory import create_app_from_env, make_embedder


@pytest.mark.parametrize(("cpus", "threads"), [(1, 1), (2, 2), (6, 6), (8, 8), (12, 8), (64, 8)])
def test_the_default_follows_the_cpu_count_up_to_eight(cpus, threads):
    assert default_embedding_threads(cpus) == threads


def test_settings_default_to_this_machines_cpu_count_capped(monkeypatch):
    monkeypatch.delenv("SEARCH_API_EMBEDDING_THREADS", raising=False)

    assert Settings().embedding_threads == default_embedding_threads()


def test_an_explicit_thread_count_wins(monkeypatch):
    monkeypatch.setenv("SEARCH_API_EMBEDDING_THREADS", "3")

    assert Settings().embedding_threads == 3


@pytest.mark.parametrize("value", ["0", "-1", "two", "1.5", "65", ""])
def test_an_unusable_thread_count_fails_startup_with_a_labelled_message(monkeypatch, value):
    monkeypatch.setenv("SEARCH_API_USE_FAKES", "true")
    monkeypatch.setenv("SEARCH_API_EMBEDDING_THREADS", value)

    with pytest.raises(SystemExit) as exc:
        create_app_from_env()

    assert str(exc.value) == "Invalid configuration. Check SEARCH_API_EMBEDDING_THREADS."


class UnitModel:
    def query_embed(self, query: str, /):
        yield np.eye(384, dtype=np.float32)[0]

    def passage_embed(self, texts: list[str], /):
        return [np.eye(384, dtype=np.float32)[0] for _ in texts]


async def test_the_model_loads_with_the_configured_thread_count(tmp_path):
    loads: list[tuple[Path | None, int]] = []

    def load(model_dir: Path | None, *, threads: int) -> UnitModel:
        loads.append((model_dir, threads))
        return UnitModel()

    settings = Settings(use_fakes=False, use_fake_embeddings=False, embedding_threads=3)
    embedder = make_embedder(settings, model_dir=tmp_path, load=load)
    await embedder.query("address proof")

    assert loads == [(tmp_path, 3)]
