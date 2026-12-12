"""Summarization port. Only document text crosses this boundary."""

from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, Field, StringConstraints

SummarySource = Literal["extractive", "llm"]
SummaryText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=600)]
Tag = Annotated[
    str, StringConstraints(strip_whitespace=True, to_lower=True, min_length=1, max_length=40)
]
Tags = Annotated[list[Tag], Field(max_length=8)]


class SummaryResult(BaseModel):
    summary: SummaryText
    source: SummarySource
    tags: Tags


class Summarizer(Protocol):
    async def summarize(self, content: str) -> SummaryResult: ...


class SummaryUnavailable(Exception):
    """The primary could not produce a summary. Only supply safe diagnostic labels."""
