from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from app.exceptions import (
    AppError,
    CardAlreadyInFinalPhaseError,
    CardNotFoundError,
    CityNotFoundError,
    InvalidPhaseError,
    PipefyAuthError,
    PipefyUpstreamError,
)

_EXCEPTION_STATUS_MAP: list[tuple[type[AppError], int, str]] = [
    (CardNotFoundError, status.HTTP_404_NOT_FOUND, "card_not_found"),
    (CityNotFoundError, status.HTTP_422_UNPROCESSABLE_CONTENT, "city_not_found"),
    (InvalidPhaseError, status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_phase"),
    (CardAlreadyInFinalPhaseError, status.HTTP_409_CONFLICT, "card_already_in_final_phase"),
    (PipefyAuthError, status.HTTP_502_BAD_GATEWAY, "pipefy_auth_error"),
    (PipefyUpstreamError, status.HTTP_502_BAD_GATEWAY, "pipefy_upstream_error"),
]


def register_error_handlers(app: FastAPI) -> None:
    """Registra o mapeamento centralizado de exceções de domínio para respostas HTTP."""

    for exc_type, http_status, error_code in _EXCEPTION_STATUS_MAP:

        def _make_handler(status_code: int, code: str):
            async def _handler(_: Request, exc: AppError) -> JSONResponse:
                content: dict = {"error": code, "detail": exc.message}
                if exc.details:
                    content["details"] = exc.details
                return JSONResponse(status_code=status_code, content=content)

            return _handler

        app.add_exception_handler(exc_type, _make_handler(http_status, error_code))
