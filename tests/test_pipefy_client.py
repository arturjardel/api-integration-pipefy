import json

import httpx
import pytest

from app.clients.pipefy import PipefyClient
from app.exceptions import PipefyAuthError, PipefyUpstreamError

API_URL = "https://api.pipefy.com/graphql"


@pytest.mark.asyncio
async def test_client_sends_bearer_token_and_paginates_table_records() -> None:
    captured_headers: list[str] = []
    calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal calls
        calls += 1
        captured_headers.append(request.headers["Authorization"])
        if calls == 1:
            return httpx.Response(
                200,
                json={
                    "data": {
                        "table_records": {
                            "edges": [{"node": {"id": "1", "title": "Fortaleza"}}],
                            "pageInfo": {"hasNextPage": True, "endCursor": "cursor-1"},
                        }
                    }
                },
            )
        return httpx.Response(
            200,
            json={
                "data": {
                    "table_records": {
                        "edges": [{"node": {"id": "2", "title": "Sobral"}}],
                        "pageInfo": {"hasNextPage": False, "endCursor": None},
                    }
                }
            },
        )

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = PipefyClient(http_client=http, api_url=API_URL, token="secret-jwt")
        records = await client.get_table_records("yJ1z4HYx")

    assert records == [{"id": "1", "title": "Fortaleza"}, {"id": "2", "title": "Sobral"}]
    assert captured_headers == ["Bearer secret-jwt", "Bearer secret-jwt"]


@pytest.mark.asyncio
async def test_client_crud_operations_and_list_pagination() -> None:
    list_calls = 0

    def handler(request: httpx.Request) -> httpx.Response:
        nonlocal list_calls
        body = json.loads(request.content.decode("utf-8"))
        query = body["query"]

        if "GetPipeMetadata" in query:
            return httpx.Response(200, json={"data": {"pipe": {"id": "303843596", "name": "Demo"}}})
        if "CreateCard" in query:
            return httpx.Response(
                200,
                json={"data": {"createCard": {"card": {"id": "10", "title": "Maria"}}}},
            )
        if "MoveCardToPhase" in query:
            return httpx.Response(
                200,
                json={
                    "data": {
                        "moveCardToPhase": {
                            "card": {"id": "10", "current_phase": {"id": "3", "done": True}}
                        }
                    }
                },
            )
        if "DeleteCard" in query:
            return httpx.Response(200, json={"data": {"deleteCard": {"success": True}}})
        if "ListPipeCards" in query:
            list_calls += 1
            if list_calls == 1:
                return httpx.Response(
                    200,
                    json={
                        "data": {
                            "allCards": {
                                "edges": [{"node": {"id": "10", "title": "A"}}],
                                "pageInfo": {"hasNextPage": True, "endCursor": "c1"},
                            }
                        }
                    },
                )
            return httpx.Response(
                200,
                json={
                    "data": {
                        "allCards": {
                            "edges": [{"node": {"id": "11", "title": "B"}}],
                            "pageInfo": {"hasNextPage": False, "endCursor": None},
                        }
                    }
                },
            )
        raise AssertionError(f"Query inesperada: {query}")

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = PipefyClient(http_client=http, api_url=API_URL, token="token")
        meta = await client.get_pipe_metadata("303843596")
        created = await client.create_card(
            pipe_id="303843596",
            title="Maria",
            fields_attributes=[{"field_id": "nome", "field_value": "Maria"}],
        )
        moved = await client.move_card_to_phase(card_id="10", destination_phase_id="3")
        listed = await client.list_pipe_cards("303843596")
        deleted = await client.delete_card("10")

    assert meta["name"] == "Demo"
    assert created["id"] == "10"
    assert moved["current_phase"]["done"] is True
    assert [c["id"] for c in listed] == ["10", "11"]
    assert deleted is True


@pytest.mark.asyncio
async def test_client_get_card_found_and_not_found() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content.decode("utf-8"))
        card_id = body["variables"]["cardId"]
        if card_id == "404":
            return httpx.Response(
                200,
                json={"data": None, "errors": [{"message": "Card not found"}]},
            )
        if card_id == "403":
            return httpx.Response(
                200,
                json={"data": None, "errors": [{"message": "Acesso negado"}]},
            )
        return httpx.Response(200, json={"data": {"card": {"id": "10", "title": "Maria"}}})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport) as http:
        client = PipefyClient(http_client=http, api_url=API_URL, token="token")
        assert (await client.get_card("10"))["id"] == "10"
        assert await client.get_card("404") is None
        assert await client.get_card("403") is None


@pytest.mark.asyncio
async def test_client_raises_auth_error_on_401() -> None:
    transport = httpx.MockTransport(lambda _: httpx.Response(401, json={"error": "Unauthorized"}))
    async with httpx.AsyncClient(transport=transport) as http:
        client = PipefyClient(http_client=http, api_url=API_URL, token="bad-token")
        with pytest.raises(PipefyAuthError):
            await client.get_pipe_metadata("303843596")


@pytest.mark.asyncio
async def test_client_raises_upstream_error_on_graphql_errors_and_http_500() -> None:
    transport_gql = httpx.MockTransport(
        lambda _: httpx.Response(200, json={"data": None, "errors": [{"message": "Invalid input"}]})
    )
    async with httpx.AsyncClient(transport=transport_gql) as http:
        client = PipefyClient(http_client=http, api_url=API_URL, token="token")
        with pytest.raises(PipefyUpstreamError) as exc_info:
            await client.delete_card("123")
        assert "Invalid input" in exc_info.value.details["graphql_errors"]

    transport_500 = httpx.MockTransport(lambda _: httpx.Response(500, text="Internal Server Error"))
    async with httpx.AsyncClient(transport=transport_500) as http:
        client = PipefyClient(http_client=http, api_url=API_URL, token="token")
        with pytest.raises(PipefyUpstreamError):
            await client.get_pipe_metadata("303843596")


@pytest.mark.asyncio
async def test_client_raises_upstream_error_on_timeout_and_network_error() -> None:
    def raise_timeout(_: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("timed out")

    def raise_connect(_: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("connection refused")

    async with httpx.AsyncClient(transport=httpx.MockTransport(raise_timeout)) as http:
        client = PipefyClient(http_client=http, api_url=API_URL, token="token")
        with pytest.raises(PipefyUpstreamError):
            await client.get_pipe_metadata("303843596")

    async with httpx.AsyncClient(transport=httpx.MockTransport(raise_connect)) as http:
        client = PipefyClient(http_client=http, api_url=API_URL, token="token")
        with pytest.raises(PipefyUpstreamError):
            await client.get_pipe_metadata("303843596")
