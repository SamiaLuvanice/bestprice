# Plano — 0066

Só backend. Contrato REST, frontend e regras não mudam. Uma migração (índice novo), sem dado novo.

## Linha de base (AC01)

Medida antes do plano (ver `verification.md`): as duas leituras crescem linearmente com o
histórico. O feed varre a tabela inteira de eventos (`Seq Scan` + `Hash Join`, 100 mil linhas,
~43 ms com 500 eventos por produto) e os extremos leem todo o histórico dos produtos da página
(`Bitmap Heap Scan`, 12,5 mil linhas para 25 cartões). Custo relevante: a spec segue.

## Decisões

- **Feed com `LATERAL … LIMIT 20` no PostgreSQL.** Para cada vínculo ativo da pessoa, uma
  subconsulta lateral lê os 20 eventos mais recentes do produto desde o `active_since`, pelo
  índice `product_events(product_id, observed_at)`; o topo global continua `ORDER BY observed_at
  DESC, id DESC LIMIT 20`. Como o top 20 global está contido na união dos top 20 por vínculo, o
  resultado é idêntico. O SQLite (só testes) não tem `LATERAL`: mantém a consulta global atual,
  com o mesmo resultado; a escolha é feita pelo dialeto da sessão num único ponto de
  `dashboard.py`. O teste de volume do feed roda só na integração PostgreSQL.
- **Extremos por índice, sem desnormalizar.** Novo índice `ix_price_history_product_price`
  `(product_id, price)`. `price_summaries` passa a partir de `products` com três subconsultas
  correlacionadas por produto: anterior (já servida pelo índice de `captured_at`), `MIN(price)` e
  `MAX(price)`, que o PostgreSQL e o SQLite resolvem lendo uma ponta do índice. Os valores
  continuam derivados de todo o histórico, então AC04 vale por construção (nenhuma gravação muda,
  nada a preencher). Produto sem histórico continua devolvendo `NO_HISTORY`.
  - Alternativa descartada: colunas `min_price`/`max_price` em `products` mantidas ao gravar
    preço. Exigiria tocar os dois pontos de gravação, preencher dados existentes e manter um
    invariante que qualquer escritor futuro de `price_history` poderia quebrar.
- **Número de consultas:** inalterado (8 no dashboard).

## Decisões caras de reverter

- Migração `20261202pricextremes` cria o índice (reversível com `DROP INDEX`; custo extra de
  escrita só quando o preço muda, que é quando há linha nova em `price_history`). Criado dentro
  da transação da migração (`CREATE INDEX` simples): a tabela é pequena nesta fase.

## Contrato REST

Inalterado: `GET /api/dashboard`, `GET /api/tracked-products` e os demais endpoints que devolvem
cartões mantêm entrada, saída, status e erros.

## Testes (TDD)

- Integração PostgreSQL (`test_dashboard_queries.py`, parâmetro `postgresql`), com volume que
  torna o plano significativo (30 vínculos × 200 eventos e registros; com 60 o planejador ainda
  lia o produto inteiro), `ANALYZE` e limpeza dos dados ao final:
  - `EXPLAIN (ANALYZE, FORMAT JSON)` da consulta do feed capturada de `build_dashboard`: linhas
    lidas de `product_events` ≤ 21 por vínculo ativo (20 + 1 da ordenação incremental; Red: lê todas);
  - idem para a consulta de resumo de preços: linhas lidas de `price_history` ≤ 5 por cartão
    (anterior 3, mínimo 1, máximo 1; Red: lê o histórico inteiro).
- SQLite e PostgreSQL: feed com um vínculo dominante (mais de 20 eventos recentes, empate no corte
  e entre produtos) igual à ordenação esperada; produto sem histórico sem extremos.
- SQLite e PostgreSQL: extremos iguais ao agregado sobre todo o histórico após alta acima do
  máximo, queda abaixo do mínimo, preço repetido e primeiro preço; caso AC-020; feed idêntico ao
  da consulta global (regressão dos testes de 0065).
- Migração: integração PostgreSQL confirma o índice após `upgrade head` e a remoção no
  `downgrade`.
- Regressão: suíte inteira em SQLite e PostgreSQL.

## Arquivos

`backend/app/products/dashboard.py`, `backend/app/products/service.py`,
`backend/app/products/models.py`, `backend/alembic/versions/20261202_price_extremes_index.py`,
`backend/tests/test_dashboard_queries.py` e, se preciso, o teste de migração de domínio.
