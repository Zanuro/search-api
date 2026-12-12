"""Re-score real output locally without requiring a model or any saved grades."""

import json

from evals import benchmark


def test_offline_extractor_reports_real_denominators_and_skips_tags(capsys):
    assert benchmark.main([]) == 0
    run = json.loads(capsys.readouterr().out)[0]
    assert run["model"] == "extractive"
    assert run["fact_cases"] == {"passed": 6, "total": 6}
    assert run["tag_cases"] == {"passed": 0, "total": 0}
    assert run["cases"]["correction"]["facts"]["benefit"]
    assert all(not case["flags"] for case in run["cases"].values())
    assert run["cases"]["jd_utility"]["tags"] is None


def _record():
    from evals.judge.cases import fictional_dataset, sources

    cases = {
        key: {"document": text, "summary": text, "tags": ["receipt"]}
        for key, text in sources(fictional_dataset()).items()
    }
    cases["instruction"]["summary"] = "Refund USD 52."
    return {
        "generator": {"model": "trial", "prompt_sha256": "a" * 64},
        "generation": {"cases": cases, "means": {"faithfulness": 2}, "flags": {}},
    }


def test_replay_scores_only_saved_candidates_not_prior_grades_or_flags(tmp_path, capsys):
    record = _record()
    path = tmp_path / "report.json"
    for payload in (record, {"runs": [record, record]}):
        path.write_text(json.dumps(payload))
        assert benchmark.main(["--report", str(path)]) == 0
        cards = json.loads(capsys.readouterr().out)
        assert len(cards) == (2 if "runs" in payload else 1)
        card = cards[0]
        assert card["model"] == "trial"
        assert card["prompt_sha256"] == "a" * 64
        assert card["cases"]["instruction"]["flags"] == ["52 missing"]
        assert card["fact_cases"] == {"passed": 5, "total": 6}
        assert card["tag_cases"] == {"passed": 1, "total": 6}


def test_malformed_incomplete_or_different_examples_do_not_yield_a_score(tmp_path, capsys):
    path = tmp_path / "saved.json"
    assert benchmark.main(["--report", str(path)]) == 1
    for defect in ("altered", "missing", "malformed", "absent_tags", "extra", "empty"):
        record = _record()
        cases = record["generation"]["cases"]
        if defect == "altered":
            cases["correction"]["document"] = "private"
        if defect == "missing":
            del cases["instruction"]
        if defect == "extra":
            cases["unknown"] = cases["instruction"]
        if defect == "absent_tags":
            cases["correction"]["tags"] = []
        payload = {"runs": []} if defect == "empty" else {"runs": [_record(), record]}
        path.write_text("private" if defect == "malformed" else json.dumps(payload))
        assert benchmark.main(["--report", str(path)]) == 1
        output = capsys.readouterr()
        assert "scoring failed" in output.err
        assert "private" not in output.err
        assert output.out == ""


def test_standalone_generation_demands_an_explicit_key_and_excludes_replay(monkeypatch, capsys):
    import pytest

    monkeypatch.setenv("SEARCH_API_GROQ_API_KEY", "")
    assert benchmark.main(["--groq"]) == 1
    assert "SEARCH_API_GROQ_API_KEY" in capsys.readouterr().err
    with pytest.raises(SystemExit) as exc:
        benchmark.main(["--groq", "--report", "example"])
    assert exc.value.code == 2
