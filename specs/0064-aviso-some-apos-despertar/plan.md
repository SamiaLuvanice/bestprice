# Plano — 0064

Só frontend. Contrato REST, backend e banco não mudam.

## Decisões

- **Despertador informa o resultado:** `createApiWaker` passa a devolver uma `Promise<boolean>`
  — `true` quando o pedido direto recebe resposta (mesmo opaca), `false` em falha, aborto aos
  60 s ou exceção síncrona; nunca rejeita. Chamadas com pedido em voo recebem a **mesma**
  promessa: sessão e cadastro abrem janelas quase juntas e as duas precisam saber do despertar.
  Sem origem válida, devolve `undefined` (no-op; AC06).
- **`useWakeRetry`:** `onWindowOpen` pode devolver `Promise<boolean> | void`. Quando a promessa
  resolve com `true`, o hook abre a janela de despertar se ainda for a mesma janela que pediu
  (contador `wakeToken`, trocado a cada abertura de janela, `retry()`, decisão e desmontagem),
  `active` for verdadeiro e a fase não for `settled` (AC05). A janela de despertar zera as
  tentativas, abre um novo temporizador de 60 s com `window = 'open'` sem passar pela transição
  `none → open` — portanto sem novo pedido direto (AC03) — e tenta de imediato se não houver
  requisição em voo; se houver, a resposta dela agenda as tentativas normalmente.
- Falha (`false`) não faz nada (AC04).
- **Revisão R1:** `markAwake` também troca o `wakeToken`; a promessa de `onWindowOpen` rejeitada é
  ignorada. Com o despertador real, `retry()` durante o pedido direto recebe a mesma promessa e a
  janela nova é reiniciada por ela quando a API responder — aceitável, pois a consulta continua sem
  decisão e cada janela aceita no máximo um despertar.

## Testes (TDD)

- `apiWaker.test.ts`: promessa resolve `true` com resposta, `false` em falha/exceção/aborto;
  chamada concorrente recebe a mesma promessa; origem inválida devolve `undefined`.
- `wakeRetry.test.ts`: despertar com janela em curso reinicia o relógio (tentativa imediata,
  60 s novos, até 6 tentativas); depois da janela esgotada volta a `waking` e decide; despertar
  falho não muda nada; consulta decidida, inativa ou com `retry()` posterior ignora o despertar
  antigo; a nova janela não chama `onWindowOpen`.
- `App.apiWaker.test.tsx`: cenário da Issue em `/login` — proxy em `429` até depois da janela,
  despertador resolvendo `true` aos 32 s — o aviso some e o formulário aparece sem ação.
- AC07 só em Stage após a promoção.

## Arquivos

Alterados: `frontend/src/auth/apiWaker.ts`, `wakeRetry.ts` e seus testes,
`frontend/src/App.apiWaker.test.tsx`. Documentação conforme `docs-impact`.
