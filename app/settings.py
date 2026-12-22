from functools import lru_cache

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Configurações da aplicação carregadas a partir de variáveis de ambiente / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    pipefy_token: SecretStr = Field(..., description="Token Bearer da API do Pipefy")
    pipefy_pipe_id: str = Field(..., min_length=1, description="ID do Pipe alvo no Pipefy")
    pipefy_api_url: str = Field(..., min_length=1, description="Endpoint GraphQL do Pipefy")
    pipefy_timeout_seconds: float = Field(..., gt=0, description="Timeout HTTP em segundos")
    pipefy_cache_ttl_seconds: int = Field(..., ge=0, description="TTL do cache em segundos")
    cors_allow_origins: str = Field(
        ...,
        min_length=1,
        description="Origens permitidas no CORS separadas por vírgula (ex: * ou URLs)",
    )

    @property
    def cors_origins_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_allow_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
