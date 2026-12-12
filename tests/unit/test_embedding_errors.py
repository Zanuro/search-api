import httpx
import numpy as np
import pytest
from pydantic import SecretStr

from search_api.config import Settings
from search_api.domain.errors import EmbeddingUnavailable
from search_api.embeddings.fastembed import FastEmbedder
from search_api.reindex import main
from tests.unit.test_create_document_api import JOHN, UTILITY_BILL
from tests.unit.wiring import make_app


class BrokenModel:
    def __init__(self, rows):
        self.rows = rows

    def query_embed(self, text):
        return iter(self.rows)

    def passage_embed(self, texts):
        return iter(self.rows)


@pytest.mark.parametrize(
    "rows",
    [
        [],
        [np.ones(384)] * 2,
        [np.ones(383)],
        [np.zeros(384)],
        [np.full(384, float("nan"))],
        [np.full(384, float("inf"))],
        [np.ones((384, 1))],
        [None],
    ],
)
async def test_malformed_passages_cannot_be_stored(rows):
    with pytest.raises(EmbeddingUnavailable):
        await FastEmbedder(lambda: BrokenModel(rows)).passages(["Confidential"])


@pytest.mark.parametrize("error", [OSError, RuntimeError, ValueError])
async def test_loader_failures_are_reported_as_unavailable(error):
    def fail():
        raise error("Confidential")

    with pytest.raises(EmbeddingUnavailable):
        await FastEmbedder(fail).query("Confidential")


async def test_model_failure_rejects_new_documents_and_degrades_search_to_keywords(caplog):
    def fail():
        raise RuntimeError("private query")

    app = make_app(embedder=FastEmbedder(fail))
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, raise_app_exceptions=False), base_url="http://test"
    ) as api:
        owner = (await api.post("/clients", json=JOHN)).json()["id"]
        path = f"/clients/{owner}/documents"
        # Fail closed: a document stored without vectors would never be found by meaning (D-065).
        created = await api.post(path, json=UTILITY_BILL)
        assert created.status_code == 503
        assert created.headers["content-type"] == "application/problem+json"
        assert created.json()["detail"] == "Document embeddings are unavailable. Try again shortly."
        assert (await api.get(path)).json() == []
        # Fail open: names, emails and keywords still answer, marked as degraded.
        found = await api.get("/search", params={"q": "private query"})
        assert found.status_code == 200
        assert found.headers["X-Search-Degraded"] == "semantic"
        assert (await api.get("/search", params={"q": "John", "type": "client"})).status_code == 200
    assert "search degraded to keywords: embeddings unavailable: RuntimeError" in caplog.text
    assert "private query" not in caplog.text


def test_reindex_reports_a_model_outage_without_leaking_content(capsys):
    async def unavailable(settings):
        raise EmbeddingUnavailable("private document")

    assert main(Settings(use_fakes=False), unavailable) == 1
    assert capsys.readouterr().err == "reindex failed: document embeddings unavailable\n"


def test_fake_mode_reindex_never_writes_fake_vectors_to_postgres(capsys):
    settings = Settings(
        use_fakes=True,
        database_url=SecretStr("postgresql://test:test@127.0.0.1:1/db"),
        database_timeout_s=0.1,
    )
    assert main(settings) == 1
    assert "reindex failed: in-memory mode" in capsys.readouterr().err
