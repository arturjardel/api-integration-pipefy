import logging
import time
from datetime import UTC, datetime
from typing import Any, Protocol

from app.exceptions import (
    CardAlreadyInFinalPhaseError,
    CardNotFoundError,
    CityNotFoundError,
    InvalidPhaseError,
    PipefyUpstreamError,
)
from app.schemas.person import (
    CityResponse,
    FormFieldResponse,
    MovePhaseResponse,
    PersonCreate,
    PersonResponse,
    PhaseResponse,
    PipeStructureResponse,
)
from app.schemas.validators import normalize_text

logger = logging.getLogger(__name__)


class PipefyGateway(Protocol):
    """Contrato esperado do cliente Pipefy (facilita injeção de fakes nos testes)."""

    async def get_pipe_metadata(self, pipe_id: str) -> dict[str, Any]: ...
    async def get_table_records(self, table_id: str) -> list[dict[str, str]]: ...
    async def get_card(self, card_id: str) -> dict[str, Any] | None: ...
    async def list_pipe_cards(self, pipe_id: str) -> list[dict[str, Any]]: ...
    async def create_card(
        self,
        *,
        pipe_id: str,
        fields_attributes: list[dict[str, Any]],
        title: str | None = None,
    ) -> dict[str, Any]: ...
    async def move_card_to_phase(
        self,
        *,
        card_id: str,
        destination_phase_id: str,
    ) -> dict[str, Any]: ...
    async def delete_card(self, card_id: str) -> bool: ...


class PersonService:
    """Camada de regras de negócio para gestão de Pessoas integradas ao Pipefy."""

    def __init__(
        self,
        *,
        client: PipefyGateway,
        pipe_id: str,
        cache_ttl_seconds: int = 60,
    ) -> None:
        self._client = client
        self._pipe_id = str(pipe_id)
        self._cache_ttl = cache_ttl_seconds

        self._pipe_meta_cache: tuple[float, dict[str, Any]] | None = None
        self._cities_cache: tuple[float, list[dict[str, str]]] | None = None

    def _is_cache_valid(self, cached_at: float) -> bool:
        return self._cache_ttl > 0 and (time.monotonic() - cached_at) < self._cache_ttl

    async def _get_pipe_metadata(self) -> dict[str, Any]:
        if self._pipe_meta_cache and self._is_cache_valid(self._pipe_meta_cache[0]):
            return self._pipe_meta_cache[1]

        meta = await self._client.get_pipe_metadata(self._pipe_id)
        self._pipe_meta_cache = (time.monotonic(), meta)
        return meta

    def _extract_city_table_id(self, meta: dict[str, Any]) -> str:
        for field in meta.get("start_form_fields") or []:
            if field.get("id") == "cidade":
                repo = field.get("connected_repo") or {}
                if table_id := repo.get("id"):
                    return str(table_id)
        raise PipefyUpstreamError(
            "Não foi possível identificar a tabela conectada ao campo 'cidade' no Pipefy."
        )

    async def _get_cities_raw(self) -> list[dict[str, str]]:
        if self._cities_cache and self._is_cache_valid(self._cities_cache[0]):
            return self._cities_cache[1]

        meta = await self._get_pipe_metadata()
        table_id = self._extract_city_table_id(meta)
        records = await self._client.get_table_records(table_id)
        self._cities_cache = (time.monotonic(), records)
        return records

    async def _resolve_city_id(self, city_input: str) -> str:
        records = await self._get_cities_raw()
        cleaned = city_input.strip()
        normalized_input = normalize_text(cleaned)

        for record in records:
            if record["id"] == cleaned or normalize_text(record["title"]) == normalized_input:
                return record["id"]

        valid_names = sorted({r["title"] for r in records if r.get("title")})
        raise CityNotFoundError(
            f"Cidade '{city_input}' não encontrada na base do Pipefy.",
            details={"cidades_validas": valid_names},
        )

    @staticmethod
    def _to_phase_response(phase_data: dict[str, Any]) -> PhaseResponse:
        return PhaseResponse(
            id=str(phase_data["id"]),
            nome=str(phase_data["name"]),
            fase_final=bool(phase_data.get("done", False)),
        )

    @classmethod
    def _to_person_response(cls, card_data: dict[str, Any]) -> PersonResponse:
        fields_map: dict[str, Any] = {}
        for item in card_data.get("fields") or []:
            field_info = item.get("field") or {}
            field_id = field_info.get("id")
            if field_id:
                fields_map[str(field_id)] = item.get("value")

        return PersonResponse(
            id=str(card_data["id"]),
            titulo=str(card_data.get("title") or ""),
            url=card_data.get("url"),
            criado_em=card_data.get("created_at"),
            fase=cls._to_phase_response(card_data["current_phase"]),
            campos=fields_map,
        )

    async def _get_owned_card(self, card_id: str) -> dict[str, Any]:
        card = await self._client.get_card(card_id)
        if not card:
            raise CardNotFoundError(f"Card '{card_id}' não encontrado.")

        card_pipe_id = str((card.get("pipe") or {}).get("id") or "")
        if card_pipe_id != self._pipe_id:
            logger.warning(
                "Acesso bloqueado ao card %s (pertence ao pipe %s, esperado %s)",
                card_id,
                card_pipe_id,
                self._pipe_id,
            )
            raise CardNotFoundError(f"Card '{card_id}' não encontrado neste pipe.")

        return card

    async def get_pipe_structure(self) -> PipeStructureResponse:
        meta = await self._get_pipe_metadata()
        table_id: str | None = None
        for field in meta.get("start_form_fields") or []:
            if field.get("id") == "cidade":
                table_id = (field.get("connected_repo") or {}).get("id")

        phases = [self._to_phase_response(p) for p in meta.get("phases") or []]
        form_fields = [
            FormFieldResponse(
                id=str(f["id"]),
                label=str(f.get("label") or f["id"]),
                tipo=str(f.get("type") or ""),
                obrigatorio=bool(f.get("required", False)),
                opcoes=list(f.get("options") or []),
            )
            for f in meta.get("start_form_fields") or []
        ]
        return PipeStructureResponse(
            id=str(meta["id"]),
            nome=str(meta["name"]),
            tabela_cidades_id=str(table_id) if table_id else None,
            fases=phases,
            campos_formulario=form_fields,
        )

    async def list_cities(self) -> list[CityResponse]:
        records = await self._get_cities_raw()
        return [CityResponse(id=r["id"], nome=r["title"]) for r in records]

    async def create_person(self, payload: PersonCreate) -> PersonResponse:
        city_id = await self._resolve_city_id(payload.cidade)
        sent_at = payload.data_envio or datetime.now(UTC)

        fields_attributes: list[dict[str, Any]] = [
            {"field_id": "nome", "field_value": payload.nome},
            {"field_id": "cidade", "field_value": [city_id]},
            {"field_id": "data", "field_value": sent_at.isoformat()},
        ]

        if payload.cpf:
            fields_attributes.append({"field_id": "cpf", "field_value": payload.cpf})
        if payload.data_de_nascimento:
            fields_attributes.append(
                {
                    "field_id": "data_de_nascimento",
                    "field_value": payload.data_de_nascimento.isoformat(),
                }
            )
        if payload.telefone:
            fields_attributes.append({"field_id": "telefone", "field_value": payload.telefone})
        if payload.sexo:
            fields_attributes.append({"field_id": "sexo", "field_value": str(payload.sexo)})
        if payload.hobbies:
            fields_attributes.append(
                {
                    "field_id": "hobbies",
                    "field_value": [str(hobby) for hobby in payload.hobbies],
                }
            )

        card = await self._client.create_card(
            pipe_id=self._pipe_id,
            title=payload.nome,
            fields_attributes=fields_attributes,
        )
        logger.info("Card criado no Pipefy: id=%s titulo=%s", card["id"], card.get("title"))
        return self._to_person_response(card)

    async def get_person(self, card_id: str) -> PersonResponse:
        card = await self._get_owned_card(card_id)
        return self._to_person_response(card)

    async def list_persons(self, *, phase_filter: str | None = None) -> list[PersonResponse]:
        cards = await self._client.list_pipe_cards(self._pipe_id)
        results = [self._to_person_response(card) for card in cards]

        if phase_filter and phase_filter.strip():
            target = normalize_text(phase_filter)
            raw_filter = phase_filter.strip()
            results = [
                p
                for p in results
                if p.fase.id == raw_filter or normalize_text(p.fase.nome) == target
            ]

        return results

    async def move_phase(
        self,
        card_id: str,
        *,
        destination: str | None = None,
    ) -> MovePhaseResponse:
        card = await self._get_owned_card(card_id)
        meta = await self._get_pipe_metadata()
        phases: list[dict[str, Any]] = meta.get("phases") or []

        current_phase = card["current_phase"]
        current_id = str(current_phase["id"])

        if destination is None:
            if current_phase.get("done"):
                raise CardAlreadyInFinalPhaseError(
                    f"O card '{card_id}' já está na fase final ({current_phase['name']})."
                )

            current_index = next(
                (idx for idx, phase in enumerate(phases) if str(phase["id"]) == current_id),
                None,
            )
            if current_index is None or current_index + 1 >= len(phases):
                raise CardAlreadyInFinalPhaseError(
                    f"O card '{card_id}' já está na última fase ({current_phase['name']})."
                )
            target_phase = phases[current_index + 1]
        else:
            normalized_dest = normalize_text(destination)
            target_phase = next(
                (
                    phase
                    for phase in phases
                    if str(phase["id"]) == destination.strip()
                    or normalize_text(str(phase["name"])) == normalized_dest
                ),
                None,
            )
            if target_phase is None:
                raise InvalidPhaseError(
                    f"Fase de destino '{destination}' não encontrada no pipe.",
                    details={"fases_validas": [str(p["name"]) for p in phases]},
                )

        updated_card = await self._client.move_card_to_phase(
            card_id=card_id,
            destination_phase_id=str(target_phase["id"]),
        )
        previous_resp = self._to_phase_response(current_phase)
        updated_resp = self._to_phase_response(updated_card["current_phase"])

        reached_final = updated_resp.fase_final
        if reached_final:
            message = (
                f"Card movido para '{updated_resp.nome}'. "
                "O card chegou à fase final do processo."
            )
        else:
            message = f"Card movido de '{previous_resp.nome}' para '{updated_resp.nome}'."

        logger.info(
            "Fase atualizada: card_id=%s de=%s para=%s fase_final=%s",
            card_id,
            previous_resp.nome,
            updated_resp.nome,
            reached_final,
        )
        return MovePhaseResponse(
            id=str(updated_card["id"]),
            titulo=str(updated_card.get("title") or card.get("title") or ""),
            url=updated_card.get("url") or card.get("url"),
            fase_anterior=previous_resp,
            fase_atual=updated_resp,
            chegou_fase_final=reached_final,
            mensagem=message,
        )

    async def delete_person(self, card_id: str) -> None:
        await self._get_owned_card(card_id)
        await self._client.delete_card(card_id)
        logger.info("Card deletado no Pipefy: id=%s", card_id)
