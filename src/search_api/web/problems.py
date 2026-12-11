"""RFC 9457 problem+json error bodies and the handlers that produce them (D-012)."""

import logging
from collections.abc import Mapping, Sequence
from http import HTTPStatus
from typing import cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from search_api.domain.errors import (
    ClientNotFound,
    DatabaseUnavailable,
    DocumentNotFound,
    DuplicateEmail,
)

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


def problem_response(problem: Problem, headers: Mapping[str, str] | None = None) -> JSONResponse:
    return JSONResponse(
        problem.model_dump(exclude_none=True),
        status_code=problem.status,
        media_type=PROBLEM_JSON,
        headers=headers,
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


async def _duplicate_email_problem(_: Request, __: Exception) -> JSONResponse:
    return problem_response(
        Problem(
            title="Duplicate email",
            status=409,
            detail="A client with this email already exists.",
        )
    )


async def _client_not_found_problem(_: Request, __: Exception) -> JSONResponse:
    return problem_response(
        Problem(title="Client not found", status=404, detail="No client exists with this id.")
    )


async def _document_not_found_problem(_: Request, __: Exception) -> JSONResponse:
    return problem_response(
        Problem(title="Document not found", status=404, detail="No document exists with this id.")
    )


async def _http_exception_problem(_: Request, exc: Exception) -> JSONResponse:
    # The framework's own errors (unknown route, wrong method), reshaped; headers such as
    # `Allow` on a 405 are kept.
    http_exc = cast(HTTPException, exc)
    return problem_response(
        Problem(
            title=HTTPStatus(http_exc.status_code).phrase,
            status=http_exc.status_code,
            detail=str(http_exc.detail),
        ),
        headers=http_exc.headers,
    )


async def _unexpected_error_problem(request: Request, exc: Exception) -> JSONResponse:
    # The client gets a generic body. The traceback goes to the server log only: Starlette
    # re-raises after this response and uvicorn logs it, so it is not repeated here.
    logger.error("unexpected %s during %s %s", type(exc).__name__, request.method, request.url.path)
    return problem_response(
        Problem(
            title="Internal server error",
            status=500,
            detail="Something went wrong on our side. Try again later.",
        )
    )


def install_problem_handlers(app: FastAPI) -> None:
    app.add_exception_handler(HTTPException, _http_exception_problem)
    app.add_exception_handler(RequestValidationError, _validation_problem)
    app.add_exception_handler(DatabaseUnavailable, _database_unavailable_problem)
    app.add_exception_handler(DuplicateEmail, _duplicate_email_problem)
    app.add_exception_handler(ClientNotFound, _client_not_found_problem)
    app.add_exception_handler(DocumentNotFound, _document_not_found_problem)
    # `Exception` is served by Starlette's outermost middleware: it answers with this handler's
    # response, then re-raises so the server logs it too.
    app.add_exception_handler(Exception, _unexpected_error_problem)
