from datetime import date, datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.schemas.validators import validate_and_format_cpf


class GenderEnum(StrEnum):
    """Opções exatas do campo 'sexo' (radio_vertical) no formulário inicial do Pipefy."""

    MASCULINO = "Masculino"
    FEMININO = "Feminino"
    PREFERE_NAO_RESPONDER = "Prefere não responder"


class HobbyEnum(StrEnum):
    """Opções exatas do campo 'hobbies' (checklist_vertical) no formulário inicial do Pipefy."""

    TEATRO = "Teatro"
    MUSICA = "Música"
    CINEMA = "Cinema"
    ESPORTES = "Esportes"
    LEITURA = "Leitura"
    VIAGEM = "Viagem"
    ARTES = "Artes"


class PersonCreate(BaseModel):
    """Payload de entrada para criação de um card de Pessoa no Pipefy."""

    nome: str = Field(..., min_length=2, max_length=150, examples=["Maria Silva"])
    cidade: str = Field(
        ...,
        min_length=1,
        description="Nome da cidade (ex: Fortaleza) ou ID do registro na tabela Cidade do Pipefy.",
        examples=["Fortaleza"],
    )
    cpf: str | None = Field(
        default=None,
        description="CPF com ou sem pontuação (validado e formatado automaticamente).",
        examples=["52998224725"],
    )
    data_de_nascimento: date | None = Field(default=None, examples=["1998-05-20"])
    telefone: str | None = Field(default=None, max_length=30, examples=["85999999999"])
    data_envio: datetime | None = Field(
        default=None,
        description="Data/hora de envio. Se omitida, preenchida automaticamente pela API.",
    )
    sexo: GenderEnum | None = Field(default=None, examples=[GenderEnum.FEMININO])
    hobbies: list[HobbyEnum] | None = Field(
        default=None,
        examples=[[HobbyEnum.LEITURA, HobbyEnum.CINEMA]],
    )

    @field_validator("nome", "cidade")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("O campo não pode conter apenas espaços.")
        return cleaned

    @field_validator("cpf")
    @classmethod
    def check_cpf(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        return validate_and_format_cpf(value)

    @field_validator("hobbies")
    @classmethod
    def deduplicate_hobbies(cls, value: list[HobbyEnum] | None) -> list[HobbyEnum] | None:
        if value is None:
            return None
        return list(dict.fromkeys(value))


class MovePhaseRequest(BaseModel):
    """Payload opcional para movimentação de fase. Se omitido, avança para a próxima fase."""

    destino: str | None = Field(
        default=None,
        description="Nome ou ID da fase de destino. Omita para avançar automaticamente.",
        examples=["Fazendo"],
    )

    @field_validator("destino")
    @classmethod
    def strip_destino(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None


class PhaseResponse(BaseModel):
    id: str
    nome: str
    fase_final: bool


class PersonResponse(BaseModel):
    id: str
    titulo: str
    url: str | None = None
    criado_em: str | None = None
    fase: PhaseResponse
    campos: dict[str, Any] = Field(default_factory=dict)


class MovePhaseResponse(BaseModel):
    id: str
    titulo: str
    url: str | None = None
    fase_anterior: PhaseResponse
    fase_atual: PhaseResponse
    chegou_fase_final: bool
    mensagem: str


class CityResponse(BaseModel):
    id: str
    nome: str


class FormFieldResponse(BaseModel):
    id: str
    label: str
    tipo: str
    obrigatorio: bool
    opcoes: list[str] = Field(default_factory=list)


class PipeStructureResponse(BaseModel):
    id: str
    nome: str
    tabela_cidades_id: str | None = None
    fases: list[PhaseResponse]
    campos_formulario: list[FormFieldResponse]


class ErrorResponse(BaseModel):
    error: str = Field(..., examples=["card_not_found"])
    detail: str = Field(..., examples=["Card '123456' não encontrado."])
    details: dict[str, Any] | None = Field(default=None)
