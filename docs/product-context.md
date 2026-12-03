# BestPrice — contexto e direção do produto

Este documento registra a visão fornecida pelo responsável pelo produto em 07/10/2026, atualizada pelas decisões das specs [0013](../specs/0013-monitoramento-mercado-livre-brasil/spec.md), [0034](../specs/0034-assistencia-compras-bestprice-ai/spec.md) e [0047](../specs/0047-chat-pesquisa-precos-web-gemini/spec.md). É a referência de produto para futuras specs; distingue requisitos pretendidos da implementação local identificada abaixo. O estado executável está em [arquitetura](architecture.md) e nos guias dos módulos.

> **Mudança de marketplace.** A versão original deste contexto tinha a Amazon como fonte, com ASIN e uma abstração conceitual `AmazonProvider`; nenhuma integração Amazon chegou a ser implementada. A spec 0013 tornou o **Mercado Livre Brasil (MLB)** o marketplace exclusivo desta fase, consultado somente pela API oficial com autorização da conta operadora do BestPrice. As referências à Amazon abaixo foram substituídas; a premissa anterior permanece rastreável na spec 0013 e no histórico Git.

## Proposta de valor

**O usuário cola o link de um anúncio do Mercado Livre uma única vez e o BestPrice passa a acompanhar automaticamente seu preço e suas alterações.**

BestPrice é uma aplicação web destinada a usuários reais e a operação em produção. Simplicidade, segurança, confiabilidade e manutenção orientam sua evolução. O usuário não precisa preencher nome, imagem, preço, ID da publicação (`MLB…`) ou outros dados que a integração deve obter automaticamente.

## Assistência de compras — decisão da spec 0034

A evolução aprovada acrescenta uma entrada por necessidade: a pessoa conversa
sobre uso, prioridades e orçamento, compara manualmente 2–3 produtos e retoma
pesquisas privadas por até 90 dias desde a criação. A assistência complementa o
monitoramento. Os dados manuais de comparação não são ofertas verificadas nem
produtos monitorados; os links são referências, sem leitura automática de páginas.
A entrada por URL continua sendo a experiência de acompanhamento automático.

A implementação local tem dashboard, assistente textual, comparador e histórico,
com contas provisionadas por comando ou criadas pelo cadastro self-service da spec
0048, que fica desligado por padrão até a integração do Mercado Livre funcionar.
Salvar e editar comparação independe da IA; analisar ou conversar exige configuração explícita. A IA fica desativada por padrão. O plano
fixa cota gratuita, sem fallback pago e com limites locais; não comprova a
configuração de cobrança da conta operadora. A 0034 escolheu `gemini-3.5-flash-lite`;
a spec 0047 trocou o modelo de todo o Assistente (chat e comparação) para
`gemini-2.5-flash-lite`, descrito abaixo. Em 03/12/2026 o Google restringiu os modelos 2.5 a quem já
os usava, e o Assistente voltou a `gemini-3.5-flash-lite` (issue #393). Não há scraping, leitura automática de
páginas, comparação automática de lojas ou nova fonte de marketplace.

### Pesquisa de preços na web no chat — spec 0047

A [spec 0047](../specs/0047-chat-pesquisa-precos-web-gemini/spec.md) reverte
parcialmente a exclusão de "pesquisa web autônoma" da 0034, apenas no chat livre.
Quando a pergunta pede preços ou ofertas atuais, o modelo pode usar o grounding
com Google Search do próprio Gemini e responder citando as fontes. O modelo decide
quando pesquisar; resposta sem busca continua válida. A resposta com busca mostra
fontes, sugestões de pesquisa do Google, momento da consulta e o rótulo
**não verificado**. Preços da web são referência: não criam monitoramento, produto
monitorado ou alerta, e o chat não elege vencedor sem evidência. A análise de
comparação continua sem busca.

A escolha de `gemini-2.5-flash-lite` segue a documentação oficial consultada em
04/11/2026: o grounding não tem free tier no `gemini-3.5-flash-lite`, enquanto o
2.5 Flash-Lite oferece cota gratuita compartilhada com o Flash. Desde a issue #393 o modelo é
`gemini-3.5-flash-lite`, cuja busca não tem free tier (há 5.000 buscas gratuitas por mês só
no plano pago): no plano gratuito, mantenha a busca desligada; se ligada, o fallback sem busca
responde e avisa. A busca só funciona
com `AI_ENABLED=true`, chave configurada e `AI_WEB_SEARCH_ENABLED=true` explícito;
sem cota ou com falha da busca, o chat tenta uma vez sem busca e avisa que a
pesquisa na web está indisponível, sem fallback pago. Com a busca ativa, o aviso
antes do envio acrescenta que a pergunta pode ser pesquisada pelo Google e que o
fornecedor guarda pergunta e resposta por 30 dias. Fontes e sugestões ficam com a
mensagem e seguem a retenção de 90 dias da conversa.

A implementação local foi validada com o Gemini simulado na fronteira HTTP. A
chamada real com grounding no free tier da conta operadora, o HTML real das
sugestões e a qualidade em português do novo modelo continuam pendentes; a spec
permanece `pronta`, sem integração, CI ou deploy presumidos.

Na implementação local da [spec 0040](../specs/0040-assistente-ia-com-robo/spec.md),
o Assistente passa a apresentar o robô original e até quatro conversas recentes
obtidas da API existente. O shell interno acompanha o Figma atual com Assistente,
Histórico e Monitoramento; a saída de dashboard e comparador dessa navegação não
remove suas páginas, dados ou APIs. Chat, retenção, privacidade e disponibilidade
da IA conservam as regras acima. Essa entrega de frontend tem validação local
controlada e ainda não comprova integração ou publicação em ambiente externo.

A [spec 0044](../specs/0044-assistente-com-menos-sobrecarga/spec.md) simplifica a
apresentação local do Assistente conforme os cortes aprovados no Figma, aplicados
ao desktop e ao mobile: pergunta direta, um exemplo no campo, robô compacto e
recentes recolhidos. O aviso essencial permanece junto ao envio e o contador de
caracteres aparece perto do limite. Isso reduz o texto inicial sem alterar chat,
política de dados, limites ou disponibilidade. A validação é local e controlada;
a spec permanece pronta, com publicação e integração pendentes.

A implementação local da [spec 0045](../specs/0045-historico-conversas-conforme-figma/spec.md)
concentra o histórico nas conversas: busca por título, cards para continuar,
paginação e exclusão confirmada também no mobile. Datas vêm dos dados reais e o
prazo de 90 dias continua informado. Comparações já salvas, suas rotas e APIs não
foram removidas. A validação desta revisão usa API controlada e exportações Figma
identificadas de 31/10/2026; não comprova edições remotas posteriores nem deploy.

Respostas da IA devem ser identificadas como não verificadas, reconhecer lacunas
e preservar a decisão da pessoa. Antes do envio, a interface informa processamento
pelo Google, possível uso do conteúdo na modalidade gratuita e orienta não inserir
dados pessoais ou confidenciais. Exclusão manual remove conteúdo do banco ativo;
a expiração nega acesso ao completar 90 dias e a limpeza física roda a cada hora
com a API em execução. Editar não renova o prazo. Essa política não promete apagar
backups ou registros do fornecedor.

A revisão e a QA locais da 0034 usam geração controlada na fronteira externa.
Configuração gratuita real e avaliação do modelo em português (AC10/AC15/AC19) continuam pendentes;
a spec permanece `pronta`, sem inferência de integração, CI ou deploy.

## Experiência principal de monitoramento

1. O usuário copia o link do anúncio no Mercado Livre, cola no BestPrice e clica em **Monitorar preço**.
2. O backend valida a URL localmente, sem requisitá-la, e extrai o ID da publicação MLB.
3. O cliente oficial do Mercado Livre, isolado em `backend/app/marketplace/`, obtém título, imagem, preço, moeda, disponibilidade e URL canônica pela API oficial, retornando dados normalizados.
4. A aplicação localiza ou cadastra o produto, cria o vínculo de monitoramento do usuário e registra o estado inicial e o primeiro preço conhecido, quando disponível.
5. Consultas periódicas atualizam o estado compartilhado, registram alterações relevantes e avaliam alertas.
6. O usuário acompanha produtos, histórico e notificações pelo BestPrice.

URLs inválidas, produto inexistente e fonte indisponível devem gerar estados compreensíveis e recuperáveis. Preço ausente não significa preço zero. A política para iniciar um monitoramento sem preço ou durante falha temporária será definida na spec correspondente, preservando o fluxo de entrada apenas por URL.

## Identidade e integração

A URL é uma entrada; o ID da **publicação** MLB (por exemplo, `MLB123456789`) é o identificador externo, não um produto universal. URLs equivalentes da mesma publicação não devem criar duplicatas, e anúncios diferentes não são agrupados por nome ou modelo. O contexto de preço é fixo: site MLB, moeda BRL, canal marketplace e preço de uma unidade, sem frete, cupom ou benefício pessoal.

Toda obtenção de dados do Mercado Livre passa pelo cliente oficial isolado em `backend/app/marketplace/`, com destinos HTTP fixos e retorno normalizado. Não há provider genérico multi-marketplace nem scraping. A autorização é OAuth de uma conta operadora do BestPrice, mantida no backend; usuários não autorizam contas próprias. Autorizar a conta não comprova acesso a anúncios de terceiros: essa validação externa continua pendente, e sem ela o cadastro operacional fica bloqueado.

A resolução de URLs e redirecionamentos precisa validar destinos permitidos e impedir acesso a redes internas (SSRF). Credenciais da integração permanecem no backend. Timeouts, rate limits, respostas inválidas, indisponibilidade e remoção de produtos devem ter tratamento explícito, sem transformar falhas de consulta em mudanças de preço ou disponibilidade.

## Monitoramento automático

Um agendador seleciona produtos pendentes, consulta o cliente oficial, compara o estado recebido, persiste alterações e avalia alertas. A frequência será configurável e compatível com os limites da fonte. O processamento precisa controlar concorrência, repetição de tarefas e falhas parciais.

O produto é compartilhado: quando vários usuários acompanham o mesmo produto, uma consulta deve alimentar todos os respectivos monitoramentos. Evitar consultas externas concorrentes ou duplicadas e duplicação de vínculos por requisições repetidas. A estratégia de coordenação, retentativas e recuperação será especificada antes da implementação; não se pressupõe uma tecnologia de fila ou scheduler.

## Histórico e métricas

Registrar o primeiro preço conhecido e mudanças relevantes, evitando amostras históricas redundantes quando o estado não mudar. Manter histórico de disponibilidade quando houver transições relevantes.

- `last_checked_at`: instante da última consulta; a spec deve explicitar se representa tentativa ou sucesso e como registrar o outro caso.
- `price_changed_at`: instante da última mudança de preço conhecida; uma consulta sem mudança não o altera.
- Apresentar preço atual, anterior, mínimo, máximo, médio, diferença absoluta, variação percentual, última alteração e última consulta.
- Usar `Decimal`/`NUMERIC` para dinheiro, com moeda explícita, e instantes UTC; formatar na interface no fuso do usuário.

Antes de implementar métricas, definir janela e base de comparação, comportamento sem histórico ou preço anterior válido e cálculo de média. Um histórico por alterações não equivale a amostras periódicas: média dos registros e média ponderada pelo tempo respondem a perguntas diferentes. Evitar comparação entre moedas ou ofertas de escopos diferentes.

## Alertas e notificações

O usuário poderá definir um preço desejado. Quando houver preço válido e comparável e `current_price <= target_price`, o sistema deverá gerar uma notificação. Queda significativa de preço e retorno à disponibilidade também são possibilidades de evolução.

As specs deverão definir canais, significado de queda significativa, reativação do alerta, frequência e prevenção de notificações repetidas enquanto a condição permanecer verdadeira. Monitoramentos, alertas e notificações pertencem ao usuário e exigem autorização em toda operação.

## Dashboard e página do produto

O dashboard deverá permitir leitura rápida dos produtos acompanhados. Indicadores possíveis: total monitorado, reduções de preço, alertas ativos, alvos atingidos, maior queda recente e atualizações recentes. Cada produto poderá mostrar imagem, nome, preço atual e anterior, variação percentual, mínimo registrado, disponibilidade e última atualização.

A página do produto deverá apresentar imagem, nome, preço atual e anterior, mínimo, máximo, média, disponibilidade, última atualização e link para o anúncio no Mercado Livre. Deverá incluir gráfico de histórico com filtros de 7 dias, 30 dias, 3 meses, 6 meses, 1 ano e todo o período. Diferenciar última consulta e última alteração, incluindo estados sem dados, dados desatualizados, carregamento e erro. Responsividade e acessibilidade fazem parte dos critérios de aceite.

## Modelo conceitual inicial

| Entidade | Responsabilidade pretendida |
|---|---|
| `User` | Identidade e acesso |
| `Product` | Identidade externa e estado compartilhado do produto |
| `TrackedProduct` | Vínculo entre usuário e produto monitorado |
| `PriceHistory` | Primeiro preço conhecido e alterações de preço |
| `AvailabilityHistory` | Alterações relevantes de disponibilidade |
| `PriceAlert` | Condição de preço desejado do usuário |
| `Notification` | Registro da comunicação de um evento ao usuário |

Este é um modelo conceitual, não um esquema aprovado. Relacionamentos, chaves, constraints, índices, retenção, exclusão e transações serão definidos nas specs e migrations. Consulte o [estado atual do banco](database.md).

## Arquitetura e stack pretendidas

Começar como monólito modular. Fluxo conceitual: React/Vite → API REST FastAPI → serviços de aplicação e domínio → repositórios → PostgreSQL. Serviços de aplicação utilizam o cliente oficial do Mercado Livre em `backend/app/marketplace/` para dados externos. Rotas validam entrada e traduzem respostas HTTP; regras de negócio permanecem testáveis fora delas. Criar módulos conforme necessidades reais, sem camadas vazias ou microserviços prematuros.

| Área | Direção | Situação na branch da spec 0013 |
|---|---|---|
| Frontend | React, Vite, TypeScript, React Router; componentes e gráficos a definir | React/Vite/TypeScript presentes; sem router ou bibliotecas de componentes/gráficos |
| Backend | Python 3.13, FastAPI, Pydantic, SQLAlchemy, Alembic, HTTPX e autenticação JWT | FastAPI/Pydantic, SQLAlchemy, Alembic e HTTPX (cliente oficial do Mercado Livre); sessão por cookie HttpOnly com token opaco, não JWT |
| Banco | PostgreSQL | Tabelas de domínio por migrations Alembic; ver [banco](database.md) |
| Infraestrutura | Docker, Compose, Git, GitHub, Actions e CI/CD | Stack local, CI e workflow de publicação de imagens/release; stage externo configurado pela spec 0018, sem destino DEV/PROD |

A tabela acima preserva o recorte histórico da spec 0013. Na implementação da
0027, o frontend já usa React Router, shadcn/ui com Tailwind CSS v4 e Recharts/shadcn
Chart. O gráfico representa o histórico carregado; filtros temporais e demais
métricas pretendidas neste contexto continuam dependendo de specs próprias.

Não instalar dependências apenas para antecipar essa lista. Introduzi-las nas specs que justificarem seu uso, mantendo os padrões existentes e contratos compatíveis entre frontend e backend.

## Ambientes e entrega

O destino é operar com **LOCAL, DEV, STAGE e PROD**, com configurações independentes para banco, secrets, URLs, credenciais, chaves e monitoramento. Nenhuma credencial deve ser versionada ou exposta na SPA, nos logs ou nas mensagens de erro.

O fluxo desejado inclui PR, lint, testes, análise, build, imagem Docker, deploy DEV, validação em STAGE e promoção segura para PROD, com rollback. A migração proposta na spec 0019 mantém `develop` para integração e `stage` para validação; quando a configuração do GitHub for aplicada, tags SemVer publicarão releases a partir da ponta validada de `stage`. A existência de branches não comprova ambientes implantados. A [spec 0018](../specs/0018-backend-stage-render-supabase/verification.md) configurou e verificou stage externo com HTTPS, migrations, health e uma ação de rollback Render que reimplantou deploy do mesmo commit. Reversão entre versões e rollback Pages não foram testados. DEV e PROD ainda precisam de destino; backups/restauração e observabilidade operacional continuam pendentes. O [fluxo GitHub](github-workflow.md) descreve as automações existentes.

Priorizar tecnologias e serviços gratuitos ou com free tier na fase inicial, avaliando limites, custo futuro e confiabilidade antes da adoção. Não há fornecedor de hospedagem escolhido por este documento.

## Qualidade e atuação técnica

Toda funcionalidade deve considerar validação, autenticação e autorização, senhas protegidas, tratamento seguro de erros, testes automatizados, migrations, logs estruturados, observabilidade, performance, acessibilidade e resiliência. Verificar também timeout, rate limit, resposta inválida, produto removido, preço ausente, duplicidade, concorrência e falhas de banco. Funcionar apenas no cenário ideal não basta para concluir uma entrega.

O agente atua como engenheiro responsável pela evolução de um produto real: analisa a arquitetura e dependências antes de codificar, explica decisões relevantes, propõe mudanças incrementais e preserva partes funcionais. Prioriza simplicidade, custo, confiabilidade, segurança e manutenção, sem abstrações sem necessidade ou soluções temporárias apresentadas como definitivas.

Mudanças de comportamento seguem `/spec` → `/plan` → `/implement` com TDD → `/verify`. Este contexto orienta o backlog; não aprova antecipadamente contratos, modelagem detalhada ou implementações.

## Próximas decisões a detalhar em specs

1. Validação externa do acesso a anúncios de terceiros pela API oficial do Mercado Livre, variantes/ofertas e eventual inclusão futura de outros marketplaces (exigiria nova spec).
2. Identidade do produto e do usuário, autenticação JWT, isolamento de dados e modelo persistido.
3. Primeiro fluxo completo de monitoramento por URL, incluindo erros e repetição de requisições.
4. Agendamento compartilhado, frequência, concorrência, histórico e semântica das métricas.
5. Dashboard, detalhe do produto, alertas e canais de notificação.
6. Operação DEV/STAGE/PROD, observabilidade, recuperação e critérios de liberação para usuários reais.
