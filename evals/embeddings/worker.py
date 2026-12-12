"""One candidate of `make eval-embeddings`, in its own process so that peak RSS and cold load
belong to that model alone.

`python -m evals.embeddings.worker JOB.json RESULT.json`: reads a `WorkerJob`, writes a
`WorkerResult`. The model must already be in the cache (the orchestrator downloads it first);
it loads with `local_files_only=True`, so the measured run never touches the network.
"""

import asyncio
import resource
import sys
import time
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
import psycopg
from fastapi import FastAPI
from psycopg_pool import AsyncConnectionPool
from pydantic import BaseModel

from evals.embeddings.adapters import (
    EmbeddingModel,
    FlooredDocuments,
    PrefixedEmbedder,
    semantic_ranking,
)
from evals.embeddings.candidates import Candidate, PlannedRun
from evals.embeddings.database import fresh_database
from evals.embeddings.report import MULTILINGUAL, DatasetInfo, Failure, ModelRun
from evals.embeddings.scoring import (
    SWEEP_FLOORS,
    DatasetScore,
    best_floor,
    channel_scores,
    language_scores,
    latency,
)
from evals.golden import EvalDataset, EvalError, GoldenQuery, load_eval_dataset
from evals.metrics import QueryResult, evaluate_query
from evals.runner import FixtureKeys, score_queries, seed_fixtures
from search_api.clients.postgres import PostgresClientRepository
from search_api.clients.service import ClientService
from search_api.db.health import PostgresDatabaseProbe
from search_api.db.pool import make_pool
from search_api.documents.postgres import PostgresDocumentRepository
from search_api.documents.service import DocumentService
from search_api.domain.errors import DatabaseUnavailable, EmbeddingUnavailable
from search_api.domain.search import DocumentCandidate
from search_api.search.postgres import PostgresClientCandidates
from search_api.search.postgres_documents import PostgresDocumentCandidates
from search_api.search.service import CANDIDATE_POOL, SearchService
from search_api.summaries.extractive import ExtractiveSummarizer
from search_api.web.app import create_app

DATABASE_TIMEOUT_S = 30.0
# The production default store cap (`Settings.max_documents`); the datasets hold at most 24.
MAX_DOCUMENTS = 500


class WorkerJob(BaseModel):
    run: PlannedRun
    datasets: list[DatasetInfo]
    tuning: str
    admin_url: str
    cache_dir: Path
    threads: int
    index: int


class WorkerResult(BaseModel):
    run: ModelRun | None = None
    failure: Failure | None = None


def register(candidate: Candidate) -> None:
    """Make a custom candidate known to fastembed in this process (idempotent)."""
    from fastembed import TextEmbedding
    from fastembed.common.model_description import ModelSource, PoolingType

    source = candidate.custom
    listed = {model["model"] for model in TextEmbedding.list_supported_models()}
    if source is None or candidate.model in listed:
        return
    TextEmbedding.add_custom_model(
        candidate.model,
        pooling=PoolingType.MEAN,
        normalization=True,
        sources=ModelSource(hf=source.hf),
        dim=source.dim,
        model_file=source.model_file,
        license=source.license,
        size_in_gb=source.size_gb,
    )


def download(candidate: Candidate, cache_dir: Path) -> None:
    """Fetch the model files into `cache_dir` without loading the model."""
    from fastembed import TextEmbedding

    register(candidate)
    TextEmbedding(model_name=candidate.model, cache_dir=str(cache_dir), lazy_load=True)


def load_model(job: WorkerJob) -> EmbeddingModel:
    from fastembed import TextEmbedding

    register(job.run.candidate)
    return TextEmbedding(
        model_name=job.run.candidate.model,
        cache_dir=str(job.cache_dir),
        threads=job.threads,
        local_files_only=True,
    )


def snapshot_dir(cache_dir: Path, hf: str) -> Path:
    """The newest downloaded snapshot of `hf` (its files are symlinks into blobs/)."""
    snapshots = cache_dir / f"models--{hf.replace('/', '--')}" / "snapshots"
    dirs = (
        sorted(snapshots.iterdir(), key=lambda path: path.stat().st_mtime)
        if snapshots.is_dir()
        else []
    )
    if not dirs:
        raise EvalError(f"no downloaded snapshot of {hf} in {cache_dir}")
    return dirs[-1]


# Weight files; a snapshot shared by two variants holds both, and only `model_file` (with its
# external `.onnx_data`) belongs to the model being measured.
WEIGHT_SUFFIXES = (".onnx", ".onnx_data")


def model_bytes(snapshot: Path, model_file: str) -> int:
    """Bytes the model loads from `snapshot`: its own weights plus every non-weight file."""
    total = 0
    for path in snapshot.rglob("*"):
        name = path.relative_to(snapshot).as_posix()
        weights = path.suffix in WEIGHT_SUFFIXES
        if path.is_file() and (not weights or name.startswith(model_file)):
            total += path.stat().st_size
    return total


def peak_rss_bytes() -> int:
    """This process's peak resident set size (macOS reports bytes, Linux kibibytes)."""
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak if sys.platform == "darwin" else peak * 1024


async def measure(
    job: WorkerJob, embedder: PrefixedEmbedder, cold_load_s: float, base_rss: int
) -> ModelRun:
    """Every dataset on its own fresh database, then the model's numbers."""
    scores: list[DatasetScore] = []
    for info in job.datasets:
        dataset = load_eval_dataset(Path(info.path))
        scores += await _score_dataset(job, info.name, dataset, embedder)
    candidate, spec = job.run.candidate, job.run.spec
    timing = latency(embedder.timings)
    return ModelRun(
        label=candidate.label,
        model=candidate.model,
        family=candidate.family,
        query_prefix=candidate.query_prefix,
        passage_prefix=candidate.passage_prefix,
        custom=candidate.custom is not None,
        license=spec.license,
        dimension=spec.dim,
        size_bytes=model_bytes(snapshot_dir(job.cache_dir, spec.hf), spec.model_file),
        cold_load_s=cold_load_s,
        base_rss_bytes=base_rss,
        peak_rss_bytes=peak_rss_bytes(),
        query_ms_median=timing.query_ms_median,
        query_ms_p95=timing.query_ms_p95,
        chunk_ms=timing.chunk_ms,
        chunks=embedder.timings.chunks,
        best_floor=best_floor([score for score in scores if score.dataset == job.tuning]),
        scores=scores,
    )


async def _score_dataset(
    job: WorkerJob, name: str, dataset: EvalDataset, embedder: PrefixedEmbedder
) -> list[DatasetScore]:
    database = f"emb_{job.index}_{''.join(c if c.isalnum() else '_' for c in name)}"
    async with fresh_database(job.admin_url, database, job.run.spec.dim) as url:
        pool = make_pool(url, DATABASE_TIMEOUT_S)
        async with pool:
            async with _api(_app(pool, embedder, SWEEP_FLOORS[0])) as api:
                keys = await seed_fixtures(api, dataset)
            nearest = await _nearest(pool, embedder, dataset)
            scores = []
            for floor in SWEEP_FLOORS:
                async with _api(_app(pool, embedder, floor)) as api:
                    hybrid = await score_queries(api, dataset, keys)
                semantic = _semantic_results(dataset, nearest, keys, floor)
                scores.append(
                    DatasetScore(
                        dataset=name,
                        floor=floor,
                        hybrid=channel_scores(hybrid),
                        semantic=channel_scores(semantic),
                        languages=language_scores(hybrid) if name == MULTILINGUAL else {},
                    )
                )
            return scores


def _app(pool: AsyncConnectionPool, embedder: PrefixedEmbedder, floor: float) -> FastAPI:
    """The production composition over Postgres, with the benchmark's embedder and floor."""
    clients = ClientService(PostgresClientRepository(pool))
    documents = DocumentService(
        PostgresDocumentRepository(pool),
        clients,
        embedder,
        ExtractiveSummarizer(),
        max_documents=MAX_DOCUMENTS,
    )
    search = SearchService(
        PostgresClientCandidates(pool),
        FlooredDocuments(PostgresDocumentCandidates(pool), floor),
        embedder,
    )
    return create_app(clients, documents, search, PostgresDatabaseProbe(pool))


@asynccontextmanager
async def _api(app: FastAPI) -> AsyncGenerator[httpx.AsyncClient]:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://eval") as api:
        yield api


def _semantic_queries(dataset: EvalDataset) -> list[GoldenQuery]:
    # Client queries cannot be answered by document vectors.
    return [query for query in dataset.queries if query.kind == "document" or query.expect_empty]


async def _nearest(
    pool: AsyncConnectionPool, embedder: PrefixedEmbedder, dataset: EvalDataset
) -> dict[str, list[DocumentCandidate]]:
    documents = PostgresDocumentCandidates(pool)
    return {
        query.id: await documents.nearest(await embedder.query(query.q), CANDIDATE_POOL)
        for query in _semantic_queries(dataset)
    }


def _semantic_results(
    dataset: EvalDataset,
    nearest: dict[str, list[DocumentCandidate]],
    keys: FixtureKeys,
    floor: float,
) -> list[QueryResult]:
    return [
        evaluate_query(
            query, [keys["document", key] for key in semantic_ranking(nearest[query.id], floor)]
        )
        for query in _semantic_queries(dataset)
    ]


def run(job: WorkerJob) -> WorkerResult:
    label = job.run.candidate.label
    base_rss = peak_rss_bytes()
    try:
        start = time.perf_counter()
        model = load_model(job)
        cold_load_s = time.perf_counter() - start
        candidate = job.run.candidate
        embedder = PrefixedEmbedder(
            model,
            job.run.spec.dim,
            query_prefix=candidate.query_prefix,
            passage_prefix=candidate.passage_prefix,
        )
        embedder.embed_query("warm up")  # first inference allocates; keep it out of the timings
        return WorkerResult(run=asyncio.run(measure(job, embedder, cold_load_s, base_rss)))
    except EmbeddingUnavailable:
        return WorkerResult(failure=Failure(label=label, reason="unexpected vector shape"))
    except DatabaseUnavailable:
        return WorkerResult(failure=Failure(label=label, reason="eval database unreachable"))
    except psycopg.Error as exc:
        reason = f"database error: {exc.diag.message_primary} (SQLSTATE {exc.sqlstate})"
        return WorkerResult(failure=Failure(label=label, reason=reason))
    except (EvalError, ValueError, OSError) as exc:
        return WorkerResult(failure=Failure(label=label, reason=str(exc).splitlines()[0][:200]))


def main(argv: list[str] | None = None) -> int:
    job_path, result_path = argv if argv is not None else sys.argv[1:]
    job = WorkerJob.model_validate_json(Path(job_path).read_bytes())
    result = run(job)
    Path(result_path).write_text(result.model_dump_json(), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
