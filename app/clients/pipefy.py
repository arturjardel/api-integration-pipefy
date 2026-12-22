import logging
from typing import Any

import httpx

from app.clients import queries
from app.exceptions import PipefyAuthError, PipefyUpstreamError

logger = logging.getLogger(__name__)


class PipefyClient:
    """Cliente assíncrono para comunicação exclusiva com a API GraphQL do Pipefy."""

    def __init__(
        self,
        *,
        http_client: httpx.AsyncClient,
        api_url: str,
        token: str,
    ) -> None:
        self._http = http_client
        self._api_url = api_url
        self._headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

    async def _execute(
        self,
        query: str,
        variables: dict[str, Any] | None = None,
        *,
        operation: str,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {"query": query}
        if variables:
            payload["variables"] = variables

        try:
            response = await self._http.post(
                self._api_url,
                json=payload,
                headers=self._headers,
            )
        except httpx.TimeoutException as exc:
            logger.error("Timeout na chamada GraphQL ao Pipefy: %s", operation)
            raise PipefyUpstreamError(
                "Tempo limite excedido ao comunicar com o Pipefy.",
                details={"operation": operation},
            ) from exc
        except httpx.HTTPError as exc:
            logger.error("Erro de rede na chamada ao Pipefy (%s): %s", operation, exc)
            raise PipefyUpstreamError(
                "Falha de comunicação com a API do Pipefy.",
                details={"operation": operation},
            ) from exc

        if response.status_code in (401, 403):
            logger.error(
                "Erro de autenticação no Pipefy (%s): HTTP %s",
                operation,
                response.status_code,
            )
            raise PipefyAuthError(
                "Falha de autenticação na API do Pipefy. Verifique o PIPEFY_TOKEN."
            )

        if response.status_code >= 400:
            logger.error("Erro HTTP do Pipefy (%s): %s", operation, response.status_code)
            raise PipefyUpstreamError(
                f"API do Pipefy retornou status HTTP {response.status_code}.",
                details={"operation": operation, "status_code": response.status_code},
            )

        body = response.json()
        if errors := body.get("errors"):
            messages = [err.get("message", "Erro desconhecido") for err in errors]
            logger.warning("Erros GraphQL no Pipefy (%s): %s", operation, messages)
            raise PipefyUpstreamError(
                "Erro retornado pela API GraphQL do Pipefy.",
                details={"operation": operation, "graphql_errors": messages},
            )

        data = body.get("data")
        if data is None:
            raise PipefyUpstreamError(
                "Resposta inesperada do Pipefy sem campo 'data'.",
                details={"operation": operation},
            )
        return data

    async def get_pipe_metadata(self, pipe_id: str) -> dict[str, Any]:
        data = await self._execute(
            queries.PIPE_METADATA_QUERY,
            {"pipeId": pipe_id},
            operation="get_pipe_metadata",
        )
        pipe = data.get("pipe")
        if not pipe:
            raise PipefyUpstreamError(f"Pipe {pipe_id} não encontrado no Pipefy.")
        return pipe

    async def get_table_records(self, table_id: str) -> list[dict[str, str]]:
        records: list[dict[str, str]] = []
        cursor: str | None = None

        while True:
            data = await self._execute(
                queries.TABLE_RECORDS_QUERY,
                {"tableId": table_id, "after": cursor},
                operation="get_table_records",
            )
            conn = data.get("table_records") or {}
            for edge in conn.get("edges") or []:
                node = edge.get("node")
                if node:
                    records.append({"id": str(node["id"]), "title": str(node["title"])})

            page_info = conn.get("pageInfo") or {}
            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")

        return records

    async def get_card(self, card_id: str) -> dict[str, Any] | None:
        try:
            data = await self._execute(
                queries.GET_CARD_QUERY,
                {"cardId": card_id},
                operation="get_card",
            )
        except PipefyUpstreamError as exc:
            errors = exc.details.get("graphql_errors") or []
            not_found_markers = ("not found", "não encontrado", "acesso negado", "permission")
            if any(
                marker in msg.lower()
                for msg in errors
                for marker in not_found_markers
            ):
                return None
            raise
        return data.get("card")

    async def list_pipe_cards(self, pipe_id: str) -> list[dict[str, Any]]:
        cards: list[dict[str, Any]] = []
        cursor: str | None = None

        while True:
            data = await self._execute(
                queries.LIST_CARDS_QUERY,
                {"pipeId": pipe_id, "after": cursor},
                operation="list_pipe_cards",
            )
            conn = data.get("allCards") or {}
            for edge in conn.get("edges") or []:
                node = edge.get("node")
                if node:
                    cards.append(node)

            page_info = conn.get("pageInfo") or {}
            if not page_info.get("hasNextPage"):
                break
            cursor = page_info.get("endCursor")

        return cards

    async def create_card(
        self,
        *,
        pipe_id: str,
        fields_attributes: list[dict[str, Any]],
        title: str | None = None,
    ) -> dict[str, Any]:
        data = await self._execute(
            queries.CREATE_CARD_MUTATION,
            {
                "pipeId": pipe_id,
                "title": title,
                "fields": fields_attributes,
            },
            operation="create_card",
        )
        return data["createCard"]["card"]

    async def move_card_to_phase(
        self,
        *,
        card_id: str,
        destination_phase_id: str,
    ) -> dict[str, Any]:
        data = await self._execute(
            queries.MOVE_CARD_MUTATION,
            {
                "cardId": card_id,
                "destinationPhaseId": destination_phase_id,
            },
            operation="move_card_to_phase",
        )
        return data["moveCardToPhase"]["card"]

    async def delete_card(self, card_id: str) -> bool:
        data = await self._execute(
            queries.DELETE_CARD_MUTATION,
            {"cardId": card_id},
            operation="delete_card",
        )
        return bool(data["deleteCard"]["success"])
