# RAG AI-First

Aplicação local para consultar documentos com busca vetorial e respostas em streaming. O repositório reúne uma API FastAPI, worker de ingestão ARQ, PostgreSQL com pgvector, Redis e interface React.

## Pré-requisitos

- Python 3.12+
- Node.js 22+ e npm
- Docker com Docker Compose
- Chave do Google AI Studio para acessar a Gemini API no Free Tier

## Configuração local

1. Crie uma chave no [Google AI Studio](https://aistudio.google.com/app/apikey). Na raiz, copie `.env.example` para `.env`, informe a chave em `GEMINI_API_KEY` e troque `JWT_SECRET` por um valor local. Nao coloque a chave em commits ou mensagens.
2. A configuracao usa `gemini-embedding-001` com vetores de 768 dimensoes e `gemini-3.8-flash` para chat. A API pode iniciar sem chave, mas recursos de IA retornarao erro ate configurar `GEMINI_API_KEY`.
3. O Free Tier tem cotas sujeitas a alteracoes. O Google informa que dados enviados no nivel gratuito podem ser usados para melhorar produtos; use somente dados publicos ou sinteticos. Quando a cota acabar, a API retorna erro e nao troca para provedor pago.
4. Crie e ative um ambiente virtual Python:

   ```powershell
   python -m venv apps/api/.venv
   apps/api/.venv/Scripts/Activate.ps1
   ```

   No macOS/Linux, use `source apps/api/.venv/bin/activate`.
5. Instale a API e as ferramentas de desenvolvimento:

   ```powershell
   Set-Location apps/api
   python -m pip install -e ".[dev]"
   Set-Location ../..
   ```

   A configuração da API carrega o `.env` da raiz, mesmo quando os comandos são executados em `apps/api`.
6. Inicie Postgres e Redis:

   ```powershell
   docker compose up -d
   ```

7. Aplique as migrações e gere o contrato OpenAPI e o SDK TypeScript. `npm install` instala a versão fixada do gerador; execute novamente a geração sempre que o contrato mudar:

   ```powershell
   Set-Location apps/api
   alembic upgrade head
   python -m rag_api.cli.export_openapi
   Set-Location ../..
   npm install
   npm run generate:sdk
   ```
8. Em três terminais, na pasta `apps/api`, inicie a API e o worker; na raiz, inicie a interface:

   ```powershell
   # Terminal 1 — apps/api
   Set-Location apps/api
   uvicorn rag_api.main:app --reload
   ```

   ```powershell
   # Terminal 2 — apps/api
   Set-Location apps/api
   arq rag_api.worker.WorkerSettings
   ```

   ```powershell
   # Terminal 3 — raiz
   npm run dev:web
   ```

9. Abra `http://127.0.0.1:5173`.

Na tela inicial, o formulário usa o endpoint de autenticação de desenvolvimento. O chat envia uma requisição autenticada `POST`, lê eventos SSE e cancela o fluxo quando você interrompe a geração. O upload aceita PDF e TXT, com limite local configurável por `MAX_UPLOAD_BYTES`; a tela acompanha o processamento e avisa quando o documento está pronto.

## Verificações

Execute os comandos Python em `apps/api` e os comandos npm na raiz:

```powershell
Set-Location apps/api
ruff check src tests
ruff format --check src tests
pytest
Set-Location ../..
```

```powershell
npm run typecheck:web
npm run test:web
npm run build:web
```

O workflow [.github/workflows/ci.yml](.github/workflows/ci.yml) instala as dependências, executa Ruff e Pytest com o limite de cobertura configurado, aplica as migrações em um Postgres com pgvector e gera o SDK antes de verificar, testar e compilar a interface.

## Contratos e chamadas de exemplo

- Regras de entrada e conclusão das tarefas (DoR/DoD) e matriz RACI: [docs/governance.md](docs/governance.md).

- Swagger/OpenAPI: `http://127.0.0.1:8000/docs` e `http://127.0.0.1:8000/openapi.json`.
- Coleção Postman: [docs/RAG-AI-First.postman_collection.json](docs/RAG-AI-First.postman_collection.json). Em Postman, importe a coleção, emita um token de desenvolvimento e envie um PDF/TXT para testar ingestão, status, busca e chat SSE.
- O SDK em `packages/sdk/src/generated` é produzido a partir do contrato exportado; não edite tipos gerados à mão.
- Critérios de aceite e evidências ainda exigidas para produção: [docs/production-readiness.md](docs/production-readiness.md).

## Limites desta versão

- `DEV_AUTH_ENABLED` deve ficar desativado fora do ambiente local. Login corporativo/IdP ainda não está implementado.
- TLS 1.3, criptografia em repouso, retenção de auditoria por cinco anos e disponibilidade de 99,9% dependem da infraestrutura e do processo de operação de produção.
- As metas de TTFT e latência de busca precisam de medições com um provedor LLM e volumes representativos; o repositório ainda não registra esses resultados.
- A API usa exclusivamente o Gemini configurado por `GEMINI_API_KEY`; nao existe fallback para outro provedor. Cota gratuita, modelos e politica de dados podem mudar conforme as regras do Google.
