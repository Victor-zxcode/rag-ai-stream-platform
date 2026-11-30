---
name: Plano RAG incremental
overview: Plano incremental do RAG AI-First (spec v2.0). Atualizado após inventário do código: backend e infraestrutura já têm implementação inicial; o frontend, SDK e CI estão em andamento. Os estados não significam que os critérios de saída foram executados ou aprovados.
todos:
  - id: fase-0-repo
    content: "Fase 0: gitignore, env example, pyproject, Ruff, esqueleto apps/api"
    status: complete
  - id: fase-1-compose
    content: "Fase 1: Docker Compose PostgreSQL pgvector + Redis com healthchecks"
    status: in_progress
  - id: fase-2-fastapi
    content: "Fase 2: FastAPI + BaseSettings V2 + RFC 7807 + /health + OpenAPI"
    status: in_progress
  - id: fase-3-alembic
    content: "Fase 3: SQLAlchemy async + V001 documents/chunks com tenant_id"
    status: in_progress
  - id: fase-4-auth
    content: "Fase 4: JWT Bearer user_id/tenant_id em todas as rotas de dados"
    status: in_progress
  - id: fase-5-rf001
    content: "Fase 5: POST /documents 202 + worker ARQ chunk/embed"
    status: in_progress
  - id: fase-6-rf002
    content: "Fase 6: busca pgvector filtrada + HNSW V002 + score 0.75"
    status: in_progress
  - id: fase-7-rf003
    content: "Fase 7: SSE chat, cancel on disconnect, retry/circuit breaker"
    status: in_progress
  - id: fase-8-rf004
    content: "Fase 8: OpenAPI estável + SDK hey-api em packages/sdk"
    status: in_progress
  - id: fase-9-web
    content: "Fase 9: Vite React Query Zustand upload + chat SSE"
    status: in_progress
  - id: fase-10-transicao
    content: "Fase 10: batch legado, warm-up Redis, Postman"
    status: complete
  - id: fase-11-dod
    content: "Fase 11: CI, cobertura 85%, checklist RNF/DoD"
    status: in_progress
isProject: false
---

# Plano de execução — RAG AI-First (spec v2.0)

Fonte: [Sistema RAG Conversacional em Tempo Real (RAG AI-First).pdf](Sistema%20RAG%20Conversacional%20em%20Tempo%20Real%20(RAG%20AI-First).pdf) + [PROJECT_RULES.md](PROJECT_RULES.md). O inventário atual deve ser conferido junto ao código; este plano descreve a arquitetura-alvo e os critérios que ainda precisam de validação.

**Situação atual:** o repositório já contém uma implementação inicial das fases de backend e transição. O pedido do usuário autorizou continuar o desenvolvimento; os estados abaixo indicam implementação no repositório, não aprovação dos critérios de saída. Testes e validação de integração ainda precisam ser executados.

## Premissas (aprovar ou alterar)

- Monorepo: `apps/api` (FastAPI), `apps/web` (React + Vite), `packages/sdk` (OpenAPI gerado), `infra/` (Compose).
- Auth MVP: JWT Bearer com claims `user_id` e `tenant_id` (necessário para GR-IA-01). Sem IdP corporativo na primeira entrega.
- LLM/embeddings: cliente OpenAI-compatível via env (`LLM_BASE_URL`, `LLM_API_KEY`, modelo de chat e de embedding). Troca de provedor sem mudar contrato da API.
- Worker de ingestão: fila Redis com **ARQ** (encaixa na whitelist Redis; Celery não está na lista).
- Dimensão de vetor: **1536** (`text-embedding-3-small` ou equivalente); índice HNSW na migração V002.
- Frontend: **Vite + React 18** (não Next.js), conforme opção da whitelist.
- Fora do MVP local: TLS 1.3 em produção, AES-256 at-rest gerenciado pelo provedor de Postgres, retenção de auditoria 5 anos (RNF003) — só *hooks* de log e checklist de deploy.
- Cobertura Pytest ≥ 85% e CI entram a partir da Fase 3 (DoD SETIC); cada RF já nasce com teste BDD.

## Arquitetura-alvo (após todas as fases)

```mermaid
flowchart LR
  Client[React_Vite] -->|HTTP_JWT| API[FastAPI]
  Client -->|SSE| API
  API --> Redis[Redis]
  API --> PG[PostgreSQL_pgvector]
  Worker[ARQ_worker] --> Redis
  Worker --> PG
  Worker --> Embed[Embedding_API]
  API --> LLM[LLM_API]
```

Fluxo RAG: auth → filtro `tenant_id`/`user_id` **antes** da busca → chunks com score ≥ 0.75 → prompt → SSE token a token; disconnect cancela a task da LLM (GR-IA-02).

## Fase 0 — Higiene do repositório

**Objetivo:** base versionável sem app ainda.

- `.gitignore`, `.env.example` (sem segredos), `README.md` com como subir Compose.
- `apps/api/pyproject.toml`: Python 3.12, FastAPI, Pydantic V2, SQLAlchemy 2 async, Alembic, redis-py async, httpx, pytest, pytest-asyncio, ruff.
- Ruff como único linter/formatador Python.
- Estrutura vazia combinada: `apps/api/src/...`, `tests/`.

**Saída:** `pip install` / `uv sync` do backend funciona; Ruff configurado. Sem containers ainda.

## Fase 1 — Infraestrutura (pedido inicial)

**Objetivo:** Postgres com `pgvector` + Redis locais, reprodutíveis.

Arquivos previstos:

- [`infra/docker-compose.yml`](infra/docker-compose.yml): serviços `postgres` (`pgvector/pgvector:pg16` ou equivalente) e `redis:7`.
- Healthchecks, volumes nomeados, portas 5432 e 6379 só em localhost.
- Variáveis só via env: `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB`, `REDIS_URL`.
- Script/init opcional: `CREATE EXTENSION IF NOT EXISTS vector;` (também será garantido no Alembic).

**Saída (BDD):**

- Dado Compose no ar, quando `pg_isready` e `redis-cli ping`, então ambos healthy.
- Conexão SQL consegue `CREATE EXTENSION vector` (ou extensão já presente).

**Fora desta fase:** app, migrações de negócio, índices HNSW.

## Fase 2 — Esqueleto FastAPI + Pydantic V2 (pedido inicial)

**Objetivo:** API sobe, configuração tipada, erros RFC 7807, healthcheck.

- `Settings` com Pydantic v2 `BaseSettings` (não V1): DB URL async, Redis URL, JWT secret, flags LLM. Sem defaults de senha de produção no código.
- App FastAPI: lifespan async (abrir/fechar engine e Redis), rotas só `async def`.
- Handler global RFC 7807: `type`, `title`, `status`, `detail`, `instance`; `media_type=application/problem+json`.
- `GET /health`: Postgres + Redis (liveness/readiness separados se couber).
- `GET /openapi.json` já publicado pelo FastAPI (base do RF004).
- Teste: `httpx.AsyncClient` + app — health 200 com Compose; erro de validação devolve problem+json.

**Saída:** `uvicorn` local aponta para Postgres/Redis do Compose. Nenhum RF de negócio ainda.

Contrato Pydantic desta fase (DoR): `HealthResponse`, `ProblemDetails`. Homologação implícita ao aprovar o plano.

## Fase 3 — Persistência e Alembic (pré-RF001)

**Objetivo:** modelo de dados com isolamento por tenant.

Migração **V001_create_documents** (matriz de rastreabilidade):

- Extensão `vector`.
- Tabelas `documents` e `chunks` (ou `document_chunks`): `id`, `user_id`, `tenant_id`, metadados do arquivo, `content`, coluna `embedding vector(1536)`, timestamps, status de processamento (`pending|processing|ready|failed`).
- Índices B-tree em `tenant_id` / `user_id`.
- Session factory `AsyncSession`; **proibido** I/O sync nas rotas.

Testes: `test` de migração sobe schema; query com filtro de tenant (ainda sem similaridade).

**Saída:** `alembic upgrade head` no Postgres do Compose.

## Fase 4 — Autorização (pré-requisito GR-IA-01)

**Objetivo:** toda rota de dados exige JWT; contexto `user_id`/`tenant_id` injetado, nunca vindo só do body.

- Dependência FastAPI: Bearer → claims → 401 problem+json se inválido.
- Stub de usuário de dev documentado no README (gerar token de teste).
- Testes: rota protegida sem token = 401; token de tenant A não lista recurso de tenant B (fixture mínima).

**Saída:** nenhum endpoint de documento/chat sem filtro de identidade.

## Fase 5 — RF001 Ingestão e vetorização assíncrona

Contrato: `DocumentUploadSchema` (Pydantic V2). Rota `POST /api/v1/documents`.

BDD spec:

- Dado usuário autenticado e PDF válido, quando POST `/api/v1/documents`, então **202 Accepted** e job assíncrono.
- Worker: parse PDF **fora** do event loop da rota (processo ARQ); chunk + overlap; embeddings via httpx async; persistência no pgvector; status `ready`.
- Erros: PDF inválido / tipo não suportado → 4xx RFC 7807; falha de embedding não derruba o worker inteiro (status `failed`).

Testes: [`test_ingestion_pipeline.py`](apps/api/tests/test_ingestion_pipeline.py) com mocks de LLM/embedding.

**Saída:** documento de um tenant aparece como `ready` com chunks vetorizados.

## Fase 6 — RF002 Busca vetorial + índice HNSW

Contrato: `VectorQuerySchema`. Migração **V002_add_pgvector_index** (HNSW ou IVFFlat, conforme volume; HNSW no spec de transição REQ-TRANS-02).

- Similaridade **sempre** com `WHERE tenant_id = :tenant_id` (e `user_id` se o modelo de ACL for por usuário). **Filtro antes** de montar contexto LLM (GR-IA-01).
- Threshold score ≥ **0.75**.
- Meta RNF001: busca ≤ 50 ms como objetivo; medir em teste de integração com volume pequeno (não 1M vetores no MVP).

Testes: [`test_vector_search.py`](apps/api/tests/test_vector_search.py) — isolamento cross-tenant e corte por score.

**Saída:** função/serviço de retrieval reutilizável pelo chat.

## Fase 7 — RF003 Chat SSE + guardrails de LLM

Contrato: `StreamChatRequest`. `POST /api/v1/chat/stream` → `text/event-stream`, eventos `data: {token}`.

- Retrieval (Fase 6) → prompt → stream httpx/SDK async.
- GR-IA-02: cancelar task da LLM no disconnect.
- GR-IA-03: retry com backoff + circuit breaker; 429 do provedor mapeado para problem+json **ou** evento SSE de erro, conforme o stream já ter começado (definir no contrato: se nenhum token, HTTP 429 problem+json; se já streaming, evento `event: error`).
- Rate limit de API via Redis.
- Fallback gracioso se LLM primária falhar (RNF002): mensagem controlada, sem vazar stack.

Testes: [`test_sse_streaming.py`](apps/api/tests/test_sse_streaming.py) — tokens, cancelamento, 429.

**Saída:** TTFT alvo ≤ 200 ms em ambiente local sem LLM real (mock rápido); com LLM real, medir e documentar.

## Fase 8 — RF004 OpenAPI e SDK

- OpenAPI estável (`openapi.json` versionado ou gerado no CI).
- Gerar `packages/sdk` com **hey-api** (preferência da whitelist) a partir do spec.
- Teste [`test_openapi_contract.py`](apps/api/tests/test_openapi_contract.py): schemas RF001–RF003 presentes; breaking change falha o job.

**Saída:** frontend não declara tipos duplicados dos contratos de API.

## Fase 9 — Frontend (após API estável)

- Vite, TypeScript `strict`, Tailwind, Shadcn/Radix, Vitest + Testing Library.
- TanStack Query v5 para documentos; Zustand para sessão de chat + SSE.
- Zod só para validar o que o SDK não cobre em runtime (eventos SSE).
- Telas: login/dev token, upload (202 + polling de status), chat com stream.
- WCAG 2.1 AA nos componentes novos.

Verificação no browser: upload, stream, disconnect, erro 429 visível.

## Fase 10 — Transição (REQ-TRANS)

- **REQ-TRANS-01:** CLI/job batch de ingestão de pasta de PDFs legados (mesmo worker da Fase 5).
- **REQ-TRANS-02:** no startup, ping Redis + `CREATE INDEX IF NOT EXISTS` já via Alembic V002; opcional script de warm-up de cache.
- **REQ-TRANS-03:** coleção Postman + Swagger já servido pelo FastAPI.

## Fase 11 — Qualidade, CI e DoD SETIC

- Pytest + pytest-asyncio; meta ≥ 85% no `apps/api`.
- Ruff clean; no frontend ESLint/Prettier (whitelist).
- CI: Compose de teste, `alembic upgrade`, pytest, gerar SDK, typecheck TS.
- Checklist RNF003 (TLS, secrets, logs de auditoria) como item de deploy, não como feature local completa.

## Ordem e dependências

```mermaid
flowchart TD
  F0[Fase0_repo] --> F1[Fase1_Compose]
  F1 --> F2[Fase2_FastAPI]
  F2 --> F3[Fase3_Alembic]
  F3 --> F4[Fase4_JWT]
  F4 --> F5[Fase5_RF001]
  F5 --> F6[Fase6_RF002]
  F6 --> F7[Fase7_RF003]
  F7 --> F8[Fase8_RF004]
  F8 --> F9[Fase9_React]
  F5 --> F10[Fase10_batch]
  F7 --> F11[Fase11_CI]
```

Próximas etapas: validar fases 1–8 contra serviços reais, fechar lacunas de UI/CI e documentar evidências das metas não funcionais. Produção exige configuração e validação próprias.

## Fora de escopo até nova aprovação

- Next.js, Pydantic V1, Celery, duplicar tipos TS, busca vetorial sem tenant, I/O sync em `async def`.
- Implementação completa de auditoria 5 anos, HSM, e cluster HA 99.9%.
