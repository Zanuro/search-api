"""Score the fixed examples without a judge. Only --groq sends data externally."""

import argparse
import asyncio
import json
import sys
from pathlib import Path

from pydantic import BaseModel, Field, TypeAdapter, ValidationError

from search_api.config import Settings
from search_api.evals.generation import check_facts, check_tags, review
from search_api.evals.golden import EvalDataset, EvalError
from search_api.evals.judge.cases import (
    configuration,
    fictional_dataset,
    generate,
    generate_candidate,
    sources,
)
from search_api.summaries import SummaryText, Tags
from search_api.summaries.extractive import ExtractiveSummarizer


class Candidate(BaseModel):
    document: str
    summary: SummaryText
    tags: Tags


class Outputs(BaseModel):
    cases: dict[str, Candidate]


class CaseScore(BaseModel):
    facts: dict[str, bool]
    tags: dict[str, bool] | None
    flags: list[str]


class Count(BaseModel):
    passed: int
    total: int


class Generator(BaseModel):
    model: str = Field(pattern=r"^[a-zA-Z0-9._/-]+$")
    prompt_sha256: str | None = Field(default=None, pattern=r"^[a-f0-9]{64}$")


class Run(BaseModel):
    generator: Generator
    generation: Outputs


class Bundle(BaseModel):
    runs: list[Run] = Field(min_length=1)


class Scorecard(Generator):
    scorer_version: int = 1
    fact_cases: Count
    tag_cases: Count
    cases: dict[str, CaseScore]


def score(run: Run) -> Scorecard:
    cases = {
        key: CaseScore(
            facts=check_facts(key, row.summary),
            tags=check_tags(key, row.tags),
            flags=review(key, row.summary),
        )
        for key, row in run.generation.cases.items()
    }
    tags = [c.tags for c in cases.values() if c.tags is not None]
    return Scorecard(
        model=run.generator.model,
        prompt_sha256=run.generator.prompt_sha256,
        cases=cases,
        fact_cases=Count(
            passed=sum(all(c.facts.values()) for c in cases.values()), total=len(cases)
        ),
        tag_cases=Count(passed=sum(all(t.values()) for t in tags), total=len(tags)),
    )


def _runs(report: Path | None, dataset: EvalDataset) -> list[Run]:
    if report is None:
        batch = asyncio.run(generate(dataset, ExtractiveSummarizer(), groq=False))
        return [
            Run(
                generator=Generator(model="extractive"),
                generation=Outputs.model_validate(batch.model_dump()),
            )
        ]
    saved = TypeAdapter(Bundle | Run).validate_json(report.read_bytes())
    runs = saved.runs if isinstance(saved, Bundle) else [saved]
    expected = sources(dataset)
    for run in runs:
        cases = run.generation.cases
        if {k: row.document for k, row in cases.items()} != expected:
            raise EvalError("expected the six unmodified source documents")
        tagged = run.generator.model != "extractive"
        if any(bool(row.tags) != tagged for row in cases.values()):
            raise EvalError("tag coverage does not match the generator")
    return runs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--groq", action="store_true", help="send six fictional examples to Groq")
    mode.add_argument("--report", type=Path, help="saved judge JSON or a bundle of runs")
    args = parser.parse_args(argv)
    try:
        dataset = fictional_dataset()
        if args.groq:
            settings = Settings()
            batch = asyncio.run(generate_candidate(dataset, settings, groq=True))
            runs = [
                Run(
                    generator=Generator.model_validate(configuration(settings, groq=True)),
                    generation=Outputs.model_validate(batch.model_dump()),
                )
            ]
        else:
            runs = _runs(args.report, dataset)
    except (OSError, ValidationError):
        print("scoring failed: unreadable report or invalid settings", file=sys.stderr)
        return 1
    except EvalError as exc:
        print(f"scoring failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps([score(run).model_dump() for run in runs], indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
