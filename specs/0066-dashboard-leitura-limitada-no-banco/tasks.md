# Tarefas — 0066

Cada tarefa só fecha com evidência registrada em `verification.md`.

## Preparação

- [x] P1 — Issue #365, branch `feature/0066-issue-365-dashboard-leitura-limitada` a partir de `origin/develop` (`f9ce874`).
- [x] P2 — Spec, linha de base (AC01) e plano; contrato REST inalterado.

## Backend

- [x] B1 — Testes Red na integração PostgreSQL: linhas lidas do feed e do resumo de preços.
- [x] B2 — Testes de extremos após novas capturas (SQLite e PostgreSQL).
- [x] B3 — Índice `(product_id, price)` no modelo e migração; teste de migração.
- [x] B4 — `price_summaries` por subconsultas correlacionadas a partir de `products`.
- [x] B5 — Feed com `LATERAL … LIMIT 20` no PostgreSQL.
- [x] B6 — Medição de depois (AC02, AC03, AC05) no mesmo volume da linha de base.
- [x] B7 — `gates.mjs --scope backend` verde com `TEST_DATABASE_URL`; complexidade sem rank >= D.

## Revisão e entrega

- [x] E1 — Revisão independente (`arch-reviewer`): aprovado com ressalvas; achados 1–4 tratados, 5 aceito.
- [x] E2 — Documentação sincronizada (`doc-sync-onboarding`; `07c2d16`): `docs/apps/backend.md`, `docs/architecture.md`, `docs/database.md` e `docs/PROGRESS.md`.
- [x] E3 — PR #374 para `develop` com CI verde (após corrigir o teste de plano para banco descartável).
- [x] E4 — PR #374 integrada em `develop` (`5d31a7c`); worktree e branches removidas; spec `implementada` (Issue #375).
