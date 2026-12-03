# Verificação — 0067

Ambiente: Windows 11, Python 3.13 (`uv`), Node 22, worktree
`.worktrees/feature-0067-issue-130-prontidao-alertas-operacionais` a partir de `origin/develop`
(`f3b3489`). PostgreSQL 17 descartável em container (`postgres:17-alpine`, `127.0.0.1:15467`,
banco `bestprice_test`) para `TEST_DATABASE_URL` e para a demonstração.

## Red (antes da implementação)

| Teste | Falha observada | Motivo esperado |
|---|---|---|
| `tests/test_worker_heartbeat.py` | `ModuleNotFoundError: No module named 'app.monitoring.models'` | Heartbeat inexistente |
| `tests/test_operational_readiness.py` | Erro de coleta: `app.operations` inexistente | Checagem inexistente |
| `test_migration_behind_head_is_reported_on_real_postgres` (PostgreSQL) | Relatório inteiro `database=failed` (`ProgrammingError`): com a migration atrás, `worker_heartbeats` não existe | Bug real encontrado: corrigido isolando cada sinal num savepoint (`_guarded`) |
| `test_rls_migration_integration.py` | Inventário de tabelas `public` sem `worker_heartbeats` | Guarda funcionando; tabela adicionada ao inventário |
| `ops-alert.test.cjs` | Escrito junto com o script; mutação "comentar sempre" fez 2 de 8 testes falharem | Os testes pegam a regra de não repetir comentário |

## Portões

| Comando | Resultado |
|---|---|
| `node .agents/scripts/gates.mjs --scope backend` (com `TEST_DATABASE_URL`) | install, lint, test e complexity ✔; **666 passed, 4 skipped** (após a revisão; 660 antes) (scripts POSIX de stage no Windows); nenhum bloco rank ≥ D |
| `node .agents/scripts/gates.mjs --scope automation` | test e harness ✔; `node --test .github/scripts/*.test.cjs`: **59 pass, 0 fail** (após a revisão) |

CI da PR #381: a primeira execução falhou em `quality / Automation` porque o actionlint/shellcheck
apontou SC2034 (variável de laço `attempt` sem uso em `stage-operational-alerts.yml`). Corrigida em
`a493fbe`. Na execução 47127411310 todos os checks passaram (Automation, Backend, Frontend,
Commit/PR policy, Secrets e CI).

## Demonstração controlada (AC14)

Script fora do repositório: roda a CLI real `python -m app.operations.readiness` e o worker real
`python -m app.monitoring.worker --once` contra o PostgreSQL migrado, provoca cada estado por SQL
ou parando o container, e passa o JSON e o status HTTP pelo `failingSignals`/`decideAlert` reais
de `.github/scripts/ops-alert.cjs`, carregando o estado da Issue de uma linha para a seguinte.
Limiares padrão (worker 900 s, atraso 7200 s, falhas 3).

| Estado | Saída | Sinais | Falhas | Ação do alerta |
|---|---|---|---|---|
| Sem ciclo do worker | 1 | database=ok migrations=ok worker=failed check_delay=ok integration=ok | worker | open |
| Recuperado: ciclo `waiting_integration` (`--once` saiu 0) | 0 | todos ok | — | close |
| Saudável (sem mudança) | 0 | todos ok | — | none |
| Worker parado (heartbeat de 20 min > 15) | 1 | worker=failed | worker | open |
| Worker recuperado | 0 | todos ok | — | close |
| Consulta atrasada 3 h, worker `waiting_integration` | 0 | check_delay=paused | — | none |
| Consulta atrasada 3 h, worker com integração ativa (> 2 h) | 1 | check_delay=failed | check_delay | open |
| Atraso + 3 falhas consecutivas | 1 | check_delay=failed integration=failed | check_delay,integration | comment |
| Consulta bem-sucedida: atraso e falhas recuperados | 0 | todos ok | — | close |
| API pública sem resposta | 0 | todos ok | api | open |
| API recuperada | 0 | todos ok | — | close |
| Migration atrás da head | 1 | migrations=failed | migrations | open |
| Migration recuperada | 0 | todos ok | — | close |
| Banco parado (`docker stop`) | 1 | database=failed | database | open |

O JSON com o banco parado contém só `checked_at`, `thresholds` e `{"database": {"status": "failed"}}`.
A falha persistente sem mudança (sem comentário novo) e o ciclo `failed` do worker estão cobertos
pelos testes unitários (`ops-alert.test.cjs`, `test_worker_signal_fails_and_recovers[failed]`).

Primeira execução da demonstração descartada: a limpeza inicial do script falhou por FK e o caso
"API sem resposta" foi mascarado por `${2:-200}` no script; ambos eram defeitos do script de
demonstração, corrigidos antes da execução registrada acima.

## Revisão independente (`arch-reviewer`)

Sem bloqueantes. Achados e tratamento:

| # | Achado | Tratamento |
|---|---|---|
| 1 | Importante: antes da promoção, o worker agendado rodaria o laço antigo de `stage` até o timeout e o alerta abriria `readiness_check` | Passo de guarda nos dois workflows: sem `--once`/checagem em `stage`, `::notice` e fim sem falha; teste de estrutura confere que todos os passos seguintes dependem da guarda |
| 2 | Importante: conta operadora ausente (flag ligado) virava `failed`, contra o texto da spec | Decisão: exige ação, é falha. Spec ajustada; teste `test_missing_operator_account_with_flag_on_is_a_failed_cycle` |
| 3 | Importante: com a integração desligada, `check_delay` alertaria para sempre | `check_delay` vira `paused` (informativo) quando o último ciclo é `waiting_integration`; teste e linha nova na demonstração; spec e runbook ajustados |
| 4 | Menor: `--once` saía 0 sem gravar o heartbeat | `run_once_recorded` devolve se gravou; `--once` sai 1 (`test_once_fails_when_heartbeat_cannot_be_recorded`, Red antes) |
| 5 | Menor: laço contínuo sem teste | `test_continuous_worker_survives_a_failed_cycle` |
| 6 | Menor: logs de Actions são públicos | Aceito e documentado no runbook (só IDs, tipos e códigos) |
| 7 | Menor: banco caindo no meio da checagem | Aceito e documentado no runbook |
| 8 | Processo: verificação, runbook, PROGRESS | Este arquivo, runbook e sincronização de documentação |

Red dos achados 2–5: 6 testes falharam pelo motivo esperado (o de conta ausente já passava; cobre
o comportamento decidido) antes das correções.

## Execução em stage (AC11, AC12, AC14)

Depois da promoção (PR #382, merge `7749923` em `stage`), o CI de `stage` passou e o Render fez o
deploy. A API e o Pages responderam `GET /api/health` 200 com `{"status":"ok","database":"ok"}`.
Os workflows foram disparados por `workflow_dispatch` em `develop`. A falha controlada usou a
variável de repositório `STAGE_OPS_WORKER_MAX_AGE_SECONDS=60`, removida em seguida. As variáveis do
repositório voltaram a ser só `PROJECT_NUMBER` e `PROJECT_OWNER`.

| Hora (UTC) | Execução | Situação | Resultado observado |
|---|---|---|---|
| 14:56 | Stage monitoring worker [47132459459](https://github.com/SamiaLuvanice/bestprice/actions/runs/47132459459) | Código novo em stage; flag `false` | Guarda não pulou; log `Monitoramento aguardando integração autorizada`; `--once` com sucesso (heartbeat `waiting_integration`) |
| 14:57 | Stage operational alerts [47132641658](https://github.com/SamiaLuvanice/bestprice/actions/runs/47132641658) | Saudável | Health público 200; `migrations` `applied`=`expected`=`20261203workerheartbeat`; `worker` ok (`waiting_integration`, 62 s); `check_delay` 0 atrasados; `integration` 0 com falhas; ação `none`, nenhuma Issue |
| 14:58 | [47132844233](https://github.com/SamiaLuvanice/bestprice/actions/runs/47132844233) | Falha controlada (limite 60 s; idade 135 s) | `Sinais com falha: worker; ação: open`; Issue [#383](https://github.com/SamiaLuvanice/bestprice/issues/383) aberta com rótulo `ops-alert`, detalhe do sinal, link do runbook e da execução, sem segredos |
| 14:59 | [47133073838](https://github.com/SamiaLuvanice/bestprice/actions/runs/47133073838) | Mesma falha persistente | Ação `none`; Issue continua aberta com 0 comentários |
| 15:00 | [47133264041](https://github.com/SamiaLuvanice/bestprice/actions/runs/47133264041) | Variável removida (limite padrão 5400 s) | `Sinais com falha: nenhum; ação: close`; comentário "Recuperado: todos os sinais saudáveis" e Issue #383 fechada como `completed` |

A migração `20261203workerheartbeat` na head comprova que o Render aplicou a cadeia de migrations
no deploy, inclusive a `20261202pricextremes` da spec 0066.

A transição "sinais mudaram → comentar" não foi provocada em stage; ela está coberta pelos testes
de `ops-alert.test.cjs` e pela demonstração local.

## Critérios de aceite

| AC | Evidência |
|---|---|
| AC01 | `test_report_never_contains_secrets_or_personal_data`, `test_unavailable_database_reports_only_database_failure` (senha e host fora do JSON e do log); números e limiares em `test_all_signals_healthy` |
| AC02 | `test_all_signals_healthy`; integração `test_worker_heartbeat_makes_readiness_healthy_on_real_postgres`; demonstração |
| AC03 | `test_unavailable_database_reports_only_database_failure`, `test_cli_without_database_configuration_reports_alert`; demonstração "Banco parado" |
| AC04 | `test_migration_behind_head_fails_and_shows_both_versions`, `test_missing_alembic_version_fails`, `test_migration_behind_head_is_reported_on_real_postgres`; demonstração |
| AC05 | `test_worker_signal_fails_and_recovers[missing/stale/failed]`, `test_waiting_integration_counts_as_alive_worker`; demonstração |
| AC06 | `tests/test_worker_heartbeat.py` (ok, waiting, erro de integração, exceção do ciclo, erro ao montar o cliente, falha ao gravar o heartbeat, uma linha só) |
| AC07 | `test_overdue_active_product_fails_check_delay_and_recovers` (vínculo inativo e atraso dentro do limite não contam); demonstração |
| AC08 | `test_consecutive_failures_at_threshold_fail_integration_and_success_recovers`; demonstração |
| AC09 | `test_settings_defaults_and_overrides`, `test_invalid_threshold_is_rejected_with_clear_message`, `test_cli_rejects_invalid_configuration_with_exit_code_2` |
| AC10 | `test_once_flag_runs_a_single_cycle_and_maps_exit_code`; `--once` real saiu 0 na demonstração |
| AC11 | `tests/test_stage_operations_workflows.py` (cron, `ref: stage`, `concurrency`, flag padrão `false`, pausa). Execução real em stage: ciclo `waiting_integration` (run 47132459459) |
| AC12 | `ops-alert.test.cjs` (abrir com rótulo, manter, comentar, fechar); estrutura do workflow testada. Em stage: abrir, manter e fechar (#383) |
| AC13 | Runbook em `docs/apps/infraestrutura.md`, seção "Prontidão e alertas operacionais — spec 0067" |
| AC14 | Demonstração local e execução em stage acima |

## Pendências explícitas

- **Execução agendada (cron):** entre 14:38 UTC (workflows registrados) e 16:08 UTC de
  03/12/2026, nenhuma execução com evento `schedule` foi criada para `stage-monitoring-worker.yml`
  (`5,35 * * * *`) nem para `stage-operational-alerts.yml` (`20,50 * * * *`); só os disparos
  manuais acima rodaram. A causa não está comprovada. A Issue #389 move o cron para `17,47` e
  `2,32`; a execução agendada ainda precisa ser observada.

- O ciclo real do worker com a API oficial continua pendente desde a spec 0013 (flag desligado).
