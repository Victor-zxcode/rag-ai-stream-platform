# Governança de desenvolvimento

Este documento registra os papéis e critérios de entrada/saída definidos na especificação de requisitos v2.0. Os papéis são funções do processo; devem ser associados a pessoas pela equipe do projeto.

## Matriz RACI

| Atividade | Responsável (R) | Aprovador (A) | Consultado (C) | Informado (I) |
|---|---|---|---|---|
| Definição de contratos Pydantic | Dev Backend | Tech Lead | Dev Frontend | Product Owner |
| Validação de guardrails de IA | Tech Lead | Segurança / Arquiteto | Especialista IA | Equipe QA |
| Execução de testes BDD | Equipe QA | Tech Lead | Dev Backend / Frontend | Product Owner |
| Aprovação de Pull Requests | Tech Lead | Tech Lead | Equipe Dev | Stakeholders |

## Definition of Ready

Uma tarefa está pronta para desenvolvimento quando:

- O contrato Pydantic V2 foi definido e aprovado pelo Tech Lead.
- Os critérios de aceitação estão descritos em Given / When / Then (Dado / Quando / Então).
- As regras de autorização e os filtros de segurança estão mapeados.

## Definition of Done

Uma tarefa está concluída quando:

- A cobertura de testes unitários e de integração do backend é de pelo menos 85%.
- Ruff não aponta problemas no backend.
- As migrações Alembic e o pipeline de CI/CD aplicável foram executados com sucesso.
- O frontend passa typecheck, testes Vitest/Testing Library e build de produção.

### Divergência de ferramentas no frontend

A especificação lista ESLint e Prettier no DoD, enquanto a whitelist `PROJECT_RULES.md` determina a stack permitida e o plano atual escolheu não adicionar essas ferramentas. Para seguir a whitelist existente, os gates atuais do frontend são TypeScript strict, Vitest/Testing Library e build. A exigência de ESLint/Prettier permanece como divergência a ser resolvida pelo responsável técnico do projeto antes de ser declarada atendida.

## Evidência local registrada

- Backend: 47 testes aprovados e cobertura de 89,73% nesta revisão; Ruff e formatação aprovados.
- Frontend: 5 testes, typecheck e build aprovados na revisão anterior às últimas alterações exclusivamente no backend/documentação.
- Alembic: cadeia reconhecida com revisão `0002` como head. A execução das migrações contra Postgres ainda depende do ambiente Docker/serviços.
- Integração contínua: workflow configurado em `.github/workflows/ci.yml`; ainda requer uma execução CI no provedor do repositório.
