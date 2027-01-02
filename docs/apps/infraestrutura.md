# Infraestrutura e automações

## Visão geral

Esta parte é a montagem do sistema: o Compose liga banco, API e interface no computador do desenvolvedor; os containers empacotam cada aplicação; e o workflow `release.yml` desta mudança verifica e publica imagens quando uma tag SemVer aponta para a ponta validada de `stage`. A ativação depende de integrar a mudança e concluir as configurações externas descritas no [fluxo GitHub](../github-workflow.md). A publicação termina no registry e não instala a aplicação em um servidor de produção.

A direção de operação em LOCAL, DEV, STAGE e PROD, com configurações independentes e rollback, está no [contexto do produto](../product-context.md). A spec 0018 acrescenta stage em Supabase, Render e Cloudflare Pages. Os três serviços estão publicados: API e proxy respondem health 200 com banco saudável. A falha controlada do banco e a recuperação do Render foram verificadas; a ação de rollback reimplantou um deploy anterior do mesmo commit. DEV e PROD não têm implantação configurada.

## Arquivos e responsabilidades

| Arquivo | Papel |
|---|---|
| `docker-compose.yml` | Orquestra PostgreSQL, backend, worker, frontend, n8n opcional (perfil `n8n`), migration, portas e volumes |
| `.env.example` | Exemplo local de variáveis do Compose |
| `backend/Dockerfile` | Imagem Python 3.13 slim com uv, Alembic, Uvicorn e o script de entrada de stage |
| `backend/start-stage.sh` | Aplica migrations e só então inicia Uvicorn na porta fornecida pelo Render |
| `frontend/Dockerfile` | Build Node 22 e imagem final Nginx 1.27 |
| `frontend/nginx.conf` | Serve SPA e encaminha `/api/` ao backend |
| `render.yaml` | Blueprint do serviço web gratuito de stage, com branch, migration, variáveis e health check |
| `frontend/functions/api/[[path]].ts` | Proxy HTTPS de mesma origem para `/api/*` no Cloudflare Pages |
| `frontend/public/_routes.json` | Invoca a Pages Function somente para `/api/*` |
| `frontend/public/_redirects` | Reescritas 200 (destino `/`) das rotas da SPA no Cloudflare Pages (spec 0051) |
| `frontend/public/_headers` | Cache imutável de um ano em `/assets/*` no Cloudflare Pages (spec 0051) |
| `frontend/scripts/not-found-page.mjs` | Plugin do Vite que copia `dist/index.html` para `dist/404.html` no fim do build (spec 0051) |
| `frontend/scripts/optimize-images.mjs` | Reduz imagens versionadas com `sharp` antes do commit (spec 0071) |
| `scripts/compose-worktree.ps1` | Isola nome Compose, volume e portas (inclusive a do n8n) por worktree no Windows |
| `.github/workflows/ci.yml` | Agrega qualidade, política de PR, política de commits (range do PR) e varredura de segredos (gitleaks nos commits do evento) sob check obrigatório `CI` (spec 0058) |
| `.github/workflows/quality.yml` | Ruff/pytest/PostgreSQL e complexidade ciclomática do backend contra `.complexity-baseline.json`, lint/test React e `npm run build:check` (build com checagens de catálogo e fontes, spec 0049), testes Node gerais, testes do núcleo do harness, `sync.mjs --check`, `diagnose.mjs`, actionlint e peso das imagens e outros binários (`image-budget.mjs --all`, specs 0071 e 0074) |
| `.github/workflows/project.yml` | Sincronização opcional com GitHub Project; job `resolve` define a chave de concorrência por Issue |
| `.github/workflows/release.yml` | Em tag `vMAJOR.MINOR.PATCH` validada contra stage, publica imagens e cria release com digests |
| `.github/workflows/validate-mercadolivre-stage.yml` | Execução manual em `develop` para consultar anúncios e validar OAuth no banco Stage; a renovação pode atualizar credenciais |
| `.github/scripts/*.cjs` | Política de PR e integração GraphQL/Project, com testes Node adjacentes; `n8n-workflow.test.cjs` confere a exportação do fluxo n8n (spec 0087) |
| `.agents/scripts/*.mjs` | Núcleo do harness (spec 0058): sync das projeções, diagnóstico, portões de `harness.yaml`, impacto em docs, política de commit (hook `commit-msg`) e peso das imagens e outros binários (`image-budget.mjs`, specs 0071 e 0074) |
| `scripts/diagnose-harness.ps1` | Wrapper Windows de `node .agents/scripts/diagnose.mjs` |

## Integração de design

A spec 0039 descontinua Paper Bridge e retira do job Automation a instalação
do pacote, a instalação do Chromium e os testes exclusivos da Bridge. Permanecem
os testes Node gerais e actionlint, além dos gates de backend e frontend. O
Playwright de regressão visual da aplicação é preservado e continua separado do
CI, conforme o [guia frontend](frontend.md#testes-e-verificação).

O Figma é consultado pelo MCP oficial autorizado no cliente, sem serviço de
bridge, porta CDP ou container adicional. As convenções e o fallback estão no
[fluxo oficial de design](frontend.md#fluxo-oficial-de-design--figma).
A configuração canônica e suas projeções são descritas no
[setup do harness](../harness-setup.md).
O MCP oficial do Paper permanece configurado para uso eventual, sem reativar
a Bridge ou adicionar automação/porta CDP ao fluxo principal Figma.

Os resultados antigos das specs 0035–0037 são históricos. Para consultar a
implementação removida, use o
[snapshot anterior à retirada](https://github.com/SamiaLuvanice/bestprice/tree/3f230793e6699f16e8443ecad045dc1d13ba3304/tools/paper-bridge).
Capturas, assets, relatórios e worktrees locais de trabalhos anteriores são
preservados; a retirada não inclui limpeza global nem desinstalação do Paper.

## Regras das automações GitHub

| Código | Responsabilidade observada |
|---|---|
| `policy.cjs` — `closingIssue`, `validatePullRequest`, `checkPullRequest` | Exige uma única linha de fechamento `Closes #n`, branch/base válidas, Issue aberta do repositório e referência à Issue nos commits (exceto commits de merge); limita validação a 250 commits |
| `project-state.cjs` — `projectStatus` | Mapeia eventos futuros para Backlog, Ready, In progress, In review, Develop ou Stage; `Released` é preservado pela renomeação da opção histórica `Main`, não é calculado pelo sync. Issue aberta sem responsável e com `specReady` vai a Ready |
| `spec-status.cjs` — `parseFeatureBranch`, `parseSpecStatus`, `specChanged`, `issueSpecState` | Liga `feature/<spec>-issue-<n>-<slug>` à Issue `#n`, lê o `status:` de `specs/<spec>-*/spec.md` no SHA atual de cada branch da Issue e indica se alguma está `pronta`; spec ilegível ou pasta ambígua vira aviso |
| `sync-project.cjs` — função exportada, `pushChangedSpec` e `wasClosedByDefaultBranchPr` | Em push de branch de feature, resolve a Issue pela branch e só segue se a spec da própria branch mudou (primeiro push e force-push contam); busca estado atual do item, preenche `specReady` para Issue aberta, consulta o `ClosedEvent` mais recente da Issue (aceito a até 60 s do `closed_at`), localiza campo/opção Status no Project e atualiza via GraphQL |
| `*.test.cjs` | Exercita regras de PR, mapeamento de status e sincronização com GraphQL simulado |

O sync mantém prioridade e ordenação existentes. Issue aberta sem responsável vai a Ready quando ao menos uma de suas branches de feature tem a spec `pronta` (spec 0014); responsável tem precedência e Issue fechada ignora a spec. Push fora do padrão de branch, sem alteração da spec da branch, para Issue inexistente ou que aponta uma PR não altera o Project nem falha. Issue fechada só vai para Develop quando o evento de fechamento atual aponta para PR mergeada em `develop`; cancelamento como “não planejada” volta a Backlog porque não há opção `Canceled` no conjunto esperado. O Project precisa ter campo `Status` com opções existentes. A integração não cria campo nem opções automaticamente.

## Topologia local

```mermaid
graph TD
  Browser -->|localhost:5173| Nginx[Nginx ou Vite]
  Nginx -->|/api/| Backend[backend:8000]
  Backend -->|DB_* / Alembic e domínio| DB[(postgres:17-alpine)]
  Worker[Worker periódico] -->|DB_*| DB
  DB --- Volume[(db-data)]
```

O Compose publica serviços em loopback. As portas padrão são frontend 5173, backend 8000 e DB 5433; internamente, Nginx escuta 80 e PostgreSQL 5432. O healthcheck do banco bloqueia a inicialização do backend até o PostgreSQL responder `pg_isready`. O backend executa `alembic upgrade head` antes de Uvicorn. O worker inicia após o health check HTTP do backend e roda `python -m app.monitoring.worker`; sem a integração autorizada, aguarda sem consultar publicações.

Para as rotas da spec 0021, `frontend/nginx.conf` aplica `try_files $uri $uri/ /index.html` aos caminhos da SPA. `/api/*` permanece no bloco de proxy e não recebe HTML de fallback. Na worktree da feature, `/`, `/login`, `/produtos`, `/produtos/:id`, `/alertas` e uma rota desconhecida responderam HTTP 200 no Nginx local; a aplicação React apresenta a tela ou o estado 404 conforme a URL e a sessão. O health da API retornou 200 com PostgreSQL, 503 durante uma parada controlada do banco local e 200 após restaurá-lo. A abertura direta e a recarga desta revisão no Cloudflare Pages de `stage` ainda precisam de validação após promoção; a configuração de stage existente não demonstra a nova revisão.

### Rotas da SPA e 404 no Cloudflare Pages — spec 0051

O Nginx local continua respondendo **200 em rota desconhecida** (o `try_files` acima não
mudou); a SPA mostra a página "não encontrada", mas o status é 200. Essa é uma diferença
conhecida em relação ao Cloudflare Pages, o único ambiente público, onde a
[spec 0051](../../specs/0051-seo-tecnico-landing-publica/spec.md) passou a responder 404 real:

- **`404.html` gerado no build.** O plugin `notFoundPage()` de
  `frontend/scripts/not-found-page.mjs`, registrado em `frontend/vite.config.ts`, copia
  `dist/index.html` para `dist/404.html` no `closeBundle` (só se o `index.html` existir).
  Com esse arquivo na raiz da saída, o Pages deixa o modo SPA e responde **404** a qualquer
  caminho sem arquivo e sem reescrita, incluindo assets inexistentes. Como o `404.html` é a
  mesma SPA, o navegador ainda mostra a página "não encontrada" atual.
- **Reescritas em `frontend/public/_redirects`.** As rotas legítimas da SPA são reescritas
  com **200 e destino `/`**: `/login`, `/cadastro`, `/produtos`, `/alertas` e `/app`, cada
  uma também com barra final, mais `/produtos/*` e `/app/*`, que cobrem qualquer
  profundidade com 200. `/` é atendido pelo próprio `index.html`. O destino não é
  `/index.html` porque, no preview do PR #288 (10/11/2026), o Pages normalizou esse destino
  para `/` e respondeu **308** em vez de reescrever. A verificação do destino `/` no preview
  seguinte está registrada como pendente na
  [verificação da 0051](../../specs/0051-seo-tecnico-landing-publica/verification.md).
- **Toda rota nova da SPA precisa entrar no `_redirects`**; sem isso, o acesso direto e a
  recarga dela respondem 404 no Pages (localmente, no Vite e no Nginx, continuam abrindo).
  `frontend/src/seo/staticSeo.test.ts` cruza as rotas declaradas em `frontend/src/App.tsx`
  com o `_redirects` e falha se faltar alguma, se um `<Route>` não tiver path literal ou se
  houver `<Route>`/`<Routes>` fora do `App.tsx`.
- **Cache em `frontend/public/_headers`.** `/assets/*` (arquivos com hash no nome) recebe
  `Cache-Control: public, max-age=31536000, immutable`. HTML, ícones, `og-image.png`,
  `robots.txt` e `sitemap.xml` mantêm a revalidação padrão do Pages
  (`public, max-age=0, must-revalidate`). Um asset inexistente responde 404 com
  `Cache-Control: no-store`, conforme a evidência de preview registrada na verificação.
- `_routes.json` e a Pages Function de `/api/*` não mudaram; `/api/*` continua no backend.

## Variáveis do Compose e worktree

As variáveis da aplicação estão tabeladas em [architecture.md](../architecture.md#estado-desta-branch). `.env.example` inclui `MERCADOLIVRE_THIRD_PARTY_VALIDATED=false`, variáveis OAuth/chave Fernet e URI de callback, três IDs MLB para a sonda, `APP_ENV=development` e cinco parâmetros `MONITOR_*`. Compose repassa OAuth, callback, IDs de validação e `MONITOR_*` a backend e worker. A configuração Render define o callback HTTPS Stage, mas não configura segredos. Para iniciar a autorização, `python -m app.marketplace.authorize_operator` imprime uma URL oficial; a aplicação precisa estar criada no DevCenter, e a mesma chave Fernet deve estar segura no ambiente que inicia o fluxo e em Stage. A versão com diagnóstico por categorias seguras foi promovida pela PR #139; o serviço Render está Live com health 200. Após três tentativas malsucedidas, a quarta autorização foi concluída e a persistência cifrada confirmada por contagem e validade, sem ler tokens. A autorização inicial foi demonstrada, mas a renovação e a consulta de anúncios ainda não. O último valor conhecido da flag Stage era `false`; a sincronização pela PR #144 não alterou variáveis de ambiente, mas o valor não foi relido após a integração. A ferramenta `python -m app.marketplace.validate_live --confirm-live-requests`, em `backend/`, usa os IDs de cenário e o banco local, consulta até três anúncios em modo de leitura (até dois GETs por anúncio) e só confirma sucesso após observar uma rotação real do token e os três resultados esperados. Os IDs não são segredos, mas precisam ser anúncios de terceiros permitidos à conta operadora. Mantenha o flag desligado até validar renovação, anúncios permitidos e limites operacionais; não provoque 429 e use dublês para validar falhas e recuperação. Os valores de monitoramento devem ser escolhidos conforme os limites oficiais validados; os padrões atuais permitem testar a operação local. O script de worktree também lê `BACKEND_PORT`, `FRONTEND_PORT` e `DB_PORT` do ambiente do PowerShell como overrides. Na ausência delas, deriva valores estáveis de branch e caminho, em faixas distintas; valida o intervalo `1..65535`; então restaura os valores de ambiente anteriores ao terminar.

O isolamento de projeto cria nomes e volumes distintos por worktree. As portas ainda podem conflitar com outro processo. O script não cria senhas próprias: Compose continua exigindo `POSTGRES_PASSWORD` em `.env` ou no ambiente.

## Operação local da assistência — spec 0034

Compose repassa `AI_ENABLED` (padrão `false`), `GEMINI_API_KEY` (padrão vazio) e,
desde a spec 0047, `AI_WEB_SEARCH_ENABLED` (padrão `false`, também em `.env.example`)
apenas ao backend. A chave não vai para o bundle da SPA. A configuração opt-in
não provisiona conta, faturamento ou segredo remoto, nem ativa monitoramento MLB.
O modelo e as cotas locais estão no [guia backend](backend.md#assistência-e-pesquisas-privadas--spec-0034).
A gratuidade depende da configuração Google da pessoa operadora; o app não audita
billing e a validação externa permanece pendente.

`frontend/nginx.conf` permite `proxy_read_timeout 60s` somente para
`/api/ai/chat` e `/api/comparisons/{id}/analyze`. A spec 0047 elevou o valor de
35 s para 60 s porque, com `AI_WEB_SEARCH_ENABLED=true`, o chat pode somar a chamada
com busca e o fallback em até 50 s no backend; 60 s fica abaixo da janela de 90 s da
tentativa. Evidência registrada na correção (commit `6599759`, não reexecutada no
doc-sync): `nginx -t` em `nginx:1.27-alpine` válido; com um backend falso que demora
45 s, a configuração anterior devolveu 504 aos 35 s e a nova devolveu 200 aos 45 s.
O proxy do Cloudflare Pages de stage não foi verificado.
O restante de `/api/` mantém 5 s de leitura; conexão usa 2 s e envio 5 s em ambos.

Desde a spec 0068, `location = /api/ai/chat/stream` (correspondência exata, que vence a
regex de chat/analyze) repassa as respostas em Server-Sent Events com `proxy_buffering off`,
`proxy_cache off`, `gzip off`, HTTP/1.1 sem `Connection` e `proxy_read_timeout 60s` como
limite de silêncio (a API envia `: ping` a cada 15 s e termina dentro de 50 s). A QA local
com `nginx:1.27` e o arquivo do commit mostrou, por `curl -N`, trechos a ~1,5 s e sem
`Content-Encoding`. A Pages Function (`frontend/functions/api/[[path]].ts`), sem alteração,
já repassa `upstream.body` sem buffering nem compressão no código; o comportamento da borda
Cloudflare e do Render só é comprovável em stage e segue pendente (AC13b da
[verificação 0068](../../specs/0068-assistente-respostas-em-stream/verification.md)).
O proxy de desenvolvimento Vite aceita `API_PROXY_TARGET`, com padrão
`http://localhost:8000`, para uma API isolada da worktree. Essa variável não
configura a Pages Function nem representa verificação do proxy Stage.

A migration local passa a `20261026research` e deve ser aplicada antes de servir
a revisão 0034; a spec 0047 acrescenta `20261104grounding` (coluna
`research_messages.grounding`), aplicada pelo mesmo `alembic upgrade head` do Compose.
As seis tabelas research recebem RLS; o head conhecido de Stage
na evidência histórica abaixo continua separado da nova revisão. O lifespan da
API agenda limpeza física horária de pesquisas; não é tarefa do worker de MLB.
Com a API parada, não há limpeza periódica, mas leituras negam registros vencidos
assim que o serviço retorna. Para executar manualmente:
`docker compose run --rm backend python -m app.research.cleanup` ou, em
`backend/` com o banco configurado, `uv run python -m app.research.cleanup`.

SPA, API e PostgreSQL foram exercitados localmente com o schema final; apenas a
fronteira de geração externa usou fixture e o adapter Google foi bloqueado para
rede real. Não houve chave, custo, alteração de Stage ou promoção nesta tarefa.
As rotas `/app/*` e os aliases anteriores dependem do mesmo fallback SPA; os
testes locais não comprovam abertura direta dessa revisão no deploy público.

## Ingestão de ofertas em Stage — spec 0086

A entrada interna de lotes de ofertas (`POST /api/internal/discovery/v1/batches`) vem desligada
(`DISCOVERY_ENABLED=false`) em `.env.example` e no Compose, e o `render.yaml` não define nenhuma
variável `DISCOVERY_*`: em Stage ela responde `503 disabled`. Ligá-la exige `DISCOVERY_ENABLED=true`
e um `DISCOVERY_SERVICE_TOKEN` de pelo menos 32 caracteres guardado só no ambiente; sem o token a API
não inicia. Em `stage` e `production` a origem fictícia nunca é aceita, então não há lote útil
enquanto não existir a fonte real (#469). Nada disto foi exercitado em Stage.

## n8n local — spec 0087

O serviço `n8n` do Compose só sobe com `COMPOSE_PROFILES=n8n`, publica em `127.0.0.1` na porta
`N8N_PORT` (padrão 5678; derivada por worktree no `compose-worktree.ps1`) e guarda dados no volume
`n8n-data`. A imagem é fixada por versão. Ele não existe em Stage. Preparo, agenda, pausa e retomada
estão em [automation/n8n](../../automation/n8n/README.md).

## Cadastro self-service em Stage — spec 0048

O cadastro é desligado por padrão em todos os ambientes (`SIGNUP_ENABLED=false` em
`.env.example`, Compose e `render.yaml`) e permanece assim por decisão do responsável
até a leitura de anúncios do Mercado Livre funcionar. Compose repassa as cinco
variáveis (`SIGNUP_ENABLED`, `SIGNUP_RATE_LIMIT_ATTEMPTS`,
`SIGNUP_RATE_LIMIT_WINDOW_MINUTES`, `TRUSTED_PROXY_SECRET`,
`SIGNUP_SOURCE_HASH_SECRET`) apenas ao serviço `backend`. Desde a spec 0057, os dois
segredos também servem ao limite de login, que está sempre ligado (seção seguinte). O Blueprint declara
`SIGNUP_ENABLED: "false"` e os dois segredos com `sync: false`, que precisam ser
preenchidos no painel; a alteração do `render.yaml` exige a sincronização manual do
Blueprint descrita abaixo. Regras e padrões estão no
[guia backend](backend.md#cadastro-self-service--spec-0048).

| Onde | Variável | Uso |
|---|---|---|
| Cloudflare Pages (produção) | `API_PROXY_SECRET` | Segredo que a Function envia em `x-bestprice-proxy-secret`, junto do `cf-connecting-ip` do visitante em `x-bestprice-client-ip` |
| Render | `TRUSTED_PROXY_SECRET` | Mesmo valor de `API_PROXY_SECRET`; só com ele a API confia no IP enviado pela Function |
| Render | `SIGNUP_SOURCE_HASH_SECRET` | Chave do HMAC-SHA256 da origem (e do e-mail no limite de login); distinta de `TRUSTED_PROXY_SECRET` |

Os dois segredos têm pelo menos 32 caracteres e devem ser diferentes; a API não
inicia se forem iguais. Gere-os aleatoriamente e guarde-os fora do repositório.
Trocar `SIGNUP_SOURCE_HASH_SECRET` só zera os limites da janela corrente.
**Não ative `--proxy-headers` nem `FORWARDED_ALLOW_IPS` no Render**: a API é
pública e acessível sem passar pelo Pages, então `X-Forwarded-For` e
`CF-Connecting-IP` são forjáveis; acesso direto à API cai num único balde pelo peer
da conexão. Localmente, Vite e Nginx não assinam a origem e o limite usa o peer.

Roteiro para ligar em Stage, quando autorizado (pendência I3 da
[verificação 0048](../../specs/0048-cadastro-self-service-usuarios/verification.md)):

1. ~~Criar `API_PROXY_SECRET` no Pages e `TRUSTED_PROXY_SECRET` (mesmo valor) e
   `SIGNUP_SOURCE_HASH_SECRET` (outro valor) no Render.~~ Feito em 13/11/2026 para a
   spec 0057 (seção seguinte); `API_PROXY_SECRET` é do tipo **Secret** no Pages.
2. Mudar `SIGNUP_ENABLED` para `true` no Render e conferir o health.
3. Pelo Pages, enviar 6 cadastros de um mesmo IP (o 6º deve responder `429`) e 1 de
   outro IP (aceito); depois, apagar as contas de teste.

Com a API em `stage`/`production` e o cadastro ligado sem `TRUSTED_PROXY_SECRET`, a
API não inicia. A migration `20261106signup` cria `signup_attempts` e é aplicada pelo
`alembic upgrade head` do Compose e do `start-stage.sh`; foi aplicada em Stage na
promoção #318, junto com `20261113loginfail`. O cadastro em si continua sem
exercício em Stage.

## Limite de tentativas de login em Stage — spec 0057

O limite de login usa a mesma origem confiável e o mesmo segredo de HMAC do cadastro,
mas não tem interruptor. Por isso, com `APP_ENV=stage` ou `production`, a API **não
inicia** sem `TRUSTED_PROXY_SECRET` e `SIGNUP_SOURCE_HASH_SECRET`, mesmo com
`SIGNUP_ENABLED=false`. O `render.yaml` continua declarando os dois com `sync: false` e
acrescenta `LOGIN_RATE_LIMIT_ACCOUNT_ATTEMPTS: "10"`,
`LOGIN_RATE_LIMIT_SOURCE_ATTEMPTS: "50"` e `LOGIN_RATE_LIMIT_WINDOW_MINUTES: "15"`;
a mudança exige a sincronização manual do Blueprint descrita abaixo. Regras em
[backend](backend.md#limite-de-tentativas-de-login--spec-0057).

**Estado em Stage (13/11/2026, promoção PR #318):** `TRUSTED_PROXY_SECRET` e
`SIGNUP_SOURCE_HASH_SECRET` estão preenchidos no Render e `API_PROXY_SECRET` (tipo
Secret, mesmo valor de `TRUSTED_PROXY_SECRET`) no Pages. O deploy de `0c80a94` subiu
com health 200 direto e pelo Pages, e a migration `20261113loginfail` foi aplicada pelo
`start-stage.sh` (um login malformado pelo Pages respondeu `422 json_required` e gravou
a falha em `login_failures`). O Blueprint foi sincronizado manualmente no mesmo dia,
criando `SIGNUP_ENABLED=false` e as três `LOGIN_RATE_LIMIT_*` com os padrões (10, 50 e
15 min), confirmados pela responsável.

**Origem real atrás do Pages, verificada:** três logins malformados enviados pelo Pages
gravaram o mesmo `source_hash`, e dois enviados direto a `*.onrender.com` gravaram
outro (consulta só de leitura no SQL Editor do Supabase, agrupando
`left(source_hash, 8)`). Ou seja, a Function repassa o IP do visitante e a API o aceita
pelo segredo do proxy. Para repetir, envie falhas de duas redes diferentes pelo Pages e
confira `select count(distinct source_hash) from login_failures` dentro da janela.

Limite conhecido: como no cadastro, o acesso direto a `*.onrender.com`, sem passar
pelo Pages, usa o peer da conexão como origem e cai num único balde; esse tráfego
pode ser bloqueado em conjunto. A SPA sempre passa pelo Pages. A migration
`20261113loginfail` cria `login_failures` e é aplicada pelo `alembic upgrade head` do
Compose e do `start-stage.sh`. No Compose local, o serviço `backend` recebe as três
`LOGIN_RATE_LIMIT_*` do `.env`, com os mesmos padrões do código; com o segredo de HMAC
vazio, a API gera um valor aleatório por processo.

## Sessões e redefinição de senha em Stage — specs 0059 e 0060

Nenhuma variável nova no Render ou no Pages. A migration `20261122sessionabs` acrescenta
`user_sessions.absolute_expires_at` (backfill `created_at + 7 dias` e `server_default`
para a instância antiga durante a troca) e é aplicada pelo `start-stage.sh`; se falhar, a
API não inicia e o deploy anterior continua no ar. Regras em
[backend](backend.md).

**Estado em Stage (22/11/2026, promoção PR #332):** o Render publicou `588859f` às
20:43:18 UTC, depois do CI verde no push em `stage`. Observado de fora, sem conta e sem
acesso ao banco:

- health 200 com banco `ok`, direto em `*.onrender.com` e pelo Pages;
- `GET /api/auth/me` com cookie inválido respondeu `401 unauthenticated`, não 500. O
  código novo lê `absolute_expires_at` em toda checagem de sessão, e o `start-stage.sh`
  não sobe a API sem a migration; daí a inferência de que a coluna existe;
- `POST /api/auth/login` pelo Pages com e-mail sem conta respondeu `401
  invalid_credentials`, não 500. A leitura da conta usa `FOR SHARE`, cujo privilégio o
  PostgreSQL confere ao executar a consulta mesmo sem linhas; o papel da `DATABASE_URL`
  tem o privilégio necessário sob RLS;
- a SPA respondeu 200 em `/login`.

**Pendente (exige conta QA descartável e a `DATABASE_URL` de Stage):** login com sucesso
e atributos do cookie (`Secure`, `HttpOnly`, `SameSite=Lax`, `Path=/api`), renovação após
mais de 1 hora, a limpeza das sessões terminadas no ciclo da API (sem acesso aos logs do
Render nesta validação) e o comando `python -m app.auth.reset_password` encerrando sessões
reais. O procedimento seguro para rodar comandos contra o banco Stage está em
[backend](backend.md).

## Login com a API acordando em Stage — spec 0061

Só frontend: nenhuma variável nova no Render ou no Pages, nenhuma migration e nenhum
contrato REST alterado. Regras em [frontend](frontend.md#sessão-com-a-api-acordando--spec-0061).

**Estado em Stage (25/11/2026, promoção PR #340, `a5a5cc8`; sincronização reversa PR
#341):** o Pages publicou o bundle `assets/index-BjHoPS1S.js`, que contém o texto do aviso
da 0061. A revisão publicada pelo Render não foi conferida; a mudança não toca a API.
Observado no Chrome, sem conta:

- com a API hibernando, `/login` mostrou o formulário com o aviso "Não conseguimos falar
  com o servidor agora…". Foram 7 consultas a `/api/auth/me` e 7 a `/api/auth/signup`
  (a inicial e 6 novas tentativas), todas `429`. Depois da janela, as tentativas pararam e
  o formulário e o aviso permaneceram;
- com a API acordada, `/login` abriu sem aviso, `/alertas` sem sessão levou a
  `/login?returnTo=%2Falertas`, e o health pelo Pages respondeu 200;
- o cadastro está desligado em Stage (`GET /api/auth/signup` → `{"enabled":false}`), então
  `/cadastro` vai ao login. O formulário de cadastro durante o despertar não foi conferido
  em Stage; ele foi conferido na QA com a API simulada.

**Achado: o tráfego pelo Pages não acorda o Render.** Com a API hibernando, toda chamada a
`https://bestprice-stage.pages.dev/api/*` respondeu `429 Too Many Requests` com
`x-render-routing: hibernate-rate-limited` em cerca de 0,25 s, inclusive as 14 da página.
Na mesma janela, `GET https://bestprice-stage-api.onrender.com/api/health` direto esperou
cerca de 35 s, respondeu 200 com banco `ok` e, a partir daí, o Pages passou a responder 200.
Inferência: o Render limita as requisições que chegam pela Pages Function sem usá-las
para acordar o serviço; quem usa só o site pode não acordar a API. A 0061 torna esse estado
visível e tolerável, mas não o resolve. A correção (por exemplo, o proxy acordar a API ao
receber esse `429`) precisa de spec própria: é a
[spec 0062](#api-acordada-pelo-navegador-em-stage--spec-0062).

**Pendente:** leitor de tela real com o aviso e o formulário de cadastro durante o
despertar em Stage (exige o cadastro habilitado).

## API acordada pelo navegador em Stage — spec 0062

Correção do achado da 0061: quando a janela de espera abre, o navegador faz um `GET` cego
e direto a `/api/health` na origem da API, sem passar pelo proxy
(`frontend/src/auth/apiWaker.ts`). Regras em
[frontend](frontend.md#sessão-com-a-api-acordando--spec-0061).

| Onde | Variável | Uso |
|---|---|---|
| Cloudflare Pages (produção) | `VITE_API_ORIGIN` | Variável de build com o mesmo valor de `API_ORIGIN` (ex.: `https://bestprice-stage-api.onrender.com`); entra no bundle, por isso exige novo build. Ausente ou inválida, o despertar é no-op |

Nenhuma variável nova no Render, nenhuma migration e nenhum contrato REST alterado.

**Estado em Stage (28/11/2026, promoção #358):** o bundle publicado contém a origem da API,
logo `VITE_API_ORIGIN` está configurada. Com a API hibernando, `/login` aberto só pelo site fez o
pedido direto (35,5 s), a API acordou e o aviso sumiu sozinho aos 62,7 s, já com a nova janela da
spec 0064 (o proxy só estabilizou depois do fim da janela original). Detalhes em
`specs/0064-aviso-some-apos-despertar/verification.md`.

**Riscos:**

- não há CSP hoje; se uma for criada, `connect-src` precisa incluir a origem da API;
- o navegador passa a expor o IP e o User-Agent da pessoa diretamente à origem
  `*.onrender.com` (antes, só via Cloudflare);
- se o despertar passar de 60 s, o pedido pode ser abortado antes de terminar. É premissa a
  confirmar no AC07; o "Tentar novamente" da 0061 abre nova janela e, com ela, novo pedido;
- depois que a API acorda, o proxy pode seguir respondendo `429`/`502` por algum tempo (cerca
  de 50 s numa medição em 26/11/2026) e a janela da 0061 terminar antes. A
  [spec 0064](frontend.md#sessão-com-a-api-acordando--spec-0061) abre uma nova janela de 60 s
  a partir da resposta do pedido direto, sem novo pedido; instabilidade acima disso ainda cai
  no erro com "Tentar novamente".

## Sonda oficial do Mercado Livre no GitHub Actions

O Render Free não disponibiliza Shell nem One-off Jobs. Após o workflow ser
integrado em `develop`, a sonda existente em `backend/app/marketplace/validate_live.py`
pode ser executada sem custo no runner hospedado pelo GitHub. Ela consulta
anúncios permitidos pela conta operadora e pode renovar/persistir o refresh token
OAuth no banco Stage; não escreve produtos e não altera
`MERCADOLIVRE_THIRD_PARTY_VALIDATED`.

Na configuração do repositório, crie o GitHub Environment `stage-validation` e
restrinja os deployments ao branch `develop`. Cadastre nele, como secrets, os
valores copiados dos respectivos campos do Render Stage:

| Secret no GitHub | Variável de origem no Render |
|---|---|
| `STAGE_DATABASE_URL` | `DATABASE_URL` |
| `STAGE_MERCADOLIVRE_OAUTH_KEY` | `MERCADOLIVRE_OAUTH_KEY` |
| `STAGE_MERCADOLIVRE_CLIENT_ID` | `MERCADOLIVRE_CLIENT_ID` |
| `STAGE_MERCADOLIVRE_CLIENT_SECRET` | `MERCADOLIVRE_CLIENT_SECRET` |

Não registre os valores em arquivos, Issue, PR, console ou artefatos. Quem tem
permissão de escrita no repositório pode alterar workflows; mantenha a proteção
de `develop` e revise os diffs de Actions antes de integrar.

No GitHub, abra **Actions → Validate Mercado Livre Stage → Run workflow**,
selecione `develop` e informe IDs MLB distintos para preço, sem preço e
indisponível. A sonda valida formato e unicidade antes de qualquer chamada e
imprime somente o relatório sanitizado com status, códigos, IDs e dados mínimos
de preço/disponibilidade. A ausência de anúncio naturalmente sem preço é uma
ação manual a registrar, não uma razão para substituir preço ausente por zero.
Não repita uma tentativa OAuth de resultado incerto: o refresh token anterior é
de uso único e o token rotacionado fica persistido no Stage.

Uma execução `passed` é evidência para a decisão operacional 0026, não uma
ativação automática. Depois da validação, remova os secrets do environment caso
não seja necessário repetir a sonda; o workflow pode ser reutilizado após
recadastrar os secrets. Ative o gate no Render somente após revisar a evidência
e confirmar os limites oficiais aplicáveis.

No relatório, um HTTP 403 mantém `error_code: integration_access_denied` e
acrescenta `blocked_resource: item` ou `blocked_resource: sale_price`, conforme
a leitura negada. Essa informação curta ajuda a direcionar a revisão do
DevCenter sem registrar o caminho com ID, resposta bruta, cabeçalhos ou dados do
anúncio. Ela não indica, por si só, qual permissão ou política precisa mudar.

## Prontidão e alertas operacionais — spec 0067

`GET /api/health` continua sendo só o health check do Render (API + `SELECT 1`) e não depende do
worker, para que um worker parado não faça o Render reiniciar a API. Os demais sinais vêm de
`python -m app.operations.readiness` (em `backend/`), que lê o banco e imprime JSON sem URL,
usuário, senha, token, e-mail nem payload da integração. Saída 0 = saudável, 1 = alerta.

A [spec 0101](../../specs/0101-codigo-compartilhado-e-prontidao/spec.md) reduziu o relatório a `database` e
`migrations`. **Stage ainda executa a checagem anterior**, com os sinais `worker`, `check_delay` e `integration`
e a saída 2 para limiar inválido, até a promoção que espera a #469. As linhas marcadas "até a promoção"
abaixo valem só para ela. Depois da promoção, um worker parado só aparece no aviso do Healthchecks.io
e nas falhas do próprio workflow. Confirme a nova prontidão em Stage antes de iniciar a #535.

Em Stage, o Render gratuito não tem processo de fundo. Dois workflows partem de `develop` e
executam o código implantado da branch `stage`.

| Workflow | Agenda (UTC) | O que faz |
|---|---|---|
| `stage-monitoring-worker.yml` | `:17` e `:47` | `python -m app.monitoring.worker --once` contra o banco Stage; grava o heartbeat em `worker_heartbeats` |
| `stage-operational-alerts.yml` | `:02` e `:32` | Sonda o health público, roda a checagem de prontidão e abre, comenta ou fecha a Issue com rótulo `ops-alert` |

Se o código de `stage` não incluir o modo `--once` ou a checagem de prontidão, o workflow
correspondente deixa um aviso (`::notice`) e pula a execução.

Ambos usam o environment `stage-validation` com `STAGE_DATABASE_URL` e as credenciais OAuth
existentes. Cada workflow executa um job por vez. As variáveis a seguir ficam em Settings →
Secrets and variables → Actions → Variables.

| Variável | Padrão | Efeito |
|---|---|---|
| `STAGE_OPS_SCHEDULES_ENABLED` | Vazia | `false` pausa os dois workflows, inclusive os disparos manuais |
| `STAGE_OPS_SCHEDULER` | Vazia | Durante a transição, `cloudflare` seleciona o disparo externo e faz os jobs do cron nativo pularem. Sem esse valor, os jobs do cron nativo executam e os externos pulam |
| `STAGE_MERCADOLIVRE_THIRD_PARTY_VALIDATED` | `false` | Só `true` faz o worker consultar anúncios; desligado, o ciclo registra `waiting_integration` |
| `STAGE_API_HEALTH_URL` | `https://bestprice-stage-api.onrender.com/api/health` | URL sondada |
| `STAGE_OPS_WORKER_MAX_AGE_SECONDS` | `5400` | Até a promoção: idade máxima do último ciclo (cron de 30 min com folga) |
| `STAGE_OPS_MAX_CHECK_DELAY_SECONDS` | `7200` | Até a promoção: atraso máximo de uma consulta vencida |
| `STAGE_OPS_MAX_CONSECUTIVE_FAILURES` | `3` | Até a promoção: falhas consecutivas que tornam a integração suspeita |

O workflow repassa os três limites como `OPS_*`. A checagem nova os ignora; eles saem na #535. Não os
retire antes da promoção: a checagem anterior usaria 900 s para o worker e abriria alertas falsos.

### Sonda HTTP da API de Stage — spec 0094

A sonda faz até quatro GETs ao health, com limite de 60 s por tentativa. O primeiro HTTP 200
encerra a sonda sem sinal de falha da API. Entre as tentativas, a espera padrão é de 20 s.
Se a resposta for HTTP 429, a espera é de 20, 40 ou 60 s conforme o número da tentativa.
A sonda usa um `Retry-After` válido em segundos ou data HTTP quando ele indica espera maior.
Se a próxima espera exceder o saldo dos 120 s de espera acumulada, a sonda encerra com
o resultado da última tentativa.

O passo **Sondar o health público** registra por tentativa o código HTTP ou a ausência de
resposta, a duração e os valores reconhecidos de `x-render-routing` e `Retry-After`.
A sonda não imprime a URL, o corpo ou outros cabeçalhos da resposta. A cadência permanece
a mesma nos planos gratuitos.

### O que fazer quando um sinal falha

A Issue `ops-alert` é aberta na primeira falha, comentada só quando o conjunto de sinais em falha
muda e fechada automaticamente na recuperação. Uma execução com falha do próprio workflow (script
quebrado, segredo ausente) não abre Issue: o GitHub notifica a falha do workflow.

| Sinal | Significa | Resposta |
|---|---|---|
| `api` | A sonda de `/api/health` terminou sem HTTP 200 | Confira as tentativas nos logs do GitHub Actions. Em um 429, `x-render-routing=hibernate-rate-limited` indica limitação enquanto a instância hiberna. Se persistir, compare o horário com Events/Logs do Render. Se o sinal `database` falhou, siga a linha abaixo. Se o deploy falhou, refaça o deploy do último commit bom de `stage` (rollback descrito em "Stage preparado pela spec 0018") |
| `database` | A checagem não conectou no banco Stage | Ver o status do projeto Supabase (pausa por inatividade, limite do plano). Restaurar o projeto e reexecutar o workflow de alerta pelo `workflow_dispatch` |
| `migrations` | `applied` ≠ `expected` | O Render aplica `alembic upgrade head` ao iniciar. Ver nos logs do deploy se a migration falhou; corrigir por PR e promover. Não aplicar migration manual sem registrar |
| `worker` (até a promoção) | Sem ciclo recente, ou último ciclo `failed` (inclui flag ligado sem conta operadora autorizada) | Abra a última execução de `stage-monitoring-worker.yml` e confira se o passo do ciclo rodou. Se faltam runs, confira o agendador selecionado e `STAGE_OPS_SCHEDULES_ENABLED`. Se o workflow estiver desativado, use `gh workflow enable stage-monitoring-worker.yml`. Para falha OAuth, siga a [sonda oficial](#sonda-oficial-do-mercado-livre-no-github-actions) |
| `check_delay` (até a promoção) | Produto com vínculo ativo vencido além do atraso máximo | Worker vivo mas sem dar conta: ver `listings_checked`, o tamanho do lote e a cadência. Com a integração aguardando autorização (último ciclo `waiting_integration`), o sinal vem como `paused`, é informado e não alerta |
| `integration` (até a promoção) | Produto(s) com falhas consecutivas no limite | Ver `last_attempt_status` dos produtos (429, token, `invalid_response`). Não forçar consultas; respeitar `Retry-After`. Persistindo, voltar `STAGE_MERCADOLIVRE_THIRD_PARTY_VALIDATED` para `false` |
| `readiness_check` | A checagem não produziu relatório válido | Erro de execução ou, até a promoção, limiar inválido em uma variável `STAGE_OPS_*`: ver o log do passo |

O repositório e os logs dessas execuções são públicos. Além do diagnóstico da sonda, os logs
podem incluir IDs internos de produto, IDs MLB consultados, tipos de exceção e códigos de erro.
Tokens, URL do banco e e-mails ficam fora dos logs. O corpo da Issue contém apenas os detalhes
dos sinais com falha. Se o banco cair no meio
da checagem, o relatório pode mostrar `database: ok` e os demais sinais com
`error: OperationalError`: trate como `database`.

Os minutos ficam fora do início da hora porque o agendador concentra carga ali. Na primeira
versão (`:05/:35` e `:20/:50`), nenhuma execução agendada foi criada em quase 1h30 depois da
integração (Issue #389).

O cron do GitHub pode atrasar ou pular execuções em horários de pico. Em repositórios públicos,
o GitHub desativa o agendamento após 60 dias sem atividade. A issue #507 registrou 11h06 entre
ciclos do worker. O agendador externo da spec 0093 mantém a mesma cadência e acrescenta um
aviso independente para interrupções do worker.

### Configurar o agendador e o monitor externos — spec 0093

O [agendador de Stage](../../automation/stage-ops-scheduler/) foi publicado no Cloudflare
Workers Free com o segredo `GITHUB_ACTIONS_TOKEN`. O check Healthchecks.io Hobbyist está
configurado com 30 minutos de período e 60 minutos de tolerância. Um ciclo manual em Stage
gravou o heartbeat e enviou o ping com sucesso.
[Execução do worker em Stage](https://github.com/SamiaLuvanice/bestprice/actions/runs/52529959505)

Os primeiros eventos de cron falharam porque o runtime do Worker, com data de compatibilidade
`2026-10-01`, rejeitou `redirect: 'error'`. A correção usa `redirect: 'manual'` e trata
respostas fora de 2xx como falha, mantendo o token restrito à requisição original. O cron nativo
segue como padrão até confirmar os dois disparos externos.

1. Integre os dois workflows atualizados em `develop`. No Healthchecks.io, crie um check no plano
   gratuito para o worker de Stage com **período de 30 minutos**, **tolerância de 60 minutos** e
   e-mail habilitado para interrupção e recuperação. Use a URL de confirmação `https://hc-ping.com/…`
   fornecida pelo check. A confirmação ocorre após um ciclo bem-sucedido, inclusive em
   `waiting_integration`, com heartbeat gravado no PostgreSQL. O Healthchecks.io recebe apenas
   o ping. O alerta por issue continua trazendo o diagnóstico da prontidão.
2. Cadastre a URL como segredo `STAGE_WORKER_HEALTHCHECKS_PING_URL` no environment
   `stage-validation`. Execute o comando abaixo e informe a URL no prompt. Um segredo ausente
   gera aviso no workflow sem bloquear o ciclo. Quando o segredo está configurado, uma falha de
   entrega aparece no passo de confirmação.

   ```powershell
   gh secret set STAGE_WORKER_HEALTHCHECKS_PING_URL --env stage-validation --repo SamiaLuvanice/bestprice
   ```

3. Crie um token de acesso pessoal fine-grained no GitHub, com validade definida, restrito ao
   repositório `SamiaLuvanice/bestprice` e permissão de repositório **Actions: write**. Na conta
   Cloudflare com Workers Free, publique o Worker com o Wrangler e cadastre o token no prompt
   do comando `secret put`. Execute os comandos da pasta
   `automation/stage-ops-scheduler/` da revisão que será publicada.

   ```powershell
   npx --yes wrangler@4.172.1 login
   npx --yes wrangler@4.172.1 deploy
   npx --yes wrangler@4.172.1 secret put GITHUB_ACTIONS_TOKEN
   ```

   O Worker publicado é `bestprice-stage-ops-scheduler`. Cada evento de cron envia
   `workflow_dispatch` para `develop` com `source=cloudflare`, nos horários UTC da tabela.
   Guarde o token apenas no Cloudflare e a URL do ping apenas no GitHub.
   [Cron Triggers do Cloudflare](https://developers.cloudflare.com/workers/configuration/cron-triggers/) ·
   [Permissões de workflow dispatch](https://docs.github.com/en/rest/actions/workflows#create-a-workflow-dispatch-event) ·
   [Configuração de checks](https://healthchecks.io/docs/configuring_checks/)

### Trocar de agendador e validar a cadência

1. Com o cron do GitHub ainda ativo e Stage fora de pausa, espere um evento de cada cron do
   Cloudflare. Confirme no GitHub que ambos criaram runs identificados como `(cloudflare)` a
   partir de `develop`. Os jobs externos devem aparecer pulados nesta etapa. A evidência
   comprova o disparo, enquanto o cron atual continua executando os jobs.
2. Selecione o Cloudflare para os dois workflows com o comando abaixo. A partir da troca, os
   runs nativos pulam os jobs e os externos executam. O disparo manual com `source=manual`
   continua disponível.

   ```powershell
   gh variable set STAGE_OPS_SCHEDULER --body cloudflare --repo SamiaLuvanice/bestprice
   ```

3. Registre os links dos primeiros runs externos que efetivamente executaram. No worker,
   confirme o sucesso de **Executar um ciclo e registrar o heartbeat** e **Confirmar heartbeat
   no Healthchecks.io**, e confira o ping no painel do monitor. No alerta, confira a checagem
   de prontidão e a ação registrada para a issue `ops-alert`. Se a troca falhar, reverta
   conforme a seção abaixo.
4. Em uma janela controlada, defina `STAGE_OPS_SCHEDULES_ENABLED=false`. Confirme que o check
   envia e-mail após 90 minutos sem um ping. Depois remova a variável e confirme o próximo ciclo
   bem-sucedido, o ping e o e-mail de recuperação. Mantenha o check ativo durante esse teste.
5. Acompanhe sete dias fora da janela de interrupção. Use os horários UTC de conclusão do passo
   de ciclo nos runs do worker (campo `completedAt` do passo em `gh run view RUN_ID --json jobs`)
   para medir os intervalos entre heartbeats, com limite de 90 minutos. Registre a evidência
   na [verificação da spec](../../specs/0093-agendamento-confiavel-stage/verification.md). Depois
   da validação, retire por PR os dois gatilhos `schedule` do GitHub e a lógica temporária de
   seleção, preservando os disparos externos, manuais e a pausa de Stage.

### Pausar, reverter ou renovar o acesso

- **Pausa.** Use `STAGE_OPS_SCHEDULES_ENABLED=false` para impedir a execução dos jobs.
  Em manutenção planejada, pause também o check do Healthchecks.io se quiser suprimir o e-mail.
  Para retomar, remova a variável, confirme a retomada do check e verifique um ciclo completo.
  Após despausar, você pode antecipar o ciclo com
  `gh workflow run stage-monitoring-worker.yml --ref develop -f source=manual`.
- **Reversão durante a transição.** Remova `STAGE_OPS_SCHEDULER` para voltar ao cron nativo.
  Os dispatches do Cloudflare serão pulados. Se for suspender o Worker, desative seus Cron Triggers.
  Confira a execução manual e o próximo run nativo do worker e da checagem.
- **Reversão após retirar o cron nativo.** Reverta por PR a retirada dos gatilhos e da lógica de
  seleção. Use o disparo manual durante a recuperação, se necessário. Quando a reversão
  estiver integrada, remova `STAGE_OPS_SCHEDULER` e confirme os dois runs nativos.
- **Rotação.** Antes do vencimento, crie um novo token com o mesmo escopo e atualize
  `GITHUB_ACTIONS_TOKEN` com `npx --yes wrangler@4.172.1 secret put GITHUB_ACTIONS_TOKEN`.
  Confirme a criação de runs nos dois horários e revogue o token anterior. Se trocar a URL
  do check, atualize o segredo do GitHub e confirme um novo ping. Mantenha os valores fora
  de logs, arquivos versionados e Issues.

## CI e entrega

```mermaid
graph LR
  PR[PR para develop/stage] --> CI[Workflow CI]
  CI --> Quality[Quality]
  CI --> Policy[Política da PR]
  Quality --> Required[Check obrigatório CI]
  Policy --> Required
  Tag[Tag SemVer na ponta atual de stage] --> Delivery[Release workflow]
  Delivery --> Health[Health de API e Pages + Quality]
  Health --> Images[Backend e frontend no GHCR]
  Images --> Release[Release GitHub com digests]
```

Quality usa Python 3.13 e PostgreSQL 17 para testes do backend; no mesmo job, o passo "Complexidade ciclomática" roda, a partir da raiz, os testes do script da skill `cyclomatic-complexity` e `complexity_report.py --baseline .complexity-baseline.json`, que falha em bloco rank D ou pior novo ou que piorou (o mesmo portão `backend:complexity` de `gates.mjs`); Node 22 para lint, testes e `npm run build:check` do frontend (build seguido de `scripts/check-no-catalog.mjs` e `scripts/check-fonts.mjs`, spec 0049); testes `node --test .github/scripts/*.test.cjs`; actionlint; e, no fim do job Automation, o passo "Imagens dentro do limite" (`node .agents/scripts/image-budget.mjs --all`), que falha em imagem versionada acima de 500 KB fora de `images.exempt` (spec 0071) e em outro binário (áudio, vídeo, arquivo compactado, PDF ou fonte) acima de 1024 KB fora de `binaries.exempt` (spec 0074); regra em `.agents/rules/evidencia.md`. O workflow `CI` é o check agregado exigido e falha se algum gate necessário falhar ou for cancelado.

Em tags `vMAJOR.MINOR.PATCH`, `release.yml` exige que a tag existente aponte para o SHA da ponta atual de `stage`, valida health da API Render e do Pages, executa Quality e publica as duas imagens no GHCR com tags da versão e SHA. Tags `build-*` não disparam releases. Gera SBOM/proveniência e cria release contendo os digests das imagens. Imagens Linux são montadas para o ambiente padrão do workflow. Uma falha parcial pode deixar uma imagem publicada sem release completa.

## Integrações operacionais

`project.yml` reage a eventos de Issues e PRs, a push em `feature/**` que altera `specs/*/spec.md` e a execução manual, e pode atualizar um GitHub Project. O job `resolve` calcula a chave (número da Issue, extraído da branch no push) e o job `sync` usa o grupo de concorrência `project-<chave>`, serializando push e eventos da mesma Issue. Sem `PROJECT_TOKEN`, emite aviso e encerra como não sincronizado; `PROJECT_OWNER` e `PROJECT_NUMBER` identificam o Project quando configurado. O token não é passado a código da cabeça da PR: o workflow faz checkout da branch padrão. No gatilho `push`, os scripts também vêm da branch padrão e a spec é lida pela API como dado, mas o YAML do workflow vem da branch publicada; só colaboradores com escrita publicam branches.

O script configure-github.ps1 aplica as proteções de develop e stage: PR, CI e conversas resolvidas, sem exclusão nem force push e sem aprovação humana obrigatória para o fluxo solo. Detalhes de permissões e reconciliação estão em [github-workflow.md](../github-workflow.md).

## Stage preparado pela spec 0018

O [Blueprint `render.yaml`](../../render.yaml) declara `bestprice-stage-api` como serviço web Docker `free` na região `virginia`, ligado à branch `stage`. `autoDeployTrigger: checksPass` solicita implantação após os checks dessa revisão, e `healthCheckPath: /api/health` só passa quando a API consulta o banco. `dockerCommand` chama `/app/start-stage.sh`, copiado e marcado como executável pelo Dockerfile. O script executa `alembic upgrade head` e, se tiver êxito, inicia Uvicorn na porta `PORT` fornecida pelo Render (padrão 10000). Migration ou conexão malsucedida impede a API de iniciar. O arquivo não cria banco Render nem worker. O deploy #69 ficou Live e aplicou as migrations até `20261014rls`.

O Blueprint estava com **Auto Sync** ativado e iniciou a implantação da promoção #67 antes do término do CI da mesma revisão. Em 14/10/2026, Auto Sync foi alterado para **No** no painel do Blueprint; o serviço continuou configurado com **Auto-Deploy: After CI Checks Pass**. Na promoção #69, sem alteração em `render.yaml`, o CI de `stage` terminou às 16:42:07 UTC e o deploy automático Render iniciou às 16:42:09 UTC. O rollback Render exercitado antes dessa promoção desativou Auto-Deploy; a opção **After CI Checks Pass** foi restaurada no painel. Alterações futuras em `render.yaml` exigem sincronização manual do Blueprint, depois dos checks e da revisão. Não acione a sincronização durante CI pendente.

Para reproduzir a configuração e concluir a validação, confira os controles de cobrança dos três provedores:

1. O projeto **Supabase Free exclusivo de stage** `bestprice-stage` foi criado em `sa-east-1` (ref `nhqlkqgliofpesfslozb`); o custo informado na criação foi 0/mês. O painel confirmou compute Nano a US$ 0/h, add-ons desativados e spend cap habilitado. A URL PostgreSQL do **Session pooler**, porta 5432, exige TLS com `sslmode=require` e fica somente como segredo `DATABASE_URL` no Render; não a registre no repositório, em logs ou no Pages. O health público comprova a conexão de banco da API. As dez tabelas `public` tiveram RLS habilitado diretamente no stage com aprovação do responsável e a migration `20261014rls` aplicou a mesma proteção no deploy #69. O head foi confirmado; 10/10 tabelas estão protegidas, sem políticas de acesso direto por `anon` ou `authenticated`.
2. O serviço Render foi vinculado ao repositório pelo Blueprint da branch `stage`. O painel mostra serviço `free`, branch `stage`, `Auto-Deploy: After CI Checks Pass`, health `/api/health`, `APP_ENV=stage` e `DATABASE_URL` como segredo. O último valor conhecido de `MERCADOLIVRE_THIRD_PARTY_VALIDATED` no painel foi `false`; não houve alteração de ambiente na sincronização da PR #144 e o valor não foi relido depois. O `sync: false` do Blueprint exige preencher `DATABASE_URL` no painel. A correção de start chegou a Live; confira a revisão Alembic e o health em cada promoção.
3. O projeto **Cloudflare Pages Free** foi criado e publicou a interface. Confirme `frontend/` como diretório raiz, `npm ci && npm run build` como comando, `dist` como saída e `stage` como branch de produção do projeto Pages. `API_ORIGIN` no ambiente de produção deve ser a origem HTTPS da API Render, sem caminho, credenciais, consulta ou barra de rota (exemplo: `https://bestprice-stage-api.onrender.com`). A Function encaminha `/api/*`; os arquivos estáticos não consomem a cota de Function.
4. As promoções `develop` → `stage` #62, #67 e #69 ocorreram por PR com CI verde. Após #69, Render e Pages publicaram `0b5aea4` e o endereço Pages retornou `GET /api/health` 200 com `status` e `database` iguais a `ok`. Login de uma conta QA descartável via Pages antes de #69 emitiu cookie `Secure`, `HttpOnly`, `SameSite=Lax` e `Path=/api`; a conta e a sessão QA foram apagadas. Em cada promoção, confira o health e a revisão Alembic sem imprimir a URL do banco.

O fluxo de rollback operacional é selecionar no Render o último deploy de API compatível e, se a interface mudou, restaurar no Pages o deploy compatível; registre SHAs e resultados de health. Antes da migration RLS, a ação de rollback do Render reimplantou um deploy anterior **do mesmo commit #67 (`7639d85`)**: ficou Live e o health direto/via Pages retornou 200. Isso exercitou o controle e a recuperação operacional, sem testar troca entre versões de código. O rollback Pages também não foi testado. A ação no Render desativa Auto-Deploy: restaure **After CI Checks Pass** no painel e confira antes da próxima promoção. Migrações já aplicadas não são revertidas automaticamente. **Após `20261014rls`, não selecione #67 como rollback**, pois o código antigo não conhece o novo head Alembic. Se esquema ou dados não forem compatíveis, planeje a correção antes de trocar o tráfego.

O limite de gasto precisa ser conferido nos **painéis e na conta** antes de criar recursos: Render `free` sozinho não impede cobrança de banda de saída ou minutos de build excedentes quando há forma de pagamento; limite do pipeline não cobre toda a banda. A conta Render usada para stage não tinha cartão em 13/10/2026. Segundo a [documentação do Render](https://render.com/docs/free#bandwidth-and-build-pipeline), sem forma de pagamento o excesso de banda suspende os serviços Free e o excesso de minutos interrompe novos builds, em vez de gerar cobrança. Mantenha apenas instâncias Free e não cadastre pagamento sem reavaliar o controle de custo. No Supabase Free, o banco tem limite operacional de 500 MB e pode ficar somente leitura; projetos pouco ativos podem pausar. Render Free pode hibernar após inatividade. A Pages Function consome a cota Free de Workers; esgotá-la pode interromper `/api/*`. Cotas e controles reais estão na [verificação 0018](../../specs/0018-backend-stage-render-supabase/verification.md); nenhum desses controles garante disponibilidade contínua.

O comportamento **local** da preparação inicial foi verificado: Ruff; 149 testes backend com PostgreSQL 17 isolado; lint, 255 testes e build frontend; 43 testes Node; migration no head e health 200 pela API/proxy Compose, 503 sem banco. A PR [#68](https://github.com/SamiaLuvanice/bestprice/pull/68) integrou a migration RLS com CI de **154 testes backend** em PostgreSQL; [#69](https://github.com/SamiaLuvanice/bestprice/pull/69) promoveu `stage` (`0b5aea4`). O CI terminou às 16:42:07 UTC, o deploy Render iniciou às 16:42:09 UTC, ficou Live e aplicou `20261014rls`; Pages publicou a mesma revisão. O projeto Pages [bestprice-stage.pages.dev](https://bestprice-stage.pages.dev) e a API Render Free [bestprice-stage-api.onrender.com](https://bestprice-stage-api.onrender.com) respondem health 200 com banco `ok`, diretamente e pelo proxy. Pausar o Supabase fez a API retornar 503 seguro; Events do Render registrou health check 503, seguido de 502 na borda. O restore recuperou o serviço e o health 200. Antes da migration, a ação de rollback Render reimplantou deploy anterior do mesmo commit #67 e ficou Live com health 200. Os painéis confirmaram Render Hobby sem cartão e pipeline limitado a US$ 0, Cloudflare Workers Free sem forma de pagamento e Supabase Free com spend cap. Stage não inclui o worker periódico e mantém a integração Mercado Livre desabilitada.

## Operação diária

- Subir stack: `docker compose up --build`.
- Parar mantendo dados: `docker compose down`.
- Banco isolado: `docker compose up -d db`.
- Worktree Windows: `./scripts/compose-worktree.ps1 up --build` e `./scripts/compose-worktree.ps1 down`.
- Consultar logs: `docker compose logs -f db backend worker frontend`.
- Publicação: ocorre por tag SemVer na ponta validada de `stage`; não é implantação em cloud.

## Pegadinhas e dívidas

- `depends_on` do frontend apenas ordena inicialização; o backend tem healthcheck HTTP em `/api/health` para iniciar o worker.
- `docker compose down` preserva `db-data`; `down -v` remove o volume e seus dados.
- O backend espera banco healthy e aplica as migrations antes de iniciar. A stack isolada `bestprice0013verify` foi reconstruída: revisão `20261009safe`, health da API e worker aguardando autorização foram conferidos. Pelo proxy Nginx, login retornou 200, URL inválida 400 e anúncio novo sem integração 503. Esses testes não cobriram OAuth real, consulta ao Mercado Livre nem navegação visual; veja [verification.md](../../specs/0013-monitoramento-mercado-livre-brasil/verification.md).
- O frontend de container é uma imagem Nginx; o modo de desenvolvimento usa Vite e proxy próprio.
- Rota da SPA nova sem linha em `frontend/public/_redirects` responde 404 no Cloudflare Pages, embora abra no Vite e no Nginx local; o teste de cruzamento em `src/seo/staticSeo.test.ts` existe para pegar isso antes do merge (spec 0051).
- O primeiro deploy público da API falhou, mas #67 corrigiu o start e #69 aplicou RLS após os checks. Health, proxy, cookie, falha de banco, recuperação e ação de rollback do Render foram conferidos nos limites da [verificação 0018](../../specs/0018-backend-stage-render-supabase/verification.md). Reversão entre versões e rollback Pages não foram testados. DEV e PROD seguem sem implantação configurada.
- Sincronização do GitHub Project depende de `PROJECT_TOKEN`, `PROJECT_OWNER` e `PROJECT_NUMBER`, registrados como configurados em [github-workflow.md](../github-workflow.md#configurar-o-project-permissão-adicional); confirme pela execução do workflow antes de afirmar que um evento chegou ao board.
- O Ready automático da 0014 foi observado no Project real após o merge em `develop`: a V04 registrou a Issue #43 em `Ready` após push da spec `pronta` e novamente após remover o responsável (ver [verification.md](../../specs/0014-project-ready-automatico/verification.md)). Remover a branch não dispara sincronização; o Status é recalculado no próximo evento da Issue.
- Dockerfiles usam versões fixas ou major/minor específicas em imagens base; dependências externas e Actions fixadas precisam de manutenção periódica.

O serviço de API do Compose recebe `AI_GUARDRAIL_POLICY` do ambiente do projeto. A aplicação usa a política padrão quando a variável está ausente. Valores aceitos e respostas de erro estão em [Segurança do assistente](backend.md#segurança-do-assistente).
