# Verificação — 0065

Ambiente: Windows 11, Python 3.13.2 (`uv`), worktree
`.worktrees/feature-0065-issue-129-dashboard-consultas-limitadas` a partir de `origin/develop`
(`c1fc6e9`). PostgreSQL 18 temporário (cluster isolado, `localhost:15433`, banco
`bestprice_test`) para `TEST_DATABASE_URL`.

## Red (antes da implementação)

`uv run pytest -q tests/test_dashboard_queries.py` (SQLite) com o código de `develop`:

| Teste | Resultado | Motivo |
|---|---|---|
| `test_query_count_does_not_grow_with_trackings` | falhou | `assert 13 == 101` — 13 consultas com 3 monitoramentos, 101 com 25 |
| `test_dashboard_never_materializes_price_history` | falhou | 44 linhas de `PriceHistory` carregadas na aplicação |
| `test_single_card_summary_reads_aggregates_only` | falhou | 3 linhas de `PriceHistory` carregadas para um cartão |
| página, indicadores/oportunidades, feed | passaram | guardas de regressão da semântica atual |

## Green

| Comando | Resultado |
|---|---|
| `uv run pytest -q tests/test_dashboard_queries.py` com `TEST_DATABASE_URL` | 16 passed (8 testes × SQLite e PostgreSQL) |
| contagem de consultas medida (`dashboard_queries`) | 8 consultas com 3 e com 25 monitoramentos (antes: 13 e 101) |
| `uv run pytest -q` com `TEST_DATABASE_URL` (suíte inteira, inclui integração PostgreSQL) | 608 passed, 2 skipped |
| `node .agents/scripts/gates.mjs --scope backend` com `TEST_DATABASE_URL` | install, lint e test verdes (608 passed, 2 skipped) |
| `complexity_report.py --baseline .complexity-baseline.json` | nenhum bloco com rank >= D; `build_dashboard` B (6), demais A |

O teste de fronteira de arredondamento (−0,005% conta, −0,004% não) falhou primeiro no SQLite
com a comparação `(anterior − atual) × 20000 ≥ anterior` (erro de ponto flutuante do dialeto de
teste; PostgreSQL passou). A comparação passou a ser feita em centavos inteiros e passa nos dois.

## Revisão independente (`arch-reviewer`)

Veredito: aprovado com ressalvas. Sem divergência semântica no PostgreSQL. Achados:

1. **Média, tratada:** a ordenação das oportunidades por `ROUND((atual − anterior) × 100 / anterior, 2)`
   divergia no SQLite (divisão inteira/ponto flutuante). Teste Red
   `test_opportunity_ties_use_rounded_percentage_then_latest_change` (300→200 vs 1000→666,75, ambos
   −33,33%; 200→197,99 = −1,005% → −1,01% vs 100→98,99) falhou no SQLite e passou no PostgreSQL;
   a ordem passou a usar a queda em centésimos de ponto a partir de centavos inteiros, verde nos dois.
2. **Baixa, tratada:** o teste acima cobre o desempate após arredondamento.
3. **Baixa, aceita como limite:** o banco ainda percorre todos os eventos dos vínculos ativos desde
   `active_since` (feed) e todo o histórico dos produtos da página (mínimo/máximo). Fica dentro da
   spec (agregados no banco, nada materializado na aplicação); se virar gargalo, `LATERAL … LIMIT`
   no feed ou extremos desnormalizados.
4. **Processo, tratada:** este registro.

## Critérios de aceite

| AC | Evidência |
|---|---|
| AC01 | `test_page_holds_twenty_cards_and_cursor_reaches_the_next`: 25 vínculos → 20 cartões na ordem, `next_cursor` leva aos 5 restantes em `GET /api/tracked-products`; consulta da página usa `LIMIT 21` (`dashboard.py`) |
| AC02 | `test_query_count_does_not_grow_with_trackings`: 8 = 8 consultas (3 vs 25) |
| AC03 | `test_indicators_and_opportunities_beyond_first_page`: 33 vínculos, 6 quedas, 2 alertas ativos, 1 alvo atingido, todos fora da 1ª página |
| AC04 | mesmo teste: ordem 30, 31, 32, 33, 34 (desempate por mudança mais recente); fora: 0,00%, stale, antes do `active_since`, > 24 h, alta, inativo; `test_drop_rounding_boundary_matches_card_percentage`; `test_opportunity_ties_use_rounded_percentage_then_latest_change` |
| AC05 | `test_recent_updates_merge_products_in_one_feed`: eventos intercalados de 23 produtos numa consulta, limite 20, ignora pré-`active_since`, vínculo inativo e outra pessoa |
| AC06 | `test_dashboard_never_materializes_price_history` e `test_single_card_summary_reads_aggregates_only` (100 → 80 → 90: 80, 80, 100, 10.00, 12.50) sem carregar `PriceHistory` |
| AC07 | dados de outra pessoa nos testes de indicadores e feed não alteram nada; 401 sem sessão coberto pela suíte HTTP existente (`test_acceptance_rules.py`), verde |
| AC08 | esquemas Pydantic inalterados (`schemas.py` fora do diff); `test_acceptance_rules.py` e `test_dashboard_metrics.py` verdes |

## Limites

- Achado 3 da revisão (volume lido dentro do banco) aceito como limite.
- Medição de desempenho em volume real (planos de execução em Stage) não foi feita; a garantia
  é o número constante de consultas e o uso dos índices existentes.
