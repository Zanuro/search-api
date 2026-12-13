"""Replay the summary benchmark and fictional seed bodies on loopback Ollama."""

import argparse
import asyncio
import json
import re
import sys
from time import perf_counter
from typing import Literal

import httpx

from evals import holdout
from evals.generation import check_facts, check_tags
from evals.golden import EvalError
from evals.judge.cases import fictional_dataset
from search_api.summaries import SummaryResult, SummaryUnavailable
from search_api.summaries.groq import _Output


class Measurement(holdout.Row):
    dataset: Literal["holdout", "seed"]
    grade: holdout.Grade | None = None
    error: str | None = None
    review: str | None = None


def review(key: str, result: SummaryResult) -> str | None:
    """Post-hoc flags for manual review, kept separate from historical grades."""
    if key in {"deposit", "grant"} and "proof of income" in result.tags:
        return "unsupported income tag"
    if key == "sr_sale" and not re.search(
        r"\b(?:1[.,]2\s*m(?:illion)?|1[, .]?200[, .]?000)\b", result.summary, re.I
    ):
        return "check sale price"
    return None


class LocalSummarizer:
    def __init__(self, client: httpx.AsyncClient, model: str, prompt: str, port: int) -> None:
        self.client = client
        self.model = model
        self.prompt = prompt
        self.url = f"http://127.0.0.1:{port}/api/chat"

    async def summarize(self, content: str) -> SummaryResult:
        try:
            response = await self.client.post(
                self.url,
                json={
                    "model": self.model,
                    "stream": False,
                    "format": "json",
                    "options": {"temperature": 0, "num_ctx": 4096, "num_predict": 384},
                    "messages": [
                        {"role": "system", "content": self.prompt},
                        {"role": "user", "content": json.dumps({"document": content[:12000]})},
                    ],
                },
            )
            response.raise_for_status()
            output = _Output.model_validate_json(response.json()["message"]["content"])
        except httpx.HTTPStatusError as exc:
            raise SummaryUnavailable(f"HTTP {exc.response.status_code}") from exc
        except httpx.RequestError as exc:
            raise SummaryUnavailable("local inference unavailable") from exc
        except (ValueError, KeyError, TypeError) as exc:
            raise SummaryUnavailable("invalid output") from exc
        return SummaryResult(summary=output.summary, tags=output.tags, source="llm")


async def replay(client: httpx.AsyncClient, model: str, port: int = 11434) -> list[Measurement]:
    seeds = fictional_dataset().documents
    generators = {
        name: LocalSummarizer(client, model, prompt, port)
        for name, prompt in holdout.PROMPTS.items()
    }
    rows: list[Measurement] = []
    for cycle in (1, 2):
        for key, case in holdout.CASES.items():
            for prompt in generators if cycle == 1 else reversed(generators):
                rows.append(await measure(generators[prompt], key, prompt, cycle, case.document))
    for doc in seeds:
        rows.append(await measure(generators["current"], doc.key, "current", 1, doc.content))
    return rows


async def measure(
    generator: LocalSummarizer, key: str, prompt: str, cycle: int, content: str
) -> Measurement:
    case = holdout.CASES.get(key)
    start = perf_counter()
    error = None
    grade = None
    flag = None
    try:
        result = await generator.summarize(content)
    except SummaryUnavailable as exc:
        error = str(exc)
    else:
        flag = review(key, result)
        if case:
            grade = holdout.grade(case, result)
        elif key in {"jd_utility", "at_trust", "eb_rsu"}:
            grade = holdout.Grade(
                facts=all(check_facts(key, result.summary).values()),
                tags=all((check_tags(key, result.tags) or {}).values()),
                distractor=False,
            )
    return Measurement(
        dataset="holdout" if case else "seed",
        model=generator.model,
        prompt=prompt,
        key=key,
        round=cycle,
        elapsed_ms=round((perf_counter() - start) * 1000),
        grade=grade,
        error=error,
        review=flag,
    )


async def preload(client: httpx.AsyncClient, model: str, port: int) -> None:
    """Load weights without including startup in the per-document timings."""
    try:
        response = await client.post(
            f"http://127.0.0.1:{port}/api/chat",
            json={"model": model, "stream": False, "messages": []},
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise SummaryUnavailable(f"Check Ollama on port {port} and local model {model}.") from exc


async def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", choices=["nevis-qwen", "nevis-granite"])
    parser.add_argument("--port", type=int, default=11434)
    args = parser.parse_args()
    async with httpx.AsyncClient(trust_env=False, timeout=60) as client:
        try:
            await preload(client, args.model, args.port)
            rows = await replay(client, args.model, args.port)
        except (SummaryUnavailable, EvalError) as exc:
            print(exc, file=sys.stderr)
            return 1
    print(json.dumps([row.model_dump(exclude_none=True) for row in rows], indent=2))
    return int(any(row.error for row in rows))


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
