# Verificação — 0064

Branch `feature/0064-issue-348-aviso-some-apos-despertar`, worktree
`.worktrees/feature-0063-issue-348-aviso-some-apos-despertar` (a pasta foi criada antes da
renumeração: 0063 já estava em uso em `develop`). Data: 28/11/2026.

## Red → Green

| Momento | Comando | Resultado |
|---|---|---|
| Red (testes novos, sem implementação) | `npx vitest run src/auth/apiWaker.test.ts src/auth/wakeRetry.test.ts` | 5 falhas pelo motivo esperado (`wake()` devolvia `undefined`; sem nova janela: 5 tentativas em vez de 6, fase `exhausted` em vez de `waking`); 47 passaram |
| Red (cenário da Issue pela `App`, implementação retirada com stash) | `npx vitest run src/App.apiWaker.test.tsx` | 1 falha esperada: o aviso continuava na tela (`toBeEmptyDOMElement`); 2 passaram |
| Green | `npx vitest run src/auth` / `src/App.apiWaker.test.tsx` | 126/126 e 3/3 |

## Portões

`node .agents/scripts/gates.mjs --scope frontend`: install ✔, lint ✔, test ✔ (946/946),
build ✔ (`tsc -b`, `vite build`, checagens de catálogo e fontes). A primeira rodada falhou no
build por tipo num teste novo (`useWakeRetry` inferido como `never`); corrigido com
`useWakeRetry<string>` e a rodada completa ficou verde.

## Critérios de aceite

| AC | Evidência |
|---|---|
| AC01 | `wakeRetry.test.ts` › "despertar com a janela em curso tenta já e reinicia o relógio de 60 s" e "depois da janela esgotada, o despertar volta a waking…"; `App.apiWaker.test.tsx` › cenário da Issue #348 (sessão e cadastro) |
| AC02 | mesmos testes: a resposta da API decide (`settled`); na `App`, o aviso some, o formulário e o link "Criar conta" aparecem sem ação |
| AC03 | "a nova janela não pede outro despertar" (`onWindowOpen` uma vez, 6 tentativas, esgota aos 60 s) e "com uma requisição em voo, o despertar não abre outra em paralelo" |
| AC04 | `wakeRetry.test.ts` › "despertar sem resposta não abre nova janela"; `apiWaker.test.ts` › resolve `false` em falha, exceção e aborto aos 60 s |
| AC05 | "consulta decidida por fora ignora o despertar", "fora do escopo (inativo)…", "o despertar de uma janela anterior a retry() não reinicia a janela nova" |
| AC06 | `apiWaker.test.ts` › "sem origem válida devolve undefined" + testes AC05 da 0062 (nenhum pedido); o hook só reabre com promessa |
| AC07 | **Pendente:** verificação em Stage após a promoção para `stage` |

## Revisão

Revisão documentada do diff (`apiWaker.ts`, `wakeRetry.ts`) com as regras de frontend: o
contador `wakeToken` invalida o despertar a cada nova janela, `retry()`, decisão,
mudança de escopo e desmontagem; a janela de despertar nunca passa pela transição
`none → open` (sem cascata); `run` é chamado por ref atribuído em efeito. Sem achados
pendentes.

## Revisão independente e QA (R1)

- **`arch-reviewer`:** aprovado com ressalvas, sem bloqueantes. Tratadas na mesma branch:
  1. AC01 com requisição em voo: a spec passa a dizer que ela vale como tentativa imediata;
  2. teste novo "requisição em voo que falha depois do despertar agenda as tentativas da janela
     nova" (fim aos 90 s, não aos 60 s). A primeira versão do teste esperava 6 tentativas; o
     código fez 4, o correto pelos atrasos (52, 56, 64, 76 s) — a expectativa foi corrigida;
  3. nome e comentário do teste de `retry()` explicam a promessa compartilhada do despertador real;
     decisão registrada no plano;
  4. testes de `markAwake` e desmontagem com despertar pendente; `markAwake` troca o `wakeToken`;
  5. comentário do `wakeToken` alinhado; 6. rejeição de `onWindowOpen` ignorada (teste novo).
- **QA:** AC01–AC06 passaram (84/84 nas suítes do despertar; 946/946 na suíte completa; teste
  exploratório 4/4 descartado). Sugestão atendida: cenário da Issue em `/cadastro` pela `App`
  versionado em `App.apiWaker.test.tsx`. Playwright não se aplica (suíte visual com fixtures).
- Depois das correções: `npx vitest run src/auth/wakeRetry.test.ts src/App.apiWaker.test.tsx`
  43/43; portões na seção abaixo.

## Portões após R1

`node .agents/scripts/gates.mjs --scope frontend`: install ✔, lint ✔, test ✔ (951/951), build ✔.
`docs-impact` repetido: só `docs/apps/frontend.md`, já sincronizado; as correções não mudam o comportamento documentado.
