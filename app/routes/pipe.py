from fastapi import APIRouter

from app.dependencies import PersonServiceDep
from app.schemas.person import CityResponse, PipeStructureResponse

router = APIRouter(tags=["Pipefy & Saúde"])


@router.get("/health", summary="Verifica se a API está no ar")
async def health_check() -> dict[str, str]:
    return {"status": "ok"}


@router.get(
    "/pipe/estrutura",
    response_model=PipeStructureResponse,
    summary="Consulta fases e campos descobertos no Pipe do Pipefy",
)
async def get_pipe_structure(service: PersonServiceDep) -> PipeStructureResponse:
    return await service.get_pipe_structure()


@router.get(
    "/cidades",
    response_model=list[CityResponse],
    summary="Lista as cidades disponíveis na tabela conectada do Pipefy",
)
async def list_cities(service: PersonServiceDep) -> list[CityResponse]:
    return await service.list_cities()
