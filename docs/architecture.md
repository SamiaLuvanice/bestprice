# Arquitetura

## Referência de design e implementação

O Figma é a referência visual principal de UI/UX. O Codex interpreta os designs e
implementa na stack existente, reutilizando componentes e tokens, seguido de
validação visual. O [guia frontend](apps/frontend.md#fluxo-oficial-de-design--figma)
concentra o procedimento e o fallback por exportações. Essa consulta não é uma
dependência de runtime da SPA, API, worker ou banco.

Paper Bridge foi descontinuada na spec 0039. O pacote e seus gates
exclusivos foram retirados; a arquitetura da aplicação permanece preservada.
O MCP oficial do Paper permanece configurado para uso eventual quando
necessário, sem reativar a Bridge ou substituir o Figma como referência principal.
As specs 0035–0037 mantêm as evidências históricas, e o
[código anterior à retirada](https://github.com/SamiaLuvanice/bestprice/tree/3f230793e6699f16e8443ecad045dc1d13ba3304/tools/paper-bridge)
pode ser consultado no Git. Esses registros não orientam novas automações.

## Estado desta branch

A aplicação combina SPA React, API FastAPI, PostgreSQL 17 e um processo worker. A spec 0034 acrescenta assistência de compras por conversa, comparação manual de 2–3 produtos e histórico privado por 90 dias. O monitoramento usa publicações do Mercado Livre Brasil (MLB) e mantém seu gate externo desligado. A [visão do produto](product-context.md) adota o Mercado Livre Brasil como marketplace exclusivo desta fase, substituindo a premissa Amazon anterior; o acesso real a anúncios de terceiros do Mercado Livre ainda depende de validação externa.

```mermaid
graph LR
  Browser[Navegador React] -->|/api e cookie de sessão| API[FastAPI]
  API --> DB[(PostgreSQL)]
  API -->|IA opt-in| Google["Gemini generateContent e streamGenerateContent"]
  Worker[Worker periódico] --> DB
  API -->|quando autorizado| ML[API oficial Mercado Livre]
  Worker -->|quando autorizado| ML
```

A SPA consome rotas de sessão, dashboard, monitoramentos, histórico, alertas e notificações por `frontend/src/api.ts`. FastAPI isola autenticação, contas e sessões em `app/auth`, consulta externa em `app/marketplace`, regras e persistência em `app/products`, seleção periódica e heartbeat do worker em `app/monitoring`, checagem de prontidão operacional em `app/operations` e pesquisas privadas em `app/research`. Os cursores comuns ficam em `app/pagination.py`. Desde a spec 0101, só `app/main.py` liga o que permanece ao monitoramento (`products`, `monitoring` e `marketplace`), que sai na #535; testes acusam nova dependência no backend e no frontend. O dashboard (`app/products/dashboard.py`) usa um número fixo de consultas limitadas, com filtros, contagens e agregações de preço feitas no PostgreSQL; desde a spec 0066, o feed lê no máximo 20 eventos por vínculo ativo (`JOIN LATERAL`) e mínimo/máximo usam o índice `(product_id, price)` de `price_history`, então o trabalho não cresce com o histórico. O cliente tipado `features/research/api.ts` usa o mesmo cookie e helpers HTTP; respostas da IA são texto não verificado, sem execução de HTML. A única busca externa é o grounding do Gemini no chat (spec 0047), opt-in; o HTML de sugestões do Google é isolado em iframe com sandbox sem scripts. O produto é compartilhado pelo identificador da publicação; cada usuário tem seu vínculo e alerta. A migration Alembic prepara o esquema antes de iniciar a API no Compose.

Na interface, `BrowserRouter` mantém `/` pública mesmo com sessão válida. `/app`
redireciona para `/app/ofertas`, a página principal (0098); Dashboard, assistente, comparador e histórico ficam em
`/app/dashboard`, `/app/assistant`, `/app/compare` e `/app/history`, com IDs nas URLs dos recursos
salvos. `App.tsx` valida a sessão antes da área protegida. `/app/monitoring` abre a
página única de monitoramento (0063), `/app/monitoring/overview` redireciona para ela
e `/app/monitoring/alerts` mostra os alertas; `/produtos`, `/produtos/:id` e `/alertas` continuam funcionais. A API valida
propriedade e expiração em cada operação. O retorno do login aceita apenas caminhos
internos conhecidos; o estado da área é isolado por usuário e desmontado no logout
ou 401, com revalidação ao restaurar uma página pelo histórico. Nginx resolve
caminhos da SPA por `index.html` e reserva `/api/*` ao proxy. A revisão 0034 foi
verificada localmente, sem deploy.

A spec 0040 atualiza a apresentação do Assistente e o shell de `/app/*`.
`RecentConversations` reutiliza `/api/research` com `kind=conversation` e limite
de quatro, com carga e recuperação independentes do chat; a lista revalida após
envio e descarta respostas após desmontagem. O robô é um asset local original.
Na simplificação local da spec 0044, o acesso aos recentes começa recolhido nos
dois tamanhos e reutiliza `useDisclosure`, com foco e rascunho preservados. A
composição e os textos mudam somente no frontend; contrato e dependências ficam
na fronteira existente. Ver [guia frontend](apps/frontend.md#assistente-e-navegação-compartilhada--specs-0040-e-0044).
Sidebar e atalhos móveis oferecem Ofertas, Assistente e Histórico (0098);
dashboard, comparador e monitoramento permanecem acessíveis por suas rotas. Na revisão local
0045, `HistoryPage` lista apenas conversas por `/api/research` com
`kind=conversation`, busca por título e páginas de 20 registros. Cards retomam a
conversa por ID e a exclusão usa a rota existente de conversas; a API e as
comparações salvas permanecem preservadas. O diálogo compartilhado de exclusão
gere foco inicial em Cancelar e retorno ao acionador ou título da página.
No monitoramento interno, `AccountArea`/`AppHeader` em modo `embedded`
compartilham marca e conta do shell; desde a 0063, não há subnavegação e o sino
fica no cabeçalho da página única, ao lado de “Ver alertas”.
Não há mudança de contrato, persistência, dependências ou configuração de IA.
Os testes desta revisão usam a fronteira HTTP controlada; não comprovam teclado
virtual real, backend/banco reais, disponibilidade do fornecedor ou deploy.

A spec 0027 aplica o redesign aprovado às telas públicas e autenticadas usando
Tailwind CSS v4 e componentes shadcn/ui locais em `frontend/src/components/ui/`.
`components.json`, o alias `@/` e `src/lib/utils.ts` mantêm a geração e combinação
das classes; os tokens continuam sendo da identidade BestPrice. A landing (0050, com os textos da 0099) apresenta a descoberta de ofertas e usa só dados ilustrativos;
os CTAs protegidos passam pelo cadastro ou pelo login quando necessário. O detalhe carrega
Recharts e Chart do shadcn sob demanda, desenha apenas histórico já carregado e
oferece tooltip decimal exato e tabela textual. Na 0027, nenhuma regra monetária,
rota HTTP ou persistência foi alterada. A [verificação da 0027](../specs/0027-redesign-figma-shadcn/verification.md)
registra os gates locais e a referência SVG usada quando o conector Figma falhou;
implantação dessa mudança ainda não foi verificada.

A spec 0049 leva os tokens do design system 2026 do Figma para `frontend/src/styles.css`
(contrato no snapshot `designsystem/tokens/figma-variables-2026-11.json`), completa a
biblioteca em `components/ui/` e acrescenta duas dependências de frontend: `sonner`
(componente de avisos da biblioteca, hoje exibido só no catálogo) e `@fontsource/geist-mono` (fonte de dados empacotada no próprio build, licença
OFL em `designsystem/licenses/`, sem serviço externo de fontes). O catálogo
`/dev/design-system` existe só no servidor de desenvolvimento. Não há mudança de API,
persistência ou backend; detalhes em [frontend.md](apps/frontend.md#design-system-2026--spec-0049).

Uma URL MLB e os vínculos já persistidos são resolvidos antes de construir o cliente externo. URL inválida ou de formato não suportado, duplicação, retomada, `Retry-After` vigente, backoff, intervalo mínimo e `not_found` recente são decididos localmente, tanto no cadastro quanto na atualização; só uma consulta necessária à publicação exige a integração. Cada consulta é serializada por publicação com trava advisory PostgreSQL em conexão própria, e a transação de leitura é confirmada antes da chamada HTTP externa. O cliente real requer `MERCADOLIVRE_THIRD_PARTY_VALIDATED=true`, variáveis OAuth configuradas e a conta operadora provisionada no banco. A configuração padrão mantém consultas externas inativas. O fluxo `authorize_operator` cria uma URL oficial com `state` assinado e prazo curto; o callback valida o estado e o redirect URI exato, troca o código e grava tokens cifrados. Em Stage, o callback público pertence à API Render e grava no banco Stage; sua rota só fica disponível após promoção/deploy, e o DevCenter deve registrar o mesmo HTTPS. Access e refresh tokens são cifrados com a chave do ambiente; API e worker usam o mesmo registro e serializam a renovação por trava PostgreSQL. Resposta ambígua de refresh bloqueia nova tentativa até reprovisionamento, e 429 adia nova tentativa conforme `Retry-After`. A autorização inicial e a persistência cifrada foram comprovadas na evidência Stage; renovação real e acesso a anúncios de terceiros continuam pendentes. O cliente aceita apenas um preço comparável entre usuários: preço restrito a comprador, variações com preços divergentes ou preço de variação diferente do `amount`/`regular_amount` resultam em `unsupported_price_context` sem gravar preço (regras em [backend.md](apps/backend.md)). Falhas de consulta, inclusive na obtenção do token OAuth, registram a tentativa sem apagar o preço anterior. O worker verifica a configuração ao iniciar cada ciclo e consulta apenas produtos com vínculo ativo e horário vencido; pula a publicação já em consulta e isola exceções inesperadas de cada publicação, registrando a falha sem interromper o ciclo nem sobrescrever um sucesso mais recente. O lote e a concorrência têm limites configuráveis; publicações diferentes em paralelo usam sessões de banco independentes. Sucesso agenda nova consulta pela cadência configurada; erro temporário preserva a última observação e agenda backoff exponencial com jitter de 20%, respeitando `Retry-After`. Após `not_found`, uma falha transitória mantém esse estado e o intervalo mínimo de 24 horas; uma nova confirmação de `not_found` zera os contadores de falha. A janela configurada de frescor determina reuso do preço, o campo `stale` e a elegibilidade do preço para alertas; preço vencido deixa a condição `unknown` e não gera notificação.

| Configuração | Uso |
|---|---|
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Banco Compose |
| `DATABASE_URL` ou `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_PORT` | Conexão API, worker e Alembic |
| `BACKEND_PORT`, `FRONTEND_PORT`, `DB_PORT` | Portas locais do Compose |
| `MERCADOLIVRE_THIRD_PARTY_VALIDATED` | Liberação explícita após validar acesso a terceiros; padrão `false` |
| `MERCADOLIVRE_CLIENT_ID`, `MERCADOLIVRE_CLIENT_SECRET`, `MERCADOLIVRE_OAUTH_KEY` | Cliente OAuth e chave Fernet da conta operadora; segredos somente no ambiente |
| `MERCADOLIVRE_REDIRECT_URI` | Redirect URI HTTPS registrado no DevCenter; em Stage aponta ao callback Render |
| `MERCADOLIVRE_VALIDATION_PRICE_ITEM_ID`, `MERCADOLIVRE_VALIDATION_NO_PRICE_ITEM_ID`, `MERCADOLIVRE_VALIDATION_UNAVAILABLE_ITEM_ID` | IDs MLB distintos e autorizados para a sonda manual somente de leitura; vazios por padrão |
| `APP_ENV` | Cookie Secure quando igual a `stage` ou `production` |
| `API_ORIGIN` | Origem HTTPS da API Render usada apenas pela Pages Function de stage; não é segredo nem entra na SPA |
| `VITE_API_ORIGIN` | Variável de build do Cloudflare Pages com o mesmo valor de `API_ORIGIN`; entra no bundle para o navegador acordar a API diretamente (spec 0062). Ausente ou inválida, o despertar é no-op |
| `SIGNUP_ENABLED`, `SIGNUP_RATE_LIMIT_ATTEMPTS`, `SIGNUP_RATE_LIMIT_WINDOW_MINUTES` | Cadastro self-service (spec 0048); padrões `false`, 5 tentativas e 60 minutos por origem |
| `LOGIN_RATE_LIMIT_ACCOUNT_ATTEMPTS`, `LOGIN_RATE_LIMIT_SOURCE_ATTEMPTS`, `LOGIN_RATE_LIMIT_WINDOW_MINUTES` | Limite de falhas de login (spec 0057); padrões 10 por origem + e-mail, 50 por origem e 15 minutos |
| `SIGNUP_SOURCE_HASH_SECRET` | Chave do HMAC da origem em `signup_attempts` e da origem e do e-mail em `login_failures`; obrigatória com o cadastro ligado e sempre em stage/production (localmente, vazia gera um segredo aleatório por processo) |
| `TRUSTED_PROXY_SECRET` (Render) e `API_PROXY_SECRET` (Pages) | Mesmo segredo, distinto do anterior, que autentica a origem do visitante enviada pela Pages Function; obrigatório em stage/production mesmo com o cadastro desligado (spec 0057) |
| `MONITOR_CHECK_INTERVAL_SECONDS`, `MONITOR_FRESHNESS_SECONDS` | Cadência após sucesso e janela de frescor, ambas com padrão de 3600 segundos e faixa de 60 a 86400 |
| `MONITOR_BATCH_LIMIT`, `MONITOR_MAX_CONCURRENCY` | Publicações por ciclo (padrão 20, faixa 1 a 100) e tentativas paralelas (padrão 1, faixa 1 a 16) |
| `MONITOR_POLL_INTERVAL_SECONDS` | Pausa entre ciclos (padrão 60 segundos, faixa 1 a 3600) |
| `OPS_WORKER_MAX_AGE_SECONDS`, `OPS_MAX_CHECK_DELAY_SECONDS`, `OPS_MAX_CONSECUTIVE_FAILURES` | Sem efeito no código atual desde a spec 0101. Limiares da checagem de prontidão anterior (spec 0067), que Stage executa até a próxima promoção: idade máxima do último ciclo do worker (padrão 900, faixa 60 a 86400), atraso máximo de consulta vencida (padrão 7200, faixa 60 a 604800) e falhas consecutivas (padrão 3, faixa 1 a 100); valor inválido encerra a checagem com código 2 |
| `AI_ENABLED`, `GEMINI_API_KEY` | Opt-in e chave Google somente backend; padrões `false` e vazio, modelo fixo `gemini-3.5-flash-lite` (issue #393; antes `gemini-2.5-flash-lite`, spec 0047) |
| `AI_WEB_SEARCH_ENABLED` | Pesquisa na web (grounding Google Search) no chat livre; padrão `false`, só vale com a IA disponível |
| `DISCOVERY_ENABLED`, `DISCOVERY_SERVICE_TOKEN` | Entrada interna de lotes de ofertas (spec 0086); padrão `false`; com ela ligada, o token de serviço (≥ 32 caracteres, somente no ambiente) é obrigatório |
| `DISCOVERY_SYNTHETIC_ENABLED` | Aceita a origem fictícia `synthetic`; padrão `false`, e nunca em `stage` ou `production` |
| `DISCOVERY_RATE_LIMIT_PER_MINUTE`, `DISCOVERY_RETENTION_DAYS` | Pedidos por minuto (padrão 30, faixa 1 a 1000) e retenção das ofertas e execuções (padrão 7 dias, faixa 1 a 365) |
| `DISCOVERY_SYNTHETIC_DIR` | Pasta dos lotes fictícios lidos pelas execuções (spec 0087); definida só no Compose local |
| `API_PROXY_TARGET` | Destino do proxy Vite em desenvolvimento; padrão `http://localhost:8000` |
| `TEST_DATABASE_URL` | Banco isolado dos testes de integração |

O módulo `app/research` separa rotas, schemas, serviço, repositório, serialização,
configuração e adapter Google. As seis tabelas novas são privadas e não compartilham
produtos com o monitoramento. Dinheiro original da comparação fica em tabela filha,
`NUMERIC(18,2)` nullable/`Decimal`; JSON guarda apenas análise e snapshots REST.
Reserva de idempotência e cotas usa transação curta PostgreSQL, liberada antes do
HTTP. O contexto é capturado sob trava; conclusão revalida expiração, exclusão e
versão antes de salvar. O lifespan da API agenda limpeza horária em thread, sem
bloquear startup/health; pesquisas vencidas já são negadas pelas consultas.
Veja [banco](database.md) e [backend](apps/backend.md#assistência-e-pesquisas-privadas--spec-0034).

O adapter usa host Google fixo, timeout de 25 s e nenhum redirect. Pela spec 0047,
o chat livre pode enviar a ferramenta nativa `google_search` do Gemini quando
`AI_WEB_SEARCH_ENABLED=true`. O backend verifica título, URL e sugestões sem acessar os
links. Uma falha recuperável permite uma segunda chamada sem busca se restarem pelo
menos 5 s do orçamento de 50 s. Bloqueios de segurança encerram a tentativa. A análise
de comparação continua sem busca e sem repetição automática. No Nginx local, o prazo
de leitura é de 60 s para chat e análise e de 5 s para as demais rotas da API.

O chat usa `POST /api/ai/chat/stream` (0068) com SSE, sem buffering ou gzip no Nginx.
O navegador lê a resposta por `fetch`. Uma thread com sessão própria gera e salva
mesmo que a conexão caia. A rota libera a conexão de autenticação antes de transmitir
e cada processo admite até oito gerações em stream. O servidor verifica a entrada
antes de reservar cota e a geração completa antes de salvar e emitir texto (0078).
O chat JSON, o SSE e a análise de comparações usam a mesma regra de saída para
distinguir a confirmação de estoque da confirmação de preço e verificar se cada
valor tem aviso ([0081](../specs/0081-avisos-de-preco/spec.md)). Se a regra bloquear
a resposta, o SSE envia `error` sem emitir nenhum `delta` de texto.

A [0079](../specs/0079-sse-resiliente-com-progresso/spec.md) acrescenta `progress`
aos eventos `reset`, `delta`, `done` e `error`. A interface exibe etapas até receber
a confirmação final. Se a transmissão cair, consulta a tentativa original por
`GET /api/ai/chat/requests/{request_id}` dentro de 90 s desde o envio. Essa leitura
privada usa o resultado armazenado no PostgreSQL e não chama o modelo nem consome
nova cota. Detalhes em
[backend](apps/backend.md#resposta-do-chat-em-stream--spec-0068) e
[frontend](apps/frontend.md#resposta-do-assistente-em-stream--spec-0068). Sem opt-in e chave, geração retorna indisponibilidade;
comparações e pesquisas salvas continuam acessíveis. A configuração gratuita e a
qualidade do modelo real permanecem pendentes; o app não audita billing Google.

No chat (JSON ou SSE) e na análise de comparações, o backend verifica o contexto antes de reservar cota ou chamar o Gemini. Uma credencial reconhecida em qualquer trecho, inclusive no histórico recuperado do PostgreSQL, bloqueia a solicitação inteira. A [regra de entrada da spec 0080](apps/backend.md#segurança-do-assistente) distingue a mensagem atual do histórico para orientar a recuperação.

Na análise de comparações, o backend também ordena os preços e converte massas e volumes antes de chamar o Gemini, sem mudar o contrato da API ([0092](apps/backend.md#fatos-calculados-na-comparação--spec-0092)).

A spec 0048 acrescenta o cadastro self-service em `app/auth`, desligado por padrão.
A SPA consulta `GET /api/auth/signup` para mostrar “Criar conta” e a rota
`/cadastro`; `POST /api/auth/signup` cria a conta e a sessão na mesma transação, com
a regra única de `app/auth/accounts.py` (também usada pela CLI e espelhada em
`frontend/src/auth/accountRules.ts`). Antes de validar, a API registra a tentativa
em `signup_attempts`, num limite por origem persistido no PostgreSQL com trava
advisory. Em stage, a origem é o `cf-connecting-ip` que a Pages Function assina com
um segredo compartilhado; sem o segredo, a API usa o peer da conexão e nunca confia
em `X-Forwarded-For`. Só o HMAC da origem é gravado, e a limpeza horária da API
remove as tentativas vencidas. Detalhes em [backend](apps/backend.md#cadastro-self-service--spec-0048)
e operação de Stage em [infraestrutura](apps/infraestrutura.md#cadastro-self-service-em-stage--spec-0048).

A spec 0057 limita falhas de login com a mesma origem confiável: duas contagens em
`login_failures` (origem + e-mail e só origem), com trava advisory por origem e uma
reserva de falha confirmada antes da verificação de senha, desfeita no sucesso. Acima
do limite, `POST /api/auth/login` responde 429 `login_rate_limited` com `Retry-After`
antes de qualquer outra checagem, e a SPA mostra a espera em minutos. Como o login está
sempre ligado, a API não inicia em stage/production sem os dois segredos. Detalhes em
[backend](apps/backend.md#limite-de-tentativas-de-login--spec-0057) e pré-condição de
Stage em [infraestrutura](apps/infraestrutura.md#limite-de-tentativas-de-login-em-stage--spec-0057).

A spec 0082 grava senhas de conta com bcrypt em `app/auth/security.py`: pré-hash
SHA-256 da senha em UTF-8 e depois `bcrypt` com `rounds=12` (dependência `bcrypt` no
backend). Cadastro, provisionamento e redefinição pela operação usam o mesmo caminho;
limites 12–1024 e o contrato HTTP não mudam. Hashes no formato anterior (`scrypt$…`)
não autenticam e não há migração automática — em ambiente de teste, recriar ou
redefinir a senha. Detalhes em
[backend](apps/backend.md#cadastro-self-service--spec-0048).

A spec 0060 dá à sessão duração por uso: ela termina após 24 horas sem requisição
autenticada ou 7 dias após o login, o que vier primeiro. As regras ficam em
`app/auth/sessions.py`; `current_user` usa o relógio injetado e, quando o novo término
ganharia pelo menos 1 hora, grava a renovação em `user_sessions` por um `UPDATE`
condicionado e a confirma antes da rota. O middleware HTTP `renewed_session_cookie`,
registrado em `app/main.py`, reenvia o mesmo token com o novo `Max-Age` em qualquer
resposta, inclusive erro; numa exceção não tratada (500) o cookie não é reenviado e só
fica mais curto. O token não rotaciona. O ciclo de limpeza da API (`app/research/cleanup.py`)
também apaga as sessões terminadas. Detalhes em [backend](apps/backend.md) e esquema em
[banco](database.md).

A spec 0086 acrescenta `app/discovery`, a entrada interna de lotes de ofertas de terceiros: `POST /api/internal/discovery/v1/batches`, desligada por padrão (`DISCOVERY_ENABLED=false`). Quem chama é um serviço, não a SPA nem uma pessoa: a autorização é um Bearer comparado ao `DISCOVERY_SERVICE_TOKEN`, a sessão de usuário não vale, e os erros usam o corpo plano `{code, field, message}` do contrato da 0084. Um limite de 30 pedidos por minuto (janela deslizante no PostgreSQL, com trava advisory) e um corpo de até 262144 bytes e 100 itens protegem a rota. Cada lote é gravado numa única transação, serializado por um lock consultivo de escrita, e é idempotente por `(source, run_id)` com hash do conteúdo. A série comparável guarda só os preços novos (`first` e `changed`), separando a última consulta da última mudança. Cinco tabelas `discovery_*` ficam sem relação com o domínio pessoal (`users`, `tracked_products`), e a limpeza horária existente (`purge_database`) apaga o que passa da retenção de 7 dias. A origem `synthetic` só é aceita fora de stage e production. A interface veio na spec 0090; a fonte real (#469) ainda não existe; o worker de monitoramento e o fluxo do Mercado Livre não mudam. Detalhes em [backend](apps/backend.md#ingestão-de-lotes-de-ofertas--spec-0086) e [banco](database.md).

A spec 0088 calcula quedas e mínimos observados na leitura, sem tabela nova, rota nem IA. A comparação fica dentro da mesma oferta (publicação, vendedor e variante) e depende de a fonte autorizar histórico. A spec 0089 o expõe a quem tem sessão em `GET /api/discovery/v1/offers` e `/offers/{id}`, com paginação por cursor, só leitura e uma fonte definida pelo ambiente. Em stage e production nenhuma fonte está liberada, então a resposta é `503 disabled`.

A spec 0091 acrescenta os favoritos privados em `/api/discovery/v1/favorites`. Um favorito é só a ligação entre a conta da sessão e uma oferta (`offer_favorites`): não cria acompanhamento, alerta, aviso nem coleta. Os dados vêm da oferta a cada leitura: quando ela vence, saem preço, avaliação e endereço; quando é apagada ou perde a fonte liberada, não sobra nenhum. A referência fica até a pessoa removê-la.

A spec 0087 acrescenta as execuções da descoberta: o n8n, serviço opcional do Compose local (perfil `n8n`), pede a coleta de uma janela de uma hora e acompanha o andamento. A API lê a fonte, calcula e grava em tarefa de fundo, com prazo renovável para permitir a retomada. O n8n não recebe credencial do PostgreSQL e é o único agendador da descoberta; o worker continua responsável só pelo monitoramento. Operação em [automation/n8n](../automation/n8n/README.md).

O Compose inicia DB, executa Alembic no backend, aguarda seu health check e inicia worker e frontend. A spec 0018 configura outra topologia: navegador → Cloudflare Pages/Function em `/api/*` → API Render → PostgreSQL Supabase exclusivo de stage. O Blueprint chama um script que executa Alembic antes de Uvicorn e usa `/api/health` como health check. O proxy mantém as chamadas e o cookie na origem da interface. Após a promoção #69, API e proxy públicos responderam health 200 com banco `ok`; login via Pages emitiu cookie `Secure` e `HttpOnly`. A migration `20261014rls` protege as dez tabelas `public` do Supabase de stage sem políticas de acesso direto. Uma pausa controlada do banco fez a API retornar 503; Events do Render registrou health check 503, seguido de 502 na borda. O restore recuperou o serviço. O Render gratuito não executa o worker contínuo; pela spec 0067, o workflow agendado `stage-monitoring-worker.yml` roda um ciclo único (`python -m app.monitoring.worker --once`) contra o banco Stage a cada 30 minutos, e `stage-operational-alerts.yml` combina o health público com a checagem de prontidão para abrir ou fechar uma Issue `ops-alert`. Esses agendamentos só têm efeito depois da promoção da spec para `stage`; a execução em stage ainda não foi registrada (ver [runbook](apps/infraestrutura.md#prontidão-e-alertas-operacionais--spec-0067)). GitHub Actions valida o código e publica imagens após o fluxo de release. Consulte os guias de [backend](apps/backend.md), [frontend](apps/frontend.md), [banco](database.md) e [infraestrutura](apps/infraestrutura.md).
