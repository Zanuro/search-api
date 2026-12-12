"""Opt-in advisory judge for a fresh local search run and fictional summary cases."""

import argparse
import asyncio
import json
import sys
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

import httpx
import psycopg
from pydantic import SecretStr, ValidationError

from search_api.config import Settings
from search_api.domain.errors import DatabaseUnavailable
from search_api.embeddings.fastembed import MODEL as EMBEDDING
from search_api.evals.__main__ import evaluate
from search_api.evals.golden import EvalDataset, EvalError
from search_api.evals.judge.cases import Batch, generate, review_flags, search_cases
from search_api.evals.judge.claude import MODEL, make_judge
from search_api.evals.judge.scoring import GENERATION, RUBRIC, SEARCH, Assessment, assess
from search_api.seed import DEFAULT_DATASET
from search_api.summaries import Summarizer
from search_api.summaries.extractive import MAX_CHARS, MAX_SENTENCES, ExtractiveSummarizer
from search_api.summaries.groq import _SYSTEM_PROMPT, GroqSummarizer

# Outbound allowlist. Recheck the fictional data before updating this digest.
FICTIONAL_SHA256 = "59755b7920532e826baf904902a358ea6db3d8ab06b2c625ea1a8c14df81c0e0"


def fictional_dataset() -> EvalDataset:
    try:
        data = DEFAULT_DATASET.read_bytes()
        if sha256(data).hexdigest() != FICTIONAL_SHA256:
            raise EvalError("unapproved golden dataset")
        return EvalDataset.model_validate_json(data)
    except (OSError, ValidationError):
        raise EvalError("cannot load golden dataset") from None


def configuration(settings: Settings, *, groq: bool) -> dict[str, str | int | float]:
    if not groq:
        return {"model": "extractive", "chars": MAX_CHARS, "sentences": MAX_SENTENCES}
    return {
        "model": settings.summary_model,
        "input_chars": settings.summary_max_input_chars,
        "timeout_s": settings.summary_timeout_s,
        "prompt_sha256": sha256(_SYSTEM_PROMPT.encode()).hexdigest(),
    }


def candidate(settings: Settings, http: httpx.AsyncClient, *, groq: bool) -> Summarizer:
    if not groq:
        return ExtractiveSummarizer()
    return GroqSummarizer(
        http, settings.groq_api_key, settings.summary_model, settings.summary_max_input_chars
    )


async def collect(
    port: int, dataset: EvalDataset, settings: Settings, groq: bool
) -> tuple[Batch, Batch]:
    url = f"postgresql://search:search@localhost:{port}/search_eval"
    try:
        results = await evaluate(url, dataset)
    except (EvalError, DatabaseUnavailable, psycopg.Error):
        raise EvalError("fresh search failed: check evaldb and the embedding model") from None
    retrieval = search_cases(dataset, results)
    async with httpx.AsyncClient(timeout=settings.summary_timeout_s) as http:
        summarizer = candidate(settings, http, groq=groq)
        generated = await generate(
            dataset, summarizer, groq=groq, timeout_s=settings.summary_timeout_s
        )
    return retrieval, generated


def run(args: argparse.Namespace) -> None:
    settings = Settings() if args.groq else Settings(groq_api_key=SecretStr(""))
    if args.groq and not settings.groq_api_key:
        raise EvalError("Groq requires SEARCH_API_GROQ_API_KEY")
    if settings.use_fake_embeddings or not 1 <= args.port <= 65535:
        raise EvalError("real embeddings and a valid local evaldb port required")
    dataset = fictional_dataset()
    retrieval, generated = asyncio.run(collect(args.port, dataset, settings, args.groq))
    judge = make_judge()
    search = assess(retrieval, judge)
    generation = assess(generated, judge)
    path = save(
        args.out_dir,
        args.label,
        configuration(settings, groq=args.groq),
        retrieval,
        search,
        generated,
        generation,
    )
    for name, result in (("retrieval", search), ("generation", generation)):
        print(name, {k: round(v, 2) for k, v in result.means.items()}, *result.skipped)
    print(f"Advisory scores out of 2. Report: {path}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--groq", action="store_true")
    parser.add_argument("--port", type=int, default=55434)
    parser.add_argument("--label", default="current")
    parser.add_argument("--out-dir", type=Path, default=Path("build/judge"))
    args = parser.parse_args(argv)
    try:
        run(args)
    except ValidationError as exc:
        fields = ", ".join(f"SEARCH_API_{str(e['loc'][0]).upper()}" for e in exc.errors())
        print(f"judge failed: check {fields}", file=sys.stderr)
        return 1
    except EvalError as exc:
        print(f"judge failed: {exc}", file=sys.stderr)
        return 1
    return 0


def save(
    out: Path,
    label: str,
    generator: dict[str, str | int | float],
    retrieval: Batch,
    search: Assessment,
    generated: Batch,
    generation: Assessment,
) -> Path:
    dataset = [
        retrieval.corpus,
        {k: c["query"] for k, c in retrieval.cases.items()},
        {k: c["document"] for k, c in generated.cases.items()},
    ]
    rubric = RUBRIC + SEARCH + "\n" + GENERATION
    report = {
        "label": label,
        "judge": MODEL,
        "generator": generator,
        "embedding": EMBEDDING,
        "rubric": rubric,
        "rubric_sha256": sha256(rubric.encode()).hexdigest(),
        "dataset_sha256": sha256(json.dumps(dataset).encode()).hexdigest(),
        "retrieval": search.model_dump() | {"with_tags": False, "cases": retrieval.cases},
        "generation": generation.model_dump()
        | {"cases": generated.cases, "flags": review_flags(generated)},
    }
    try:
        out.mkdir(parents=True, exist_ok=True)
        path = out / f"{datetime.now(UTC):%Y%m%dT%H%M%S%fZ}-judge.json"
        with path.open("x", encoding="utf-8") as file:
            json.dump(report, file, indent=2)
        return path
    except OSError:
        raise EvalError("cannot write judge report") from None


if __name__ == "__main__":
    raise SystemExit(main())
