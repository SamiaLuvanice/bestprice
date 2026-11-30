# Tarefas — 0065

Cada tarefa só fecha com evidência registrada em `verification.md`.

## Preparação

- [x] P1 — Issue #129, branch `feature/0065-issue-129-dashboard-consultas-limitadas` a partir de `origin/develop` (`c1fc6e9`).
- [x] P2 — Spec e plano; contrato REST inalterado.

## Backend

- [x] B1 — Testes Red (`test_dashboard_queries.py`): contagem de consultas e histórico materializado.
- [x] B2 — `price_summaries`/`tracked_responses` em `service.py`; `tracked_response` sem carregar histórico.
- [x] B3 — `dashboard.py`: página limitada, indicadores, oportunidades e feed no banco.
- [x] B4 — Testes em SQLite e PostgreSQL; fronteira de arredondamento.
- [x] B5 — `gates.mjs --scope backend` verde; complexidade sem rank >= D.

## Revisão e entrega

- [x] E1 — Revisão independente (`arch-reviewer`): aprovado com ressalvas; achados 1, 2 e 4 tratados, 3 aceito como limite.
- [x] E2 — Documentação sincronizada (`doc-sync-onboarding`; `c4d0857`): `docs/apps/backend.md` e `docs/architecture.md`.
- [ ] E3 — PR para `develop` com CI verde.
- [ ] E4 — PR integrada; spec `implementada`; limpeza da worktree.
