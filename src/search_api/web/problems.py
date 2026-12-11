"""RFC 9457 problem+json error bodies and the handlers that produce them (D-012)."""

import logging
from collections.abc import Sequence
from typing import cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel

from search_api.domain.errors import DatabaseUnavailable

PROBLEM_JSON = "application/problem+json"

logger = logging.getLogger(__name__)


class FieldError(BaseModel):
    field: str
    message: str


class Problem(BaseModel):
    type: str = "about:blank"
    title: str
    status: int
    detail: str
    errors: list[FieldError] | None = None


def problem_response(problem: Problem) -> JSONResponse:
    return JSONResponse(
        problem.model_dump(exclude_none=True),
        status_code=problem.status,
        media_type=PROBLEM_JSON,
    )


def _field_name(location: Sequence[str | int], error_type: str) -> str:
    """`("body", "social_links", 0)` → `social_links.0`; an unparseable body → `body`."""
    if error_type == "json_invalid" or len(location) < 2:
        return "body"
    return ".".join(str(part) for part in location[1:])


async def _validation_problem(_: Request, exc: Exception) -> JSONResponse:
    # Starlette routes only RequestValidationError here (see install_problem_handlers).
    validation_errors = cast(RequestValidationError, exc).errors()
    errors = [
        FieldError(field=_field_name(error["loc"], error["type"]), message=error["msg"])
        for error in validation_errors
    ]
    return problem_response(
        Problem(
            title="Invalid request",
            status=422,
            detail="The request has invalid or missing fields.",
            errors=errors,
        )
    )


async def _database_unavailable_problem(request: Request, exc: Exception) -> JSONResponse:
    logger.warning(
        "database unavailable during %s %s: %s",
        request.method,
        request.url.path,
        type(exc.__cause__).__name__ if exc.__cause__ else "unknown cause",
    )
    return problem_response(
        Problem(
            title="Service unavailable",
            status=503,
            detail="The database is unavailable. Try again shortly.",
        )
    )


def install_problem_handlers(app: FastAPI) -> None:
    app.add_exception_handler(RequestValidationError, _validation_problem)
    app.add_exception_handler(DatabaseUnavailable, _database_unavailable_problem)
