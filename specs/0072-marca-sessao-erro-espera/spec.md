---
numero: 0072
titulo: Teste visual da marca no erro de sessão respeita a espera da 0061
tipo: bug
prioridade: P2
status: implementada
toca: [frontend]
depende_de: [0061]
issue: https://github.com/SamiaLuvanice/bestprice/issues/412
agente_sugerido: qa
---

# 0072 — Teste visual da marca no erro de sessão respeita a espera da 0061

Issue: https://github.com/SamiaLuvanice/bestprice/issues/412

## Problema e público

Afeta quem roda a suíte visual (`frontend/tests/visual`), que hoje roda só localmente (o CI ainda não a executa). O cenário
"marca sessao-erro" de `frontend/tests/visual/brand.spec.ts` falha nos quatro projetos
(viewport-320, 390, 768 e 1280) porque `getByRole('alert')` não aparece em 5 s. A QA da
0071 achou a falha em 05/12/2026, e ela também acontece em `develop`.

## Como reproduzir

1. Em `frontend/`, rode `npm ci` e `npx playwright install chromium-headless-shell`.
2. Rode `npx playwright test tests/visual/brand.spec.ts -g "sessao-erro"`.
3. Os 4 projetos falham com `getByRole('alert')` não encontrado.

## Causa (evidência)

O snapshot da página no momento da falha mostra `status` com "Carregando sua conta…" e o
aviso "Não conseguimos falar com o servidor agora…". Esse é o estado de espera da spec 0061:
um 503 em `/api/auth/me` abre uma janela de novas tentativas de 60 s, e o erro com
`role="alert"` só aparece quando a janela termina sem resposta. O teste é anterior a essa
mudança intencional e continuou esperando o alerta imediato. A tela não regrediu: o erro de
sessão continua anunciado com `role="alert"` ao fim da janela.

## Comportamento esperado

O cenário simula a API indisponível, confirma a espera da 0061 e avança o relógio da página
até a janela terminar. Depois disso, confere a marca na tela de erro de sessão, que anuncia o
erro com `role="alert"`.

## Critérios de aceite

- **AC01** — Com `/api/auth/me` respondendo 503, o cenário confirma primeiro o estado de espera
  (`role="status"` com o aviso do servidor), a ausência do alerta antes de 60 s e, ao fim da janela, o erro com
  `role="alert"` e o texto da falha.
- **AC02** — "marca sessao-erro" passa nos 4 projetos, inclusive na etapa de recarregamento
  (viewports até 390 px), sem espera real de 60 s.
- **AC03** — Os demais cenários de `brand.spec.ts` continuam passando.
- **AC04** — Nenhum código de produção e nenhuma referência de imagem mudam.

## Fora de escopo

- Alterar a janela, os atrasos ou a tela de espera da 0061.
- Atualizar referências de imagem sem entender a causa.
