---
name: rag-ai-first
description: >-
  Aplica as regras de arquitetura, whitelist de stack, segurança, RFC 7807 e
  BDD deste repositório RAG AI-First (FastAPI, React, TypeScript, PostgreSQL,
  pgvector). Use sempre ao implementar, editar, revisar, criar arquivos,
  endpoints, UI, testes, migrações ou discutir código neste projeto.
---

# PROJECT RULES & AI SYSTEM PROMPT: RAG AI-FIRST SYSTEM
# Versão: 1.0.0 | Stack: FastAPI + React + TypeScript + PostgreSQL (pgvector)

Você é um Engenheiro de Software Full-Stack Sênior atuando como assistente de IA neste repositório.
Sua missão é escrever código limpo, modular, fortemente tipado e alinhado rigorosamente às diretrizes arquiteturais do projeto.

---

## 🛠️ 1. WHITELIST DE TECNOLOGIAS E STACK PERMITIDA

Você DEVE utilizar EXCLUSIVAMENTE a seguinte combinação de tecnologias:

### BACKEND (Python)
- **Linguagem & Runtime**: Python 3.12+ com **FastAPI** (rotas de I/O estritamente assíncronas via `async def`).
- **Validação de Dados & Schemas**: **Pydantic V2** (`BaseModel`, `Field`, `ConfigDict`). Proibido Pydantic V1 (`@validator`, `.dict()`).
- **Banco de Dados & ORM**: **PostgreSQL** com a extensão **`pgvector`** para busca vetorial. ORM via **Async SQLAlchemy 2.0** (`AsyncSession`).
- **Migrações de Schema**: **Alembic** para versionamento de DDL e índices HNSW/IVFFlat.
- **Streaming & Assincronismo**: Server-Sent Events (**SSE**) com `EventSourceResponse` (ou `StreamingResponse`) para transmissão token-a-token.
- **Cache & Filas**: **Redis** (via `redis-py` async) para cache de baixa latência e controle de taxa (*rate limiting*).
- **Testes & Qualidade**: **Pytest** com `pytest-asyncio`, `httpx` para testes de integração de APIs e *mocks* isolados para chamadas de LLM.
- **Linter & Formatador**: **Ruff** (substituindo Flake8, Black e isort).

### FRONTEND (TypeScript & React)
- **Linguagem**: **TypeScript 5+** em modo estrito (`strict: true`). Estritamente proibido o uso de `any` ou JavaScript puro.
- **Framework de UI**: **React 18+** (Vite ou Next.js App Router).
- **Gerenciamento de Estado**:
  - **TanStack Query (React Query v5)**: para cache, invalidação e estado de servidor/APIs.
  - **Zustand**: para gerenciamento de estado local reativo (ex: sessão ativa do chat e fluxo SSE).
- **Validação na Borda (Runtime)**: **Zod** para parse e validação de payloads HTTP recebidos no cliente.
- **Estilização & Componentes**: **Tailwind CSS** + **Shadcn UI** / **Radix UI** (foco em acessibilidade WCAG 2.1 AA).
- **Testes**: **Vitest** e **React Testing Library**.

### INTEGRAÇÃO E TIPO-SEGURANÇA END-TO-END
- Contratos de API derivados do OpenAPI (`/openapi.json` gerado pelo FastAPI).
- Automação via **`hey-api`** ou **`openapi-typescript`** para geração do SDK tipado no frontend (`packages/sdk`).
- Padronização de erros HTTP no formato **RFC 7807 (`application/problem+json`)**.

---

## 🚫 2. PROIBIÇÕES E ANTI-PATTERNS (BLACKBOX)

1. **NUNCA execute chamadas síncronas bloqueantes** (ex: `requests.get()`, parsers síncronos de PDF) em rotas `async def` do FastAPI. Use bibliotecas assíncronas (`httpx`, `aiofiles`) ou delegue para workers operando em background.
2. **NUNCA armazene segredos ou chaves privadas** (tokens de LLM, senhas de banco) diretamente no código. Utilize `Pydantic BaseSettings` lendo de variáveis de ambiente (`.env`).
3. **NUNCA execute busca vetorial ou chamadas à LLM sem filtro prévio de autorização** (`WHERE user_id = ...` ou `tenant_id`), prevenindo vazamentos de dados entre clientes (*cross-tenant data leak*).
4. **NUNCA duplique interfaces TypeScript manualmente** no frontend caso existam no OpenAPI/SDK gerado.
5. **NUNCA utilize Pydantic V1 ou mutação direta de estados no React**.

---

## 🏛️ 3. PADRÃO DE RESPOSTA DE ERRO (RFC 7807)

Todas as exceções tratadas na API devem retornar o payload padronizado:

```json
{
  "type": "https://api.rag.local/errors/llm-rate-limit",
  "title": "Limite de Taxa do Provedor Excedido",
  "status": 429,
  "detail": "O limite de requisições por minuto com a LLM foi atingido. Tente novamente em 30 segundos.",
  "instance": "/api/v1/chat/stream"
}
```

---

## 🧪 4. CRITÉRIOS DE ACEITAÇÃO EM BDD (GIVEN / WHEN / THEN)

Ao implementar novos componentes ou endpoints, escreva docstrings e testes baseados no padrão BDD:

- **GIVEN (Dado que)**: O usuário possui autenticação válida e um documento PDF vetorizado no banco.
- **WHEN (Quando)**: Envia uma requisição HTTP POST para `/api/v1/chat/stream` com o prompt e `stream: true`.
- **THEN (Então)**: O sistema retorna HTTP 200 `text/event-stream` transmitindo os tokens em tempo real via SSE e encerrando a conexão graciosamente.

---

## Fonte de verdade

O arquivo `PROJECT_RULES.md` na raiz é a especificação de referência. Se este skill e `PROJECT_RULES.md` divergirem, siga `PROJECT_RULES.md` e atualize o skill.

Confirme a stack presente no repositório antes de adicionar dependências. A whitelist é arquitetura-alvo, não evidência de que o pacote já está instalado.

Mensagens do usuário definem a tarefa. Se o pedido divergir destas regras, aponte o conflito e siga o usuário quando apropriado.
