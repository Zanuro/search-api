"""RFC 9457 problem+json error bodies and the handlers that produce them (D-012)."""

import logging
from collections.abc import Mapping, Sequence
from http import HTTPStatus
from typing import cast

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict
from starlette.exceptions import HTTPException

from search_api.domain.errors import (
    ClientNotFound,
    DatabaseUnavailable,
    DocumentLimitReached,
    DocumentNotFound,
    DuplicateEmail,
    EmbeddingUnavailable,
)
from search_api.domain.paging import InvalidCursor
from search_api.uploads.extract import UploadError

PROBLEM_JSON = "application/problem+json"

logger = logging.getLogger(__name__)


class FieldError(BaseModel):
    field: str
    message: str


class Problem(BaseModel):
    model_config = ConfigDict(frozen=True)

    type: str = "about:blank"
    title: str
    status: int
    detail: str
    errors: list[FieldError] | None = None


# The fixed bodies the handlers send; /openapi.json shows these same objects (web/openapi.py).
BAD_BODY = Problem(
    title=HTTPStatus.BAD_REQUEST.phrase, status=400, detail="There was an error parsing the body"
)
BODY_TOO_LARGE = Problem(
    title=HTTPStatus.REQUEST_ENTITY_TOO_LARGE.phrase,
    status=413,
    detail="The JSON body exceeds 1 MiB.",
)
INVALID_REQUEST = Problem(
    title="Invalid request", status=422, detail="The request has invalid or missing fields."
)
CLIENT_NOT_FOUND = Problem(
    title="Client not found", status=404, detail="No client exists with this id."
)
DOCUMENT_NOT_FOUND = Problem(
    title="Document not found", status=404, detail="No document exists with this id."
)
DUPLICATE_EMAIL = Problem(
    title="Duplicate email", status=409, detail="A client with this email already exists."
)
DOCUMENT_LIMIT = Problem(
    title="Document limit reached",
    status=409,
    detail="This workspace stores at most its configured number of documents. "
    "Delete one to make room.",
)
RATE_LIMITED = Problem(  # `detail` names the budget and the wait; this is the documented example.
    title="Too many requests",
    status=429,
    detail="This API key has used its read budget for this minute. Retry in 42 s.",
)
DATABASE_UNAVAILABLE = Problem(
    title="Service unavailable",
    status=503,
    detail="The database is unavailable. Try again shortly.",
)
EMBEDDING_UNAVAILABLE = Problem(
    title="Service unavailable",
    status=503,
    detail="Document embeddings are unavailable. Try again shortly.",
)
INTERNAL_ERROR = Problem(
    title="Internal server error",
    status=500,
    detail="Something went wrong on our side. Try again later.",
)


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


async def _cursor_problem(_: Request, __: Exception) -> JSONResponse:
    error = FieldError(
        field="cursor", message="Invalid or stale cursor. Restart from the first page."
    )
    return problem_response(INVALID_REQUEST.model_copy(update={"errors": [error]}))


async def _validation_problem(_: Request, exc: Exception) -> JSONResponse:
    # Starlette routes only RequestValidationError here (see install_problem_handlers).
    validation_errors = cast(RequestValidationError, exc).errors()
    errors = [
        FieldError(field=_field_name(error["loc"], error["type"]), message=error["msg"])
        for error in validation_errors
    ]
    return problem_response(INVALID_REQUEST.model_copy(update={"errors": errors}))


async def _database_unavailable_problem(request: Request, exc: Exception) -> JSONResponse:
    logger.warning(
        "database unavailable during %s %s: %s",
        request.method,
        request.url.path,
        type(exc.__cause__).__name__ if exc.__cause__ else "unknown cause",
    )
    return problem_response(DATABASE_UNAVAILABLE)


async def _embedding_unavailable_problem(request: Request, exc: Exception) -> JSONResponse:
    logger.warning(
        "embeddings unavailable during %s: %s",
        request.method,
        type(exc.__cause__).__name__ if exc.__cause__ else "invalid output",
    )
    return problem_response(EMBEDDING_UNAVAILABLE)


async def _duplicate_email_problem(_: Request, __: Exception) -> JSONResponse:
    return problem_response(DUPLICATE_EMAIL)


async def _client_not_found_problem(_: Request, __: Exception) -> JSONResponse:
    return problem_response(CLIENT_NOT_FOUND)


async def _document_limit_problem(_: Request, __: Exception) -> JSONResponse:
    return problem_response(DOCUMENT_LIMIT)


async def _document_not_found_problem(_: Request, __: Exception) -> JSONResponse:
    return problem_response(DOCUMENT_NOT_FOUND)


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
    return problem_response(INTERNAL_ERROR)


async def _upload_problem(_: Request, exc: Exception) -> JSONResponse:
    error = cast(UploadError, exc)
    fields = [FieldError(field="file", message=str(error))] if error.status == 422 else None
    return problem_response(
        Problem(
            status=error.status,
            title=HTTPStatus(error.status).phrase,
            detail=str(error),
            errors=fields,
        )
    )


def install_problem_handlers(app: FastAPI) -> None:
    app.add_exception_handler(UploadError, _upload_problem)
    app.add_exception_handler(InvalidCursor, _cursor_problem)
    app.add_exception_handler(HTTPException, _http_exception_problem)
    app.add_exception_handler(RequestValidationError, _validation_problem)
    app.add_exception_handler(DatabaseUnavailable, _database_unavailable_problem)
    app.add_exception_handler(EmbeddingUnavailable, _embedding_unavailable_problem)
    app.add_exception_handler(DuplicateEmail, _duplicate_email_problem)
    app.add_exception_handler(ClientNotFound, _client_not_found_problem)
    app.add_exception_handler(DocumentNotFound, _document_not_found_problem)
    app.add_exception_handler(DocumentLimitReached, _document_limit_problem)
    # `Exception` is served by Starlette's outermost middleware: it answers with this handler's
    # response, then re-raises so the server logs it too.
    app.add_exception_handler(Exception, _unexpected_error_problem)
