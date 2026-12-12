import hashlib
import json
from pathlib import Path

import httpx
import pytest
from pydantic import SecretStr

from evals.golden import EvalError
from evals.judge.__main__ import main, save
from evals.judge.cases import Batch, candidate, configuration
from evals.judge.scoring import Assessment
from search_api.config import Settings
from search_api.seed import DEFAULT_DATASET

EXTENDED_DATASET = Path("evals/datasets/search_extended.json")


async def test_report_tracks_actual_candidate_model_and_prompt_but_never_key():
    settings = Settings(summary_model="alternative", groq_api_key=SecretStr("private"))
    config = configuration(settings, groq=True)

    def respond(request):
        body = json.loads(request.content)
        assert config["model"] == body["model"] == "alternative"
        prompt = body["messages"][0]["content"]
        assert config["prompt_sha256"] == hashlib.sha256(prompt.encode()).hexdigest()
        content = json.dumps({"summary": "Rental payment", "tags": ["receipt"]})
        return httpx.Response(200, json={"choices": [{"message": {"content": content}}]})

    async with httpx.AsyncClient(transport=httpx.MockTransport(respond)) as http:
        output = await candidate(settings, http, groq=True).summarize("Rental payment")
        default = await candidate(settings, http, groq=False).summarize("Rental payment")
    assert output.source == "llm"
    assert default.source == "extractive"
    assert "private" not in str(config)
    assert configuration(settings, groq=False)["model"] == "extractive"


@pytest.mark.parametrize("secret", ["", "bad token"])
def test_groq_opt_in_requires_valid_credentials_before_any_calls(monkeypatch, secret, capsys):
    monkeypatch.setenv("SEARCH_API_GROQ_API_KEY", secret)
    assert main(["--groq"]) == 1
    error = capsys.readouterr().err
    assert "judge failed:" in error
    assert "SEARCH_API_GROQ_API_KEY" in error
    assert "bad token" not in error


def test_reports_keep_each_run_and_separate_retrieval_from_generation(tmp_path):
    retrieval = Batch(corpus={"a": "name"}, cases={"q": {"query": "name", "top": ["a"]}})
    generated = Batch(cases={"x": {"document": "doc", "summary": "doc", "tags": []}})
    search = Assessment(candidates={}, controls={}, means={"ranking": 1}, skipped=[])
    generation = Assessment(candidates={}, controls={}, means={"faithfulness": 2}, skipped=["tags"])

    def run(label):
        return save(
            tmp_path, label, {"model": "extractive"}, retrieval, search, generated, generation
        )

    first, second = run("before"), run("after")
    assert first != second
    report = json.loads(first.read_text())
    assert report["label"] == "before"
    assert report["retrieval"]["with_tags"] is False
    assert report["generation"]["means"] == {"faithfulness": 2}
    assert report["retrieval"]["means"] == {"ranking": 1}
    assert report["retrieval"]["cases"] == retrieval.cases
    assert report["generator"]["model"] == "extractive"
    assert report["judge"] == "claude-opus-5-5"
    assert len(report["rubric_sha256"]) == len(report["dataset_sha256"]) == 64
    tmp_path = first  # file in place of output directory
    with pytest.raises(EvalError, match="write"):
        run("blocked")


@pytest.mark.parametrize("dataset", [DEFAULT_DATASET, EXTENDED_DATASET])
def test_changed_local_dataset_cannot_send_private_records(monkeypatch, tmp_path, capsys, dataset):
    altered = dataset.read_text().replace("Senior partner", "Private user")
    monkeypatch.chdir(tmp_path)
    dataset.parent.mkdir(parents=True)
    dataset.write_text(altered)
    monkeypatch.setenv("SEARCH_API_USE_FAKE_EMBEDDINGS", "false")
    assert main(["--port", "1", "--dataset", str(dataset)]) == 1
    assert f"unapproved dataset {dataset.name}" in capsys.readouterr().err


@pytest.mark.parametrize(
    "text,expected",
    [
        ("EUR 800.00 replaces EUR 8,000.", ["superseded 8000 present"]),
        ("EUR 8\u202f000,00", ["800 missing", "superseded 8000 present"]),
        ("EUR 800,00", []),
        ("EUR 800.05", ["800 missing"]),
    ],
)
def test_perfect_judge_grades_cannot_hide_superseded_values(tmp_path, text, expected):
    batch = Batch(cases={"correction": {"summary": text, "document": "pension"}})
    search = Batch(cases={"a": {"query": "test"}})
    grades = Assessment(candidates={}, controls={}, means={"faithfulness": 2}, skipped=[])
    report = save(tmp_path, "trial", {}, search, grades, batch, grades)
    generation = json.loads(report.read_text())["generation"]
    assert generation["means"]["faithfulness"] == 2
    assert generation["flags"]["correction"] == expected
