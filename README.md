# RAG AI-First

Aplicação local para consultar documentos com busca vetorial e respostas em streaming. O repositório reúne uma API FastAPI, worker de ingestão ARQ, PostgreSQL com pgvector, Redis e interface React.

## Pré-requisitos

- Python 3.12+
- Node.js 22+ e npm
- Docker com Docker Compose
- Ollama instalado localmente para chat e embeddings sem custo por token

## Configuração local

1. Instale o Ollama e execute `ollama pull qwen2.5:3b` e `ollama pull nomic-embed-text`.
2. Na raiz, copie `.env.example` para `.env` e mantenha `OLLAMA_URL=http://127.0.0.1:11434`.
3. Inicie o Ollama antes da API. O modelo de chat e o de embeddings rodam localmente; nenhum prompt ou documento precisa ser enviado a um provedor externo.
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

   As configurações `docker-compose.yml` e `infra/docker-compose.yml` usam o mesmo projeto,
   porta local `5433` e volumes nomeados; ambas preservam os mesmos dados.

7. Aplique as migrações, indexe o CDC interno e gere o contrato OpenAPI e o SDK TypeScript. O seeder considera somente a Lei 8.078/1990, sem as leis e decretos anexados ao arquivo-fonte:

   ```powershell
   Set-Location apps/api
   alembic upgrade head
   python -m rag_api.scripts.seed_cdc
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

A interface abre diretamente no workspace de estudo do CDC, sem tela de login. Em modo local, ela solicita automaticamente um token de desenvolvimento para acessar as rotas protegidas; `DEV_AUTH_ENABLED` deve permanecer ativo somente nesse ambiente. O chat envia uma requisição autenticada `POST`, lê eventos SSE e cancela o fluxo quando você interrompe a geração. O upload aceita PDF e TXT, com limite local configurável por `MAX_UPLOAD_BYTES`; o worker ARQ processa os arquivos em segundo plano e a tela acompanha o status até ficarem prontos para consulta.

## Estudar o CDC e comparar documentos

O Código de Defesa do Consumidor é indexado no banco pelo comando `python -m rag_api.scripts.seed_cdc`; não é necessário enviar o CDC pela interface. Para comparar um documento, envie um contrato, termo ou política de troca/devolução em PDF ou TXT e aguarde o estado **Pronto**.

- PDFs precisam conter texto selecionável. PDFs digitalizados como imagem não são lidos, pois esta versão não inclui OCR.
- Arquivos TXT devem estar codificados em UTF-8. O limite padrão é 25 MiB (`MAX_UPLOAD_BYTES`).
- O upload apenas indexa o conteúdo. Depois que estiver pronto, faça uma pergunta no chat para recuperar trechos do documento e do CDC, por exemplo: “Compare a regra de cancelamento deste contrato com o Art. 51 do CDC”.
- A duração da requisição de envio cobre a transferência, validação e enfileiramento. O tempo total até **Pronto** também inclui extração de texto, divisão em trechos, geração local de embeddings pelo Ollama e gravação no pgvector. O chat só gera uma resposta quando você envia uma pergunta.
- Documentos enviados ficam associados à identidade local da sessão. Use arquivos públicos ou sem dados pessoais durante os testes.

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
- A API usa Ollama localmente para chat e embeddings; nao exige chave ou creditos externos.
