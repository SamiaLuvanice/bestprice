# Plano — 0065

Só backend. Contrato REST, frontend e esquema do banco não mudam.

## Decisões

- **Resumo de preços em consulta agregada:** `price_summaries(session, product_ids)` devolve, por
  produto, anterior (subconsulta correlacionada `ORDER BY captured_at DESC, id DESC LIMIT 1
  OFFSET 1`, servida pelo índice `price_history(product_id, captured_at)`), mínimo e máximo
  (`MIN`/`MAX` agrupados). Uma consulta por lote; nenhuma linha de histórico chega à aplicação.
  `tracked_response` usa o lote de um produto; `tracked_responses` monta vários cartões com
  produtos, alertas e resumos carregados em lote (3 consultas fixas).
- **Dashboard:**
  1. página: vínculos ativos ordenados, `LIMIT 21`;
  2. indicadores: uma consulta agregada (`COUNT` com `CASE`) sobre vínculos ativos ⟕ alerta ⋈
     produto, com as condições de `target_reached` de `alert_response` traduzidas para SQL e o
     prazo de atualidade como parâmetro (`now - freshness_window`);
  3. oportunidades: as condições em SQL; queda arredondada `< 0` sem divisão:
     `(anterior - atual) * 20000 >= anterior` com `anterior > 0` (equivale a
     `ROUND_HALF_UP(variação, 2) < 0`); ordem por `ROUND((atual - anterior) * 100 / anterior, 2)`,
     `price_changed_at DESC`, `products.id`; `COUNT` em consulta separada e `LIMIT 5` na lista;
  4. atualizações: um `SELECT` de `product_events ⋈ tracked_products` filtrando pessoa, vínculo
     ativo e `observed_at >= active_since`, `ORDER BY observed_at DESC, id DESC LIMIT 20`
     (o limite de 20 por produto do código atual nunca muda o top 20 global);
  5. cartões da página e das oportunidades em um único `tracked_responses`.
- `GET /api/tracked-products` passa a usar `tracked_responses` (mesmo ganho, mesma saída).
- Sem migração: os índices existentes atendem.

## Testes (TDD)

- `test_dashboard_queries.py` (SQLite, chamada direta da rota com relógio fixo):
  - contador de consultas (evento `before_cursor_execute`): 3 e 25 monitoramentos → mesmo número;
  - 25 monitoramentos: 20 cartões, ordem, `next_cursor` → 21º via listagem;
  - indicadores e oportunidades fora da 1ª página; queda que arredonda a `0.00%` fora;
  - eventos de produtos diferentes intercalados, anteriores a `active_since` e de outra pessoa;
  - outra pessoa com vínculos/alertas não altera nada.
- Teste do resumo de preços sem carregar histórico: espião que falha se `PriceHistory` for
  materializado como entidade no dashboard.
- Regressão: `test_dashboard_metrics.py`, `test_acceptance_rules.py` e integração PostgreSQL
  existentes continuam verdes.

## Arquivos

`backend/app/products/service.py`, `routes.py`, novo `backend/app/products/dashboard.py` (consultas
do dashboard), `backend/tests/test_dashboard_queries.py`.
