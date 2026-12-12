"""`make eval-embeddings`: compare embedding models through the real search pipeline.

Plans the candidates from the pinned fastembed's `list_supported_models()`, downloads each into
the model cache (outside the repository), runs it in a worker process against fresh databases
created next to `--admin-url`, and writes `docs/evals/<date>-embeddings.md` + `.json`.
"""

import argparse
import os
import platform
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path
from typing import Final

from pydantic import ValidationError

from evals.embeddings.candidates import BASELINE, PlannedRun, plan, supported_models
from evals.embeddings.report import (
    HELDOUT,
    MULTILINGUAL,
    TUNING,
    DatasetInfo,
    EmbeddingReport,
    Failure,
    ModelRun,
    Recommendation,
    recommend,
    write_report,
)
from evals.embeddings.scoring import SWEEP_FLOORS
from evals.embeddings.worker import WorkerJob, WorkerResult, download
from evals.golden import EvalError, load_eval_dataset
from search_api.search.ranker import SEMANTIC_FLOOR

DATASETS: Final[tuple[tuple[str, Path], ...]] = (
    (TUNING, Path("evals/datasets/search_golden.json")),
    (HELDOUT, Path("evals/datasets/search_heldout.json")),
    (MULTILINGUAL, Path("evals/datasets/search_multilingual.json")),
)
DEFAULT_CACHE: Final = Path(
    os.environ.get("FASTEMBED_CACHE_PATH", Path.home() / ".cache" / "fastembed")
)
DEFAULT_OUT_DIR: Final = Path("docs/evals")
# Production embeds with two ONNX threads (embeddings/fastembed.py); every model gets the same.
THREADS: Final = 2
WORKER_TIMEOUT_S: Final = 1800.0
WORKER: Final = [sys.executable, "-m", "evals.embeddings.worker"]


def run_worker(
    job: WorkerJob,
    scratch: Path,
    *,
    command: list[str] | None = None,
    timeout_s: float = WORKER_TIMEOUT_S,
) -> WorkerResult:
    """Run one job in a fresh process; a crash or a hang becomes a labelled failure."""
    label = job.run.candidate.label
    job_path, result_path = scratch / f"job-{job.index}.json", scratch / f"result-{job.index}.json"
    job_path.write_text(job.model_dump_json(), encoding="utf-8")
    try:
        done = subprocess.run(
            [*(command or WORKER), str(job_path), str(result_path)], timeout=timeout_s, check=False
        )
    except subprocess.TimeoutExpired:
        return WorkerResult(
            failure=Failure(label=label, reason=f"worker timed out after {timeout_s} s")
        )
    if done.returncode != 0 or not result_path.exists():
        reason = f"worker exited with code {done.returncode}"
        return WorkerResult(failure=Failure(label=label, reason=reason))
    try:
        return WorkerResult.model_validate_json(result_path.read_bytes())
    except ValidationError:
        return WorkerResult(failure=Failure(label=label, reason="unreadable worker result"))


def main(argv: list[str] | None = None, today: date | None = None) -> int:
    args = _parser().parse_args(argv)
    from fastembed import TextEmbedding, __version__

    planned = plan(
        supported_models(TextEmbedding.list_supported_models()),
        version=__version__,
        only={name.strip() for name in args.models.split(",") if name.strip()},
    )
    try:
        datasets = [
            DatasetInfo(
                name=name, path=path.as_posix(), queries=len(load_eval_dataset(path).queries)
            )
            for name, path in DATASETS
        ]
        runs, failures = _run_all(planned.runs, datasets, args)
        report = EmbeddingReport(
            day=today or date.today(),
            fastembed_version=__version__,
            threads=THREADS,
            machine=f"{platform.system()} {platform.machine()}, {os.cpu_count()} CPUs",
            baseline=BASELINE.label,
            production_floor=SEMANTIC_FLOOR,
            datasets=datasets,
            floors=list(SWEEP_FLOORS),
            runs=runs,
            failures=failures,
            skipped=planned.skipped,
            recommendation=_recommend(runs),
        )
        paths = write_report(report, args.out_dir)
    except EvalError as exc:
        print(f"eval-embeddings failed: {exc}", file=sys.stderr)
        return 1
    print(f"{report.recommendation.verdict}: {report.recommendation.english}")
    print("\n".join(f"wrote {path}" for path in paths))
    return 0


def _recommend(runs: list[ModelRun]) -> Recommendation:
    return recommend(
        runs, baseline=BASELINE.label, tuning=TUNING, heldout=HELDOUT, multilingual=MULTILINGUAL
    )


def _run_all(
    planned: list[PlannedRun], datasets: list[DatasetInfo], args: argparse.Namespace
) -> tuple[list[ModelRun], list[Failure]]:
    runs: list[ModelRun] = []
    failures: list[Failure] = []
    with tempfile.TemporaryDirectory(prefix="eval-embeddings-") as scratch:
        for index, item in enumerate(planned):
            label = item.candidate.label
            print(f"[{index + 1}/{len(planned)}] {label}", file=sys.stderr, flush=True)
            try:
                download(item.candidate, args.cache_dir)
            except (OSError, ValueError, RuntimeError) as exc:
                failures.append(Failure(label=label, reason=f"download failed: {exc}"[:200]))
                continue
            job = WorkerJob(
                run=item,
                datasets=datasets,
                tuning=TUNING,
                admin_url=args.admin_url,
                cache_dir=args.cache_dir,
                threads=THREADS,
                index=index,
            )
            result = run_worker(job, Path(scratch))
            if result.run is not None:
                runs.append(result.run)
            elif result.failure is not None:
                failures.append(result.failure)
    return runs, failures


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument(
        "--admin-url", required=True, help="a throwaway Postgres; one database per model is created"
    )
    parser.add_argument("--models", default="", help="comma-separated labels or model ids")
    parser.add_argument("--cache-dir", type=Path, default=DEFAULT_CACHE)
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    return parser


if __name__ == "__main__":
    raise SystemExit(main())
