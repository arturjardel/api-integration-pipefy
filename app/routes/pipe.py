from fastapi import APIRouter

from app.dependencies import PersonServiceDep
from app.schemas.person import CityResponse, ErrorResponse, PipeStructureResponse

router = APIRouter(tags=["Pipefy & Saúde"])

_UPSTREAM_RESPONSE = {
    502: {
        "model": ErrorResponse,
        "description": "Falha de autenticação ou comunicação com o Pipefy",
    },
}


@router.get("/health", summary="Verifica se a API está no ar")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get(
    "/pipe/estrutura",
    response_model=PipeStructureResponse,
    responses=_UPSTREAM_RESPONSE,
    summary="Consulta fases e campos descobertos no Pipe do Pipefy",
)
async def get_pipe_structure(service: PersonServiceDep) -> PipeStructureResponse:
    return await service.get_pipe_structure()


@router.get(
    "/cidades",
    response_model=list[CityResponse],
    responses=_UPSTREAM_RESPONSE,
    summary="Lista as cidades disponíveis na tabela conectada do Pipefy",
)
async def list_cities(service: PersonServiceDep) -> list[CityResponse]:
    return await service.list_cities()
