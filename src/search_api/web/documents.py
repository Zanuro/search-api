"""Document endpoints. No business logic: validate, call the service, shape the response."""

from fastapi import APIRouter, Response, status

from search_api.documents.service import DocumentService
from search_api.domain.documents import Document, DocumentCreate


def build_documents_router(service: DocumentService) -> APIRouter:
    router = APIRouter(tags=["documents"])

    # Ids are `str`, not `UUID`: a malformed id is a 404 (no such resource), not a 422.
    @router.post(
        "/clients/{client_id}/documents",
        status_code=status.HTTP_201_CREATED,
        response_model=Document,
    )
    async def create_document(client_id: str, body: DocumentCreate, response: Response) -> Document:
        document = await service.create(client_id, body)
        response.headers["Location"] = f"/documents/{document.id}"
        return document

    @router.get("/documents/{document_id}", response_model=Document)
    async def get_document(document_id: str) -> Document:
        return await service.get(document_id)

    @router.get("/clients/{client_id}/documents", response_model=list[Document])
    async def list_client_documents(client_id: str) -> list[Document]:
        return await service.list_for_client(client_id)

    return router
