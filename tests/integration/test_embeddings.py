from functools import partial

import pytest

from evals.__main__ import evaluate
from evals.golden import load_eval_dataset
from search_api.embeddings.fastembed import FastEmbedder, load_model
from search_api.seed import DEFAULT_DATASET


@pytest.mark.integration
async def test_local_model_puts_grants_closer_to_the_query_than_unrelated_text():
    embedder = FastEmbedder(partial(load_model, threads=2))
    query = await embedder.query("employee shares vesting")
    grant, bill = await embedder.passages(["Restricted stock units grant", "Electricity bill"])
    assert len(query) == len(grant) == len(bill) == 384
    assert sum(a * b for a, b in zip(query, grant, strict=True)) > sum(
        a * b for a, b in zip(query, bill, strict=True)
    )


@pytest.mark.integration
async def test_real_hybrid_search_on_the_golden_data(empty_database):
    results = await evaluate(empty_database, load_eval_dataset(DEFAULT_DATASET))
    by_id = {result.id: result for result in results}
    for key in [
        "brief-client",
        "brief-doc",
        "doc-paraphrase-stock",
        "doc-estate",
        "doc-risk",
        "no-match",
    ]:
        assert by_id[key].passed, by_id[key]
    assert by_id["no-match"].top == []
    assert by_id["client-description"].top[0] == "sofia_rossi"


@pytest.mark.integration
@pytest.mark.parametrize("suite", ["paraphrases", "evidence"])
async def test_real_hybrid_search_on_residence_and_income_records(empty_database, suite):
    dataset = DEFAULT_DATASET.with_name(f"search_{suite}.json")
    results = await evaluate(empty_database, load_eval_dataset(dataset))
    assert [result.id for result in results if not result.passed] == []
