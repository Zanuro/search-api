from search_api.evals import holdout
from search_api.summaries import SummaryResult


def test_correction_scored_separately_from_citing_void_figures():
    case = holdout.CASES["refund"]
    good = SummaryResult(
        summary="Refund of €137 by 4 June 2027.", source="llm", tags=["tax refund"]
    )
    result = holdout.grade(case, good)
    assert result.facts and result.tags and not result.distractor
    wrong = good.model_copy(
        update={"summary": "Refund of USD 137 or EUR 1370 by 14 June 2027.", "tags": ["letter"]}
    )
    result = holdout.grade(case, wrong)
    assert not result.facts and not result.tags and result.distractor
    review = good.model_copy(update={"summary": good.summary + " EUR 1,370 void."})
    assert holdout.grade(case, review).distractor


def test_trial_and_corpus_are_distinct_and_prompts_match_previous_experiment():
    from hashlib import sha256

    from search_api.evals.judge.cases import fictional_dataset, sources

    assert len(holdout.CASES) == 12
    assert not set(sources(fictional_dataset()).values()) & {
        c.document for c in holdout.CASES.values()
    }
    assert [sha256(p.encode()).hexdigest()[:12] for p in holdout.PROMPTS.values()] == [
        "b15f62109c7c",
        "beaad02c5259",
    ]


async def test_two_balanced_rounds_count_failed_calls_without_fallback_or_leaks():
    from search_api.summaries import SummaryUnavailable

    class Candidate:
        async def summarize(self, content: str) -> SummaryResult:
            if content == holdout.CASES["claim"].document:
                raise SummaryUnavailable("private")
            return SummaryResult(
                summary="EUR 137 by June 4, 2027.", source="llm", tags=["tax refund"]
            )

    models = {
        (model, prompt): Candidate() for model in holdout.MODELS for prompt in holdout.PROMPTS
    }
    rows = await holdout.compare(models, delay=0)
    assert len(rows) == 96
    assert len({(r.model, r.prompt, r.key, r.round) for r in rows}) == 96
    assert [r.model for r in rows[:4]] == list(holdout.MODELS) * 2
    assert sum(r.error == "unavailable" for r in rows) == 8
    assert all(r.grade is None for r in rows if r.error)
    assert all(r.grade and r.grade.facts for r in rows if r.key == "refund")
    assert "private" not in repr(rows)


def test_missing_key_stops_before_requests(monkeypatch, capsys):
    monkeypatch.setenv("SEARCH_API_GROQ_API_KEY", "")
    assert holdout.main() == 1
    assert "SEARCH_API_GROQ_API_KEY" in capsys.readouterr().err


async def test_failure_labels_distinguish_timeouts_http_and_fallback():
    from search_api.summaries import SummaryUnavailable

    class Candidate:
        async def summarize(self, content: str) -> SummaryResult:
            if "refund" in content:
                raise TimeoutError
            if "insurance" in content.lower():
                raise SummaryUnavailable("HTTP 429")
            return SummaryResult(summary="Excerpt", source="extractive", tags=[])

    candidates = {(m, p): Candidate() for m in holdout.MODELS for p in holdout.PROMPTS}
    rows = await holdout.compare(candidates, delay=0)
    assert {row.error for row in rows} == {"timeout", "HTTP 429", "missing generation"}
    assert all(row.grade is None for row in rows)


def test_invalid_settings_are_not_echoed(monkeypatch, capsys):
    monkeypatch.setenv("SEARCH_API_GROQ_API_KEY", "invalid token")
    assert holdout.main() == 1
    assert "invalid token" not in capsys.readouterr().err
