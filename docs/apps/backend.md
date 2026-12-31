# Módulo backend

## Implementação atual nesta branch

O FastAPI mantém `GET /api/health` e acrescenta sessão BestPrice, monitoramentos MLB, histórico, dashboard, alertas, notificações e pesquisas privadas de assistência de compras. `backend/app/main.py` registra os roteadores e um formato de erro com `error.code` e `error.message`. SQLAlchemy acessa PostgreSQL pelo `backend/app/db.py`; Alembic mantém o esquema em `backend/alembic/`.

O engine de domínio (`create_database_engine`, cacheado) reaproveita conexões e as mantém utilizáveis sem intervenção: revalida a conexão ao retirá-la (`pool_pre_ping`), descarta a que passou de `pool_recycle=300 s` desde a abertura, reutiliza primeiro as mais recentes (`pool_use_lifo`), limita a espera por uma conexão do conjunto em `pool_timeout=10 s` e a abertura de conexão nova em `connect_timeout=5 s`. Os valores ficam como constantes em `backend/app/db.py`. O health e o Alembic usam conexões próprias (não o conjunto de domínio) e não seguem esses limites. Detalhes e limites em [verification da spec 0022](../../specs/0022-conexao-resiliente-ao-banco/verification.md).

| Área | Rotas |
|---|---|
| Sessão | `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout` |
| Cadastro (público, spec 0048) | `GET /api/auth/signup` (disponibilidade), `POST /api/auth/signup` |
| Monitoramentos | `POST/GET /api/tracked-products`, `GET/DELETE /api/tracked-products/{id}`, `POST /api/tracked-products/{id}/refresh` |
| Dados e alerta | `GET /api/tracked-products/{id}/history`, `POST/GET/PATCH/DELETE /api/tracked-products/{id}/alert` |
| Visão geral | `GET /api/dashboard`, `GET /api/notifications`, `PATCH /api/notifications/{id}` |
| Saúde | `GET /api/health` |
| OAuth Mercado Livre | `GET /api/marketplace/oauth/callback`, `GET /api/marketplace/oauth/complete` (redirect de integração; omitido do OpenAPI) |
| Descoberta de ofertas (interna, specs 0086 e 0087) | `POST /api/internal/discovery/v1/batches`, `POST /api/internal/discovery/v1/executions`, `GET /api/internal/discovery/v1/executions/{execution_id}` (credencial de serviço, não usa a sessão; desligada por padrão) |
| Ofertas (spec 0089) | `GET /api/discovery/v1/offers`, `GET /api/discovery/v1/offers/{id}` (exigem sessão; `503 disabled` enquanto nenhuma fonte estiver liberada) |
| Favoritos de ofertas (spec 0091) | `GET /api/discovery/v1/favorites`, `PUT` e `DELETE /api/discovery/v1/favorites/{offer_id}` (exigem sessão; listar e remover funcionam com a vitrine desligada) |

As rotas de domínio exigem sessão. O login cria um token aleatório, guarda apenas seu hash em `user_sessions` e envia cookie HttpOnly `bestprice_session` com caminho `/api` e SameSite Lax. `APP_ENV=stage` ou `production` ativa a marca Secure; em `development`, ela não é enviada. A sessão termina após 24 horas sem requisição autenticada (`user_sessions.expires_at`, deslizante) ou 7 dias após o login (`absolute_expires_at`), o que vier primeiro (spec 0060). `current_user` (`backend/app/auth/routes.py`, regras em `backend/app/auth/sessions.py`) usa o relógio injetado `get_clock`; quando o novo término ganharia pelo menos 1 hora, grava `expires_at = min(agora + 24 h, teto)`, confirma (UPDATE condicionado à linha ainda existir e ao teto; se um logout ou purge concorrente a apagou, a requisição recebe `401 unauthenticated`) e o middleware `renewed_session_cookie` reenvia o mesmo token com `Max-Age` até o novo término em qualquer resposta, inclusive erro. Assim há no máximo uma escrita por sessão por hora e o cookie nunca passa do teto; o token não rotaciona. Em erro 500 não tratado o cookie não é reenviado e fica com o término anterior (só encurta). A migração `20261122sessionabs` dá à coluna o padrão `now() + 7 dias` para a instância antiga durante a implantação. O logout revoga a sessão. `purge_database` (`app/research/cleanup.py`) chama `purge_expired_sessions` na partida da API e a cada hora e apaga as sessões terminadas de qualquer conta; a validade nunca depende dessa limpeza. A conta pode ser criada pelo cadastro self-service (seção abaixo, desligado por padrão) ou por `python -m app.auth.provision EMAIL`, executado em `backend/` com banco configurado, que solicita a senha no terminal (12 a 1024 caracteres, com confirmação) e cria uma conta. A CLI não depende do interruptor do cadastro. Para quem esqueceu a senha, a operação usa `uv run python -m app.auth.reset_password EMAIL` (spec 0059), também em `backend/`: o comando encontra a conta pelo e-mail normalizado como no login, pede a nova senha duas vezes sem eco (nunca como argumento), aplica as regras de senha do cadastro e, numa única transação, grava o novo hash e apaga todas as linhas de `user_sessions` da conta; e-mail sem conta, senha fora das regras ou confirmação diferente terminam com erro em português sem alterar nada. Para que nenhum login concorrente escape, o login lê a conta com `FOR SHARE` até confirmar a sessão e a redefinição trava a linha com `FOR UPDATE` antes de apagar as sessões: um login em curso termina antes e a sessão dele é apagada; um login iniciado durante a redefinição espera e já confere a senha nova. Antes de rodar, confirme a identidade de quem pede fora do sistema: o comando confia em quem o executa e não envia nada à pessoa. Em Stage, como o Render Free não oferece Shell, rode o mesmo comando a partir de `backend/` com a `DATABASE_URL` do banco Stage definida só no terminal da sessão, sem gravá-la em arquivo e sem deixá-la no histórico do terminal: no PowerShell, leia-a com `$env:DATABASE_URL = [System.Net.NetworkCredential]::new('', (Read-Host -AsSecureString 'DATABASE_URL')).Password` e remova-a ao final com `Remove-Item Env:DATABASE_URL`; no bash, use `read -rs DATABASE_URL && export DATABASE_URL` e, ao final, `unset DATABASE_URL`. A redefinição não zera a contagem do limite de login (spec 0057); se a pessoa errou muitas vezes, oriente-a a aguardar o fim da janela.

O engine de domínio usa `hide_parameters=True` (spec 0048): mensagens de erro e logs de SQL do SQLAlchemy não trazem os valores dos parâmetros (e-mail, hash, tokens). Isso não cobre mensagens do próprio PostgreSQL, como o `DETAIL` de violação de unicidade, que registra o e-mail no log do servidor a cada 409 do cadastro (limite O2 da [verificação 0048](../../specs/0048-cadastro-self-service-usuarios/verification.md)).

Para validação manual e somente de leitura da API oficial, configure os três IDs MLB distintos e autorizados (`MERCADOLIVRE_VALIDATION_PRICE_ITEM_ID`, `MERCADOLIVRE_VALIDATION_NO_PRICE_ITEM_ID`, `MERCADOLIVRE_VALIDATION_UNAVAILABLE_ITEM_ID`) em `.env` e execute `docker compose run --rm backend python -m app.marketplace.validate_live --confirm-live-requests` com o banco local saudável e migrado e tokens da conta operadora provisionados. A ferramenta recusa execução sem confirmação explícita ou quando `MERCADOLIVRE_THIRD_PARTY_VALIDATED=true`, consulta cada item uma vez (até dois GETs por anúncio, mais um POST OAuth se houver rotação) e não altera dados de produto. O JSON sanitizado não inclui tokens, títulos nem URLs; seu estado geral é `passed` apenas quando os três cenários correspondem e a rotação do token foi observada, `requires_manual_action` para IDs inválidos, credenciais OAuth ausentes, anúncios que não correspondam aos cenários ou rotação ainda não observada, e `failed` quando uma consulta falha. Para HTTP 403, o item também informa `blocked_resource` como `item` ou `sale_price`; o código continua `integration_access_denied` e nenhum corpo ou detalhe arbitrário da API é exibido. Em resultados mistos, falhas reais têm precedência no estado geral. Execute quando o token estiver a até cinco minutos do vencimento; caso contrário, o token manager não renova e o relatório registra a ação manual para agendar a validação da rotação. Não gere tráfego para forçar 429. Mesmo com sucesso, isso não demonstra o ciclo de cadastro/worker; siga a [verificação 0026](../../specs/0026-validacao-operacional-mercado-livre/verification.md) e mantenha o flag desligado até concluir a validação operacional.

O início do fluxo authorization-code usa `docker compose run --rm backend python -m app.marketplace.authorize_operator`, com `MERCADOLIVRE_CLIENT_ID`, `MERCADOLIVRE_OAUTH_KEY` e `MERCADOLIVRE_REDIRECT_URI` no ambiente; o comando imprime apenas a URL oficial com `state` assinado e expirável. O callback valida esse estado e o redirect exato antes de trocar o código, grava access/refresh tokens cifrados usando a chave Fernet do Stage e redireciona para uma resposta genérica sem credenciais. O access log remove a query da URL de callback; o log da aplicação registra apenas categorias fixas/allowlist para falhas, sem mensagem da exceção ou traceback. O app foi criado no DevCenter; o redirect HTTPS e as permissões persistidas foram conferidos, e a chave Fernet coincide entre quem gerou a URL e Stage. A revisão atual está em Stage e o serviço está Live com health 200. Após três tentativas malsucedidas, a quarta autorização foi concluída e a existência e validade da credencial foram confirmadas por consulta limitada de metadados, sem ler tokens. A autorização inicial e a persistência foram demonstradas; renovação real e consulta de anúncios ainda não.

`POST /api/tracked-products` aceita URL de publicação MLB e compartilha a publicação entre usuários, mantendo vínculos individuais. O ID é extraído localmente de `produto.mercadolivre.com.br` ou `www.mercadolivre.com.br`; a URL recebida nunca é requisitada. Além dos links diretos de anúncio, uma página de catálogo `/slug/p/MLB…` só é aceita quando `pdp_filters` contém um único `item_id:MLB…` válido. Repetições do mesmo ID significam uma seleção; IDs diferentes retornam 400 `ambiguous_item_id`, e filtro ausente ou malformado retorna 400 `unsupported_url_format`. O ID MLB no caminho `/p/` identifica o catálogo e nunca substitui o ID da publicação selecionada; um filtro cujo `item_id` repete esse ID do catálogo também retorna 400 `unsupported_url_format`. Antes de criar o cliente externo, a rota rejeita URL fora do domínio ou malformada (400 `invalid_url`), link curto (`meli.la`, `/sec/`), busca, categoria ou ofertas (`lista.mercadolivre.com.br`, `/ofertas`) e outros caminhos que não identificam um anúncio (400 `unsupported_url_format`), além de caminhos diretos com mais de um ID MLB (400 `ambiguous_item_id`); cada código traz mensagem própria em PT-BR. Em seguida informa vínculo ativo duplicado (409 `already_tracked`, com `tracked_product_id`) ou retoma um vínculo interrompido (200). Se outra requisição ou o worker já estiver consultando a mesma publicação, quem já tem vínculo ativo recebe 409 `already_tracked`; os demais recebem 503 `integration_unavailable` com `retry_after_seconds=5`.

Quando a publicação já existe mas não está fresca, o cadastro aplica as mesmas barreiras da atualização antes de chamar a fonte: `Retry-After` vigente (429 `integration_rate_limited`), backoff de falha ou intervalo manual de 60 segundos (429 `refresh_not_due`, com mensagem de cadastro) e `not_found` confirmado há menos de 24 horas (404 `product_not_found`, sem nova consulta). Uma falha da fonte nessa publicação compartilhada grava a tentativa e o backoff no produto sem criar vínculo; para publicação nova, nenhuma linha é criada. Uma publicação que exige consulta à API oficial retorna 503 `integration_not_configured` por padrão, com a mensagem de que o cadastro de novos anúncios e as atualizações ficam suspensos até a integração oficial ser autorizada. Essa consulta exige `MERCADOLIVRE_THIRD_PARTY_VALIDATED=true`, cliente OAuth configurado e tokens da conta operadora provisionados. Execute `uv run python -m app.marketplace.provision` em `backend/` para inserir os tokens iniciais por prompts no terminal, com banco migrado e `MERCADOLIVRE_OAUTH_KEY` configurada. O comando recebe validade restante em segundos, superior a cinco minutos; não obtém a autorização inicial. Não foi comprovada autorização real para anúncios de terceiros. Mantenha o flag desligado até essa confirmação externa.

Erros da fonte são traduzidos por `SOURCE_ERRORS` em `backend/app/products/service.py`, cada um com mensagem específica e segura: `product_not_found` (404), `integration_rate_limited` (429, com `retry_after_seconds` quando conhecido), `integration_invalid_response` e `unsupported_price_context` (502), `integration_unavailable`, `integration_auth_required`, `integration_access_denied` e `integration_not_configured` (503). Códigos desconhecidos viram `integration_unavailable`. O código `product_busy` deixou de existir.

`backend/app/marketplace/client.py` só aceita um preço comparável entre usuários. Retorna `unsupported_price_context`, sem gravar preço nem alterar o histórico compartilhado, quando: o `sale_price` não está em BRL; `conditions.context_restrictions` contém algo além de `channel_marketplace` ou `conditions.eligible` é `false` (preço restrito a comprador, nível de fidelidade ou cupom); as variações com `price` próprio divergem entre si; ou o preço comum das variações não é igual ao `amount` nem ao `regular_amount` do `sale_price`. Uma promoção sobre o preço cheio das variações é aceita e grava o `amount`. Variação sem `price` segue o preço do item; diferenças abaixo de 1 centavo colapsam após o arredondamento único; preço de variação, `regular_amount`, `conditions` ou `variations` malformados viram `integration_invalid_response`; sem `amount`, o anúncio fica sem preço e nenhum preço de variação o substitui. Essas regras foram testadas com dublês no formato documentado da API; o formato real e falsos positivos/negativos (variantes como itens irmãos, preço personalizado sem `conditions`) dependem de validação com credenciais reais.

O cliente `MercadoLivreClient` arredonda o preço uma única vez para centavos com `ROUND_HALF_UP` na fronteira da fonte, de modo que comparação e `NUMERIC(18,2)` vejam o mesmo valor. A imagem usa `secure_thumbnail` e, na falta dele, `thumbnail`, aceitando apenas URLs de `mlstatic.com`.

`OperatorTokenManager` cifra os tokens no banco e renova o access token até cinco minutos antes do vencimento. API e worker travam o registro `operator_credentials` ao obter o token, impedindo duas renovações simultâneas no PostgreSQL. Após 429, o prazo de `Retry-After` é persistido; sem header válido, usa 60 segundos. Falhas em que o pedido de renovação comprovadamente não saiu (erro de conexão, timeout de conexão ou de pool, protocolo não suportado) não bloqueiam o refresh, porque o refresh token não foi consumido; após timeout de leitura ou outra resposta ambígua, o refresh fica bloqueado até novo provisionamento. A rota retorna erro de integração sem revelar tokens. Os testes usam respostas simuladas e não provam renovação real com a API oficial.

Listagens de monitoramentos, histórico e notificações devolvem `{items, next_cursor}`, aceitam `limit` de 1 a 100 (padrão 20) e `cursor`. O histórico aceita ainda `from` e `to` como instantes UTC. Notificações aceitam `unread_only`. Erros de entrada usam `validation_error`; vínculos de outro usuário retornam 404. Marcar uma notificação como lida é uma atualização condicional atômica: marcações concorrentes preservam o primeiro `read_at`. O dashboard declara `DashboardResponse` (`summary`, `opportunities`, `tracked_products` e `recent_updates` com `ProductEventResponse`), resume apenas vínculos próprios e retorna oportunidades, monitoramentos e atualizações recentes. Todos os instantes das respostas usam `UtcDateTime` e saem em ISO 8601 com `Z`; cada conexão SQLAlchemy executa `SET TIME ZONE 'UTC'` ao ser aberta. As oportunidades exibem até cinco quedas válidas nas últimas 24 horas, ordenadas pela maior queda percentual, pela mudança de preço mais recente e pelo ID do produto. A queda anterior ao início do vínculo não entra nessa lista. O resumo de preço usa todo o histórico compartilhado para obter anterior, mínimo e máximo; pedir uma página do histórico não altera esses valores. Desde a spec 0065, `build_dashboard` (`backend/app/products/dashboard.py`) monta o dashboard com um número fixo de consultas, independente da quantidade de vínculos: busca a página com `LIMIT 21`, filtra, conta e ordena indicadores e oportunidades no banco, lê as atualizações recentes em uma consulta e agrega anterior, mínimo e máximo no PostgreSQL (`price_summaries` e `tracked_responses` em `service.py`, também usados por `GET /api/tracked-products`); contrato e regras não mudaram. Desde a spec 0066, essas leituras não crescem com o histórico: no PostgreSQL, as atualizações recentes usam `JOIN LATERAL` e leem no máximo 20 eventos por vínculo ativo (desde `active_since`) pelo índice `(product_id, observed_at)` de `product_events` antes de ordenar e limitar o feed; no SQLite, usado só nos testes, a consulta global continua e devolve o mesmo resultado. Mínimo e máximo vêm de subconsultas `MIN`/`MAX` correlacionadas, servidas pelo índice `ix_price_history_product_price` `(product_id, price)`, sem varrer o histórico e sem dado novo persistido; produto sem histórico continua sem extremos. O número de consultas (8) e o contrato não mudaram.

`POST /api/tracked-products/{id}/refresh` resolve o vínculo e os bloqueios antes de criar o cliente externo: `Retry-After` vigente retorna 429 `integration_rate_limited`; backoff de falha ou intervalo manual de 60 segundos retorna 429 `refresh_not_due`, mesmo com a integração desligada. Com a integração desligada (`integration_not_configured`), a fonte nunca é chamada e nenhuma tentativa é gravada. A transação de leitura é confirmada antes da chamada HTTP externa, de modo que nenhuma transação fica aberta durante a consulta; a serialização por publicação é feita por trava advisory PostgreSQL de sessão, mantida em conexão dedicada em AUTOCOMMIT (até 5 segundos de espera na API).

`backend/app/monitoring/worker.py` verifica publicações vencidas com vínculo ativo, usando a mesma atualização da rota de refresh com trava sem espera: publicação já em consulta por outro processo é pulada no ciclo. A pausa entre ciclos, o tamanho do lote e a concorrência são configuráveis; para publicações distintas em paralelo, cada tentativa usa sua própria sessão de banco. O processo verifica a configuração da integração ao iniciar cada ciclo e aguarda quando indisponível. Desde a spec 0067, cada ciclo (`run_once_recorded`) termina gravando o heartbeat na linha única `monitoring` de `worker_heartbeats` (início, fim, resultado e anúncios consultados), com resultado `ok`, `waiting_integration` (flag desligado ou variáveis OAuth ausentes, código `integration_not_configured`) ou `failed` (qualquer outro erro da integração, como conta operadora não autorizada com o flag ligado, ou exceção do ciclo, registrada no log só pelo tipo). Uma falha no ciclo ou ao gravar o heartbeat não interrompe o laço contínuo. `python -m app.monitoring.worker --once` executa um único ciclo e termina com código 0 quando o ciclo conclui (inclusive `waiting_integration`) e 1 quando o ciclo falha ou o heartbeat não foi gravado; é o modo usado pelo agendamento de stage. Uma exceção inesperada em uma publicação não interrompe o ciclo: o worker registra apenas ID e tipo da exceção no log e, sob a trava da publicação, grava `invalid_response` (erro de formato dos dados) ou `temporary_error`, sem sobrescrever uma tentativa mais recente, como um sucesso concorrente. O refresh aceita um relógio injetado; falhas temporárias preservam o último preço conhecido e agendam nova tentativa com backoff exponencial, jitter de 20% e respeito a `Retry-After`. Falha ao obter o token OAuth também registra `last_attempt_at` e `last_attempt_status` pela regra do refresh; `integration_unavailable` é persistido como `temporary_error`. Uma confirmação `product_not_found` define `lookup_status=not_found`, limpa contadores de falha e agenda pelo menos 24 horas. Se uma falha transitória vier depois, o anúncio permanece `not_found` e a próxima tentativa continua a pelo menos 24 horas. O agendamento persistido impede reconsulta prematura. Testes PostgreSQL confirmaram uma única atualização da mesma publicação sob duas sessões concorrentes e duas consultas simultâneas a publicações distintas com limite 2; um teste com processos de SO distintos (`test_worker_processes_integration.py`, fonte dublê) confirmou que cada publicação devida é consultada uma única vez por ciclo. O ciclo real do worker com a API oficial não foi validado.

`MONITOR_CHECK_INTERVAL_SECONDS` determina a próxima consulta após sucesso (padrão 3600); `MONITOR_FRESHNESS_SECONDS` define por quanto tempo um preço pode ser reutilizado, quando a resposta marca `stale` e se um alerta pode avaliar o preço (padrão 3600). Um preço fora dessa janela deixa a condição do alerta como `unknown` e não gera notificação até uma observação válida. `MONITOR_BATCH_LIMIT` limita publicações por ciclo (padrão 20), `MONITOR_MAX_CONCURRENCY` limita tentativas paralelas (padrão 1) e `MONITOR_POLL_INTERVAL_SECONDS` controla a pausa (padrão 60). Os valores são inteiros validados; ajuste-os depois de confirmar os limites reais da integração autorizada.

Ao avaliar um preço válido, o backend trava e recarrega as linhas de `price_alerts` em ordem de chave primária antes de verificar se aquele episódio já foi notificado; as rotas de alerta avaliam apenas o alerta que já travaram, evitando deadlock com a atualização compartilhada. A edição do alvo também trava a linha antes de ler a revisão e incrementá-la. Criação, edição e exclusão de alerta, além da interrupção do monitoramento, travam e recarregam o vínculo antes da decisão local. Se a edição habilitar o alerta primeiro, a interrupção seguinte desabilita o alerta junto com o vínculo. Se a interrupção obtiver a trava primeiro, a tentativa posterior de habilitar o alerta retorna `tracking_inactive`. Avaliações simultâneas do mesmo alerta produzem uma notificação por episódio, edições simultâneas preservam as revisões sucessivas e cadastros simultâneos do mesmo alerta deixam um registro e uma notificação; a segunda tentativa retorna `alert_already_exists`. A unicidade de `(alert_id, revision, episode)` em `notifications` continua como proteção no banco. Quatro testes com duas sessões PostgreSQL cobrem essas corridas; demais transições concorrentes e processos distintos ainda precisam de verificação.

## Cadastro self-service — spec 0048

`backend/app/auth/accounts.py` é a regra única de criação de conta, usada pelo cadastro e pela CLI: e-mail com até 320 caracteres (contados antes do `strip`), no formato `nome@domínio.tld` (`EMAIL_PATTERN`, a mesma expressão do frontend em `accountRules.ts`) e normalizado com `strip().lower()`; senha de 12 a 1024 caracteres (code points). `add_account` valida, gera o hash bcrypt (pré-hash SHA-256 da senha em UTF-8, depois `bcrypt` com `rounds=12`; spec 0082), faz `flush` sem commit e, sem pré-consulta, converte a violação da restrição única `users.email` em `EmailAlreadyRegistered`. O login só reaproveita os limites de tamanho e a normalização; não aplica o formato, para que contas antigas continuem entrando, e responde `401 invalid_credentials` a qualquer violação. Hashes no formato anterior (`scrypt$…`) não autenticam — em ambiente de teste, recriar ou redefinir a senha. A CLI (`provision.py`) chama `add_account` e passa a recusar o que o cadastro recusa, inclusive e-mail já criado pelo cadastro.

| Rota | Comportamento |
|---|---|
| `GET /api/auth/signup` | `200 {"enabled": bool}` com `Cache-Control: no-store`; pública, não consulta o banco nem conta tentativa |
| `POST /api/auth/signup` | Corpo `{"email","password"}` em `application/json` (`extra="forbid"`; a confirmação de senha fica só na interface). `201` com `{id,email}` e o mesmo cookie de sessão do login (`issue_session`) |

A ordem de avaliação do POST faz parte do contrato: interruptor desligado → `404 signup_unavailable`, sem registrar tentativa; limite da origem excedido → `429 signup_rate_limited` com `retry_after_seconds` e `Retry-After`, sem registrar; senão a tentativa é registrada e confirmada **antes** de qualquer validação; Content-Type diferente de JSON, JSON malformado ou texto não codificável em UTF-8 → `422` com `fields[body].code=json_required` (impede login CSRF por formulário `text/plain`); formato ou regras de conta → `422 validation_error` com todos os campos (`email_required`, `email_too_long`, `email_invalid`, `password_too_short`, `password_too_long`); e-mail existente → `409 email_already_registered` com `fields[email]`, sem sessão e sem alterar a conta existente. `fields` nunca ecoa o valor enviado. `ApiError` ganhou `fields` opcional e o formatador de validação é reutilizado. Uma sessão já existente é ignorada; o cadastro emite cookie novo. Contrato completo em [plan.md da 0048](../../specs/0048-cadastro-self-service-usuarios/plan.md#contrato-rest).

O limitador (`backend/app/auth/limiter.py`) é uma janela deslizante por origem persistida em `signup_attempts` no PostgreSQL, não em memória (o Render Free hiberna e reinicia). `pg_advisory_xact_lock` serializa envios simultâneos da mesma origem; a contagem roda numa sessão própria com commit, então falha na criação não desfaz a tentativa. Sucessos, duplicados e erros de validação contam; recusas por 429 não, para que o `Retry-After` informado continue verdadeiro. A origem vem de `x-bestprice-client-ip` apenas quando `x-bestprice-proxy-secret` confere com `TRUSTED_PROXY_SECRET` (`hmac.compare_digest`) e o valor é um IP válido; nos demais casos usa o peer da conexão. IPv6 é reduzido ao `/64` e IPv4 mapeado vira IPv4. Só o HMAC-SHA256 da origem normalizada, com `SIGNUP_SOURCE_HASH_SECRET`, é gravado (64 hexadecimais); o IP não é gravado nem logado. Cada verificação apaga as tentativas vencidas da própria origem, e `purge_database` (`app/research/cleanup.py`) chama `purge_signup_attempts` na partida da API e a cada hora, mantendo a retenção em cerca de janela + 1 h.

| Variável | Padrão | Regra |
|---|---|---|
| `SIGNUP_ENABLED` | `false` | Só `true` liga |
| `SIGNUP_RATE_LIMIT_ATTEMPTS` | `5` | Inteiro de 1 a 1000 |
| `SIGNUP_RATE_LIMIT_WINDOW_MINUTES` | `60` | Inteiro de 1 a 1440 |
| `TRUSTED_PROXY_SECRET` | vazio | Se preenchido, ≥ 32 caracteres; obrigatório em `stage`/`production` mesmo com o cadastro desligado (limite de login, spec 0057) |
| `SIGNUP_SOURCE_HASH_SECRET` | vazio | ≥ 32 caracteres; obrigatório com o cadastro ligado em qualquer ambiente e, pelo limite de login (spec 0057), sempre em `stage`/`production` |

`signup_settings()` roda no `lifespan`: valor inválido, segredo curto, segredo obrigatório ausente ou `TRUSTED_PROXY_SECRET` igual a `SIGNUP_SOURCE_HASH_SECRET` impedem a API de iniciar, e a mensagem nunca repete o valor. Com o cadastro desligado, `signup_settings()` não exige nenhum dos segredos, mas `login_settings()` passa a exigi-los em `stage`/`production` (seção seguinte). O cadastro permanece desligado por decisão do responsável até a leitura de anúncios do Mercado Livre funcionar; a operação em Stage está em [infraestrutura](infraestrutura.md#cadastro-self-service-em-stage--spec-0048). A [verificação 0048](../../specs/0048-cadastro-self-service-usuarios/verification.md) registra 456 testes backend aprovados e 2 skips com PostgreSQL real, concorrência (AC08), limite com relógio fixo (AC09) e sigilo (AC10); a origem real atrás do Pages não foi verificada em Stage.

## Limite de tentativas de login — spec 0057

`POST /api/auth/login` limita **falhas** em duas contagens de janela deslizante, persistidas em `login_failures` no PostgreSQL e compartilhadas por todas as instâncias da API: por origem + e-mail normalizado (padrão 10) e por origem, para quaisquer e-mails (padrão 50), ambas em 15 minutos. A origem é a mesma do cadastro (`x-bestprice-client-ip` só com `x-bestprice-proxy-secret` válido, senão o peer; IPv6 reduzido ao `/64`). Origem e e-mail ficam guardados só como HMAC-SHA256 com `SIGNUP_SOURCE_HASH_SECRET`; o e-mail recebe o prefixo `login-email:` para não colidir com o domínio da origem. Nada disso é gravado em claro nem logado. O bloqueio vale para a origem, não para a conta: o dono entra de outra origem, e sessões já abertas continuam válidas.

| Status | Corpo | Quando | Conta como falha |
|---|---|---|---|
| `200` | `{id,email}` + cookie de sessão | credenciais corretas, origem abaixo dos limites | não: desfaz a própria reserva e anula o `account_hash` das falhas anteriores da combinação |
| `401` | `invalid_credentials`, "E-mail ou senha inválidos." | e-mail sem conta, senha errada ou campo acima do máximo | origem + e-mail e origem |
| `422` | `validation_error` com `fields` (`body.code=json_required` para Content-Type diferente de JSON ou JSON inválido) | corpo malformado, campo ausente ou extra | só origem (`account_hash` nulo) |
| `429` | `login_rate_limited`, "Muitas tentativas de login. Tente novamente mais tarde.", `retry_after_seconds` + `Retry-After` | qualquer das contagens no limite; avaliado antes de tudo, inclusive do formato | não |

A ordem faz parte do contrato (`backend/app/auth/routes.py`): o corpo cru é interpretado só para extrair o e-mail da contagem; em seguida `PostgresLoginLimiter.reserve` (`backend/app/auth/login_limiter.py`), numa sessão própria, toma `pg_advisory_xact_lock(hashtextextended('login:' || source_hash, 0))`, apaga as falhas vencidas da origem, calcula as esperas e, se nenhuma contagem estourou, **grava e confirma uma reserva de falha antes do bcrypt**, liberando o lock. Só depois saem o 422 de formato e a verificação de credenciais. No sucesso, `record_success` apaga a reserva e anula o `account_hash` das falhas anteriores daquela origem + e-mail na sessão da requisição, confirmada junto com a sessão do usuário por `issue_session`. Assim a contagem por origem não é zerada por quem entra na própria conta, e envios simultâneos nunca registram mais falhas do que o limite. A espera informada é a maior das duas: `falhas[len − limite].failed_at + janela − agora`, no mínimo 1 s. Recusas por 429 não gravam nada.

Toda falha de credencial executa exatamente uma verificação bcrypt de mesmo custo: e-mail sem conta verifica contra `DUMMY_PASSWORD_HASH` (`backend/app/auth/security.py`, gerado na importação com os mesmos parâmetros) e campo acima do máximo verifica uma senha fictícia curta contra ele. Assim o tempo de resposta não revela se a conta existe. O login passou a usar `parse_json_body`, o mesmo do cadastro: exige `Content-Type: application/json` (proteção contra login CSRF por `text/plain`), e um surrogate isolado vira 422 em vez de 500. `purge_database` (`app/research/cleanup.py`) chama `purge_login_failures` na partida e a cada hora, como no cadastro.

| Variável | Padrão | Regra |
|---|---|---|
| `LOGIN_RATE_LIMIT_ACCOUNT_ATTEMPTS` | `10` | Inteiro de 1 a 1000 (origem + e-mail) |
| `LOGIN_RATE_LIMIT_SOURCE_ATTEMPTS` | `50` | Inteiro de 1 a 10000, nunca menor que o anterior |
| `LOGIN_RATE_LIMIT_WINDOW_MINUTES` | `15` | Inteiro de 1 a 1440 |

`login_settings()` roda no `lifespan`, depois de `signup_settings()`. Valor fora da faixa, limite por origem menor que o de origem + e-mail, segredos iguais ou, com `APP_ENV` `stage`/`production`, ausência de `TRUSTED_PROXY_SECRET` ou `SIGNUP_SOURCE_HASH_SECRET` impedem a API de iniciar, mesmo com o cadastro desligado. A mensagem nunca repete o valor. O motivo é que o login está sempre ligado: sem os segredos, todo o tráfego do Pages cairia numa única origem, e 50 falhas de qualquer pessoa bloqueariam o login de todos. Fora de `stage`/`production`, sem `SIGNUP_SOURCE_HASH_SECRET`, a API gera um segredo aleatório por processo (`ephemeral_hash_secret`), suficiente para um único processo local; reiniciar zera as contagens. Nos testes HTTP de outras áreas (SQLite), `tests/conftest.py` injeta um dublê do limitador; os testes `test_login_*` de integração usam o PostgreSQL real.

A [verificação 0057](../../specs/0057-limite-tentativas-login/verification.md) registra 547 testes backend aprovados e 2 skips (80 `test_login_*` sem skip) com PostgreSQL 17 real, concorrência com 20 threads (AC11), duas engines simulando instâncias (AC12) e a medição do AC08 com medianas abaixo de 20% de diferença. Depois da promoção #318, a partida em Stage com os segredos e a origem real atrás do Pages foram verificadas; ver [infraestrutura](infraestrutura.md#limite-de-tentativas-de-login-em-stage--spec-0057). Contrato completo em [plan.md da 0057](../../specs/0057-limite-tentativas-login/plan.md#contrato-rest).

## Ingestão de lotes de ofertas — spec 0086

`backend/app/discovery/` recebe lotes de ofertas de terceiros e guarda a série de preços comparáveis. A entrada é interna; a consulta por quem tem sessão está em [Consulta de ofertas](#consulta-de-ofertas--spec-0089). A interface é a [vitrine da 0090](frontend.md#vitrine-de-ofertas--spec-0090); a fonte real (#469) ainda não existe. Hoje o único `source` aceito é `synthetic` (dados fictícios). O contrato do corpo e das respostas vem da spec 0084; a regra de negócio e a decisão de projeto estão em [spec](../../specs/0086-ingestao-lotes-ofertas/spec.md) e [plan](../../specs/0086-ingestao-lotes-ofertas/plan.md).

`POST /api/internal/discovery/v1/batches` não usa o cookie de sessão. A autorização é uma credencial de serviço no cabeçalho `Authorization: Bearer`, comparada com `DISCOVERY_SERVICE_TOKEN` por `hmac.compare_digest`. A ordem de avaliação faz parte do contrato (`backend/app/discovery/routes.py`):

| Ordem | Situação | Resposta |
|---|---|---|
| 1 | `DISCOVERY_ENABLED` diferente de `true` | `503 disabled` |
| 2 | Sem Bearer: sem cookie de sessão / com cookie de sessão | `401 unauthenticated` / `403 forbidden` |
| 3 | Bearer que não confere | `403 forbidden` |
| 4 | Limite de pedidos por minuto excedido | `429 rate_limited` com `Retry-After` |
| 5 | Corpo acima de 262144 bytes (conta os bytes lidos, não só `Content-Length`) | `413 payload_too_large` |
| 6 | Corpo que não é JSON em UTF-8 puro (UTF-16, UTF-32 e BOM também são recusados; JSON aninhado demais idem) | `400 invalid_json` |
| 7 | `version` inteira diferente de 1 (`true`, `1.0` e texto não são inteiros e caem em `invalid_field`) / corpo fora do esquema (1 a 100 itens, todos os campos obrigatórios, propriedades extras proibidas, sem caractere NUL em texto; o caminho devolvido é truncado em 200 caracteres) | `422 unsupported_version` / `422 invalid_field` com o caminho do primeiro campo inválido |
| 8 | `source=synthetic` fora do ambiente de demonstração | `403 synthetic_forbidden` (`field: source`) |
| 9 | `run_id` já recebido com conteúdo diferente | `409 run_conflict` (`field: run_id`) |
| 10 | Falha de banco | `503 source_unavailable`; nada é gravado e o mesmo lote pode ser reenviado |

Os erros desta rota usam o corpo plano `{code, field, message}` do contrato da 0084 (`DiscoveryError` e seu handler em `backend/app/discovery/errors.py`), e não o envelope `error.code` do restante da API; a mensagem nunca repete a carga nem a credencial. Um usuário logado, mas sem a credencial de serviço, é autenticado sem permissão (403), e nenhuma conta de usuário tem acesso a esta rota.

O limite (`backend/app/discovery/limiter.py`) é uma janela deslizante de 1 minuto persistida em `discovery_request_attempts`, por `pg_advisory_xact_lock`, e vale para o serviço inteiro (não por origem). Cada pedido que passa da autorização registra uma tentativa antes de o corpo ser lido, então corpo grande ou inválido também conta; recusas por 429 não registram, para que o `Retry-After` informado continue verdadeiro. A tentativa é confirmada numa transação própria.

O mesmo `(source, run_id)` com o mesmo conteúdo é idempotente: devolve a resposta salva sem regravar nada. O conteúdo é comparado por SHA-256 do JSON canônico (a ordem das propriedades não importa; a ordem dos itens, sim). Todo lote adquire um lock consultivo único de escrita (`WRITE_LOCK_KEY`, em `repository.py`) no início da transação, o que serializa os lotes e também a retenção, que pega o mesmo lock: a verificação da chave, a leitura do estado atual e as gravações não competem entre si. O registro do lote, as ofertas, as observações e os itens saem numa única transação; se ela falha, nada fica registrado.

A resposta é `{version, source, run_id, counts, results}`, com um `{index, external_id, reason}` por item, na ordem de envio (só a análise é reordenada por instante de observação). As regras puras ficam em `backend/app/discovery/rules.py`, sem banco nem relógio global, com o instante de recebimento injetado. O motivo de cada item é:

| Motivo | Quando |
|---|---|
| `invalid_destination`, `ambiguous_listing`, `unknown_validity`, `expired`, `unavailable`, `missing_price`, `unknown_shipping`, `future` | Rejeição, avaliada nesta ordem fixa (destino fora do padrão `https://ofertas.invalid/…`; publicação ausente ou igual ao catálogo; sem validade; vencida; indisponível; sem preço; frete desconhecido; observação posterior ao recebimento) |
| `duplicate`, `stale` | Já existe observação aceita da mesma identidade (publicação, vendedor e variante) no mesmo instante ou mais recente |
| `conditional` | Aceita, mas com condição (`coupon`, `pix` ou `personal`): atualiza a última observação da oferta, sem entrar na série comparável |
| `first`, `changed` | Preço incondicional que abre ou muda a série |
| `unchanged` | Preço incondicional igual ao último da série |

A série comparável (`discovery_price_observations`) guarda só `first` e `changed`; `unchanged` não acrescenta linha. Na oferta, `last_observed_at` registra a última consulta aceita e `last_changed_at` a última mudança de preço, separadas de propósito. Dinheiro é `Decimal` criado da string validada e persiste como `NUMERIC(12,2)`; instantes são UTC. As tabelas não têm chave estrangeira para o domínio pessoal (`tracked_products`, `users`): a descoberta não cria vínculo nem lê conta. O log de cada lote registra apenas `run_id`, origem e contagens, pelo logger `uvicorn.error.discovery` (até a spec 0087 esse registro não era emitido pelo Uvicorn).

Uma **execução** (`executions.py`, spec 0087) coleta uma janela de uma hora: `POST …/executions` com `{version, source, window}` cria, acompanha ou retoma a chave `(source, window)`. Responde `202` em andamento, `200` terminada e `409 run_conflict` se o conteúdo mudou depois de parte gravada. A janela precisa ser hora cheia em UTC, no máximo 5 minutos no futuro e dentro da retenção; fora disso, `422 invalid_field`. O `GET` só lê, com `404 not_found` para chave desconhecida. As recusas seguem a tabela acima.

O processamento roda em tarefa de fundo da API, um lote por transação, e renova um prazo de 60 segundos a cada lote. Se o processo cai, o prazo vence, a leitura mostra `failed`/`interrupted` e o próximo `POST` retoma: todos os lotes são reenviados, e os já gravados devolvem o resultado original. Só a tentativa atual escreve no registro. `partial` indica ao menos uma entrada recusada (`REFUSALS`, em `rules.py`). O `execution_id` aparece no log e no `run_id` dos lotes.

A fonte fictícia (`synthetic.py`) lê `batch-*.json` de `DISCOVERY_SYNTHETIC_DIR` e desloca os horários para o início da primeira tentativa. Quem aciona as execuções é o n8n, único agendador da descoberta: [automation/n8n](../../automation/n8n/README.md).

**Quedas e mínimos (spec 0088).** `assess_offers` (`service.py`) avalia ofertas já lidas, sem gravar nada, com as regras puras de `assessment.py` e o instante injetado. Cada `Assessment` traz motivos, valores e uma explicação curta em português. A base é só a série da própria oferta, sem o preço atual. O anterior é o último valor diferente e o mínimo é o menor antes do atual; os percentuais usam `ROUND_HALF_UP` com duas casas. Oferta vencida, condicionada ou sem contexto inequívoco não é comparada, e uma série que não termina no preço atual devolve `incomplete_history`, sem números. O desconto anunciado pela fonte fica em `source_discount`, fora da comparação. Só as fontes em `HISTORY_SOURCES` têm histórico e cálculos; para as demais a série nem é lida. `rank_opportunities` ordena as quedas por novo mínimo, maior percentual, mudança mais recente e identificador. Campos e motivos no [plano da 0088](../../specs/0088-quedas-e-minimos-observados/plan.md).

`purge_database` (`app/research/cleanup.py`) chama `purge_expired_discovery`, na partida da API e a cada hora: apaga as ofertas cuja validade passou há mais do que a retenção, os lotes recebidos e as execuções iniciadas além dela (`DISCOVERY_RETENTION_DAYS`), com observações e itens em cascata. A purga pega o mesmo lock de escrita dos lotes, então espera um lote em andamento em vez de disputar as mesmas linhas. Só tabelas `discovery_*` são tocadas. A retenção lê só `DISCOVERY_RETENTION_DAYS` (`discovery_retention()`), sem exigir a credencial de serviço, para a limpeza das demais tabelas não depender da configuração da descoberta.

| Variável | Padrão | Regra |
|---|---|---|
| `DISCOVERY_ENABLED` | `false` | Só `true` liga a rota; desligada, ela responde 503 |
| `DISCOVERY_SERVICE_TOKEN` | vazio | ≥ 32 caracteres; obrigatória com a descoberta ligada |
| `DISCOVERY_SYNTHETIC_ENABLED` | `false` | Só `true` aceita `source=synthetic`, e apenas fora de `stage` e `production` |
| `DISCOVERY_RATE_LIMIT_PER_MINUTE` | `30` | Inteiro de 1 a 1000 |
| `DISCOVERY_RETENTION_DAYS` | `7` | Inteiro de 1 a 365 |
| `DISCOVERY_SYNTHETIC_DIR` | vazio | Pasta dos lotes fictícios. O Compose monta os exemplos da 0084 em `/app/synthetic`, somente leitura. Vazia, a execução falha com `source_unavailable` |

`discovery_settings()` roda no `lifespan`, depois de `login_settings()`: valor fora da faixa, ou token curto com a descoberta ligada, impede a API de iniciar, e a mensagem nunca repete o valor. Com a descoberta desligada, o token não é exigido. Como `synthetic` é a única origem aceita, em `stage` e `production` a rota não aceita lote algum enquanto não existir a fonte real (#469). O `.env.example` e o Compose local trazem as cinco primeiras variáveis (descoberta desligada por padrão); `DISCOVERY_SYNTHETIC_DIR` tem valor fixo no Compose. O `render.yaml` e os workflows não definem nenhuma delas, então Stage fica com a descoberta desligada, e a rota não foi exercitada em Stage.

### Consulta de ofertas — spec 0089

`offer_routes.py` serve lista e detalhe só com dados guardados: não coleta, não grava e não usa IA. As verificações seguem a ordem sessão (`401`), fonte liberada (`503 disabled`), parâmetros (`422`) e oferta (`404`/`410`). `OfferRoute` traduz tudo para o corpo plano `{code, field, message}`, inclusive o 401, e envia `Cache-Control: private, no-store`. A fonte visível vem de `DiscoverySettings.visible_source`, nunca da requisição; em stage e production ainda não há nenhuma.

- **Parâmetros:** `q`, `category`, `min_price`, `max_price`, `sort` (`recent`, `price_asc`, `price_desc`, `opportunity`), `limit` (1 a 50, padrão 20) e `cursor`. Parâmetro desconhecido é recusado. Faixa ou ordem por preço exclui oferta com condição.
- **Páginas:** por chave, desempatadas pelo `id` (`offer_queries.py`). O cursor (`offer_cursor.py`) guarda última chave, ordem e resumo dos filtros; em outra consulta responde `invalid_cursor`.
- **Oportunidades:** a ordem de `rank_opportunities` é recalculada em SQL para não carregar todas as ofertas. Ao mudar a regra em `assessment.py`, mude `_opportunities` junto: um teste compara as duas com séries aleatórias.
- **Sem itens:** `empty` sem ofertas em vigor, `no_match` com filtro sem resultado, `503 source_unavailable` se não há ofertas em vigor e a última coleta falhou ou foi interrompida.
- **Detalhe:** acrescenta `price_history`, com até 100 preços, só quando há cobertura. Vencida responde `410`, sem preço nem link.

Contrato e exemplos em [plan](../../specs/0089-api-lista-e-detalhe-de-ofertas/plan.md).

### Favoritos de ofertas — spec 0091

`favorite_routes.py` guarda o que cada conta salvou, com a sessão, o erro plano e o `Cache-Control` da consulta de ofertas. A conta vem sempre da sessão, nunca do pedido, e toda consulta de `favorite_queries.py` filtra por ela. Remover o favorito de outra conta responde o mesmo `204` de remover o que não existe, então a resposta não revela nada.

- **Salvar** (`PUT`, `204`): só oferta em vigor da fonte liberada; `404` se não existe, `410` se venceu, `503 disabled` com a vitrine desligada. Repetir não muda a data. A chave primária com `ON CONFLICT DO NOTHING` resolve pedidos simultâneos.
- **Remover** (`DELETE`, `204`) e **listar** (`GET`) não exigem a vitrine ligada, para a pessoa poder limpar o que restou.
- **Situações da lista:** `active` traz a oferta como na 0089; `expired`, só os dados que a identificam, sem preço, endereço nem avaliação; `unavailable`, `offer: null`, quando a oferta foi apagada ou a fonte não está liberada. Páginas por chave, `saved_at` decrescente e `offer_id`.
- **`favorite`** em cada item da lista e no detalhe diz se a conta da sessão salvou a oferta, com uma consulta por página.

Nenhuma dessas rotas grava em produtos, acompanhamentos, alertas ou ofertas. Contrato e exemplos em [plan](../../specs/0091-favoritos-privados-de-ofertas/plan.md).

## Assistência e pesquisas privadas — spec 0034

`backend/app/research/` reúne rotas, schemas, serviço, repositório, serialização,
modelos, configuração, adapter Google e limpeza. Todas as rotas abaixo exigem a
sessão existente, usam UUID e datas UTC e nunca aceitam `user_id` do cliente.
Recurso alheio, excluído ou expirado retorna 404 `research_not_found`.

| Método e rota | Comportamento |
|---|---|
| `GET /api/ai/capabilities` | Disponibilidade, provider/modelo, limites públicos e `web_search` (spec 0047); sem chave |
| `POST /api/ai/chat` | `{conversation_id,request_id,message}`; devolve o par user/assistant, cada mensagem com `grounding`, e cria conversa somente no primeiro sucesso |
| `POST /api/ai/chat/stream` | Mesmo corpo e regras do chat JSON, com progresso e conclusão por SSE (0068, 0078 e 0079) |
| `GET /api/ai/chat/requests/{request_id}` | Consulta privada da tentativa de chat, sem reservar cota nem gerar outra resposta (0079) |
| `GET/DELETE /api/ai/conversations/{id}` | Recuperar conversa própria ou excluir com mensagens e conteúdo dos snapshots |
| `POST /api/comparisons` | Salvar título, uso e 2–3 produtos manuais; 201, sem depender da IA |
| `GET/PUT/DELETE /api/comparisons/{id}` | Ler, editar com `version` ou excluir; edição incrementa versão e limpa análise |
| `POST /api/comparisons/{id}/analyze` | `{request_id,version}`; análise identificada como IA para a versão salva |
| `GET /api/research` | `kind=all\|conversation\|comparison`, `q` até 100 caracteres, `offset>=0`, `limit` 1–50 (20); `{items,next_offset}` |

Pesquisa aplica filtro por título sem diferenciar caixa antes da paginação e ordena
por atualização decrescente, tipo e ID. Dashboard solicita seis registros;
histórico usa 20. Paginação por offset não garante snapshot entre alterações.
Produtos manuais têm nome, detalhes, preço decimal string ou null, moeda BRL e URL
opcional; URLs são apenas referência, nunca requisitadas. Preço original é
`NUMERIC(18,2)`/`Decimal` em tabela filha. Veja [banco](../database.md).

`AI_ENABLED=false` e `GEMINI_API_KEY` vazia são os padrões. Só `AI_ENABLED=true`
com chave não vazia libera geração; ambas pertencem ao backend. O modelo fixo é
`gemini-3.5-flash-lite` desde a issue #393. A spec 0047 usava `gemini-2.5-flash-lite`, que o Google
restringiu a quem já o usava: chaves novas recebem 404. É usado para chat
e comparação, via `generateContent` no host Google fixo, sem redirect. A comparação
não tem retry automático; o chat com pesquisa na web tem o único fallback descrito
abaixo. O plano prevê cota gratuita sem faturamento e sem fallback pago;
a aplicação não verifica billing da conta operadora. Nenhuma chave ou chamada
real foi usada na QA; disponibilidade e qualidade do modelo em português seguem
pendentes, incluindo AC10/AC15/AC19 da spec.

| Limite local inicial | Valor |
|---|---|
| Mensagem / título | 2.000 / 100 caracteres |
| Contexto recente / resposta | 16.000 caracteres / 1.024 tokens e 8.000 caracteres |
| Por pessoa | 20 tentativas por dia UTC e 3 por minuto |
| Por aplicação | 60 tentativas por dia UTC e 5 por minuto |
| Timeout HTTP Google | 25 s por chamada, conferidos pelo relógio durante toda a leitura desde a spec 0068 (antes, por fase do httpx); chat com busca: orçamento de 50 s para a chamada e o fallback |
| Idempotência / tentativa pendente | Replay por até 24 horas / prazo de 90 segundos |

Contadores são persistidos e independentes da pesquisa. Tentativas reservadas
contam inclusive em falha do provider; exclusão/expiração não restitui consumo.
Trava advisory transacional curta serializa reserva e cotas no PostgreSQL. O
contexto é capturado sob trava do recurso antes de liberar a transação; nenhuma
transação permanece aberta na geração HTTP. Conclusão revalida propriedade,
expiração, exclusão e versão para não gravar resultado obsoleto.

`(user_id,request_id)` e fingerprint tornam reenvio do mesmo payload idempotente:
resultado concluído é repetido sem geração/cota extra; payload diferente causa
409 `research_conflict`, tentativa ativa causa 409 `request_in_progress`. Replay
sempre revalida o recurso antes do snapshot. A tentativa sem conclusão após 90 s
vira falha recuperável, sem regeneração automática; não há garantia de exatamente
uma chamada Google diante de timeout ambíguo. Primeira geração com falha não
persiste conversa vazia; numa conversa existente, o par só é salvo atomicamente no
sucesso. Falha conhecida usa um novo request ID na nova tentativa explícita.

Erros mantêm o envelope `ApiError`: 422 `validation_error`, 503
`research_unavailable` para persistência, 503 `ai_unavailable`, 504 `ai_timeout`,
502 `ai_invalid_response` e 429 `ai_rate_limited` com `Retry-After`. Não expõem SQL,
credenciais ou resposta bruta do provider. O adapter só aceita texto não vazio,
limitado e com conclusão STOP. O prompt orienta reconhecer lacunas, sem inventar
preço, estoque, especificações ou ofertas; isso não comprova qualidade factual.

### Pesquisa na web no chat — spec 0047

`AI_WEB_SEARCH_ENABLED` (padrão `false`) só vale com a IA disponível:
`web_search_enabled` exige `AI_ENABLED=true`, `GEMINI_API_KEY` não vazia e o valor
`true` explícito. Com ela ligada, `generate_chat` envia
`tools: [{"google_search": {}}]` e um prompt próprio: preços da web são referências
não verificadas, citadas por loja; sem preço confiável, o modelo diz que não
encontrou e não elege vencedor; conteúdo da web é dado. A análise de comparação
(`generate`) nunca envia `tools` e mantém o prompt "Não há busca web".

`app/research/grounding.py` extrai `groundingMetadata` sem requisitar as URLs:

| Situação do candidato | Resultado |
|---|---|
| Sem metadata ou sem chunks, queries e `searchEntryPoint` | `grounding` `null` (o modelo não pesquisou) |
| Fontes `https` válidas e `searchEntryPoint.renderedContent` | `searched`: até 10 fontes únicas por URL, título até 200 caracteres (ou o host), URL até 2.048, HTML intacto até 32.000 |
| Sinal de busca sem fonte `https` válida, HTML ausente ou grande demais | Grounding inválido, tratado como falha da busca |

Uma falha recuperável da chamada com busca (429, outro 4xx, 5xx, transporte, timeout ou
grounding inválido) gera **uma** nova tentativa sem `tools` e com o prompt sem busca;
a resposta sai com `grounding.status=unavailable`. Se essa tentativa falhar, valem
os erros existentes. Chamada e fallback dividem um orçamento monotônico de 50 s: o
fallback recebe `min(25, restante)` e, com menos de 5 s, retorna 504 `ai_timeout`.
O httpx aplica o limite por fase, então um servidor muito lento ainda pode passar
de 50 s; a janela de 90 s da tentativa continua protegendo a consistência. O
fallback registra `logger.warning` apenas com status HTTP e código/classe do erro,
sem corpo, prompt ou chave. Uma unidade da cota local pode gerar duas requisições
ao Google; o teto do corpo da resposta passou de 128.000 para 160.000 bytes.

O service carimba `searched_at` com o relógio injetado, em UTC com `Z`, e grava o
grounding em `research_messages.grounding` junto da mensagem do assistente;
mensagens sem busca ficam com SQL NULL. Replay idempotente devolve o mesmo
grounding sem nova chamada, e resultados salvos antes da 0047 continuam válidos
com `grounding` ausente tratado como `null`.

```json
"grounding": {
  "status": "searched",
  "searched_at": "2026-11-04T19:09:17.681580Z",
  "sources": [{"title": "Loja", "url": "https://..."}],
  "search_suggestions_html": "<style>…</style><div>…</div>"
}
```

`unavailable` tem `sources: []` e `search_suggestions_html: null`. A validação usou
somente transporte Gemini simulado; o formato real de `renderedContent`, a validade
das URIs de redirecionamento do Google ao longo dos 90 dias e a cota com grounding da
conta operadora seguem pendentes. Ver
[verificação 0047](../../specs/0047-chat-pesquisa-precos-web-gemini/verification.md)
e [revisão](../../specs/0047-chat-pesquisa-precos-web-gemini/review.md).

### Resposta do chat em stream — spec 0068

`POST /api/ai/chat/stream` recebe o mesmo `ChatInput` de `/api/ai/chat`, que continua
intacto. Erros anteriores ao stream mantêm status e envelope JSON atuais: 401, 422,
404 `research_not_found`, 503 `ai_unavailable`, 429 `ai_rate_limited` com
`Retry-After`, 409 `request_in_progress`, 504 `ai_timeout` (tentativa pendente há 90 s
ou mais), 409 `research_conflict`, o status salvo de uma tentativa que falhou e 503
`research_unavailable`. Com sucesso, a resposta é `200 text/event-stream` com
`Cache-Control: no-cache, no-transform` e `X-Accel-Buffering: no`, sem
`Content-Encoding` (a API não comprime). Cada evento tem `event:` e um `data:` com JSON
numa linha:

| Evento | `data` |
|---|---|
| `progress` | `{"stage":"generating"}`, `{"stage":"retrying_without_search"}` ou `{"stage":"verifying"}` |
| `reset` | `{}` indica que o servidor descartou a geração com busca |
| `delta` | `{"text":"resposta aprovada e salva"}` em um único evento |
| `done` | `ChatOutput`, idêntico ao JSON de `/api/ai/chat` |
| `error` | `{"error": {status, code, message, retry_after_seconds}}` |

A [spec 0079](../../specs/0079-sse-resiliente-com-progresso/spec.md) acrescenta
`progress` sem expor conteúdo da geração. Uma tentativa nova emite `generating` ao
começar a gerar e `verifying` antes de verificar o texto completo e as fontes. Se a
pesquisa falhar, `reset` pode ser seguido por `retrying_without_search` quando começar
a segunda chamada, ou por `error` se faltar tempo. O sucesso emite `delta` e `done`
após a gravação. O stream termina em `done` ou `error`. Após 15 s sem eventos, sai o
comentário `: ping`. Repetir um envio concluído com o mesmo corpo e `request_id` dentro
da janela de 24 h devolve apenas `done` no SSE ou o resultado em JSON na outra rota.
A repetição não gera resposta nem consome cota.

O Gemini é chamado em `:streamGenerateContent?alt=sse` (`stream_chat` em `provider.py`;
`generate_chat` agrega o mesmo iterador, então a rota JSON usa o mesmo parsing).
`app/research/streaming.py` lê as linhas SSE, ignora partes `thought`, acumula o
`groundingMetadata` e aplica no fim as regras de `parse_response` (`STOP`, texto não
vazio, até 8.000 caracteres e grounding válido). Passar desse tamanho, ou de 160 kB
recebidos, gera `ai_invalid_response` na hora. Tempos:

- cada chamada tem prazo monotônico de `min(25 s, restante)`, conferido a cada trecho e
  a cada timeout de leitura; um provedor em silêncio ou gotejando também vira
  `ai_timeout` (o vigia usa a extensão `trace` do httpcore, fixado no `uv.lock`);
- com busca, chamada e recomeço dividem 50 s, e o recomeço exige ao menos 5 s restantes;
- o leitor da fila (`drain`) encerra com `error` `ai_timeout` depois de 90 s sem evento
  final, como rede de segurança.

Falhas recuperáveis da pesquisa permitem um recomeço sem busca. Um bloqueio de segurança
do Gemini encerra a tentativa. O servidor acumula a resposta mesmo quando a pesquisa está
desligada. O único `delta` contém o texto aprovado e já salvo. O replay envia apenas `done`.

Depois da reserva, uma thread produtora abre a própria `Session`
(`create_database_engine()`), chama o provedor, salva com `complete_chat` (ou
`fail_attempt` em erro) e publica os eventos numa `asyncio.Queue` do loop da requisição.
A queda da conexão cancela só o leitor; a geração e o salvamento continuam. A reserva
também usa sessão própria, e a autenticação da rota (`stream_user`) usa
`Depends(get_session, scope="function")`, fechada logo após autenticar, para nenhuma
conexão do pool ficar presa durante o stream. No máximo 8 streams simultâneos por
processo; acima disso, 503 `ai_unavailable` antes de reservar cota (repetições não
ocupam vaga). Threads produtoras não são interrompidas no desligamento: a tentativa
fica `processing` e vence em 90 s.

A [verificação 0068](../../specs/0068-assistente-respostas-em-stream/verification.md)
usou Gemini simulado na fronteira HTTP, PostgreSQL e Nginx reais. A
[verificação 0079](../../specs/0079-sse-resiliente-com-progresso/verification.md)
exercitou interrupções no Chromium com proxy Vite, API, PostgreSQL e provedor simulado.

#### Recuperação da tentativa de chat — spec 0079

`GET /api/ai/chat/requests/{request_id}` usa o cookie de sessão e o UUID no caminho.
A rota consulta a tentativa do titular em `research_ai_requests`, inclusive antes de a
primeira conversa existir. A leitura independe do provedor e não altera a tentativa.
As respostas JSON incluem `Cache-Control: private, no-store`, inclusive em erros.

| Resposta | Significado |
|---|---|
| 200 | `ChatOutput` salvo, com as mensagens e o mesmo `grounding` da conclusão |
| 202 | `{"request_id":"<uuid>","state":"processing","retry_after_seconds":2}` e `Retry-After: 2` |
| 401 ou 422 | Sessão inválida ou UUID malformado, respectivamente |
| 404 `research_not_found` | Ausente, de outra conta, de comparação, de conversa excluída ou expirada, ou tentativa com 24 h ou mais |
| 503 `recovery_unavailable` | Falha temporária no acesso ao banco durante a consulta ou autenticação, com `Retry-After: 2` |
| 504 `ai_timeout` | Tentativa ainda pendente após 90 s desde a reserva |
| Erro salvo | Status, código, mensagem e espera da falha definitiva original, inclusive 503 `research_unavailable` |

O logger `uvicorn.error.ai_chat` registra em INFO o UUID da tentativa, a operação,
o resultado e o código de erro quando aplicável. `accepted` indica geração iniciada,
`pending` identifica a consulta em andamento, `recovered` indica que a API devolveu o
resultado e `failed` identifica falha da consulta. Esses registros dispensam perguntas,
respostas e fontes. A entrega HTTP não comprova a exibição no navegador.

A UI informa antes do envio que Google processa o texto e pode usá-lo na modalidade
gratuita, e orienta não incluir dados pessoais/confidenciais. O backend não adiciona
email, cookie, ID de usuário ou segredo ao contexto. Texto livre pode conter o que
a pessoa digitar; não há garantia de sanitização de todos os dados pessoais.
Pesquisas expiram 90 dias após criação, sem prorrogação. O lifespan da API agenda
limpeza a cada 3.600 s em thread, sem bloquear health/startup; durante indisponibilidade
a remoção pode atrasar, mas o acesso já é negado. O comando manual em `backend/` é
`uv run python -m app.research.cleanup`, que imprime as pesquisas expiradas e as sessões
terminadas removidas. Exclusão se limita ao banco ativo, sem
promessa sobre backups ou registros do fornecedor.

A [verificação 0034](../../specs/0034-assistencia-compras-bestprice-ai/verification.md)
registra 239 testes aprovados, dois skips POSIX no Windows e um warning; 46 focados
com HTTP, transporte simulado, PostgreSQL e RLS. Ruff passou; o módulo novo tem
64 blocos com média A/2,34 e máximo B/10. O gate global respeitou a baseline e as
dívidas legadas permaneceram idênticas à base. Esses resultados foram fornecidos
pelos gates/revisão anteriores ao doc-sync; não comprovam CI ou deploy.

## Verificação e limites

Em `backend/`, execute `uv sync --locked --extra dev`, `uv run ruff check .` e `uv run pytest -q`. A partir da raiz, `python .agents/skills/cyclomatic-complexity/scripts/complexity_report.py` mede a complexidade ciclomática de `backend/app` com radon (dev-dependência da extra `dev`) e falha em bloco rank D ou pior (CC >= 21); o `.complexity-baseline.json` na raiz congela a complexidade dos blocos registrados, com chaves `caminho::bloco` que usam `/` em qualquer sistema operacional (hoje nenhum bloco está em rank D e o baseline não guarda entrada rank D; as de `get_dashboard`, que saiu do rank D com a spec 0065 ao mover a montagem para `build_dashboard`, e de `parse_product_url`, hoje rank C, foram removidas), de modo que o gate só acusa bloco novo ou que piorou — a regra está em `.agents/rules/complexity.md`. Esse relatório e os testes do próprio script são o portão `backend:complexity` de `node .agents/scripts/gates.mjs` e rodam no job `quality / Backend` do CI. `TEST_DATABASE_URL` habilita os testes contra PostgreSQL isolado; sem ela, esses testes são pulados. O teste multiprocesso inicia workers via `subprocess` (`tests/worker_process_child.py`) contra esse banco, cria e remove apenas usuários `@worker-processes.invalid` e segura a trava advisory (`listing_lock_key` em `backend/app/products/locking.py`) das demais publicações para não tocá-las; mesmo assim, use um banco descartável. A [verificação da spec 0013](../../specs/0013-monitoramento-mercado-livre-brasil/verification.md) registra os resultados reais e as lacunas. `GET /api/health` responde 200 com `{"status":"ok","database":"ok"}` quando `SELECT 1` funciona, ou 503 com ambos os campos `unavailable` sem banco. Não prova esquema, credenciais Mercado Livre nem o worker, e continua assim de propósito, para que um worker parado não faça o Render reiniciar a API. Esses sinais vêm da checagem de prontidão operacional da spec 0067, `python -m app.operations.readiness` (em `backend/`, sem rota HTTP): ela imprime um JSON sem URL do banco, credenciais, tokens, e-mails nem payload da integração, com os sinais `database`, `migrations` (revisão aplicada comparada à head do código), `worker` (idade e resultado do último heartbeat), `check_delay` (produtos com vínculo ativo vencidos além do atraso máximo; `paused`, sem alerta, quando o último ciclo foi `waiting_integration`) e `integration` (produtos com vínculo ativo com `failure_count` no limite ou acima), além dos limiares `OPS_*` usados. Cada sinal roda em savepoint próprio, então uma tabela ausente por migration pendente afeta só aquele sinal. Saída 0 = saudável, 1 = alerta, 2 = limiar inválido. Limiares, workflows de stage e respostas a cada sinal estão no [runbook de infraestrutura](infraestrutura.md#prontidão-e-alertas-operacionais--spec-0067).

## Fatos calculados na comparação — spec 0092

Antes de chamar o Gemini, `calculated_facts` (`backend/app/research/comparison_facts.py`) ordena os preços informados e converte massas e volumes escritos em unidades diferentes. Os resultados entram no contexto antes de `<dados>`, citando só "Produto N" e números, porque o nome do produto é texto não confiável. Medidas contraditórias, embalagens múltiplas, faixas, taxas e números de leitura dupla (`1.200 kg`) não geram conversão. O texto avisa que os valores vieram da pessoa e continuam não verificados; sem esse aviso, o modelo os chamava de verificados (issue #528). Os fatos orientam o modelo, mas nenhuma regra de saída confere se a resposta os seguiu. O contrato da API e os dados salvos não mudam.

## Segurança do assistente

Em chat, SSE e análise de comparação, a API normaliza Unicode, remove controles e recusa padrões conhecidos de troca de instruções ou pedidos fora de compras antes da reserva de cota. O contexto encaminhado ao Gemini mascara CPF, e-mail, telefone brasileiro com DDD e sequências de cartão válidas por Luhn. O aviso aparece na resposta. Novos títulos e mensagens de chat usam o texto tratado. A comparação manual mantém os campos fornecidos. O histórico existente passa pelo filtro quando volta a compor uma solicitação. O prazo de retenção é de 90 dias.

Na entrada (spec 0080), a regra `secret` verifica o texto normalizado antes do mascaramento. Se reconhecer uma credencial na mensagem ou nos campos da comparação enviados para análise, a API orienta a removê-la e tentar novamente. Se a credencial estiver no histórico usado como contexto, seja em mensagem do usuário ou do assistente, a orientação é iniciar uma nova conversa. Em ambos os casos, a API devolve HTTP 422 em JSON com `error.code` igual a `ai_guardrail_blocked`, inclusive na rota de streaming, antes de abrir o SSE.

**Respostas fixas e escopo (specs [0095](../../specs/0095-respostas-fixas-e-escopo-do-assistente/spec.md) e [0100](../../specs/0100-assistente-sem-monitoramento/spec.md)).** `backend/app/research/fixed_answers.py` reconhece perguntas sobre o próprio produto (como monitorar, link recusado, preço ausente, alerta que não veio, criar alerta, outras lojas, compra, cupom e privacidade) e responde com texto fixo, sem chamar o Gemini nem gastar a cota diária. Mensagens com mais de 120 caracteres ou mais de uma pergunta vão para a IA. A resposta fixa é salva como as demais, vale nas rotas JSON e SSE e exige o assistente habilitado. O texto de privacidade repete os avisos de `frontend/src/features/research/common.tsx`: mude os dois juntos. Desde a 0100, os textos dizem que o BestPrice não monitora preços nem cria alertas e apontam para Ofertas. A regra `scope_claim` bloqueia respostas novas em que a IA afirma ou oferece compra, monitoramento, alerta ou cupom, atribui monitoramento ou alerta ao BestPrice ou ensina a usá-los; citar a função em outro serviço é permitido. As instruções ao Gemini (`PRODUCT_FACTS` em `provider.py`) trazem os mesmos limites em estilo telegráfico, porque `prompt_leak` bloqueia respostas que repetem oito palavras seguidas delas. A `scope_claim` não se aplica ao histórico, para não travar conversas antigas.

A saída passa por regras de vazamento de instruções, credenciais reconhecíveis, dados pessoais e alegações de preço verificado. Fontes aceitam HTTPS com host válido e excluem endereços IP privados. As sugestões do Google devem passar pela validação de marcação integral. Um bloqueio do provedor encerra a tentativa. A recusa usa `ai_guardrail_blocked` (422). Uma política inválida ou falha interna de verificação de texto usa `ai_guardrail_unavailable` (503). O log da regra contém `request_id`, `rule` e `action`.

Na política padrão da [spec 0081](../../specs/0081-avisos-de-preco/spec.md), tanto “Estoque confirmado” quanto “Estoque não confirmado” preservam a informação de estoque. Se nenhum preço tiver aviso, a regra `price` acrescenta “Preços mencionados são valores não verificados.” ao final. Se apenas parte dos valores tiver aviso, a regra acrescenta “(não verificado)” junto a cada valor restante. Um aviso geral que já cobre todos os preços é preservado sem repetição. A regra `price_claim` bloqueia “Preço confirmado de R$ 100” mesmo quando outra frase diz que o estoque não foi confirmado.

Configure `AI_GUARDRAIL_POLICY` como objeto JSON. O padrão é `{}`. Por exemplo, `{"pii":"block"}` recusa uma solicitação com dados pessoais. Para adicionar uma regra, declare seu identificador e ação em `DEFAULT_POLICY` de `backend/app/research/guardrails.py`, aplique-a na fronteira apropriada e inclua um caso de risco e uma compra legítima em `test_research_guardrails.py`. Teste a persistência e a resposta HTTP ou SSE quando o comportamento visível mudar.

**Limites.** As regras reconhecem formatos e expressões conhecidos. Podem recusar descrições legítimas, deixar passar paráfrases e confundir sequências numéricas de produtos com dados pessoais. A análise de trechos do prompt usa sequências de oito palavras. A validação dos hosts é sintática e não consulta DNS nem acompanha redirecionamentos. A pesquisa web ocorre no Gemini, fora do alcance da filtragem prévia do backend. Preços pesquisados continuam sendo referências.
