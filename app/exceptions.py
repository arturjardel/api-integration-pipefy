class AppError(Exception):
    """Erro base de domínio da aplicação."""

    def __init__(self, message: str, *, details: dict | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class PipefyAuthError(AppError):
    """Token inválido, expirado ou sem permissão no Pipefy."""


class PipefyUpstreamError(AppError):
    """Falha de comunicação ou erro inesperado retornado pela API do Pipefy."""


class CardNotFoundError(AppError):
    """Card não encontrado ou não pertence ao Pipe configurado."""


class CityNotFoundError(AppError):
    """Cidade informada não encontrada na tabela conectada do Pipefy."""


class InvalidPhaseError(AppError):
    """Fase de destino informada não existe no Pipe configurado."""


class CardAlreadyInFinalPhaseError(AppError):
    """Tentativa de avançar um card que já está na fase final."""
