"""Client endpoints. No business logic: validate, call the service, shape the response."""

from fastapi import APIRouter, Response, status

from search_api.clients.service import ClientService
from search_api.domain.clients import Client, ClientCreate


def build_clients_router(service: ClientService) -> APIRouter:
    router = APIRouter(tags=["clients"])

    @router.post("/clients", status_code=status.HTTP_201_CREATED, response_model=Client)
    async def create_client(body: ClientCreate, response: Response) -> Client:
        client = await service.create(body)
        response.headers["Location"] = f"/clients/{client.id}"
        return client

    return router
