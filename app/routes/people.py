from typing import Annotated

from fastapi import APIRouter, Body, Query, Response, status

from app.dependencies import PersonServiceDep
from app.schemas.person import (
    MovePhaseRequest,
    MovePhaseResponse,
    PersonCreate,
    PersonResponse,
)

router = APIRouter(prefix="/pessoas", tags=["Pessoas"])


@router.post(
    "",
    response_model=PersonResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Cria um card de Pessoa no Pipefy",
)
async def create_person(
    payload: PersonCreate,
    service: PersonServiceDep,
) -> PersonResponse:
    return await service.create_person(payload)


@router.get(
    "",
    response_model=list[PersonResponse],
    summary="Lista os cards de Pessoas cadastrados no Pipe",
)
async def list_persons(
    service: PersonServiceDep,
    fase: Annotated[
        str | None,
        Query(
            description="Filtro opcional por nome ou ID da fase (ex: 'Fazendo' ou 'Concluído').",
        ),
    ] = None,
) -> list[PersonResponse]:
    return await service.list_persons(phase_filter=fase)


@router.get(
    "/{card_id}",
    response_model=PersonResponse,
    summary="Consulta os detalhes e fase atual de um card de Pessoa",
)
async def get_person(
    card_id: str,
    service: PersonServiceDep,
) -> PersonResponse:
    return await service.get_person(card_id)


@router.patch(
    "/{card_id}/fase",
    response_model=MovePhaseResponse,
    summary="Avança ou altera a fase do card (informa ao atingir a fase final)",
)
async def move_person_phase(
    card_id: str,
    service: PersonServiceDep,
    payload: Annotated[MovePhaseRequest | None, Body()] = None,
) -> MovePhaseResponse:
    destination = payload.destino if payload else None
    return await service.move_phase(card_id, destination=destination)


@router.delete(
    "/{card_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deleta um card de Pessoa pelo ID",
)
async def delete_person(
    card_id: str,
    service: PersonServiceDep,
) -> Response:
    await service.delete_person(card_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
