# Plano — 0067

Backend (heartbeat, ciclo único, checagem de prontidão), uma migration, dois workflows agendados e
um script Node de decisão de alerta. Contrato REST inalterado: `GET /api/health` continua sendo o
health check do Render e não passa a depender do worker (senão o Render reiniciaria a API por
causa de um worker parado).

## Decisões

- **Sem endpoint público novo.** A checagem de prontidão é um comando
  (`python -m app.operations.readiness`) que lê o banco diretamente e imprime JSON. O workflow de
  alerta já tem a URL do banco Stage no environment `stage-validation`; assim, contagens internas
  não ficam expostas na internet e não há token novo para gerenciar. A disponibilidade da API é
  medida de fora, pelo `GET /api/health` público.
- **Heartbeat em tabela própria.** `worker_heartbeats` (uma linha por nome de worker, `monitoring`):
  `cycle_started_at`, `cycle_finished_at` (timestamptz), `status`
  (`ok` | `waiting_integration` | `failed`) e `listings_checked`. Gravado em sessão própria ao fim
  de cada ciclo; falha ao gravar o heartbeat é registrada em log sem derrubar o worker. RLS
  habilitado como nas demais tabelas `public` (Supabase de stage).
- **Integração não autorizada x falha da integração.** `integration_not_configured` vira
  `waiting_integration` (worker vivo, não alerta). Qualquer outro erro ao montar o cliente (ex.:
  renovação do token OAuth) ou exceção do ciclo vira `failed`.
- **Ciclo único.** `python -m app.monitoring.worker --once` executa `run_once()` (o mesmo usado pelo
  laço contínuo) e sai com 0 para `ok`/`waiting_integration` e 1 para `failed`.
- **Sinais** em `app/operations/readiness.py`, com relógio injetável:
  - banco: `SELECT 1` com prazo curto; exceção vira `unavailable` com só o nome do tipo em log;
  - migrations: `alembic_version` x head do `ScriptDirectory` do código em execução;
  - worker: idade de `cycle_finished_at` ≤ `OPS_WORKER_MAX_AGE_SECONDS` e status ≠ `failed`;
  - atraso: produtos com vínculo ativo e `next_check_at < now - OPS_MAX_CHECK_DELAY_SECONDS`
    (conta e maior atraso);
  - integração: produtos com vínculo ativo e `failure_count >= OPS_MAX_CONSECUTIVE_FAILURES`
    (`failure_count` já é zerado no sucesso; spec 0013).
  - Padrões: worker 900 s, atraso 7200 s, falhas 3. Stage usa worker 5400 s (cron de 30 min com
    folga para os atrasos do GitHub). Validação igual a `MONITOR_*` (inteiro e faixa).
  - Saída: JSON com `status` geral, cada sinal e limiares; código 0 saudável, 1 alerta, 2 config
    inválida.
- **Workflows** (rodam a partir de `develop`, que é a branch padrão exigida pelo `schedule`, mas
  fazem checkout de `stage` para executar o código implantado e comparar a head certa):
  - `stage-monitoring-worker.yml`: cron `5,35 * * * *` + `workflow_dispatch`; `concurrency` sem
    cancelamento; segredos do `stage-validation`; flag de `vars.STAGE_MERCADOLIVRE_THIRD_PARTY_VALIDATED`
    (padrão `false`); `MONITOR_BATCH_LIMIT=20`, `MONITOR_MAX_CONCURRENCY=1`.
  - `stage-operational-alerts.yml`: cron `20,50 * * * *` + `workflow_dispatch`; sonda o health
    público com novas tentativas (Render pode estar dormindo), roda a checagem e chama
    `.github/scripts/ops-alert.cjs`, que decide e aplica abrir/comentar/fechar a Issue com rótulo
    `ops-alert`. Permissão `issues: write`. A URL pública vem de `vars.STAGE_API_URL`.
- **Decisão de alerta** pura em `decideAlert(openIssue, failingSignals)`; a assinatura dos sinais
  em falha fica num marcador HTML no corpo/comentário, para comentar só quando ela muda.

## Decisões caras de reverter

- Migration `20261203workerheartbeat` cria `worker_heartbeats` (reversível com `DROP TABLE`; só
  dado operacional).
- O cron consome minutos do GitHub Actions (repositório público: sem custo).

## Testes (TDD)

- Unitários SQLite: heartbeat em cada desfecho do ciclo, `--once` e códigos de saída, cada sinal
  saudável/falha/recuperação, limiares inválidos, relatório sem segredos.
- Integração PostgreSQL: checagem contra banco migrado (head real), migration atrás (downgrade de
  um passo) e banco indisponível; migration da tabela (upgrade/downgrade, RLS).
- Node (`node --test`): matriz de decisões do alerta e chamadas REST com `fetch` simulado.
- Workflows: teste de estrutura (cron, checkout de `stage`, concurrency, permissões) em pytest,
  como `test_stage_start.py`.
