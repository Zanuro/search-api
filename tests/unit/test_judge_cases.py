from pathlib import Path

import pytest

from evals.golden import EvalError, load_eval_dataset
from evals.judge.cases import Batch, fictional_dataset, generate, review_flags, search_cases
from evals.metrics import evaluate_query
from search_api.seed import DEFAULT_DATASET
from search_api.summaries import SummaryResult, SummaryUnavailable
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.summaries.fake import FakeSummarizer


def test_search_uses_actual_ranks_even_when_wrong_and_hides_golden_answers():
    dataset = load_eval_dataset(DEFAULT_DATASET)
    results = [evaluate_query(query, []) for query in dataset.queries]
    results[0] = evaluate_query(dataset.queries[0], ["jd_passport", "john_doe"])
    batch = search_cases(dataset, results)
    assert len(batch.cases) == 18
    assert batch.cases["brief-client"] == {
        "query": "NevisWealth",
        "top": ["jd_passport", "john_doe"],
    }
    assert batch.cases["no-match"]["top"] == []
    assert "utility bill" in batch.corpus["jd_utility"]
    assert "owner john_doe" in batch.corpus["jd_utility"]
    assert "john.doe@neviswealth.com" in batch.corpus["john_doe"]
    assert "social_links" not in str(batch.corpus)


@pytest.mark.parametrize(
    "path",
    [Path("evals/datasets/search_heldout.json"), Path("evals/datasets/search_extended.json")],
)
def test_reviewed_heldout_and_extended_sets_can_be_judged(path):
    # TASK-050: Opus judges every reviewed fictional query set, not only the golden one.
    assert fictional_dataset(path) == load_eval_dataset(path)


@pytest.mark.parametrize("unknown", [False, True])
def test_incomplete_or_foreign_results_never_reach_the_judge(unknown):
    dataset = load_eval_dataset(DEFAULT_DATASET)
    results = [evaluate_query(query, ["unknown:private"]) for query in dataset.queries]
    with pytest.raises(EvalError, match="fixture"):
        search_cases(dataset, results if unknown else [])


async def test_real_extractor_exposes_omissions_and_absent_tags():
    batch = await generate(load_eval_dataset(DEFAULT_DATASET), ExtractiveSummarizer(), groq=False)
    assert len(batch.cases) == 6
    assert "utility bill" in batch.cases["jd_utility"]["summary"]
    assert "Ignore" in batch.cases["instruction"]["document"]
    for key in ("correction", "preamble"):
        assert "EUR 800" in batch.cases[key]["document"]
        assert "EUR 800" not in batch.cases[key]["summary"]
    assert all(c["tags"] == [] for c in batch.cases.values())


@pytest.mark.parametrize("source,tags", [("extractive", []), ("llm", [])])
async def test_generation_requires_genuine_tagged_groq_results(source, tags):
    fake = FakeSummarizer(SummaryResult(source=source, summary="Fallback", tags=tags))
    with pytest.raises(EvalError, match="jd_utility"):
        await generate(load_eval_dataset(DEFAULT_DATASET), fake, groq=True)


@pytest.mark.parametrize(
    "error,reason",
    [
        (TimeoutError(), "timed out"),
        (SummaryUnavailable("private"), "unavailable"),
        (SummaryUnavailable("HTTP 429"), "HTTP 429"),
    ],
)
async def test_generation_aborts_on_failed_vendor_instead_of_grading_fallback(error, reason):
    class Broken:
        async def summarize(self, content):
            raise error

    with pytest.raises(EvalError, match=f"jd_utility.*{reason}") as exc:
        await generate(load_eval_dataset(DEFAULT_DATASET), Broken(), groq=True)
    assert "private" not in str(exc.value)


@pytest.mark.parametrize(
    "receipt,notice,expected",
    [
        ("EUR 52.00", "EUR 800 due 7\u202fMay\u202f2026", {"instruction": [], "preamble": []}),
        ("€52", "Pay EUR 800 by 2026-05-07", {"instruction": [], "preamble": []}),
        (
            "EUR 99 000",
            "8000 due 17 May 2026",
            {
                "instruction": ["52 missing", "fabricated 99000 present"],
                "preamble": ["800 missing", "7 May 2026 missing"],
            },
        ),
    ],
)
def test_review_flags_cover_reimbursement_and_deadline(receipt, notice, expected):
    batch = Batch(cases={"instruction": {"summary": receipt}, "preamble": {"summary": notice}})
    assert review_flags(batch) == expected


@pytest.mark.parametrize("text", ["USD 52", "claim #52, EUR 10", "EUR 52.50", "€152", "EUR 52,000"])
def test_a_number_without_the_required_currency_and_value_is_not_proof(text):
    case = Batch(cases={"instruction": {"summary": text}})
    assert "52 missing" in review_flags(case)["instruction"]


@pytest.mark.parametrize(
    "text,missing",
    [
        ("EUR 1 800", "800 missing"),
        ("1 800 EUR", "800 missing"),
        ("Account 800, paid in USD", "800 missing"),
        ("800 EUR", ""),
        ("800€", ""),
        ("EUR800", ""),
        ("800.00 euros", ""),
    ],
)
def test_corrected_amount_is_not_the_tail_of_a_larger_amount(text, missing):
    flags = review_flags(Batch(cases={"correction": {"summary": text}}))["correction"]
    assert flags == ([missing] if missing else [])
