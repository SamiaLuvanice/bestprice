---
numero: 0065
titulo: Dashboard com consultas limitadas
tipo: melhoria
prioridade: P1
status: implementada
toca: [backend]
depende_de: [0013]
issue: https://github.com/SamiaLuvanice/bestprice/issues/129
---

# 0065 — Dashboard com consultas limitadas

Issue: https://github.com/SamiaLuvanice/bestprice/issues/129

## Problema e público

Afeta toda pessoa que abre o dashboard (`GET /api/dashboard`). Hoje, para devolver no máximo
20 cartões, 5 oportunidades e 20 atualizações, a API:

- carrega **todos** os vínculos ativos da pessoa e monta um cartão para cada um;
- para cada cartão, lê **todo** o histórico de preços do produto só para obter anterior, mínimo
  e máximo, e faz consultas separadas do produto e do alerta;
- consulta eventos **produto a produto** (uma consulta por vínculo).

O número de consultas e o volume lido crescem com a quantidade de monitoramentos e de mudanças
de preço. O dashboard fica mais lento à medida que a pessoa usa o produto.

## Resultado esperado

O dashboard devolve exatamente os mesmos dados de hoje, com um número de consultas ao banco que
não depende de quantos monitoramentos a pessoa tem, e sem trazer à aplicação mais linhas do que
as exibidas (além de agregados calculados no banco).

Severidade: P1 — custo cresce com o uso real; sem regressão funcional visível hoje.

## Escopo

- Inclui: `GET /api/dashboard` e o cálculo de anterior/mínimo/máximo usado pelos cartões de
  monitoramento (o mesmo cálculo atende os demais endpoints que devolvem cartões).
- Não inclui: mudança de contrato REST, de frontend, de regras de negócio dos indicadores,
  paginação de `recent_updates` ou novas telas.

## Regras preservadas (spec 0013)

Todas as regras de indicadores, oportunidades, feed, ordenação e autorização da spec 0013
continuam valendo sem alteração, em especial:

- `tracked_count`: vínculos ativos da pessoa; `active_alert_count`: alertas habilitados em
  vínculos ativos; `target_reached_count`: desses, os com condição `target_reached`.
- `price_drop_count`/`opportunities`: última mudança é queda (variação arredondada a duas casas
  menor que zero, anterior maior que zero) nas últimas 24 h e desde `active_since`, publicação
  localizada, disponível, não stale e última tentativa `ok`; até 5, por maior queda percentual,
  depois mudança mais recente, depois ID do produto.
- `tracked_products`: primeiros 20 vínculos ativos por `active_since` desc e ID desc, com
  `next_cursor` compatível com `GET /api/tracked-products`.
- `recent_updates`: últimos 20 eventos dos vínculos ativos, ocorridos desde `active_since`,
  mais recentes primeiro, desempate por ID.

## Critérios de aceite

- [x] **AC01 — Página limitada:** com 25 monitoramentos ativos, o dashboard traz à aplicação no
  máximo 21 vínculos para montar `tracked_products` (20 exibidos + 1 para saber se há próxima
  página); `items` tem 20 cartões na ordem atual e `next_cursor` leva ao 21º em
  `GET /api/tracked-products`.
- [x] **AC02 — Consultas constantes:** o número de consultas SQL de `GET /api/dashboard` é o mesmo
  para uma pessoa com 3 e com 25 monitoramentos, cada um com histórico e eventos.
- [x] **AC03 — Indicadores no banco:** `tracked_count`, `active_alert_count`,
  `target_reached_count` e `price_drop_count` mantêm os valores atuais com mais de 20
  monitoramentos, inclusive quando os vínculos que os afetam estão fora da primeira página.
- [x] **AC04 — Oportunidades:** as 5 oportunidades e sua ordem continuam as mesmas com mais de 20
  monitoramentos e oportunidades fora da primeira página; quedas que arredondam para `0.00%`,
  stale, anteriores ao `active_since` ou com mais de 24 h continuam fora.
- [x] **AC05 — Atualizações em lote:** `recent_updates` reúne eventos de produtos diferentes numa
  única consulta, mantém a ordem e o limite de 20 e ignora eventos anteriores ao `active_since`
  e de vínculos inativos.
- [x] **AC06 — Resumo de preços:** anterior, mínimo, máximo, diferença e variação dos cartões são
  calculados sem carregar o histórico inteiro na aplicação, com os mesmos valores de hoje
  (ex.: histórico `100.00 → 80.00 → 90.00` → `90.00`, `80.00`, `80.00`, `100.00`, `10.00`,
  `12.50`).
- [x] **AC07 — Autorização:** dados de outra pessoa (vínculos, alertas, eventos) não entram em
  nenhum indicador, cartão ou atualização; sem sessão a resposta continua `401`.
- [x] **AC08 — Contrato estável:** o formato JSON de `GET /api/dashboard` e dos demais endpoints
  que devolvem cartões não muda.

## Dependências

Spec 0013 (regras do dashboard). Sem migração de banco esperada; os índices existentes
(`price_history(product_id, captured_at)`, `product_events(product_id, observed_at)`,
`tracked_products(user_id, active)`) atendem as consultas.
