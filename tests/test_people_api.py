from fastapi.testclient import TestClient

from tests.conftest import FakePipefyClient


def test_health_and_pipe_structure_with_cache(
    api_client: TestClient,
    fake_pipefy: FakePipefyClient,
) -> None:
    health = api_client.get("/health")
    assert health.status_code == 200
    assert health.json() == {"status": "ok"}

    struct = api_client.get("/pipe/estrutura")
    assert struct.status_code == 200
    body = struct.json()
    assert body["tabela_cidades_id"] == "yJ1z4HYx"
    assert [f["nome"] for f in body["fases"]] == ["Caixa de entrada", "Fazendo", "Concluído"]

    cities = api_client.get("/cidades")
    assert cities.status_code == 200
    assert len(cities.json()) == 3

    # Segunda chamada deve reaproveitar o cache TTL (apenas 1 consulta ao client)
    api_client.get("/pipe/estrutura")
    api_client.get("/cidades")
    assert fake_pipefy.meta_calls == 1
    assert fake_pipefy.table_calls == 1


def test_create_person_formats_cpf_deduplicates_hobbies_and_resolves_city_without_accents(
    api_client: TestClient,
) -> None:
    response = api_client.post(
        "/pessoas",
        json={
            "nome": "  Maria Silva  ",
            "cidade": "maracanau",
            "cpf": "52998224725",
            "data_de_nascimento": "1998-05-20",
            "telefone": "85999999999",
            "sexo": "Feminino",
            "hobbies": ["Leitura", "Leitura", "Cinema"],
        },
    )

    assert response.status_code == 201
    data = response.json()
    assert data["titulo"] == "Maria Silva"
    assert data["fase"]["nome"] == "Caixa de entrada"
    assert data["fase"]["fase_final"] is False
    assert data["campos"]["cpf"] == "529.982.247-25"
    assert data["campos"]["cidade"] == ["850256388"]
    assert data["campos"]["hobbies"] == ["Leitura", "Cinema"]
    assert "data" in data["campos"]


def test_create_person_accepts_city_record_id(api_client: TestClient) -> None:
    response = api_client.post(
        "/pessoas",
        json={"nome": "João Pedro", "cidade": "850256930"},
    )
    assert response.status_code == 201
    assert response.json()["campos"]["cidade"] == ["850256930"]


def test_create_person_rejects_invalid_cpf_before_calling_pipefy(
    api_client: TestClient,
    fake_pipefy: FakePipefyClient,
) -> None:
    response = api_client.post(
        "/pessoas",
        json={"nome": "Carlos", "cidade": "Fortaleza", "cpf": "111.111.111-11"},
    )
    assert response.status_code == 422
    assert fake_pipefy.table_calls == 0


def test_create_person_rejects_unknown_city_with_valid_options(api_client: TestClient) -> None:
    response = api_client.post(
        "/pessoas",
        json={"nome": "Ana", "cidade": "Cidade Inexistente"},
    )
    assert response.status_code == 422
    body = response.json()
    assert body["error"] == "city_not_found"
    assert "Fortaleza" in body["details"]["cidades_validas"]


def test_advance_phase_until_final_phase_and_block_after_done(api_client: TestClient) -> None:
    created = api_client.post("/pessoas", json={"nome": "Artur", "cidade": "Fortaleza"}).json()
    card_id = created["id"]

    # 1º avanço: Caixa de entrada -> Fazendo
    step1 = api_client.patch(f"/pessoas/{card_id}/fase")
    assert step1.status_code == 200
    body1 = step1.json()
    assert body1["fase_anterior"]["nome"] == "Caixa de entrada"
    assert body1["fase_atual"]["nome"] == "Fazendo"
    assert body1["chegou_fase_final"] is False

    # 2º avanço: Fazendo -> Concluído (fase final!)
    step2 = api_client.patch(f"/pessoas/{card_id}/fase")
    assert step2.status_code == 200
    body2 = step2.json()
    assert body2["fase_atual"]["nome"] == "Concluído"
    assert body2["fase_atual"]["fase_final"] is True
    assert body2["chegou_fase_final"] is True
    assert "fase final" in body2["mensagem"].lower()

    # 3º avanço já na fase final -> 409 Conflict
    step3 = api_client.patch(f"/pessoas/{card_id}/fase")
    assert step3.status_code == 409
    assert step3.json()["error"] == "card_already_in_final_phase"


def test_move_to_specific_phase_and_reject_invalid_phase(api_client: TestClient) -> None:
    created = api_client.post("/pessoas", json={"nome": "Clara", "cidade": "Caucaia"}).json()
    card_id = created["id"]

    moved = api_client.patch(f"/pessoas/{card_id}/fase", json={"destino": "concluido"})
    assert moved.status_code == 200
    assert moved.json()["chegou_fase_final"] is True

    invalid = api_client.patch(f"/pessoas/{card_id}/fase", json={"destino": "Fase Fantasma"})
    assert invalid.status_code == 422
    assert invalid.json()["error"] == "invalid_phase"
    assert "Fazendo" in invalid.json()["details"]["fases_validas"]


def test_list_and_filter_persons_by_phase(api_client: TestClient) -> None:
    c1 = api_client.post("/pessoas", json={"nome": "Pessoa A", "cidade": "Fortaleza"}).json()
    api_client.post("/pessoas", json={"nome": "Pessoa B", "cidade": "Fortaleza"})
    api_client.patch(f"/pessoas/{c1['id']}/fase")

    all_items = api_client.get("/pessoas")
    assert all_items.status_code == 200
    assert len(all_items.json()) == 2

    filtered = api_client.get("/pessoas", params={"fase": "fazendo"})
    assert filtered.status_code == 200
    assert [p["titulo"] for p in filtered.json()] == ["Pessoa A"]


def test_delete_person_and_protect_other_pipe_cards(
    api_client: TestClient,
    fake_pipefy: FakePipefyClient,
) -> None:
    created = api_client.post("/pessoas", json={"nome": "Temporária", "cidade": "Fortaleza"}).json()
    card_id = created["id"]

    deleted = api_client.delete(f"/pessoas/{card_id}")
    assert deleted.status_code == 204
    assert api_client.get(f"/pessoas/{card_id}").status_code == 404

    # Card inexistente -> 404
    assert api_client.delete("/pessoas/000000").status_code == 404

    # Card de outro pipe -> 404 e NÃO pode ser removido!
    other_pipe_resp = api_client.delete("/pessoas/999001")
    assert other_pipe_resp.status_code == 404
    assert "999001" in fake_pipefy.cards
