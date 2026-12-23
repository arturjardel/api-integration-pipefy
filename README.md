<div align="center">

# Pipefy Integration API

**API REST em Python (FastAPI) que integra um cadastro de Pessoas à API GraphQL do Pipefy:
cria, consulta, avança ou altera fases — avisando ao atingir a fase final — e exclui com segurança.**

![Python](https://img.shields.io/badge/Python-3.14-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.168-009688?logo=fastapi&logoColor=white)
![Pydantic](https://img.shields.io/badge/Pydantic-v2-E92063?logo=pydantic&logoColor=white)
![GraphQL](https://img.shields.io/badge/Pipefy-GraphQL-E10098?logo=graphql&logoColor=white)
![Poetry](https://img.shields.io/badge/Poetry-2.4-60A5FA?logo=poetry&logoColor=white)
![Pytest](https://img.shields.io/badge/pytest-15%20passed%20%7C%2097%25%20cov-0A9EDC?logo=pytest&logoColor=white)
![Ruff](https://img.shields.io/badge/Ruff-lint-D7FF64?logo=ruff&logoColor=black)
![Docker](https://img.shields.io/badge/Docker-pronto-2496ED?logo=docker&logoColor=white)

[Demo ao vivo](#-em-resumo) •
[O desafio](#-o-desafio) •
[O Pipefy](#-entendendo-o-pipefy) •
[Arquitetura](#-arquitetura) •
[Endpoints](#-endpoints) •
[Qualidade](#-qualidade-e-testes) •
[Como rodar](#-como-rodar)

</div>

---

## 📌 Em resumo

| | |
|---|---|
| **O que é** | API REST em Python que funciona como middleware entre clientes externos e a API GraphQL do Pipefy |
| **API em produção** | **[https://api-integration-pipefy.vercel.app/docs](https://api-integration-pipefy.vercel.app/docs)** *(Swagger interativo)* |
| **Caso de uso (Front-end)** | **[WelcomeHub — Portal de Onboarding](https://welcomehub.arturjardel.com.br)** ([repositório](https://github.com/arturjardel/welcome-hub)) |
| **Requisitos cobertos** | Criar card de Pessoa (`201`), deletar por ID (`204`), avançar/alterar fase avisando na fase final (`200` / `409`) |
| **Diferenciais** | Descoberta dinâmica da tabela `Cidade`, cache TTL, paginação por cursor, logs, CORS via `.env`, coleção Bruno e CI |
| **Testes e cobertura** | `15` testes passando em `< 1s` (**`97%` de cobertura**), 100% offline — incluindo testes do cliente HTTP GraphQL |
| **Para rodar** | Docker (`docker compose up -d --build`) ou Poetry (`poetry install && poetry run uvicorn app.main:app --reload`) |

---

## 🎯 O desafio

Construir uma API em Python que se comunique com um **Pipe do Pipefy** voltado ao cadastro de **Pessoas**, atendendo três operações obrigatórias (mais rotas de apoio para descoberta e consulta):

| # | Operação | Rota | Status |
|:-:|---|---|:---:|
| 1 | Criar card de Pessoa com os campos descobertos no Pipefy | `POST /pessoas` | `201` |
| 2 | Excluir card pelo ID (bloqueando cards de outros Pipes) | `DELETE /pessoas/{card_id}` | `204` |
| 3 | Avançar/alterar fase e **retornar aviso ao chegar na fase final** | `PATCH /pessoas/{card_id}/fase` | `200` / `409` |

---

## 🧭 Entendendo o Pipefy

Antes de escrever as rotas, a API GraphQL do Pipefy foi inspecionada para descobrir a estrutura real do Pipe `303843596` (*Desafio - Vaga Profectum 2026*):

```mermaid
flowchart LR
    F["Formulário inicial<br/>campos da Pessoa"] --> A
    T[("Tabela Cidade<br/>(Database Pipefy)")] -. "campo Cidade<br/>(connector)" .-> F
    subgraph PIPE["Pipe: Desafio - Vaga Profectum 2026"]
        direction LR
        A["Caixa de entrada"] --> B["Fazendo"] --> C["Concluído<br/>(done: true)"]
    end
```

### Campos descobertos no formulário inicial

| Campo (`field_id`) | Tipo no Pipefy | Obrigatório | Como a API trata |
|---|---|:---:|---|
| `nome` | `short_text` | ✅ | Remove espaços extras e define como título do card |
| `cidade` | `connector` | ✅ | Descobre a tabela conectada via `connected_repo` e aceita nome (sem acento/case-insensitive) ou ID |
| `cpf` | `cpf` | | Valida os dígitos verificadores reais e formata como `000.000.000-00` |
| `data_de_nascimento` | `date` | | Validado como `YYYY-MM-DD` |
| `telefone` | `phone` | | Texto livre (até 30 caracteres) |
| `sexo` | `radio_vertical` | | Validado via `GenderEnum` (`Masculino`, `Feminino`, `Prefere não responder`) |
| `hobbies` | `checklist_vertical` | | Validado via `HobbyEnum` com deduplicação automática |
| `data` | `datetime` | | Preenchida automaticamente pela API em UTC se não enviada |

---

## 🧱 Arquitetura

O código segue **arquitetura em camadas** com separação estrita de responsabilidades:

```mermaid
flowchart TD
    U["Cliente<br/>Swagger, Bruno ou WelcomeHub"] -->|"HTTP + JSON"| R
    subgraph API["api-integration-pipefy"]
        R["<b>app/routes</b><br/>rotas finas FastAPI"] --> S["<b>app/services</b><br/>regras de negócio + cache TTL"]
        S --> C["<b>app/clients</b><br/>PipefyClient + queries.py"]
        SC["<b>app/schemas</b><br/>Pydantic v2 + CPF"] -.-> R
        E["<b>app/error_handlers.py</b><br/>AppError -> status HTTP"] -.-> R
        ST["<b>app/settings.py</b><br/>.env + SecretStr"] -.-> C
    end
    C -->|"GraphQL + Bearer Token"| P[("Pipefy API")]
```

| Camada | Responsabilidade |
|---|---|
| **`app/settings.py`** | Carrega e valida todas as variáveis obrigatórias do `.env` com `pydantic-settings` e `SecretStr` |
| **`app/exceptions.py`** | Exceções puras de domínio (`CardNotFoundError`, `CityNotFoundError`, `CardAlreadyInFinalPhaseError`, etc.) |
| **`app/clients/`** | `queries.py` (queries/mutations GraphQL) e `pipefy.py` (`httpx.AsyncClient`, paginação por cursor, tratamento de `401`, timeout e erros GraphQL em HTTP `200`, incluindo `"Acesso negado"` → `404`) |
| **`app/schemas/`** | Contratos de entrada/saída (`PersonCreate`, `MovePhaseResponse`, `ErrorResponse`), Enums e validação real de CPF |
| **`app/services/`** | Regras de negócio: descoberta dinâmica de `Cidade`, cache TTL em memória, proteção de escopo do Pipe e controle de fase final |
| **`app/routes/`** | Endpoints REST finos com documentação OpenAPI completa (`404`, `409`, `422`, `502`) |
| **`app/main.py`** | Factory `create_app()`, `lifespan` (connection pooling do `httpx`) e `CORSMiddleware` configurável via `.env` |

---

## 🔌 Endpoints

| Método | Rota | Descrição | Status |
|---|---|---|:-:|
| `GET` | `/health` | Verifica se a API está operacional | `200` |
| `GET` | `/pipe/estrutura` | Retorna fases, campos do formulário e ID da tabela de cidades | `200` |
| `GET` | `/cidades` | Lista as cidades disponíveis na tabela conectada do Pipefy | `200` |
| `POST` | `/pessoas` | Cria um card de Pessoa no Pipefy | `201` |
| `GET` | `/pessoas` | Lista cards do Pipe (suporta filtro `?fase=fazendo`) | `200` |
| `GET` | `/pessoas/{card_id}` | Consulta detalhes e fase atual de um card | `200` / `404` |
| `PATCH` | `/pessoas/{card_id}/fase` | Avança para a próxima fase (sem body) ou move para `{"destino": "..."}` | `200` / `409` / `422` |
| `DELETE` | `/pessoas/{card_id}` | Exclui o card pelo ID (apenas se pertencer ao Pipe configurado) | `204` / `404` |

### Coleção Bruno para demonstração

A pasta `bruno/` inclui **15 requisições numeradas** (fluxo feliz + todos os cenários de erro) com captura automática de `{{card_id}}` no passo `04` e dois ambientes prontos:
- **`Local`** (`http://127.0.0.1:8000`)
- **`Producao`** (`https://api-integration-pipefy.vercel.app`)

<details>
<summary><b>📚 Exemplos com curl</b></summary>

<br>

**Cadastrar uma Pessoa**

```bash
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
```

**Avançar fase (avisa quando chega em Concluído)**

```bash
curl -X PATCH https://api-integration-pipefy.vercel.app/pessoas/<CARD_ID>/fase
```

**Mover para fase específica**

```bash
curl -X PATCH https://api-integration-pipefy.vercel.app/pessoas/<CARD_ID>/fase \
  -H "Content-Type: application/json" \
  -d '{"destino": "caixa de entrada"}'
```

**Deletar card**

```bash
curl -X DELETE https://api-integration-pipefy.vercel.app/pessoas/<CARD_ID>
```

</details>

---

## 🧪 Qualidade e Testes

```mermaid
flowchart LR
    T1["pytest (API)"] --> R["Rotas + Schemas"] --> S["PersonService"] --> F["FakePipefyClient<br/>(em memória)"]
    T2["pytest (Client)"] --> C["PipefyClient"] --> M["httpx.MockTransport<br/>(HTTP simulado)"]
```

- **15 testes automatizados** (`97%` de cobertura total) rodando **100% offline** sem token e sem alterar o board real:
  - `tests/test_people_api.py` → criação, CPF inválido, cidade sem acento/inexistente, cache TTL, avanço até fase final (`chegou_fase_final: true`), bloqueio `409`, filtro `?fase=` e proteção contra exclusão de cards de outro Pipe.
  - `tests/test_pipefy_client.py` → envio do Bearer token, paginação por cursor, HTTP `401`/`500`, erros GraphQL dentro de HTTP `200`, erro `"Acesso negado"` → `404` e timeout/erro de rede.
- **GitHub Actions CI** (`.github/workflows/ci.yml`) executando `ruff check` e `pytest --cov` automaticamente em todo push/PR para `main`.

```bash
poetry run ruff check app tests
poetry run pytest -v --cov=app --cov-report=term-missing
```

---

## 🚀 Como rodar

### 1. Configurar variáveis de ambiente (`.env`)

```bash
cp .env.example .env
```

| Variável | Obrigatória | Descrição |
|---|:-:|---|
| `PIPEFY_TOKEN` | ✅ | Token Bearer de acesso à API do Pipefy |
| `PIPEFY_PIPE_ID` | ✅ | ID do Pipe de cadastro de Pessoas (`303843596`) |
| `PIPEFY_API_URL` | ✅ | Endpoint GraphQL (`https://api.pipefy.com/graphql`) |
| `PIPEFY_TIMEOUT_SECONDS` | ✅ | Timeout HTTP em segundos (ex.: `15`) |
| `PIPEFY_CACHE_TTL_SECONDS` | ✅ | TTL do cache de metadados em segundos (ex.: `60`) |
| `CORS_ALLOW_ORIGINS` | ✅ | Origens liberadas separadas por vírgula (ex.: `*`) |

### 2. Opção A — Docker Compose

```bash
docker compose up -d --build
```

### 3. Opção B — Poetry (Local)

```bash
poetry install
poetry run uvicorn app.main:app --reload
```

Acesse:
- Swagger UI: `http://127.0.0.1:8000/docs`
- Healthcheck: `http://127.0.0.1:8000/health`

---

## 🧰 Tecnologias

| Ferramenta | Uso |
|---|---|
| **Python 3.14** + **Poetry 2.4** | Linguagem e gestão determinística de dependências |
| **FastAPI** + **Uvicorn** | Framework web assíncrono, OpenAPI/Swagger e servidor ASGI |
| **Pydantic v2** + **pydantic-settings** | Validação de schemas, CPF, Enums e leitura segura do `.env` |
| **httpx** | Cliente HTTP assíncrono para GraphQL com `MockTransport` nos testes |
| **Pytest** + **pytest-cov** + **Ruff** | Testes automatizados, cobertura (`97%`) e lint |
| **Docker** + **GitHub Actions** + **Vercel** | Containerização com healthcheck, CI e deploy em produção |
| **Bruno** | Coleção de requisições versionada no Git para demonstração |

---

## 🔭 Próximos passos

Evoluções planejadas para suportar cenários corporativos maiores (em conjunto com o **WelcomeHub**):

- **Autenticação e Links de Convite (`POST /convites`):** emissão de tokens temporários e de uso único para proteger o cadastro público de Pessoas, além de perfil autenticado para o time de RH/Admin.
- **Suporte a Anexos e Checklist por Fase:** integração com os campos `anexo` / `anexo_2` da fase *Caixa de entrada* do Pipefy para envio de documentos e validação de etapas obrigatórias antes de avançar.
- **Webhooks do Pipefy:** endpoint para receber eventos de movimentação feitos diretamente no Pipefy e manter sistemas externos sincronizados em tempo real.
- **Mapeamento dinâmico de campos:** leitura completa do schema do formulário para operar múltiplos Pipes sem alterações de código.

