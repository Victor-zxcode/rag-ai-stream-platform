# Checklist de prontidão para produção

Este checklist separa os requisitos funcionais já implementados das garantias que dependem de ambiente, operação ou medição. Nenhum item abaixo deve ser tratado como aprovado sem evidência anexada ao release.

| Requisito | Estado no código local | Evidência necessária antes de produção |
|---|---|---|
| RN-NEG-001: reduzir em 60% o tempo de consulta | Não medido | Definir tarefas e documentos representativos, registrar tempo atual e tempo com RAG, comparar uma amostra de usuários e guardar resultados agregados. |
| RNF001: TTFT ≤ 200 ms | Não medido com provedor real | Instrumentar tempo de autenticação, embedding, retrieval, conexão LLM e primeiro evento SSE; medir p50/p95 e separar ambiente local de produção. |
| RNF001: busca ≤ 50 ms com 1 milhão de vetores | Não validado nessa escala | Carga isolada representativa, plano de execução do Postgres, configuração HNSW, filtros de tenant/usuário, concorrência e latência p95/p99. |
| RNF002: fallback de chat | Implementado como opção por configuração | Configurar um segundo provedor aprovado, testar indisponibilidade, 429, circuito aberto, falha antes do primeiro token e indisponibilidade simultânea. |
| RNF002: disponibilidade ≥ 99,9% | Não garantida pelo código local | Definir SLO e janela de medição; implantar réplicas, health checks, alertas, backups, restore testado e procedimento de resposta a incidentes. |
| RNF003: TLS 1.3 em trânsito | Fora da API local | Terminar TLS em gateway/load balancer gerenciado, validar certificados e impedir tráfego externo em HTTP. |
| RNF003: AES-256 em repouso | Depende do Postgres/storage de produção | Habilitar criptografia gerenciada, documentar gestão e rotação de chaves e testar restauração dos backups criptografados. |
| RNF003: auditoria imutável por 5 anos | Ainda não implementada | Definir eventos e dados mínimos, exportar para armazenamento com retenção imutável, controlar acesso, sincronizar relógios e testar busca e retenção. |
| RNF004: cobertura backend ≥ 85% | 47 testes passaram localmente (o smoke test de servicos e ignorado sem Docker); cobertura medida em 89,73%; Ruff e formatação passaram | Guardar o relatório de uma execução CI da revisão a ser publicada. |
| Contrato OpenAPI e SDK | Geração configurada no CI | Guardar o artefato gerado e confirmar que mudanças incompatíveis falham no typecheck do frontend. |
| Autenticação de produção | Apenas JWT MVP e token de desenvolvimento | Integrar IdP, validar emissor/audiência/rotação, desativar `DEV_AUTH_ENABLED` e revisar autorização por tenant e usuário. |

## Critérios mínimos de publicação

- `DEV_AUTH_ENABLED=false` e nenhuma chave de teste ou segredo de desenvolvimento no ambiente.
- Revisão de autorização confirmando que ingestão, status, retrieval e contexto enviado a qualquer provedor LLM continuam filtrados por `tenant_id` e `user_id`.
- Testes de migração, API e frontend aprovados na CI; relatório de cobertura backend acima do limite configurado.
- Plano de backup/restore, retenção, rotação de chaves, logs, métricas, alertas, rollback e resposta a incidente revisado por quem opera o serviço.
- Medições de desempenho e produtividade anexadas ao release, com dataset, configuração, número de execuções e percentis registrados.

HNSW é um índice aproximado. A documentação do pgvector registra que os filtros WHERE são aplicados depois da busca aproximada e podem reduzir os resultados para filtros seletivos; considere iterative scans, índices dos filtros ou particionamento por tenant após medir recall e latência com dados representativos. Consulte https://github.com/pgvector/pgvector#filtering.

A integração com Postgres e Redis não foi executada localmente porque Docker não está instalado. O CI agora inicia esses serviços, aplica migrações e roda um smoke test real da rota de saúde incluindo Postgres, Redis e conexão ARQ. TLS, criptografia em repouso, retenção de auditoria, disponibilidade e resultados de desempenho são propriedades do sistema implantado. A API local e o Compose deste repositório, sozinhos, não as comprovam.
