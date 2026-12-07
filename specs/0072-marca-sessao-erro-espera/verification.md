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

## Revisão

Revisão documentada do diff com `frontend.md` e `testing.md`:
- o relógio simulado só é instalado no estado `error`, e os outros 8 cenários ficam iguais;
- a asserção ficou mais forte, porque confere o texto do erro além da visibilidade;
- não há espera real de 60 s nem `waitForTimeout`.

## Limites

Só rodou Chromium headless local (os 4 projetos de viewport do `playwright.config`). Não houve
revisão independente por outra pessoa; ela fica para o PR.
