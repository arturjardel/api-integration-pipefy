<div align="center">

# Pipefy Integration API

**API REST em Python (FastAPI) integrada à API GraphQL do Pipefy para cadastro de Pessoas, controle de fases e exclusão segura de cards.**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![GraphQL](https://img.shields.io/badge/Pipefy-GraphQL-E10098?logo=graphql&logoColor=white)
![Poetry](https://img.shields.io/badge/Poetry-2.4-60A5FA?logo=poetry&logoColor=white)
![Pytest](https://img.shields.io/badge/pytest-15%20passed%20%7C%2097%25%20cov-0A9EDC?logo=pytest&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-lint-D7FF64?logo=ruff&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker&logoColor=white)

**[Swagger ao vivo (Vercel)](https://api-integration-pipefy.vercel.app/docs)** •
**[Demo Front-end (WelcomeHub)](https://welcomehub.arturjardel.com.br)** •
**[Repo Front-end](https://github.com/arturjardel/welcome-hub)**

</div>

---

## Visão Geral

Esta API atua como uma **camada de integração (middleware)** entre sistemas externos (portais web, apps ou automações) e um Pipe do **Pipefy** via GraphQL, desacoplando o consumidor do token, de queries GraphQL e de IDs internos do Pipefy.

### Requisitos atendidos

| # | Requisito do Case | Endpoint | Status |
|:-:|---|---|:---:|
| 1 | Criar card de Pessoa com os campos descobertos no Pipefy | `POST /pessoas` | `201` |
| 2 | Deletar card pelo ID (com proteção de escopo do Pipe) | `DELETE /pessoas/{card_id}` | `204` |
| 3 | Avançar/alterar fase do card e **informar na resposta ao atingir a fase final** | `PATCH /pessoas/{card_id}/fase` | `200` / `409` |

Além dos 3 requisitos principais, a API expõe rotas de apoio (`GET /health`, `GET /pipe/estrutura`, `GET /cidades`, `GET /pessoas`, `GET /pessoas/{card_id}`) para facilitar descoberta, consulta e integração com clientes front-end.

---

## Estrutura Descoberta no Pipefy

Antes da implementação, a estrutura do Pipe (`303843596` — *Desafio - Vaga Profectum 2026*) foi inspecionada diretamente via GraphQL:

```mermaid
flowchart LR
    F["Formulário Inicial (Pessoa)"] --> P1
    T[("Tabela Cidade (connector)")] -.-> F
    subgraph Pipe["Pipe 303843596"]
        direction LR
        P1["Caixa de entrada"] --> P2["Fazendo"] --> P3["Concluído (done: true)"]
    end
```

| Campo (`field_id`) | Tipo no Pipefy | Obrigatório | Tratamento na API |
|---|---|:---:|---|
| `nome` | `short_text` | Sim | Trim + usado como título do card |
| `cidade` | `connector` | Sim | Descoberta automática da tabela conectada + busca por nome (sem acento) ou ID |
| `cpf` | `cpf` | Não | Validação real de dígitos verificadores + formatação `000.000.000-00` |
| `data_de_nascimento` | `date` | Não | Formato ISO `YYYY-MM-DD` |
| `telefone` | `phone` | Não | Texto livre |
| `data` | `datetime` | Não | Preenchida automaticamente pela API se omitida |
| `sexo` | `radio_vertical` | Não | `GenderEnum` (`Masculino`, `Feminino`, `Prefere não responder`) |
| `hobbies` | `checklist_vertical` | Não | `HobbyEnum` com deduplicação automática |

---

## Arquitetura e Diferenciais

```mermaid
flowchart TD
    Client["Cliente (Swagger / Bruno / WelcomeHub)"] -->|REST + JSON| Routes["app/routes (FastAPI)"]
    Routes --> Service["app/services/person_service.py"]
    Service --> Gateway["app/clients/pipefy.py + queries.py"]
    Gateway -->|GraphQL + Bearer Token| Pipefy[("Pipefy API")]
    Schemas["app/schemas (Pydantic v2)"] -.-> Routes
    Errors["app/error_handlers.py"] -.-> Routes
    Settings["app/settings.py (.env + SecretStr)"] -.-> Gateway
```

- **Descoberta dinâmica da tabela `Cidade`:** lê `connected_repo` direto do schema do Pipe (sem precisar fixar o ID da tabela no `.env`).
- **Paginação por cursor GraphQL:** `get_table_records` e `list_pipe_cards` paginam via `hasNextPage` / `endCursor`.
- **Cache TTL em memória:** evita chamadas repetidas ao Pipefy para metadados do Pipe e lista de cidades (`PIPEFY_CACHE_TTL_SECONDS`).
- **Proteção de escopo no `DELETE` e `GET`:** valida se o card pertence ao `PIPEFY_PIPE_ID` configurado antes de consultar, mover ou excluir.
- **Tratamento completo de erros:** traduz erros HTTP, timeouts e erros GraphQL (incluindo `"Acesso negado"` do Pipefy em PT-BR → `404`), com `ErrorResponse` documentado no OpenAPI (`404`, `409`, `422`, `502`).
- **Segurança:** `SecretStr` para o token, todas as configurações obrigatórias via `.env` (sem valores padrão hardcoded) e `CORSMiddleware` com origens configuráveis via `.env`.
- **Qualidade:** `15` testes automatizados (incluindo testes do `PipefyClient` com `httpx.MockTransport`), **`97%` de cobertura**, `Ruff` e **GitHub Actions CI**.

---

## Como Rodar

### Variáveis de ambiente (`.env`)

Copie o arquivo modelo e preencha o `PIPEFY_TOKEN`:

```bash
cp .env.example .env
```

| Variável | Descrição | Exemplo |
|---|---|---|
| `PIPEFY_TOKEN` | Token Bearer da API do Pipefy | `eyJhbGci...` |
| `PIPEFY_PIPE_ID` | ID do Pipe alvo | `303843596` |
| `PIPEFY_API_URL` | Endpoint GraphQL do Pipefy | `https://api.pipefy.com/graphql` |
| `PIPEFY_TIMEOUT_SECONDS` | Timeout HTTP em segundos | `15` |
| `PIPEFY_CACHE_TTL_SECONDS` | TTL do cache de metadados (segundos) | `60` |
| `CORS_ALLOW_ORIGINS` | Origens liberadas separadas por vírgula | `*` |

### Opção 1 — Docker Compose

```bash
docker compose up -d --build
```

### Opção 2 — Poetry (Local)

```bash
poetry install
poetry run uvicorn app.main:app --reload
```

Acesse:
- Swagger UI: `http://127.0.0.1:8000/docs`
- Healthcheck: `http://127.0.0.1:8000/health`

---

## Testes, Cobertura e Lint

Todos os testes rodam **100% offline** (sem token e sem alterar o board do Pipefy):

```bash
poetry run ruff check app tests
poetry run pytest -v --cov=app --cov-report=term-missing
```

---

## Demonstração com Bruno

A pasta `bruno/` contém uma coleção pronta com **15 requisições** (fluxo completo de sucesso + cenários de erro `404`, `409` e `422`) e dois ambientes:
- **`Local`** (`http://127.0.0.1:8000`)
- **`Producao`** (`https://api-integration-pipefy.vercel.app`)

O passo `04 - Cadastrar Pessoa` captura automaticamente o `card_id` criado na variável `{{card_id}}` para os passos seguintes.

---

## Exemplos com `curl`

```bash
# Cadastrar Pessoa
curl -X POST https://api-integration-pipefy.vercel.app/pessoas \
  -H "Content-Type: application/json" \
  -d '{
    "nome": "Maria Silva",
    "cidade": "Fortaleza",
    "cpf": "52998224725",
    "data_de_nascimento": "1998-05-20",
    "telefone": "85999999999",
    "sexo": "Feminino",
    "hobbies": ["Leitura", "Cinema"]
  }'

# Avançar fase (omite body para ir à próxima fase; avisa ao chegar em Concluído)
curl -X PATCH https://api-integration-pipefy.vercel.app/pessoas/<CARD_ID>/fase

# Deletar card
curl -X DELETE https://api-integration-pipefy.vercel.app/pessoas/<CARD_ID>
```
