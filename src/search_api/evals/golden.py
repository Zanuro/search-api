"""The golden dataset (`evals/datasets/search_golden.json`) as typed models: seed data + queries."""

from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, ValidationError, model_validator

from search_api.seed import SeedDataset

# Which result type a query is about; `any` queries count towards MRR only (D-034).
QueryKind = Literal["client", "document", "any"]

ExpectationName = Literal[
    "expect_top", "expect_any_top3", "expect_any_top5", "expect_top3_include", "expect_empty"
]
# The expectations that list fixture keys, in report order.
KEYED_EXPECTATIONS: tuple[ExpectationName, ...] = (
    "expect_top",
    "expect_any_top3",
    "expect_any_top5",
    "expect_top3_include",
)


class EvalError(Exception):
    """The eval cannot run or report; the message says why (dataset, database, API or output)."""


class GoldenQuery(BaseModel):
    """One golden query and what its results must look like (fixture keys, not ids)."""

    # A misspelt expectation must fail loudly, not be ignored and pass.
    model_config = ConfigDict(extra="forbid")

    id: str
    q: str
    kind: QueryKind
    note: str | None = None
    expect_top: list[str] = []
    expect_any_top3: list[str] = []
    expect_any_top5: list[str] = []
    expect_top3_include: list[str] = []
    expect_empty: bool = False

    @model_validator(mode="after")
    def _has_one_kind_of_expectation(self) -> Self:
        keyed = any(self.expected(name) for name in KEYED_EXPECTATIONS)
        if self.expect_empty and keyed:
            raise ValueError(f"query {self.id}: expect_empty excludes other expectations")
        if not self.expect_empty and not keyed:
            raise ValueError(f"query {self.id}: needs at least one expectation")
        return self

    def expected(self, name: ExpectationName) -> list[str]:
        """The keys an expectation lists (`expect_empty` lists none)."""
        return [] if name == "expect_empty" else getattr(self, name)

    @property
    def relevant(self) -> list[str]:
        """Every key any expectation names, in first-mention order: the relevant set."""
        keys = [key for name in KEYED_EXPECTATIONS for key in self.expected(name)]
        return list(dict.fromkeys(keys))


class EvalDataset(SeedDataset):
    """The seed data plus the golden queries; every key a query names is a seeded fixture."""

    version: int
    queries: list[GoldenQuery]

    @model_validator(mode="after")
    def _queries_are_scorable(self) -> Self:
        known = {item.key for item in [*self.clients, *self.documents]}
        seen: set[str] = set()
        for query in self.queries:
            if query.id in seen:
                raise ValueError(f"duplicate query id {query.id}")
            seen.add(query.id)
            unknown = [key for key in query.relevant if key not in known]
            if unknown:
                raise ValueError(f"query {query.id} names unknown key {', '.join(unknown)}")
        return self


def load_eval_dataset(path: Path) -> EvalDataset:
    try:
        return EvalDataset.model_validate_json(path.read_bytes())
    except FileNotFoundError as exc:
        raise EvalError(f"dataset not found: {path}") from exc
    except OSError as exc:
        raise EvalError(f"cannot read dataset {path}: {exc.strerror}") from exc
    except ValidationError as exc:
        reasons = "; ".join(f"{_location(error['loc'])}{error['msg']}" for error in exc.errors())
        raise EvalError(f"invalid dataset {path}: {reasons}") from exc


def _location(loc: tuple[int | str, ...]) -> str:
    return f"{'.'.join(str(part) for part in loc)}: " if loc else ""
