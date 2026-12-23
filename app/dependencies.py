from typing import Annotated

import httpx
from fastapi import Depends, Request

from app.clients.pipefy import PipefyClient
from app.services.person_service import PersonService
from app.settings import get_settings


def get_person_service(request: Request) -> PersonService:
    """Obtém o PersonService do app.state (com fallback seguro para ambientes serverless)."""
    if not hasattr(request.app.state, "person_service"):
        settings = get_settings()
        http_client = httpx.AsyncClient(timeout=settings.pipefy_timeout_seconds)
        pipefy_client = PipefyClient(
            http_client=http_client,
            api_url=settings.pipefy_api_url,
            token=settings.pipefy_token.get_secret_value(),
        )
        request.app.state.person_service = PersonService(
            client=pipefy_client,
            pipe_id=settings.pipefy_pipe_id,
            cache_ttl_seconds=settings.pipefy_cache_ttl_seconds,
        )
    return request.app.state.person_service


PersonServiceDep = Annotated[PersonService, Depends(get_person_service)]
