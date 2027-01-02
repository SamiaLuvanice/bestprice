# Banco de dados

## Esquema atual nesta branch

`20261014_enable_public_rls.py` (revisão `20261014rls`) habilita Row Level Security em `alembic_version`, `products`, `users`, `price_history`, `product_events`, `tracked_products`, `user_sessions`, `notifications`, `price_alerts` e `operator_credentials`, sem criar políticas de acesso direto para `anon` ou `authenticated`. A API FastAPI usa a conexão PostgreSQL do proprietário das tabelas. O downgrade exige procedimento manual de segurança, pois desabilitar RLS reabriria tabelas que já têm permissões concedidas no Supabase. A proteção foi aplicada diretamente no Supabase `bestprice-stage` em 14/10/2026 com aprovação do responsável e depois reproduzida no deploy #69: log Alembic `20261009safe -> 20261014rls`, head confirmado, 10/10 tabelas com RLS ativo, nenhuma política em `public` e health público 200.

As migrations em `backend/alembic/versions/` criam o esquema SQLAlchemy definido em `backend/app/auth/models.py` (contas, sessões e limites de acesso), `backend/app/products/models.py` e `backend/app/research/models.py`; `20261009_operator_credentials.py` e `20261009_oauth_refresh_safety.py` acrescentam as credenciais da conta operadora e o controle de renovação. A migration `20261026_research.py` acrescenta as pesquisas da spec 0034 após `20261014rls`; o head do código passa a `20261026research`. O head Stage citado na evidência anterior é `20261014rls`; a nova revisão não foi implantada nesta tarefa. Aplique em `backend/` com `uv run alembic upgrade head` após configurar `DATABASE_URL` ou `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD` e, opcionalmente, `DB_PORT`. O Compose aplica as migrations antes de iniciar Uvicorn. O volume `db-data` persiste entre subidas; não remova volumes para aplicar migrations.

| Tabela | Conteúdo e relação principal |
|---|---|
| `users` | Conta com e-mail único e hash de senha |
| `user_sessions` | Sessões por usuário, hash de token único, `expires_at` `timestamptz` (término por inatividade: 24 h, renovado no máximo 1x/hora) e `absolute_expires_at` `timestamptz NOT NULL` (teto de 7 dias desde o login; spec 0060) |
| `signup_attempts` | Tentativas do cadastro self-service (spec 0048): `source_hash` `CHAR(64)` com o HMAC-SHA256 da origem, nunca o IP, e `attempted_at` `timestamptz`; sem relação com `users` |
| `login_failures` | Falhas de login e reservas em verificação (spec 0057): `source_hash` `CHAR(64)`, `account_hash` `CHAR(64)` nulo (HMAC do e-mail normalizado; nulo para corpo malformado ou depois de um sucesso da combinação) e `failed_at` `timestamptz`; nunca e-mail nem IP; sem relação com `users` |
| `operator_credentials` | Registro único (`id = 1`) da conta operadora: tokens cifrados, expiração, bloqueio de refresh e prazo para nova tentativa após 429 |
| `worker_heartbeats` | Último ciclo de cada worker (spec 0067): `name` como chave (hoje só `monitoring`), `cycle_started_at` e `cycle_finished_at` `timestamptz`, `status` (`ok`, `waiting_integration` ou `failed`) e `listings_checked`; uma linha sobrescrita a cada ciclo, sem relação com outras tabelas |
| `products` | Publicação MLB compartilhada, `external_id` único, estado da consulta, preços e próximo horário de verificação |
| `tracked_products` | Vínculo usuário–publicação; combinação `user_id, product_id` única |
| `price_history` | Preços observados por publicação, moeda, contexto e instante |
| `product_events` | Alterações observadas por publicação |
| `price_alerts` | Um alerta por vínculo, alvo, estado, revisão e episódio |
| `notifications` | Ocorrência por usuário e alerta; combinação `alert_id, revision, episode` única |

A migration nova cria seis tabelas e habilita RLS em todas, sem políticas para
`anon`/`authenticated`; a API mantém autorização por proprietário e expiração.
O banco descartável migrado do zero confirmou `NUMERIC(18,2)` e seis flags RLS
ativas. Isso não demonstra aplicação dessa migration em Stage.

| Tabela research | Conteúdo e relação principal |
|---|---|
| `research_conversations` | Conversa privada por usuário; título, criação, atualização e expiração |
| `research_messages` | Mensagem textual user/assistant; FK com cascata e posição única por conversa; `grounding` JSONB nullable com a pesquisa na web da resposta (spec 0047) |
| `research_comparisons` | Comparação privada, uso declarado, versão e análise JSON nullable |
| `research_comparison_products` | Dados originais ordenados; PK `(comparison_id, position)`, posições 0–2, FK com cascata; preço `NUMERIC(18,2)` nullable e positivo quando informado |
| `research_ai_requests` | Unicidade `(user_id, request_id)`, fingerprint, estado e snapshot/erro; target sem FK para conservar tombstone sem conteúdo após exclusão |
| `research_ai_usage` | Contadores persistidos independentes da pesquisa, por pessoa/aplicação e janela UTC, sem prompt ou resposta |

`ComparisonProduct.price` usa `Decimal` criado da string validada; o REST representa
o valor com duas casas ou null. Preço ausente não vira zero. A análise e snapshots
REST são JSON, sem substituir a coluna monetária original. Edição substitui os
filhos na mesma transação, incrementa versão e invalida a análise, preservando a
expiração. Os modelos não criam `Product`/`TrackedProduct` de monitoramento.

A migration `20261104_message_grounding.py` (revisão `20261104grounding`, após
`20261026research`) acrescenta `research_messages.grounding` JSONB, nullable e sem
default; o head do código passa a `20261104grounding`. É aditiva, não reescreve a
tabela e o downgrade remove a coluna. Mensagens de usuário, respostas sem busca e
linhas anteriores ficam com SQL NULL (o modelo usa `none_as_null=True`). Respostas
do chat com busca guardam `status` (`searched` ou `unavailable`), `searched_at` UTC
com `Z`, até 10 fontes `{title,url}` e o HTML de sugestões do Google. Como o dado
fica na própria linha, expira e é excluído em cascata com a conversa. O banco
descartável da QA confirmou upgrade, downgrade e novo upgrade, com RLS preservado
em `research_messages`; a revisão não foi aplicada em Stage.

Conversas e comparações expiram após 90 dias desde a criação, sem renovação por
edição. Leituras sempre exigem `expires_at > now`; exclusão manual remove filhos e
conteúdo dos snapshots imediatamente do banco ativo. Tombstones de tentativas
persistem sem conteúdo para impedir ressurreição por replay; a janela de replay é
24 h. Limpeza horária remove pesquisas vencidas, tentativas com mais de 24 h e
contadores cuja janela venceu há pelo menos dois dias. Excluir uma pesquisa não
restitui cota. O CLI `uv run python -m app.research.cleanup`, em `backend/`, usa a
mesma limpeza e imprime as pesquisas expiradas e as sessões terminadas removidas;
backups e registros Google não fazem parte dessa garantia.

A migration `20261106_signup_attempts.py` (revisão `20261106signup`, após
`20261104grounding`) cria `signup_attempts` com `id BIGINT GENERATED ALWAYS AS
IDENTITY`, índices `(source_hash, attempted_at)` e `(attempted_at)` e RLS habilitado,
sem políticas, como as demais tabelas; o head do código passa a `20261106signup`. O
downgrade apaga a tabela, que só guarda tentativas temporárias. A retenção é curta:
cada verificação do limite apaga as tentativas vencidas da origem e a limpeza da API
(na partida e a cada hora) apaga as vencidas de todas as origens, mantendo cerca de
janela + 1 h. A conta criada pelo cadastro é uma linha comum em `users`; a restrição
única de `users.email` decide a duplicidade, inclusive em envios simultâneos. A
revisão foi aplicada em Stage junto com `20261113loginfail` (promoção #318). Ver [backend](apps/backend.md#cadastro-self-service--spec-0048).

A migration `20261113_login_failures.py` (revisão `20261113loginfail`, após
`20261106signup`) cria `login_failures` com `id BIGINT GENERATED ALWAYS AS IDENTITY`,
índices `(source_hash, failed_at)`, `(source_hash, account_hash, failed_at)` e
`(failed_at)` e RLS habilitado, sem políticas; o head do código passa a
`20261113loginfail`. O downgrade apaga a tabela, que só guarda falhas temporárias. A
retenção segue o cadastro: cada reserva apaga as falhas vencidas da própria origem, e a
limpeza da API (na partida e a cada hora) apaga as vencidas de todas as origens. Um
login bem-sucedido apaga a própria reserva e anula `account_hash` nas falhas anteriores
da combinação, que continuam contando para a origem. A revisão foi aplicada em Stage
pelo `start-stage.sh` na promoção #318 (13/11/2026). Ver [backend](apps/backend.md#limite-de-tentativas-de-login--spec-0057).

A migration `20261122_session_absolute_expiry.py` (revisão `20261122sessionabs`, após
`20261113loginfail`) acrescenta `user_sessions.absolute_expires_at` `timestamptz NOT
NULL`; o head do código passa a `20261122sessionabs`. As sessões existentes recebem
`created_at + 7 dias` e mantêm o `expires_at`, que passa a significar o término por
inatividade (24 h desde a última renovação). A sessão vale enquanto o instante atual for
anterior aos dois prazos. A coluna tem `server_default now() + interval '7 days'` apenas
no PostgreSQL migrado, para que a instância antiga da API, que ainda não conhece a coluna,
continue criando sessões durante a implantação; o modelo SQLAlchemy não declara esse
padrão e a API nova sempre grava o valor explícito. A renovação é um `UPDATE` de
`expires_at` condicionado à linha existir e ao teto não ter passado. A limpeza da API (na
partida e a cada hora, na mesma transação dos demais purges) apaga as sessões cujo
`expires_at` ou `absolute_expires_at` já passou; a validade nunca depende dessa limpeza. O
downgrade remove a coluna, e as sessões continuam válidas até o `expires_at`. A QA aplicou
a migration em PostgreSQL 17 descartável; a revisão não foi aplicada em Stage. Ver
[backend](apps/backend.md) e a [verificação 0060](../specs/0060-sessao-renovada-e-limpa/verification.md).

A migration `20261202_price_extremes_index.py` (revisão `20261202pricextremes`, após
`20261122sessionabs`) cria o índice `ix_price_history_product_price` em `price_history`
`(product_id, price)`; o head do código passa a `20261202pricextremes`. Com ele, o mínimo e
o máximo de cada cartão do dashboard são lidos numa ponta do índice, sem varrer o histórico,
e nenhum dado novo é persistido nem precisa ser preenchido. O índice é criado sem
`CONCURRENTLY`, o que bloqueia escrita em `price_history` durante a criação; com o volume
atual isso foi aceito no plano da spec. O downgrade remove o índice. A migration foi testada
(upgrade, downgrade e novo upgrade) em PostgreSQL 18 descartável; a revisão não foi aplicada
em Stage. Ver [backend](apps/backend.md) e a
[verificação 0066](../specs/0066-dashboard-leitura-limitada-no-banco/verification.md).

A migration `20261203_worker_heartbeat.py` (revisão `20261203workerheartbeat`, após
`20261202pricextremes`) cria `worker_heartbeats`, mapeada em `backend/app/monitoring/models.py`
e registrada em `backend/alembic/env.py`, e habilita RLS nela, sem políticas, como nas demais
tabelas `public`; o head do código passa a `20261203workerheartbeat`. A tabela guarda só estado
operacional do worker. A checagem `python -m app.operations.readiness` deixou de lê-la na spec 0101 e
compara só a revisão de `alembic_version` com a head do código. O
downgrade remove a tabela sem perda de dado de negócio. Os testes de integração em PostgreSQL 17
descartável cobrem upgrade com RLS ativo, downgrade e o inventário RLS de
`test_rls_migration_integration.py`; a revisão não foi aplicada em Stage (o Render a aplica ao iniciar, depois da
promoção). Ver [backend](apps/backend.md) e a
[verificação 0067](../specs/0067-prontidao-alertas-operacionais/verification.md).

A migration `20261222_discovery_ingestion.py` (revisão `20261222discoveryingest`, após
`20261203workerheartbeat`; spec 0086) cria as cinco tabelas da ingestão de ofertas, mapeadas em
`backend/app/discovery/models.py` e registradas em `backend/alembic/env.py`, e habilita RLS em todas,
sem políticas, como nas demais tabelas `public`.
Nenhuma tem chave estrangeira para `users`, `products` ou `tracked_products`: a descoberta é separada do
acompanhamento pessoal, e o downgrade apenas remove as cinco tabelas, sem tocar em dado pessoal. O
inventário RLS de `test_rls_migration_integration.py` inclui as novas tabelas. Os testes de
integração da migration (`test_discovery_migration_integration.py`) exigem `TEST_DATABASE_URL`; esta
sincronização de documentação não os executou, e a revisão não foi aplicada em Stage.

A migration `20261223_discovery_executions.py` (revisão `20261223discoveryexec`; spec 0087)
acrescenta `discovery_executions`, também com RLS, sem políticas e sem relação com o domínio pessoal. O
downgrade remove só essa tabela. Não foi aplicada em Stage.

A migration `20261225_offer_favorites.py` (revisão `20261225offerfavorites`, head do código; spec 0091) cria
`offer_favorites`, a única ligação entre contas e a descoberta: `user_id` (chave estrangeira para `users`,
sem cascata, como nas demais tabelas pessoais: apagar uma conta exige apagar antes os favoritos dela),
`offer_id` e `saved_at`, com chave primária `(user_id, offer_id)`, que impede duplicados também em pedidos
simultâneos. `offer_id` não tem chave estrangeira de propósito: a retenção apaga a oferta, e a
pessoa continua vendo que salvou algo e podendo remover. A tabela não guarda título, preço nem imagem. Tem
RLS sem políticas, como as demais. O downgrade remove a tabela, e com ela os favoritos. Não foi aplicada em Stage.

| Tabela discovery | Conteúdo e relação principal |
|---|---|
| `discovery_runs` | Um lote recebido: `source`, `run_id`, `content_hash` (SHA-256 do conteúdo canônico), `received_at`, `counts` JSON; única por `(source, run_id)`, o que dá a idempotência |
| `discovery_offers` | Oferta atual por identidade única `(source, listing_id, seller_id, variant)`: título, categoria, destino, `price` e `reference_price` `NUMERIC(12,2)` (positivos), moeda `BRL`, frete, condição, `expires_at` (sempre maior que `last_observed_at`), `first_observed_at`, `last_observed_at` (última consulta aceita) e `last_changed_at` (última mudança de preço, nulo antes dela); `last_run_id` com `ON DELETE SET NULL` |
| `discovery_price_observations` | Série comparável: só `first` e `changed` (CHECK em `reason`), `price` positivo e `observed_at`; única por `(offer_id, observed_at)`; cascata com a oferta, `run_id` com `SET NULL` |
| `discovery_run_items` | Resultado de cada item do lote: PK `(run_id, position)`, `external_id` e `reason`; cascata com o lote, `offer_id` com `SET NULL`; permite repetir a resposta de um lote já recebido |
| `discovery_executions` | Coleta de uma janela: única por `(source, window_start)` e por `execution_id`; `status` (`running`, `succeeded`, `partial`, `failed`), `attempt`, `started_at` (da primeira tentativa), `finished_at`, `lease_expires_at` (vencido em `running` indica interrupção), `batches` JSON com as contagens por lote e `error` |
| `discovery_request_attempts` | Pedidos recentes para o limite por minuto: `id` `BIGINT GENERATED ALWAYS AS IDENTITY` e `attempted_at` `timestamptz`, com índice por instante; sem relação com outras tabelas |

A retenção é de 7 dias por padrão (`DISCOVERY_RETENTION_DAYS`, 1 a 365): `purge_database`, na partida da API e a cada
hora, apaga ofertas cuja validade passou além da retenção e lotes recebidos ou execuções iniciadas além dela, com observações e itens em
cascata; as tentativas do limite são apagadas pela própria verificação, que descarta as anteriores à janela de 1
minuto. Uma única chave de lock consultivo de escrita serializa os lotes e a própria purga, e o limite usa outra. Ver
[backend](apps/backend.md#ingestão-de-lotes-de-ofertas--spec-0086).

Valores monetários persistem como `NUMERIC(18,2)`; o cliente Mercado Livre já entrega o preço arredondado a centavos (`ROUND_HALF_UP`), então o valor comparado é o mesmo persistido. Instantes usam colunas com fuso; `backend/app/db.py` executa `SET TIME ZONE 'UTC'` em cada nova conexão SQLAlchemy (em autocommit, para sobreviver a rollbacks), e a API serializa os instantes com `Z` independentemente do fuso padrão do servidor. Há índices para próxima consulta, vínculos ativos por usuário, histórico por publicação e instante, histórico por publicação e preço (`ix_price_history_product_price`, spec 0066), eventos por publicação e notificações por usuário. Os detalhes de colunas e constraints estão nos modelos e na migration. Histórico e publicação são compartilhados; vínculo, alerta, sessão e notificação têm escopo individual.

Cadastro e atualização de uma mesma publicação são serializados por `pg_try_advisory_lock` (chave derivada do `external_id`), de nível de sessão e mantido em conexão dedicada em AUTOCOMMIT; a sessão de domínio confirma a leitura antes da chamada HTTP externa, para que nenhuma transação fique aberta durante a consulta. A API espera até 5 segundos pela trava e o worker não espera. A avaliação e a edição de um alerta usam trava de linha em `price_alerts` no PostgreSQL; a avaliação compartilhada trava os alertas da publicação em ordem de chave primária e as rotas travam apenas o alerta envolvido, o que evita deadlock entre alertas de usuários distintos. Depois de esperar outra transação, a sessão recarrega o estado do alerta antes de decidir a notificação ou a próxima revisão. Criação, edição e exclusão de alerta e interrupção do monitoramento também travam e recarregam `tracked_products` antes de decidir pelo estado `active`. A restrição única de `notifications` permanece como proteção adicional. Testes com duas sessões confirmaram uma notificação por episódio, revisões sequenciais, alerta desabilitado nas duas ordens de edição/interrupção e um alerta com uma notificação no cadastro simultâneo; a segunda tentativa retorna `alert_already_exists`.

A chave Fernet fica somente no ambiente (`MERCADOLIVRE_OAUTH_KEY`), não no banco. A trava de linha desse registro serializa refresh entre API e worker; uma resposta ambígua exige reprovisionamento para evitar reutilizar refresh token possivelmente consumido. A API ainda usa psycopg com conexão curta para o health check. As rotas de domínio usam sessões SQLAlchemy criadas a partir da mesma configuração de banco, sobre um engine que reaproveita conexões com `pool_pre_ping`, recicla as que passam de 300 s, reutiliza as mais recentes e limita a espera por conexão e a abertura de conexão nova por prazo (`backend/app/db.py`; ver [spec 0022](../specs/0022-conexao-resiliente-ao-banco/verification.md)). `DATABASE_URL` tem precedência sobre os campos `DB_*`. A aplicação não cria usuários automaticamente: contas vêm do cadastro self-service, desligado por padrão, ou do comando de provisionamento; veja [backend](apps/backend.md). A redefinição de senha pela operação (spec 0059) troca `users.password_hash` e apaga todas as linhas de `user_sessions` da conta numa única transação, travando a linha de `users` com `FOR UPDATE`; o login lê a conta com `FOR SHARE` até confirmar a sessão, de modo que nenhum login concorrente mantém sessão criada com a senha antiga.

O teste de integração requer `TEST_DATABASE_URL` apontando a um banco isolado, com URL `postgresql://...` compatível também com o health check psycopg. A continuação da spec 0013 aplicou a migration em PostgreSQL 17 isolado, verificou unicidade e `Decimal`, testou duas sessões concorrentes para cadastro e atualização de uma publicação, falha de escrita após o flush sem linhas remanescentes nem trava advisory presa, e workers em processos distintos; os limites constam em [verification.md](../specs/0013-monitoramento-mercado-livre-brasil/verification.md).
