import os
from collections.abc import Iterator
from typing import Any

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("PIPEFY_TOKEN", "fake-token")
os.environ.setdefault("PIPEFY_PIPE_ID", "303843596")
os.environ.setdefault("PIPEFY_API_URL", "https://api.pipefy.com/graphql")
os.environ.setdefault("PIPEFY_TIMEOUT_SECONDS", "5")
os.environ.setdefault("PIPEFY_CACHE_TTL_SECONDS", "60")
os.environ.setdefault("CORS_ALLOW_ORIGINS", "*")

from app.dependencies import get_person_service  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.person_service import PersonService  # noqa: E402
from app.settings import get_settings  # noqa: E402

PIPE_ID = "303843596"
OTHER_PIPE_ID = "999999999"
CITY_TABLE_ID = "yJ1z4HYx"

PHASES: list[dict[str, Any]] = [
    {"id": "323403002", "name": "Caixa de entrada", "done": False, "cards_count": 0},
    {"id": "323403003", "name": "Fazendo", "done": False, "cards_count": 0},
    {"id": "323403004", "name": "Concluído", "done": True, "cards_count": 0},
]

CITIES: list[dict[str, str]] = [
    {"id": "850256930", "title": "Fortaleza"},
    {"id": "850256388", "title": "Maracanaú"},
    {"id": "850256822", "title": "Caucaia"},
]


class FakePipefyClient:
    """Implementação em memória de PipefyGateway para testes rápidos e determinísticos."""

    def __init__(self) -> None:
        self.meta_calls = 0
        self.table_calls = 0
        self._seq = 1000
        self.cards: dict[str, dict[str, Any]] = {
            "999001": {
                "id": "999001",
                "title": "Card de Outro Pipe",
                "url": f"https://app.pipefy.com/pipes/{OTHER_PIPE_ID}#cards/999001",
                "created_at": "2026-12-01T10:00:00Z",
                "pipe": {"id": OTHER_PIPE_ID},
                "current_phase": PHASES[0],
                "fields": [],
            }
        }

    async def get_pipe_metadata(self, pipe_id: str) -> dict[str, Any]:
        self.meta_calls += 1
        return {
            "id": pipe_id,
            "name": "Desafio - Vaga Profectum 2026",
            "start_form_fields": [
                {
                    "id": "nome",
                    "label": "Nome",
                    "type": "short_text",
                    "required": True,
                    "options": [],
                    "connected_repo": None,
                },
                {
                    "id": "cidade",
                    "label": "Cidade",
                    "type": "connector",
                    "required": True,
                    "options": [],
                    "connected_repo": {"id": CITY_TABLE_ID, "name": "Cidade"},
                },
            ],
            "phases": PHASES,
        }

    async def get_table_records(self, table_id: str) -> list[dict[str, str]]:
        assert table_id == CITY_TABLE_ID
        self.table_calls += 1
        return list(CITIES)

    async def get_card(self, card_id: str) -> dict[str, Any] | None:
        return self.cards.get(str(card_id))

    async def list_pipe_cards(self, pipe_id: str) -> list[dict[str, Any]]:
        return [
            card for card in self.cards.values() if str(card["pipe"]["id"]) == str(pipe_id)
        ]

    async def create_card(
        self,
        *,
        pipe_id: str,
        fields_attributes: list[dict[str, Any]],
        title: str | None = None,
    ) -> dict[str, Any]:
        self._seq += 1
        card_id = str(self._seq)
        card = {
            "id": card_id,
            "title": title or "",
            "url": f"https://app.pipefy.com/pipes/{pipe_id}#cards/{card_id}",
            "created_at": "2026-12-22T10:00:00Z",
            "pipe": {"id": str(pipe_id)},
            "current_phase": PHASES[0],
            "fields": [
                {
                    "field": {"id": item["field_id"], "label": item["field_id"]},
                    "value": item["field_value"],
                }
                for item in fields_attributes
            ],
        }
        self.cards[card_id] = card
        return card

    async def move_card_to_phase(
        self,
        *,
        card_id: str,
        destination_phase_id: str,
    ) -> dict[str, Any]:
        card = self.cards[str(card_id)]
        target = next(p for p in PHASES if p["id"] == str(destination_phase_id))
        card["current_phase"] = target
        return card

    async def delete_card(self, card_id: str) -> bool:
        return self.cards.pop(str(card_id), None) is not None


@pytest.fixture
def fake_pipefy() -> FakePipefyClient:
    return FakePipefyClient()


@pytest.fixture
def api_client(
    monkeypatch: pytest.MonkeyPatch,
    fake_pipefy: FakePipefyClient,
) -> Iterator[TestClient]:
    """Cria um TestClient isolado com variáveis de ambiente fake e serviço em memória."""
    monkeypatch.setenv("PIPEFY_TOKEN", "fake-token")
    monkeypatch.setenv("PIPEFY_PIPE_ID", PIPE_ID)
    monkeypatch.setenv("PIPEFY_API_URL", "https://api.pipefy.com/graphql")
    monkeypatch.setenv("PIPEFY_TIMEOUT_SECONDS", "5")
    monkeypatch.setenv("PIPEFY_CACHE_TTL_SECONDS", "60")
    monkeypatch.setenv("CORS_ALLOW_ORIGINS", "*")
    get_settings.cache_clear()

    service = PersonService(client=fake_pipefy, pipe_id=PIPE_ID, cache_ttl_seconds=60)
    app = create_app()
    app.dependency_overrides[get_person_service] = lambda: service

    with TestClient(app) as client:
        yield client

    get_settings.cache_clear()
