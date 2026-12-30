# BestPrice

O BestPrice reúne assistência de compras por conversa, comparação manual de 2–3 produtos e histórico privado de pesquisas por 90 dias, além do monitoramento de publicações do Mercado Livre Brasil. A direção do produto mudou na [spec 0097](specs/0097-ofertas-como-proposta-central/spec.md): a vitrine de ofertas passa a ser central, e o monitoramento será retirado em etapas. Este guia descreve o que está implementado hoje; a visão está no [contexto do produto](docs/product-context.md). A stack é FastAPI, React e PostgreSQL. A IA é opt-in e fica desativada por padrão; a integração real com anúncios de terceiros permanece bloqueada até a validação externa existente.

## Preparar e executar localmente

Pré-requisitos: Python 3.13, uv, Node.js 22, npm e Docker Compose.

1. Copie `.env.example` para `.env` e substitua `POSTGRES_PASSWORD`.
2. Suba o banco com `docker compose up -d db`.
3. Em `backend/`, rode `uv sync --locked --extra dev`. Configure `DATABASE_URL` para o banco local, por exemplo `postgresql://bestprice:SENHA@localhost:5433/bestprice`, e execute `uv run alembic upgrade head`.
4. Ainda em `backend/`, crie uma conta com `uv run python -m app.auth.provision EMAIL`; a senha é solicitada sem eco. Para redefinir a senha de quem a esqueceu, use `uv run python -m app.auth.reset_password EMAIL` depois de confirmar a identidade da pessoa fora do sistema; a nova senha também é pedida sem eco e todas as sessões da conta são encerradas (detalhes, inclusive Stage, em [backend](docs/apps/backend.md)). Inicie a API com `uv run uvicorn app.main:app --reload --port 8000`.
5. Em `frontend/`, rode `npm ci` e `npm run dev`. Abra <http://localhost:5173/login>. O Vite encaminha `/api` para a API local.

`/` é a landing pública, inclusive com sessão válida. O login leva a `/app/ofertas`, a página principal (0098), ou retorna à rota protegida solicitada. A área usa `/app/assistant`, `/app/compare` e `/app/history`; conversas e comparações salvas têm o ID no caminho. O monitoramento saiu do menu e abre pelo endereço `/app/monitoring`, uma página única com indicadores e lista (0063; `/app/monitoring/overview` redireciona para ela), e alertas em `/app/monitoring/alerts`; `/produtos`, `/produtos/:id` e `/alertas` permanecem funcionais. As telas podem ser abertas por URL, recarregadas e percorridas com voltar/avançar. Nginx entrega `index.html` aos caminhos da SPA e mantém `/api/*` no proxy. A revisão 0034 foi verificada localmente, sem promoção ou validação em Stage.

A spec 0027 aplica o redesign aprovado com componentes locais shadcn/ui, Tailwind
CSS v4 e Recharts/shadcn Chart no detalhe. A landing pública em `/` (spec 0050) segue os quadros
do Figma com dados apenas ilustrativos; os CTAs de monitoramento levam ao cadastro ou
ao login e, com sessão, direto a `/app/monitoring`. A conta mantém os dados e
operações da API. O gráfico informa histórico parcial e permite consultar os
valores exatos. Veja o [guia frontend](docs/apps/frontend.md) para componentes,
referências visuais e limites.

Para usar a IA, a pessoa operadora precisa configurar `AI_ENABLED=true` e
`GEMINI_API_KEY` somente no ambiente do backend; o modelo fixado no código é
`gemini-3.5-flash-lite` (issue #393). A busca na web não tem plano gratuito nesse modelo. O padrão de `.env.example` é desativado/chave vazia.
A pesquisa de preços na web no chat (grounding Google Search) exige também
`AI_WEB_SEARCH_ENABLED=true`, desligada por padrão; a análise de comparação nunca pesquisa.
O plano prevê configuração própria em cota gratuita e sem faturamento; o aplicativo
não audita a cobrança da conta Google. Nenhuma chamada real ou avaliação da
qualidade do modelo foi feita nesta entrega. Salvar, editar e recuperar comparações
manuais funciona sem IA. Não há scraping nem leitura dos links informados ou das
fontes devolvidas pela pesquisa na web; a chamada real com grounding não foi validada. Veja limites locais, privacidade e operação no [guia backend](docs/apps/backend.md#assistência-e-pesquisas-privadas--spec-0034).

As pesquisas expiram 90 dias após a criação, sem extensão por edição. A API as
torna inacessíveis no vencimento e tenta removê-las fisicamente a cada hora enquanto
está em execução. Para executar a limpeza manualmente em `backend/`, use
`uv run python -m app.research.cleanup` com o banco configurado; o comando imprime as
pesquisas expiradas e as sessões terminadas removidas. A exclusão se
refere ao banco ativo do BestPrice, sem promessa sobre backups ou registros Google.
Em desenvolvimento isolado, `API_PROXY_TARGET` pode apontar o proxy Vite para outra
API; o padrão continua `http://localhost:8000`.

Também é possível subir a stack com `docker compose up --build`. Nesse modo, o backend aplica Alembic antes de iniciar; o worker espera o backend ficar saudável. Em worktree Windows, use `./scripts/compose-worktree.ps1 up --build` para isolar portas e volume. `docker compose down` preserva os dados. A coleta de ofertas fictícias com n8n é opcional e tem [instruções próprias](automation/n8n/README.md).

O worker usa por padrão uma consulta por publicação a cada 3600 segundos, lote de 20, uma tentativa por vez e pausa de 60 segundos entre ciclos. `.env.example` permite ajustar `MONITOR_CHECK_INTERVAL_SECONDS`, `MONITOR_FRESHNESS_SECONDS`, `MONITOR_BATCH_LIMIT`, `MONITOR_MAX_CONCURRENCY` e `MONITOR_POLL_INTERVAL_SECONDS`. Defina a frequência e a concorrência conforme os limites oficiais da integração depois de validá-la; a [arquitetura](docs/architecture.md#estado-desta-branch) mostra padrões e faixas aceitas.

`GET /api/health` responde 200 quando o banco aceita `SELECT 1`; não testa o esquema nem a API externa. Sem validação oficial para anúncios de terceiros, mantenha `MERCADOLIVRE_THIRD_PARTY_VALIDATED=false`: consultas novas à publicação retornam 503. O formulário aceita links diretos de anúncio e páginas de catálogo que indiquem um único anúncio em `pdp_filters`; o ID de catálogo não é usado como publicação. URLs inválidas, links curtos, buscas, categorias e páginas de catálogo sem seleção ou cuja seleção repete o ID do catálogo recebem 400; vínculo duplicado retorna 409, vínculo interrompido pode ser retomado com 200 e o intervalo mínimo de atualização retorna 429 antes da integração. A interface permite entrar com conta provisionada e navegar pelos dados já existentes.

O código dispõe de armazenamento cifrado e renovação OAuth da conta operadora. Para uma operação autorizada, configure `MERCADOLIVRE_CLIENT_ID`, `MERCADOLIVRE_CLIENT_SECRET`, `MERCADOLIVRE_REDIRECT_URI` e uma chave Fernet única em `MERCADOLIVRE_OAUTH_KEY`, fora do repositório. O callback HTTPS registrado no DevCenter é `https://bestprice-stage-api.onrender.com/api/marketplace/oauth/callback`; use a mesma chave Fernet com segurança no ambiente que inicia o fluxo e no Stage. O app e suas configurações de callback e permissões foram conferidos no DevCenter. Após três tentativas malsucedidas, a quarta autorização em Stage foi concluída e a persistência cifrada foi confirmada; o serviço está Live com health 200. Isso demonstra autorização inicial, não a renovação do refresh token nem a leitura de anúncios. Para iniciar o fluxo, execute `docker compose run --rm backend python -m app.marketplace.authorize_operator` para gerar uma URL oficial com `state` assinado; conclua a autorização na conta operadora, que retorna ao callback Stage e guarda os tokens cifrados no banco Stage. O `uv run python -m app.marketplace.provision` continua disponível para reprovisionar tokens fornecidos manualmente se uma renovação ficar bloqueada após resposta ambígua. Mantenha `MERCADOLIVRE_THIRD_PARTY_VALIDATED=false` até validar a renovação e o acesso permitido.

Para validação operacional, configure três IDs MLB distintos em `MERCADOLIVRE_VALIDATION_PRICE_ITEM_ID`, `MERCADOLIVRE_VALIDATION_NO_PRICE_ITEM_ID` e `MERCADOLIVRE_VALIDATION_UNAVAILABLE_ITEM_ID`, usando apenas anúncios de terceiros autorizados para a conta. Mantenha `MERCADOLIVRE_THIRD_PARTY_VALIDATED=false`. Com banco local saudável e migrado e tokens da conta operadora provisionados, execute `docker compose run --rm backend python -m app.marketplace.validate_live --confirm-live-requests`; a ferramenta faz três consultas somente de leitura (até seis GETs de item/preço e, quando necessário, uma renovação OAuth) e imprime JSON sem títulos, URLs nem tokens. O relatório usa `passed` somente quando os três cenários correspondem e a renovação OAuth foi observada; usa `requires_manual_action` quando faltam IDs válidos ou credenciais OAuth, um anúncio não corresponde ao cenário ou a renovação ainda precisa ser agendada. Falhas reais de consulta permanecem `failed`, mesmo se outro cenário exigir ação manual. Para confirmar renovação, execute quando a credencial provisionada estiver a até cinco minutos do vencimento. Não provoque 429: use os testes simulados para falha e recuperação e siga a cadência informada oficialmente. A sonda não demonstra cadastro/worker ponta a ponta nem ativa o flag. Registre a saída sanitizada e os limites em [verificação 0026](specs/0026-validacao-operacional-mercado-livre/verification.md). Até obter evidência real e operacional, mantenha a integração desligada.

## Design e implementação

O Figma é a ferramenta oficial de UI/UX e a referência visual principal do
BestPrice IA. O fluxo é **Figma → Codex → Implementação → Validação visual**, com
evolução gradual de cada tela e reutilização dos componentes e tokens existentes.
O [guia frontend](docs/apps/frontend.md#fluxo-oficial-de-design--figma) concentra
as convenções de frames desktop/mobile, MCP oficial e referências exportadas.

Paper Bridge foi descontinuada pela spec 0039; o MCP oficial do Paper permanece
configurado para uso eventual quando necessário, mantendo Figma como padrão.
A aplicação e seus testes
visuais continuam independentes dessa integração; histórico e evidências das
specs 0035–0037 permanecem preservados.

## Verificar

Em `backend/`: `uv run ruff check .` e `uv run pytest -q`; `TEST_DATABASE_URL` habilita testes contra PostgreSQL isolado. Em `frontend/`: `npm run lint`, `npm test -- --run` e `npm run build:check` (build seguido das checagens de catálogo fora do `dist/` e de fontes, o mesmo comando do CI; ver o [guia frontend](docs/apps/frontend.md#design-system-2026--spec-0049)); a verificação visual local roda com `npm run test:visual` e não faz parte do CI. Ela reúne snapshots públicos e cenários de rotas/estados em 320/390/768/1280 px, com axe, overflow, alvos de toque, menu aberto e persistência da marca após transições móveis. O esquema claro/escuro é emulado nos snapshots, mas a aplicação permanece clara. `PLAYWRIGHT_BASE_URL` permite outra porta e `PLAYWRIGHT_CHROMIUM_EXECUTABLE_PATH` seleciona um Chromium já instalado. Resultados e limites estão nas verificações das specs [0013](specs/0013-monitoramento-mercado-livre-brasil/verification.md) (API e integração), [0012](specs/0012-area-usuario-monitoramento/verification.md) (área do usuário), [0021](specs/0021-navegacao-por-rotas/verification.md) (navegação por URL), [0025](specs/0025-harness-design-tooling/verification.md) (design tooling e regressão visual), [0027](specs/0027-redesign-figma-shadcn/verification.md) (redesign, componentes e gráfico) e [0029](specs/0029-identidade-bestprice-consistente/verification.md) (marca compartilhada e diagnóstico da logo móvel).

A [verificação 0034](specs/0034-assistencia-compras-bestprice-ai/verification.md) registra os gates finais, a integração local com PostgreSQL real e os limites de IA ainda pendentes.

A [documentação de onboarding](docs/index.md) detalha arquitetura, esquema, módulos e infraestrutura. O processo de contribuição usa spec, plano, implementação, verificação, PR para `develop` e revisão independente. A spec 0019 define releases no GHCR por tag SemVer no SHA validado em `stage`; o fluxo só fica ativo após integrar a mudança e aplicar as configurações externas descritas em [docs/github-workflow.md](docs/github-workflow.md). A publicação não configura implantação em produção.

A política de segurança do assistente usa os padrões da aplicação. Para endurecer uma regra via `AI_GUARDRAIL_POLICY`, consulte [Segurança do assistente](docs/apps/backend.md#segurança-do-assistente).
