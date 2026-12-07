# 0072 — Verificação

Data: 07/12/2026. Branch `feature/0072-issue-412-marca-sessao-erro-espera`, base `origin/develop` (`b2340d2`).

## Vermelho (antes do ajuste)

`npx playwright test tests/visual/brand.spec.ts -g "sessao-erro"`: **4 failed**, todos com
`expect(locator).toBeVisible()` e `getByRole('alert')` não encontrado. O `error-context.md`
do projeto viewport-1280 mostra a página no estado de espera da 0061:

```
- status:
  - paragraph: Carregando sua conta…
  - text: Não conseguimos falar com o servidor agora. Ele pode estar iniciando; isso leva alguns segundos.
```

Causa: o teste é anterior à 0061 (`df637c1`, 25/11/2026). Desde ela, o 503 abre a janela de 60 s
(`WINDOW_MS` em `frontend/src/auth/wakeRetry.ts`), e o `role="alert"` só aparece quando a janela
termina. A tela não regrediu.

## Verde (depois do ajuste)

| Comando | Resultado |
|---|---|
| `npx playwright test tests/visual/brand.spec.ts` | 36 passed (1,1 min): 9 cenários × 4 projetos (AC02, AC03) |
| `npx playwright test tests/visual/brand.spec.ts -g "sessao-erro" --repeat-each 5` | 20 passed (36,7 s), sem intermitência (AC02) |
| `node .agents/scripts/gates.mjs --scope frontend` | install, lint, test e build verdes; Vitest 69 arquivos, 982 testes |
| `node .agents/scripts/docs-impact.mjs` | Nenhum documento mapeado é impactado |

- AC01: `sessionError()` confere o `status` com o aviso, avança 60 s com `page.clock.runFor` e
  espera o `alert` com "Serviço temporariamente indisponível.". Vale na abertura e no recarregamento.
- AC04: `git diff --stat origin/develop` mostra só `frontend/tests/visual/brand.spec.ts` e esta spec.
  Nada mudou em `src/` nem em `__screenshots__`.

## Revisão independente (arch-reviewer)

Aprovado, sem bloqueadores nem achados importantes. A causa foi confirmada no código:
`wakeRetry.ts` → `useSessionCheck.ts` → `App.tsx`, onde `unavailable` mostra `role="alert"`. A
ordem dos timers com `page.clock` é determinística. O revisor rodou `sessao-erro --repeat-each 5`
e teve 20 passed. Das 4 sugestões, 2 foram aplicadas no ajuste abaixo. As outras 2 ficam
registradas: o `60_000` fixo, que já aponta para `WINDOW_MS` no comentário, e a porta 5173
compartilhada entre execuções concorrentes, que é anterior a esta spec.

## QA (qa)

AC01 a AC04 foram aprovados.
- **Tela real** (backend desligado, relógio real, 390 px, `/produtos`): o `status` aparece com o
  aviso em ~3 s e ~55 s, sem `alert`. Em ~60 s aparece o `role="alert"`. A tela não regrediu.
- **`sessao-erro --repeat-each 3`:** 12 passed.
- **`brand.spec.ts`:** em duas execuções houve falhas de `ENOENT` ao gravar o trace, inclusive em
  cenários sem relógio simulado. Nenhuma asserção falhou. Com `--trace off`, 36 passed.
- **Suíte visual completa:** 324 passed e 1 falha intermitente em `landing.spec.ts` AC12 (menu em
  animação de saída), sem relação com o diff. Isolada com `--repeat-each 5`, passou 15/15.
- **Portões do frontend:** verdes, com 982 testes Vitest.

## Ajuste pós-revisão

- O `/api/health` é abortado no estado `error`. Assim o despertar da 0062 não reabre a janela,
  nem com `VITE_API_ORIGIN` definida (sugestão da revisão).
- O teste confere que o `alert` não aparece antes de 60 s: `runFor(59_000)` → `toHaveCount(0)` →
  `runFor(1_000)` (lacuna apontada pela QA).
- A spec deixou de citar o CI, porque a suíte visual só roda localmente.
- Reexecução: `sessao-erro --repeat-each 3` com 12 passed (18,2 s) e `brand.spec.ts` com
  36 passed (1,1 min).

## Revisão

Revisão documentada do diff com `frontend.md` e `testing.md`:
- o relógio simulado só é instalado no estado `error`, e os outros 8 cenários ficam iguais;
- a asserção ficou mais forte, porque confere o texto do erro além da visibilidade;
- não há espera real de 60 s nem `waitForTimeout`.

## Limites

Só rodou Chromium headless local (os 4 projetos de viewport do `playwright.config`). Não houve
revisão independente por outra pessoa; ela fica para o PR.

## Encerramento

07/12/2026: o PR #415 entrou em `develop` (`6d052b4`) com todos os checks obrigatórios verdes
(CI, PR policy, Commit policy, Secrets, quality Frontend/Backend/Automation). A revisão
independente e a QA aprovaram. A spec passa a `implementada`. A worktree e as
branches local e remota da tarefa foram removidas.
