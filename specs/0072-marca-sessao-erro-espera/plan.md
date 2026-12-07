# 0072 — Plano

- Arquivo: `frontend/tests/visual/brand.spec.ts`.
- No estado `error`, instalar o relógio simulado do Playwright (`page.clock.install()`) antes da
  navegação. Assim os timers da janela (`WINDOW_MS = 60_000`, `frontend/src/auth/wakeRetry.ts`)
  avançam sem espera real.
- Helper `sessionError(page)`: espera o `status` com o aviso de servidor, roda
  `page.clock.runFor(60_000)` e espera o `alert` com "Serviço temporariamente indisponível.".
  O mesmo helper serve à abertura e ao recarregamento.
- Os outros estados não usam o relógio simulado. Nada muda em `src/`.
- TDD: o cenário já falha pelo motivo esperado (vermelho registrado na Issue e em
  `verification.md`). Depois do ajuste, ele precisa passar nos 4 projetos.
