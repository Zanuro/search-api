"""The eval reads the golden dataset into typed queries and refuses one it cannot score."""

import json
from collections import Counter
from pathlib import Path

import pytest
from pydantic import ValidationError

from evals.golden import EvalError, GoldenQuery, load_eval_dataset
from search_api.seed import DEFAULT_DATASET

HELDOUT_DATASET = Path("evals/datasets/search_heldout.json")
MULTILINGUAL_DATASET = Path("evals/datasets/search_multilingual.json")
EXTENDED_DATASET = Path("evals/datasets/search_extended.json")

CLIENT = {"key": "jo", "first_name": "Jo", "last_name": "Doe", "email": "jo@example.com"}
DOCUMENT = {"key": "bill", "client": "jo", "title": "Utility bill", "content": "Electricity."}


def _write(tmp_path: Path, queries: list[dict]) -> Path:
    path = tmp_path / "golden.json"
    data = {"version": 1, "clients": [CLIENT], "documents": [DOCUMENT], "queries": queries}
    path.write_text(json.dumps(data))
    return path


def test_the_committed_golden_dataset_loads():
    dataset = load_eval_dataset(DEFAULT_DATASET)

    assert len(dataset.queries) == 18
    brief = next(query for query in dataset.queries if query.id == "brief-doc")
    assert brief.relevant == ["jd_utility", "mg_water", "mg_bank", "lo_lease"]


def test_the_heldout_set_scores_new_queries_over_the_golden_seed():
    # Held out from concept-map tuning (TASK-046): same documents, none of the golden queries.
    golden = load_eval_dataset(DEFAULT_DATASET)
    heldout = load_eval_dataset(HELDOUT_DATASET)

    assert len(heldout.queries) >= 12
    assert (heldout.clients, heldout.documents) == (golden.clients, golden.documents)
    golden_texts = {query.q.casefold() for query in golden.queries}
    assert not [query.q for query in heldout.queries if query.q.casefold() in golden_texts]


def test_the_extended_set_mixes_every_query_family_over_the_golden_seed():
    # TASK-050: written before measuring v0.4.0 and never used to tune ranking or matching.
    golden = load_eval_dataset(DEFAULT_DATASET)
    heldout = load_eval_dataset(HELDOUT_DATASET)
    extended = load_eval_dataset(EXTENDED_DATASET)

    assert 30 <= len(extended.queries) <= 40
    assert (extended.clients, extended.documents) == (golden.clients, golden.documents)
    earlier = {query.q.casefold() for query in golden.queries + heldout.queries}
    assert not [query.q for query in extended.queries if query.q.casefold() in earlier]
    families = Counter(query.id.split("-")[1] for query in extended.queries)
    assert families.keys() == {"client", "doc", "mixed", "neg"}
    assert min(families.values()) >= 4
    negatives = [query for query in extended.queries if query.id.startswith("x-neg-")]
    assert all(query.expect_empty for query in negatives)
    clients = {client.key for client in golden.clients}
    mixed = [query for query in extended.queries if query.id.startswith("x-mixed-")]
    assert all(set(query.relevant) - clients for query in mixed), "mixed queries ask for a document"


def test_the_multilingual_set_asks_four_languages_over_the_golden_seed():
    # TASK-049: non-English queries reach the English golden documents only through embeddings.
    golden = load_eval_dataset(DEFAULT_DATASET)
    multilingual = load_eval_dataset(MULTILINGUAL_DATASET)

    assert multilingual.clients[: len(golden.clients)] == golden.clients
    assert multilingual.documents[: len(golden.documents)] == golden.documents
    assert len(multilingual.documents) - len(golden.documents) >= 4
    for language in ("es", "fr", "de", "ro"):
        queries = [q for q in multilingual.queries if q.id.startswith(f"{language}-")]
        assert len(queries) >= 5, language
        assert [q for q in queries if q.expect_empty], f"{language}: needs a negative query"
        assert [q for q in queries if set(q.relevant) & {d.key for d in golden.documents}]


@pytest.mark.parametrize(
    ("query", "reason"),
    [
        ({"id": "a", "q": "x", "kind": "client", "expect_top": ["ghost"]}, "unknown key ghost"),
        ({"id": "a", "q": "x", "kind": "client", "expect_top5": ["jo"]}, "expect_top5"),
        ({"id": "a", "q": "x", "kind": "client"}, "needs at least one expectation"),
        (
            {"id": "a", "q": "x", "kind": "any", "expect_empty": True, "expect_top": ["jo"]},
            "expect_empty excludes",
        ),
        ({"id": "a", "q": "x", "kind": "people", "expect_top": ["jo"]}, "kind"),
    ],
)
def test_a_query_the_eval_cannot_score_is_refused_with_the_reason(tmp_path, query, reason):
    with pytest.raises(EvalError, match=reason):
        load_eval_dataset(_write(tmp_path, [query]))


def test_duplicate_query_ids_are_refused(tmp_path):
    query = {"id": "same", "q": "x", "kind": "client", "expect_top": ["jo"]}

    with pytest.raises(EvalError, match="duplicate query id same"):
        load_eval_dataset(_write(tmp_path, [query, query]))


def test_a_missing_dataset_is_refused(tmp_path):
    with pytest.raises(EvalError, match="not found"):
        load_eval_dataset(tmp_path / "nope.json")


def test_a_dataset_that_is_not_json_is_refused(tmp_path):
    path = tmp_path / "golden.json"
    path.write_text("{not json")

    with pytest.raises(EvalError, match="invalid dataset"):
        load_eval_dataset(path)


@pytest.mark.parametrize(
    "kind, field, keys",
    [
        ("client", "expect_top", ["bill"]),
        ("document", "expect_any_top3", ["jo"]),
        ("client", "expect_top", ["jo", "jo"]),
    ],
)
def test_bad_labels_cannot_inflate_search_metrics(tmp_path, kind, field, keys):
    with pytest.raises(EvalError, match="query bad"):
        load_eval_dataset(_write(tmp_path, [{"id": "bad", "q": "x", "kind": kind, field: keys}]))


def test_a_benchmark_without_queries_is_not_a_valid_run(tmp_path):
    with pytest.raises(EvalError, match="queries"):
        load_eval_dataset(_write(tmp_path, []))


def test_top_three_cannot_require_four_distinct_results():
    query = {
        "id": "bad",
        "q": "x",
        "kind": "any",
        "expect_top3_include": ["one", "two", "three", "four"],
    }
    with pytest.raises(ValidationError, match="expect_top3_include"):
        GoldenQuery.model_validate(query)
