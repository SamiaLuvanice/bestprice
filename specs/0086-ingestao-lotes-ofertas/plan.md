# Plano 0086 — ingestão de lotes de ofertas

[Spec](spec.md) · [Tarefas](tasks.md) · [#462](https://github.com/SamiaLuvanice/bestprice/issues/462)

## Contrato

Vale integralmente o [plano da 0084](../0084-contrato-ofertas-lotes-sinteticos/plan.md)
para `POST /api/internal/discovery/v1/batches`: corpo, limites, motivos e
ordem de recusa, identidade, desempate, conflito e erros. Esta spec não o
altera. O que a 0084 deixou aberto fica decidido aqui.

Corpo de erro **plano** `{"code","field","message"}`, como na 0084, e não o
envelope `{"error": {...}}` do restante da API. Um tratador próprio de exceção
do módulo faz isso, sem mexer no tratador global.

Ordem das verificações (cada falha encerra sem efeito):

1. Descoberta desligada → 503 `disabled`, antes da autenticação: só revela a chave de ligar, e não há como autenticar sem credencial configurada.
2. Sem `Authorization: Bearer` → 401 `unauthenticated`. Credencial que não
   confere → 403 `forbidden`. Comparação em tempo constante.
3. Limite de 30 pedidos por minuto por serviço → 429 `rate_limited` com
   `Retry-After`. Só pedidos autenticados contam, para quem não tem a
   credencial não gastar a cota do serviço.
4. Corpo acima de 262144 bytes → 413. Conta o fluxo lido, não só `Content-Length`.
5. JSON inválido → 400 `invalid_json`. Versão ≠ 1 → 422 `unsupported_version`.
   Esquema (extra, tipo, moeda, instante sem fuso, 1–100 itens) → 422
   `invalid_field` com o primeiro campo, sem ecoar valor.
6. `source: synthetic` fora do ambiente de demonstração → 403
   `synthetic_forbidden`. Vem depois do esquema porque o contrato só conhece
   `synthetic` como valor válido de `source`.
7. Mesma chave com conteúdo diferente → 409 `run_conflict`. Mesmo conteúdo →
   200 com o resultado guardado.
8. Falha do banco → 503 `source_unavailable`, sem efeito (uma só transação).

Respostas `200` seguem `result-1.json`/`result-2.json`. Os testes comparam o
JSON devolvido com esses arquivos, os mesmos que n8n e a SPA vão consumir.

### Configuração (somente ambiente)

| Variável | Padrão | Regra |
| --- | --- | --- |
| `DISCOVERY_ENABLED` | `false` | Desligado: 503 `disabled`, nada lido nem gravado. |
| `DISCOVERY_SERVICE_TOKEN` | vazio | Obrigatório com a descoberta ligada, ≥ 32 caracteres. Falha na partida da API se faltar. Nunca registrado. |
| `DISCOVERY_SYNTHETIC_ENABLED` | `false` | Só vale fora de `APP_ENV` `stage`/`production`. |
| `DISCOVERY_RATE_LIMIT_PER_MINUTE` | `30` | 1–1000. |
| `DISCOVERY_RETENTION_DAYS` | `7` | 1–365. Quanto tempo uma oferta vencida é mantida. |

`.env.example` precisa listar as variáveis. Eu não pude ler esse arquivo nesta
sessão (leitura bloqueada pela política de auto mode); a atualização fica como
pendência explícita para quem puder editá-lo.

## Persistência

Quatro estruturas novas, sem chave estrangeira para usuários, produtos,
histórico oficial, alertas ou notificações, o que impede a ingestão de
tocá-los por construção.

| Tabela | Papel | Unicidade |
| --- | --- | --- |
| `discovery_runs` | Execução. Origem, chave (`run_id`), hash SHA-256 do conteúdo canônico, recebimento, contagens agregadas (JSONB). | `(source, run_id)` |
| `discovery_offers` | Oferta = publicação + vendedor + variante. Fatos vigentes da entrada vencedora, `first_observed_at`, `last_observed_at` (última consulta), `last_changed_at` (última mudança de preço comparável), `expires_at`. Preço em `NUMERIC(12,2)`. | `(source, listing_id, seller_id, variant)` |
| `discovery_price_observations` | Série comparável: só `first` e `changed`. | `(offer_id, observed_at)` |
| `discovery_run_items` | Resultado por entrada: índice, ID externo, motivo, oferta (nula se recusada ou removida). | `(run_id, index)` |

Mais `discovery_request_attempts`, janela deslizante do limite de pedidos por
serviço, no molde do limitador de cadastro.

- O resultado de um reenvio é reconstruído de `discovery_run_items` na ordem
  do índice mais as contagens. Não se guarda o JSON da resposta.
- Cada tabela habilita RLS como as demais e entra em `PUBLIC_TABLES` do teste
  de RLS.
- Migration `20261222_discovery_ingestion.py` com `down_revision =
  "20261203workerheartbeat"`. `downgrade` remove só as tabelas novas.

### Simultaneidade

Cada lote roda em **uma transação** que começa com
`pg_advisory_xact_lock` de uma chave fixa de escrita da descoberta. Isso
serializa todos os lotes: a verificação da chave de execução, a leitura da
oferta atual e as gravações acontecem sem corrida e sem ordenação de locks, o
que elimina deadlock entre lotes que tocam as mesmas ofertas. As restrições de
unicidade ficam como segunda barreira. **Alternativa descartada:** um lock por
identidade ou `INSERT … ON CONFLICT` por item. Exigiria ordenar os locks para
evitar impasse e reler o estado por item, para um volume de ≤ 30 lotes por
minuto de ≤ 100 entradas. Reabrir se a carga real exigir paralelismo.

### Regras

Uma função pura recebe as entradas já validadas, o relógio e o estado atual
das identidades afetadas e devolve o motivo de cada entrada e as mudanças a
gravar. Porta as regras da referência executável de
`backend/tests/test_discovery_contract.py` (ordem de recusa, prioridade
`observed_at`, incondicional, ID externo, posição, `stale`/`duplicate`,
`first`/`changed`/`unchanged`/`conditional`). Sem banco, sem relógio global.

- A oferta vigente passa a ser a entrada aceita mais recente da identidade,
  condicionada ou não (como `latest` da referência).
- A série (e `last_changed_at`) só muda com preço incondicional diferente do
  último registrado na série.
- `unchanged` e `conditional` atualizam `last_observed_at`; só `first` e
  `changed` gravam observação.
- O instante de recebimento do lote é o `now` injetado. `future` compara com ele.

### Retenção

`purge_expired_discovery(session, now, retention)` apaga as ofertas com
`expires_at <= now - retention` (inclusivo), as suas observações (cascata) e as
execuções com `received_at <= now - retention`, com seus itens (cascata). O
item de resultado guarda a oferta com `ON DELETE SET NULL`, para uma oferta
removida antes da execução não impedir o reenvio de devolver o resultado. A
função entra no `purge_database` existente (partida e a cada hora), na mesma
transação dos demais purges. Nenhuma outra tabela é lida ou apagada. O estado é
conferido nos testes por consulta direta, já que lista e detalhe não existem.

## Arquivos

Novos em `backend/app/discovery/`: `settings.py`, `schemas.py` (Pydantic do
lote), `errors.py`, `rules.py` (função pura), `repository.py` (SQL),
`service.py` (transação, lock, repetição, conflito), `limiter.py`, `routes.py`.
Migration em `alembic/versions/`. Alterados: `main.py` (rota, tratador,
validação de configuração na partida), `alembic/env.py` (importa os modelos),
`research/cleanup.py` (purga), teste de RLS.

Testes em `backend/tests/`: `test_discovery_rules.py` (função pura, sem
banco), `test_discovery_http.py` (autorização, limites, esquema e erros, com
dublê da fronteira do banco), `test_discovery_ingestion_integration.py` e
`test_discovery_concurrency_integration.py` (PostgreSQL via
`TEST_DATABASE_URL`), `test_discovery_migration_integration.py`. O contrato
offline da 0084 permanece.

## Decisões caras de reverter

1. **Lock global de escrita** (acima).
2. **Chave de identidade** `(source, listing_id, seller_id, variant)` como
   única: mudar exige migração de dados.
3. **Erro plano** deste endpoint diferente do envelope global: quem consumir
   precisa tratar os dois formatos.
4. **Sem FK para o domínio pessoal**: esta é a barreira do AC07.

## Riscos

- Execução serializada limita vazão. Aceito pelo limite de 30 pedidos/min.
- O limite de 262144 bytes depende de ler o fluxo e não só o cabeçalho.
  Teste cobre o corpo sem `Content-Length` correto.
- Rota síncrona em threadpool: leitura do corpo é assíncrona, o trabalho de
  banco é síncrono. Nenhum psycopg síncrono no event loop.
- O desvio do `.env.example` pode deixar a documentação de variáveis atrás do
  código. Registrado como pendência.
