import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import httpx
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.clients.pipefy import PipefyClient
from app.error_handlers import register_error_handlers
from app.routes import people, pipe
from app.services.person_service import PersonService
from app.settings import get_settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Gerencia o ciclo de vida do cliente HTTP e do PersonService compartilhado."""
    settings = get_settings()
    async with httpx.AsyncClient(timeout=settings.pipefy_timeout_seconds) as http_client:
        pipefy_client = PipefyClient(
            http_client=http_client,
            api_url=settings.pipefy_api_url,
            token=settings.pipefy_token.get_secret_value(),
        )
        app.state.person_service = PersonService(
            client=pipefy_client,
            pipe_id=settings.pipefy_pipe_id,
            cache_ttl_seconds=settings.pipefy_cache_ttl_seconds,
        )
        yield


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Pipefy Integration API",
        description=(
            "API REST em Python (FastAPI) integrada à API GraphQL do Pipefy "
            "para cadastro, movimentação de fases e exclusão de Pessoas."
        ),
        version="1.0.0",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=False,
        allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=["*"],
    )
    register_error_handlers(app)
    app.include_router(pipe.router)
    app.include_router(people.router)
    return app


app = create_app()
