"""Authenticated multipart transfers, publication status and lease recovery."""

import asyncio
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Form, Response, UploadFile
from fastapi.responses import JSONResponse
from pydantic import JsonValue, SecretStr

from search_api.documents.chunker import chunk
from search_api.documents.service import DocumentService
from search_api.domain.documents import Document
from search_api.domain.errors import DocumentNotFound
from search_api.uploads.extract import (
    MAX_BYTES,
    PART_BYTES,
    TOO_LARGE,
    UploadError,
    extract,
    file_type,
)
from search_api.uploads.jobs import Job, Progress, Worker, conflict
from search_api.web.auth import data_router
from search_api.web.openapi import (
    DOCUMENT_EXAMPLE,
    INVALID_REQUEST_EXAMPLE,
    problem_responses,
    success_response,
)
from search_api.web.problems import (
    BAD_BODY,
    CLIENT_NOT_FOUND,
    DATABASE_UNAVAILABLE,
    DOCUMENT_LIMIT,
    DOCUMENT_NOT_FOUND,
    INTERNAL_ERROR,
    Problem,
)

_PROGRESS: dict[str, JsonValue] = {
    "id": DOCUMENT_EXAMPLE["id"],
    "status": "pending",
    "completed": 0,
    "total": 47,
}


def build_upload_router(
    service: DocumentService, worker: Worker, api_keys: tuple[SecretStr, ...]
) -> APIRouter:
    router = data_router("documents", api_keys)
    store = worker.store
    parsers = asyncio.Semaphore(2)

    @router.post(
        "/clients/{client_id}/documents/upload",
        status_code=201,
        response_model=Document,
        summary="Import a PDF, DOCX or UTF-8 TXT file",
        responses={
            **success_response(201, "Created and searchable.", DOCUMENT_EXAMPLE),
            202: {
                "model": Progress,
                "description": "Part accepted or queued. Poll Location when pending.",
                "content": {"application/json": {"example": _PROGRESS}},
            },
            **problem_responses(
                BAD_BODY,
                CLIENT_NOT_FOUND,
                DOCUMENT_LIMIT,
                Problem(status=413, title="File too large", detail=TOO_LARGE),
                Problem(status=415, title="Unsupported file", detail="Use PDF, DOCX or TXT."),
                INVALID_REQUEST_EXAMPLE,
                INTERNAL_ERROR,
                DATABASE_UNAVAILABLE,
            ),
        },
    )
    async def upload(
        client_id: str,
        file: UploadFile,
        response: Response,
        background: BackgroundTasks,
        title: Annotated[str | None, Form(max_length=300)] = None,
        part: Annotated[int, Form(ge=1, le=7)] = 1,
        parts: Annotated[int, Form(ge=1, le=7)] = 1,
        upload_id: Annotated[UUID | None, Form()] = None,
    ) -> Document | JSONResponse:
        """For files up to 4 MiB send just file and an optional title. For up to 25 MiB
        send sequential 4 MiB parts (last can be shorter), numbered from 1, with the
        same filename and parts count. Use the first response id as upload_id on later
        parts. The final part supplies the optional title. No OCR. Only text is kept.
        Hosted generation can send extracted text to Groq. Use fictional data only."""
        owner = await service.check_capacity(client_id)
        name = file.filename or ""
        if len(name) > 300 or "\x00" in name:
            raise UploadError(422, "Use a filename of at most 300 characters.")
        file_type(name)
        raw = await file.read(PART_BYTES + 1)
        if (
            len(raw) > PART_BYTES
            or (parts - 1) * PART_BYTES + (len(raw) if part == parts else 1) > MAX_BYTES
        ):
            raise UploadError(413, "Use 4 MiB parts and a file of at most 25 MiB.")
        if (
            part > parts
            or (part == 1) != (upload_id is None)
            or (part < parts and len(raw) != PART_BYTES)
        ):
            raise conflict()
        if parts > 1:
            staged = await store.part(owner, upload_id, part, parts, name, raw)
            if isinstance(staged, UUID):
                progress = Progress(id=staged, status="receiving", completed=part, total=parts)
                return JSONResponse(progress.model_dump(mode="json"), status_code=202)
            raw = staged
        async with parsers:
            doc, large = await asyncio.to_thread(extract, name, title, raw)
        if not large:
            created = await service.create(client_id, doc)
            response.headers["Location"] = f"/documents/{created.id}"
            return created
        job = Job.new(owner, doc.title, doc.content, pdf_page_starts=doc.pdf_page_starts)
        await store.enqueue(job)
        background.add_task(worker.run, job.id)
        return JSONResponse(
            job.progress().model_dump(mode="json"),
            status_code=202,
            headers={"Location": f"/documents/{job.id}/status", "Retry-After": "2"},
            background=background,
        )

    @router.get(
        "/documents/{document_id}/status",
        summary="Check import progress",
        responses={
            **success_response(200, "Completed passages and total until ready.", _PROGRESS),
            **problem_responses(DOCUMENT_NOT_FOUND, INTERNAL_ERROR, DATABASE_UNAVAILABLE),
        },
    )
    async def status(document_id: str, background: BackgroundTasks, response: Response) -> Progress:
        try:
            key = UUID(document_id)
        except ValueError as exc:
            raise DocumentNotFound from exc
        response.headers["Cache-Control"] = "no-store"
        progress = await store.status(key)
        if progress is None:
            doc = await service.get(document_id)
            total = len(chunk(doc.title, doc.content))
            return Progress(id=key, status="ready", completed=total, total=total)
        if progress.status == "pending":
            background.add_task(worker.run, key)
        return progress

    return router
