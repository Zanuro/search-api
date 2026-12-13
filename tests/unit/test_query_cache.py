"""Only successful query inference is reusable. Every search still consults storage."""

import numpy as np
import pytest
from pydantic import ValidationError

from search_api.config import Settings
from search_api.domain.errors import EmbeddingUnavailable
from search_api.factory import make_embedder


class CountingModel:
    def __init__(self):
        self.calls = []
        self.offline = False

    def query_embed(self, query: str, /):
        self.calls.append(query)
        if self.offline:
            raise RuntimeError
        yield np.eye(1, 384)[0]

    def passage_embed(self, texts: list[str], /):
        self.calls.append(texts)
        return np.eye(len(texts), 384)


def real_adapter(model, size=2):
    settings = Settings(use_fakes=False, use_fake_embeddings=False, query_cache_size=size)
    return make_embedder(settings, load=lambda model_dir, *, threads: model)


async def test_repeats_reuse_inference_and_evict_the_least_recently_used_query():
    model = CountingModel()
    adapter = real_adapter(model)
    first = await adapter.query("a")
    first.clear()
    await adapter.query("b")
    assert len(await adapter.query("a")) == 384
    await adapter.query("c")
    await adapter.query("b")
    assert model.calls == ["a", "b", "c", "b"]


async def test_failed_queries_retry_and_passages_and_separate_apps_never_share_results():
    model = CountingModel()
    adapter = real_adapter(model)
    model.offline = True
    with pytest.raises(EmbeddingUnavailable):
        await adapter.query("q")
    model.offline = False
    await adapter.query("q")
    await adapter.query("q")
    await adapter.passages(["q"])
    await adapter.passages(["q"])
    await real_adapter(model).query("q")
    assert model.calls == ["q", "q", ["q"], ["q"], "q"]


async def test_zero_disables_cache():
    model = CountingModel()
    adapter = real_adapter(model, 0)
    await adapter.query("q")
    await adapter.query("q")
    assert model.calls == ["q", "q"]


@pytest.mark.parametrize("size", [-1, 1025])
def test_cache_has_a_hard_upper_bound(size):
    with pytest.raises(ValidationError):
        Settings(query_cache_size=size)
