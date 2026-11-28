# Tarefas — 0064

Cada tarefa só fecha com evidência registrada em `verification.md`.

## Preparação

- [x] P1 — Issue #348, branch `feature/0064-issue-348-aviso-some-apos-despertar` a partir de `origin/develop` (`82f6d84`); renumerada de 0063 (já usada em `develop`).
- [x] P2 — Spec e plano (`ec5c4c0`); contrato REST inalterado.

## Frontend

- [x] F1 — `apiWaker.ts` devolve `Promise<boolean>` compartilhada: testes Red e implementação (`11e9940`).
- [x] F2 — `useWakeRetry` abre a janela de despertar: testes Red AC01–AC05 e implementação (`11e9940`).
- [x] F3 — Cenário da Issue pela `App` (`App.apiWaker.test.tsx`): Red sem a implementação, Green com ela.
- [x] F4 — `gates.mjs --scope frontend` verde (946/946).

## Revisão, QA e entrega

- [x] E1 — Documentação sincronizada (`doc-sync-onboarding`; `69fee38`).
- [x] E2 — PR #357 para `develop` com CI verde.
- [x] E3 — Revisão independente (`arch-reviewer`): aprovado com ressalvas, todas tratadas (R1).
- [x] E4 — QA independente: AC01–AC06 passaram; teste de `/cadastro` versionado.
- [x] E5 — PR #357 integrada em `develop` (`8332da1`); worktree e branches removidas; spec `implementada` (Issue #360).
- [x] E6 — Promoção #358 (`ef00469`), sincronização reversa #359; AC07 verificado em Stage em 28/11/2026.
