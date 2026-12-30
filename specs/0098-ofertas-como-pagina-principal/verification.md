# 0098 — Verificação

Execução em 30/12/2026, sobre `33c7727` de `develop`. API simulada nos testes; sem rede externa.

| Critério | Resultado | Evidência |
|---|---|---|
| AC01 | Aprovado | `routes.test.tsx` (`/app`, `/app/`, destino externo ou inválido), `App.test.tsx` (login e cadastro) |
| AC02 | Aprovado | `routes.test.tsx`: `/app/history`, `/app/dashboard` e `/app/monitoring` respeitados. Já passava antes da mudança |
| AC03 | Aprovado | `App.test.tsx`, `LandingPage.test.tsx` e `landing.spec.ts` |
| AC04 | Aprovado | `research.test.tsx` e `offers.spec.ts`: marca "BestPrice IA — Ofertas" |
| AC05 | Aprovado | `offers.list.test.tsx` e `offers.spec.ts`: ordem exata nos dois menus; `research.test.tsx`: Dashboard sem link |
| AC06 | Aprovado | `offers.list.test.tsx`: vazia e `503 disabled` |
| AC07 | Aprovado | `offers.list.test.tsx`: nova tentativa preservada |
| AC08 | Aprovado | `offers.favorites.test.tsx` |
| AC09 | Aprovado | `routes.test.tsx` e `monitoring.test.tsx`: rotas diretas e títulos |
| AC10 | Aprovado | `routes.test.tsx` |
| AC11 | Aprovado | `offers.spec.ts` em 1440 e 390 px e comparação com os quadros |

## Red e Green

- Red: 20 falhas em 337 testes, todas por destino, menu ou texto antigos. O teste do AC08 foi escrito
  depois e também falhou antes da mudança.
- A revisão achou uma falha no AC01: o login com destino inválido levava à landing, e um teste antigo
  fixava isso. O teste foi corrigido, falhou, e passou com o destino calculado uma só vez em `App.tsx`.
- Green: 1205 testes em 75 arquivos.
- Testes existentes em nove arquivos do Vitest e três do Playwright foram ajustados porque dependiam do destino ou do item de menu antigos. O dublê
  da API passou a responder a lista de ofertas, agora aberta após o login.

## Comandos

- `gates.mjs --skip-install --scope frontend`: lint, testes (1205) e build aprovados em duas execuções
  seguidas. Uma execução anterior, simultânea à de automação, teve uma falha em 1205: "preserva o destino
  protegido durante login e recarga" não encontrou a tela no tempo limite. A causa não foi investigada
  além da repetição.
- `gates.mjs --skip-install --scope automation`: três portões aprovados, 135 testes.
- Playwright em `offers`, `assistant`, `brand` e `landing`: 204 aprovados, 100 pulados e 4 falhas.
  Três eram do teste novo, que clicava no menu coberto pelo atalho em foco; corrigido, passou nos quatro
  tamanhos. A quarta, "A1 — selo menor preço" da landing, passou sozinha nesta branch e em `develop`.
  Na repetição completa, 208 aprovados, 100 pulados e nenhuma falha. Nenhuma referência visual mudou.
- `impeccable detect`: um aviso, anterior a esta spec, no fundo em grade da landing.

## Comparação com o Figma

Capturas em 1440 e 390 px da lista, vazia, desligada e salvas foram comparadas com os quadros listados em
[figma.md](figma.md). Textos, ordem do menu e ação conferem. O botão "Salvas" e os corações não estão no
quadro da lista e foram mantidos, pois são da 0091. Axe sem violações e sem rolagem horizontal.

## Revisão independente

O papel `arch-reviewer` aprovou com ajustes, um deles bloqueante (o AC01 acima). Todos foram aplicados,
exceto a página pública de endereço inexistente (`NotFoundPage.tsx`), que diz "volte para o seu
acompanhamento": fica fora do AC10 e precisa entrar na #532. O papel `doc-sync-onboarding` corrigiu trechos de
três documentos, e `designsystem/README.md` foi atualizado.

## Limites

- Sem conferência com a API real nem em Stage: o contrato e o backend não mudaram.
- As capturas ficam fora do repositório.
- A integração iniciou a espera de Stage pela fonte real (#469).

## Integração

Com a autorização da responsável pelo produto, o [PR #538](https://github.com/SamiaLuvanice/bestprice/pull/538) entrou
em `develop` em 30/12/2026 (`2f25484`), sem promoção prévia para Stage. O [CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/52840600422)
passou.
