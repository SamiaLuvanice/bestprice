# Verificação — 0066

Ambiente: Windows 11, Python 3.13 (`uv`), worktree
`.worktrees/feature-0066-issue-365-dashboard-leitura-limitada` a partir de `origin/develop`
(`f9ce874`). PostgreSQL 18 temporário (cluster isolado, `localhost:15433`, banco
`bestprice_test`) para `TEST_DATABASE_URL` e para as medições.

## Medição (AC01, AC02, AC03, AC05)

Script de medição (fora do repositório): popula uma pessoa com 100 vínculos ativos, cada produto
com N registros de histórico e N eventos (mais 100 vínculos de outra pessoa), executa
`build_dashboard`, captura o SQL emitido e roda `EXPLAIN (ANALYZE, BUFFERS)` com os mesmos
parâmetros nas consultas do feed e do resumo de preços (25 cartões: página e oportunidades).
Todos os buffers foram lidos do cache (`shared hit`).

| Leitura | Volume (N por produto; linhas na tabela) | Antes | Depois |
|---|---|---|---|
| Feed (`recent_updates`) | 500; 100 mil eventos | `Seq Scan` em `product_events` (100.000 linhas) + `Hash Join` (50.000); 1.238 buffers; 42,9 ms | `Nested Loop` + `LATERAL`: `Index Scan Backward` com 21 linhas × 100 vínculos; 440 buffers; 3,9–4,4 ms |
| Feed | 50; 10 mil eventos | `Seq Scan` (10.000) + `Hash Join` (5.000); 127 buffers; 8,7 ms | `LATERAL` com `Bitmap Heap Scan` de 50 linhas × 100 vínculos; 5.209 buffers; 8,5 ms |
| Mínimo/máximo (`price_summaries`) | 500; 100 mil registros | `Bitmap Heap Scan` em `price_history` (12.500 linhas) + `HashAggregate`; 451 buffers; 6,9 ms | `Index Only Scan` (e `Backward`) em `ix_price_history_product_price`, 1 linha × 25 para cada extremo; anterior lê 3 × 25; 305 buffers; 1,2 ms |
| Mínimo/máximo | 50; 10 mil registros | 278 buffers; 1,8 ms | 280 buffers; 0,65 ms |

Conclusão de AC01: as duas leituras cresciam linearmente com o histórico (o feed varria até
eventos de outras pessoas). Isso é relevante, então a spec seguiu.

Depois da mudança, as linhas lidas não dependem mais do tamanho do histórico quando ele é
grande: no feed, até 21 por vínculo ativo (20 mais 1 que a ordenação incremental lê para fechar o
grupo); no resumo, 5 por cartão (anterior 3, mínimo 1, máximo 1).

## Red (antes da implementação)

`TEST_DATABASE_URL=… uv run pytest -q tests/test_dashboard_queries.py` com o código de `develop`
(30 vínculos × 200 eventos e 200 registros de histórico, `ANALYZE`):

| Teste | Resultado | Motivo |
|---|---|---|
| `test_feed_reads_at_most_twenty_events_per_tracking[postgresql]` | falhou | 6.000 linhas lidas de `product_events` (limite 21 × 30 = 630) |
| `test_price_extremes_do_not_scan_the_history[postgresql]` | falhou | 4.080 linhas lidas de `price_history` (limite 5 × 20 = 100) |
| `test_extremes_follow_every_capture` (4 casos × 2 bancos) | passaram | guardas de regressão dos valores atuais |

Na primeira versão (60 por produto) o planejador ainda preferia ler o produto inteiro mesmo com
`LATERAL`. Por isso o volume do teste subiu para 200, quando o índice passa a valer; o motivo do
Red continuou o mesmo.

## Green

| Comando | Resultado |
|---|---|
| `TEST_DATABASE_URL=… uv run pytest -q tests/test_dashboard_queries.py` | 30 passed, 2 skipped (os dois testes de plano no parâmetro `sqlite`) |
| `TEST_DATABASE_URL=… uv run pytest -q tests/test_price_extremes_migration_integration.py` | 1 passed (índice criado no `upgrade`, removido no `downgrade`, recriado) |
| `TEST_DATABASE_URL=… uv run pytest -q` (suíte inteira) | 623 passed, 4 skipped (2 de `test_stage_start.py`, POSIX; 2 de plano em SQLite), após os achados da revisão |
| `uv run pytest -q` (só SQLite) | 501 passed, 122 skipped (integração sem `TEST_DATABASE_URL`) |
| `TEST_DATABASE_URL=… node .agents/scripts/gates.mjs --scope backend` | install, lint, test e complexity verdes; nenhum bloco com rank >= D |

## Revisão independente (`arch-reviewer`)

Veredito: aprovado com ressalvas, sem achado de severidade alta. O revisor comparou os dois
caminhos do feed (`LATERAL` e consulta global) no mesmo PostgreSQL com dados aleatórios, empates e
vínculos inativos: 0 divergências. Também comparou `price_summaries` antigo e novo em 855
produtos: resultados iguais. Achados:

1. **Média, tratada:** o feed não era testado onde o limite por vínculo corta. O teste novo
   `test_feed_cuts_a_dominant_tracking_and_breaks_ties_by_id` tem um vínculo com 22 eventos
   recentes, 5 deles empatados no corte, e empates entre produtos. Ele roda nos dois bancos e, no
   PostgreSQL, pega as mutações "`LIMIT` interno 10" e "desempate interno por `id ASC`" (cada uma
   falhou; o código voltou ao original).
2. **Média, tratada:** faltava teste de produto sem histórico. O teste novo é
   `test_product_without_history_has_no_extremes`. A mutação "extremos 0 sem histórico" o fez
   falhar nos dois bancos.
3. **Baixa, tratada em parte:** os testes de plano dependem do planejador e acumulavam dados.
   Agora removem os próprios dados ao final e documentam a dependência das estatísticas. A
   dependência continua como limite (abaixo).
4. **Baixa, tratada:** plano, tarefas e verificação atualizados e versionados.
5. **Baixa, aceita:** `CREATE INDEX` sem `CONCURRENTLY` bloqueia escrita em `price_history`
   durante a criação. Com o volume atual isso é aceitável, e a decisão está no plano.

## Falha no CI da PR #374 e correção

O primeiro CI (`quality / Backend`, PostgreSQL 17) falhou em
`test_feed_reads_at_most_twenty_events_per_tracking[postgresql]` com `assert 6000 <= 630`. O
resultado do feed estava correto; o que falhou foi a garantia de leitura limitada.

Reprodução local: banco novo e suíte inteira antes do teste (`uv run pytest -q`), 1 failed,
622 passed. O plano mostrou a causa. Depois da suíte, o banco compartilhado tem centenas de
produtos com 1 ou 2 eventos, e o PostgreSQL estima cerca de 3 eventos por produto
(`Bitmap Heap Scan … rows=3`, real 200). Por isso escolhe ler todos e ordenar (`top-N heapsort`)
em vez de parar no 21º pelo índice. Um índice `(product_id, observed_at, id)`, testado à parte,
não mudou essa escolha e foi descartado.

Correção (só no teste): os dois testes de plano rodam num banco PostgreSQL descartável, criado
por teste, migrado até o head e removido ao final. Ele contém só o volume do cenário, com as
estatísticas que o cenário representa.

| Comando | Resultado |
|---|---|
| `TEST_DATABASE_URL=… uv run pytest -q` (banco novo, suíte inteira) | 623 passed, 4 skipped |
| `uv run pytest -q tests/test_dashboard_queries.py`, repetido 2× após a suíte | 30 passed, 2 skipped (cada) |
| mesmos testes com `dashboard.py`/`service.py` de `develop` | falham: 6.000 e 4.080 linhas lidas |
| bancos `bestprice_volume_*` restantes | nenhum |

## Critérios de aceite

| AC | Evidência |
|---|---|
| AC01 | tabela de medição, coluna "Antes" |
| AC02 | medição (21 linhas por vínculo com 500 eventos por produto); `test_feed_reads_at_most_twenty_events_per_tracking`; `test_feed_cuts_a_dominant_tracking_and_breaks_ties_by_id`; `test_recent_updates_merge_products_in_one_feed` (ordem, limite, `active_since`, inativo, outra pessoa) verde nos dois bancos |
| AC03 | medição (`Index Only Scan`, 1 linha por extremo); `test_price_extremes_do_not_scan_the_history`; `test_single_card_summary_reads_aggregates_only` (AC-020: 80, 80, 100, 10.00, 12.50) verde nos dois bancos |
| AC04 | `test_extremes_follow_every_capture`: primeira captura, alta acima do máximo, queda abaixo do mínimo, preço repetido; `test_product_without_history_has_no_extremes`. Os extremos continuam derivados de todo o histórico, sem dado novo a preencher, então produtos existentes mantêm os valores |
| AC05 | tabela de medição, antes e depois |
| AC06 | `test_query_count_does_not_grow_with_trackings` (mesmo número para 3 e 25); esquemas Pydantic fora do diff; `test_acceptance_rules.py` (inclui 401) verde |
| AC07 | suíte verde em SQLite e PostgreSQL. O `LATERAL` é só do PostgreSQL, e o teste de plano correspondente roda na integração |

## Limites

- Com histórico pequeno (cerca de 50 eventos por produto), o planejador escolhe ler os eventos do
  produto inteiro em cada vínculo (`Bitmap Heap Scan`). Isso gasta mais buffers que a varredura
  única de antes (5.209 contra 127, todos em cache), no mesmo tempo. O ganho aparece quando o
  histórico cresce, que é o caso que a spec trata.
- O SQLite (só testes) mantém a consulta global do feed; o resultado é o mesmo, o plano não.
- O limite do AC02 depende das estatísticas do PostgreSQL, não é garantia estrutural. O `LIMIT`
  por vínculo garante o resultado, e o índice só é usado quando o planejador estima que compensa.
  Em produção, se a média de eventos por produto for baixa e uma pessoa tiver produtos com
  histórico muito maior que a média, o planejador pode ler todos os eventos desses produtos,
  como aconteceu no CI. Mesmo assim, só lê eventos dos produtos da pessoa, nunca a tabela
  inteira como antes.
- Medição feita em cluster local com dados sintéticos, não em Stage.
