# Tarefas — 0067

Cada tarefa só fecha com evidência registrada em `verification.md`.

## Preparação

- [x] P1 — Issue #130, branch `feature/0067-issue-130-prontidao-alertas-operacionais` a partir de `origin/develop` (`f3b3489`).
- [x] P2 — Spec e plano; decisões do responsável registradas (cron no GitHub Actions, alerta por Issue).

## Backend

- [x] B1 — Red: heartbeat por ciclo e `--once` (SQLite).
- [x] B2 — Modelo e migration `worker_heartbeats` com RLS; `run_once` e `--once`.
- [x] B3 — Red: sinais de prontidão, limiares e relatório sem segredos.
- [x] B4 — `app/operations/readiness.py` e CLI.
- [x] B5 — Integração PostgreSQL: head real, migration atrás, banco indisponível, migration da tabela.

## Automação

- [x] A1 — Red/Green: `.github/scripts/ops-alert.cjs` (decisão e chamadas REST).
- [x] A2 — Workflows `stage-monitoring-worker.yml` e `stage-operational-alerts.yml` com teste de estrutura.

## Verificação e entrega

- [x] V1 — Demonstração controlada em PostgreSQL local (AC14).
- [x] V2 — `gates.mjs` (backend, automation) verde.
- [x] E1 — Revisão independente (`arch-reviewer`): sem bloqueantes; achados 1–5 corrigidos, 6–7 aceitos e documentados.
- [x] E2 — Runbook e documentação sincronizada (`doc-sync-onboarding`; `e1bd1d3`).
- [x] E3 — PR #381 para `develop`.
- [x] E4 — PR #381 integrada em `develop` (`733ebf7`); promoção #382 (`7749923`); execução em stage registrada (Issue #384).
