"""`python -m evals.embeddings`: each model runs in a worker process; a worker that crashes or
hangs becomes a labelled failure in the report instead of stopping the benchmark. No model is
loaded here: the workers are stand-in commands."""

import sys
from pathlib import Path

import pytest

from evals.embeddings.__main__ import DATASETS, main, run_worker
from evals.embeddings.candidates import BASELINE, PlannedRun, SupportedModel
from evals.embeddings.worker import WorkerJob

SPEC = SupportedModel(
    model=BASELINE.model, dim=384, size_gb=0.067, license="mit", hf="x/y", model_file="model.onnx"
)


def _job(tmp_path: Path) -> WorkerJob:
    return WorkerJob(
        run=PlannedRun(candidate=BASELINE, spec=SPEC),
        datasets=[],
        tuning="golden",
        admin_url="postgresql://unused",
        cache_dir=tmp_path,
        threads=2,
        index=0,
    )


def test_a_crashed_worker_is_a_failure_with_its_exit_code(tmp_path):
    result = run_worker(
        _job(tmp_path), tmp_path, command=[sys.executable, "-c", "raise SystemExit(3)"]
    )

    assert result.failure is not None
    assert result.failure.reason == "worker exited with code 3"


def test_a_hung_worker_is_stopped_and_reported(tmp_path):
    command = [sys.executable, "-c", "import time; time.sleep(30)"]

    result = run_worker(_job(tmp_path), tmp_path, command=command, timeout_s=0.5)

    assert result.failure is not None
    assert result.failure.reason == "worker timed out after 0.5 s"


def test_the_three_datasets_are_the_golden_held_out_and_multilingual_sets():
    assert [(name, path.name) for name, path in DATASETS] == [
        ("golden", "search_golden.json"),
        ("held-out", "search_heldout.json"),
        ("multilingual", "search_multilingual.json"),
    ]


def test_the_admin_database_url_is_required(capsys):
    with pytest.raises(SystemExit) as exit_:
        main([])

    assert exit_.value.code == 2
    assert "--admin-url" in capsys.readouterr().err
