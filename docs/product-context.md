# BestPrice — contexto e direção do produto

Este documento registra a visão fornecida pelo responsável pelo produto em 07/10/2026, atualizada pelas decisões das specs [0013](../specs/0013-monitoramento-mercado-livre-brasil/spec.md), [0034](../specs/0034-assistencia-compras-bestprice-ai/spec.md), [0047](../specs/0047-chat-pesquisa-precos-web-gemini/spec.md) e [0097](../specs/0097-ofertas-como-proposta-central/spec.md). É a referência de produto para futuras specs; distingue requisitos pretendidos da implementação local identificada abaixo. O estado executável está em [arquitetura](architecture.md) e nos guias dos módulos.

> **Mudança de direção em 30/12/2026.** A [spec 0097](../specs/0097-ofertas-como-proposta-central/spec.md) tornou a descoberta de ofertas a proposta central e decidiu retirar o monitoramento de preços. O monitoramento ainda existe no código até a [#535](https://github.com/SamiaLuvanice/bestprice/issues/535), mas não recebe novas funções.

## Proposta de valor

**A pessoa encontra ofertas do Mercado Livre Brasil no BestPrice, entende o que se sabe sobre o preço e segue para a loja quando decidir comprar.**

BestPrice é uma aplicação web destinada a usuários reais e a operação em produção. Simplicidade, segurança, confiabilidade e manutenção orientam sua evolução. O BestPrice não monitora preços a pedido, não cria alertas, não compra e não aplica cupons.

## Experiência principal: ofertas

1. A pessoa conhece o produto na landing pública, em `/`, e entra ou cria uma conta.
2. Após login ou cadastro, chega a Ofertas (`/app/ofertas`), a página principal. Um endereço de retorno válido é respeitado.
3. Busca, filtra e ordena as ofertas em vigor e abre o detalhe.
4. No detalhe, vê preço, condições, origem, momento da observação e, quando houver base comparável, a variação e o menor preço já observado.
5. Salva a oferta para rever depois ou segue para a loja. O favorito é privado, não acompanha o preço e não avisa.

A coleta de ofertas é agendada e independente das pessoas. O histórico descreve o que o BestPrice observou, e não todo o passado do anúncio. Preço ausente não é zero, oferta vencida não aparece como vigente, e desconto informado pela fonte fica separado da variação calculada.

### Fonte das ofertas

O Mercado Livre Brasil é o único marketplace desta fase. Hoje só existe a fonte fictícia, bloqueada em Stage e Produção. A [spec 0083](../specs/0083-viabilidade-fonte-ofertas/spec.md) não encontrou fonte com direitos, cobertura e custo comprovados. A [#469](https://github.com/SamiaLuvanice/bestprice/issues/469) só pode conectar uma fonte com autorização comprovada em spec própria, sem scraping. A integração OAuth do Mercado Livre será retirada e não servirá de fonte.

Enquanto não houver fonte real, a nova página principal fica em `develop` e não é promovida para Stage.

## Assistência de compras — decisão da spec 0034

A evolução aprovada acrescenta uma entrada por necessidade: a pessoa conversa
sobre uso, prioridades e orçamento, compara manualmente 2–3 produtos e retoma
pesquisas privadas por até 90 dias desde a criação. Os dados manuais de comparação
não são ofertas verificadas; os links são referências, sem leitura automática de páginas.

**Direção da 0097:** a assistência complementa as ofertas. O Assistente passará a buscar
apenas nas ofertas em vigor, e o comparador será descontinuado, em spec própria. Até essa
entrega, vale o comportamento descrito nesta seção.

A implementação local tem dashboard, assistente textual, comparador e histórico,
com contas provisionadas por comando ou criadas pelo cadastro self-service da spec
0048, que fica desligado por padrão. A condição original para ligá-lo, a integração do
Mercado Livre funcionar, deixou de valer com a 0097, e a nova ainda será definida.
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
obtidas da API existente. O menu interno tem Ofertas, Assistente e
Histórico desde a [0098](../specs/0098-ofertas-como-pagina-principal/spec.md); a saída de dashboard e comparador dessa navegação não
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

## Monitoramento de preços: em retirada

O acompanhamento por link, o histórico pessoal, os alertas, as notificações e o dashboard deixam de fazer parte do produto. A [spec 0013](../specs/0013-monitoramento-mercado-livre-brasil/spec.md) descreve o comportamento que continua no código, e a [0097](../specs/0097-ofertas-como-proposta-central/spec.md) define a ordem de saída.

- A navegação, as páginas públicas e o Assistente deixam de oferecer monitoramento antes da remoção do código.
- Telas, API, worker e integração OAuth saem na #535, depois que a nova página principal chegar a Stage com fonte real.
- Os dados são apagados na #536, sem backup e após confirmação da responsável pelo produto. Contas, ofertas, favoritos e conversas são preservados.

Enquanto o código existir, continuam obrigatórios a autorização por usuário, a proteção das credenciais no backend e os destinos HTTP fixos.

## Regras de dados

- Usar `Decimal`/`NUMERIC` para dinheiro, com moeda explícita, e instantes UTC; formatar na interface no fuso do usuário.
- Comparar somente preços da mesma publicação e das mesmas condições. Anúncios diferentes não são agrupados por nome ou modelo.
- Favoritos, conversas e comparações pertencem ao usuário e exigem autorização em toda operação.
- Preço comparável é o de uma unidade da publicação, em BRL, sem frete, cupom ou benefício pessoal. Produto de catálogo não identifica uma publicação (specs [0031](../specs/0031-link-catalogo-publicacao/spec.md) e [0084](../specs/0084-contrato-ofertas-lotes-sinteticos/spec.md)).
- Links recebidos de fontes ou de pessoas são dados: o backend não segue endereços arbitrários, valida destino e redirecionamentos e bloqueia redes internas (SSRF). Credenciais de fontes ficam só no backend.
- Falha de consulta nunca vira mudança de preço ou de disponibilidade.

Consulte o [estado atual do banco](database.md).

## Arquitetura e stack pretendidas

Começar como monólito modular. Fluxo conceitual: React/Vite → API REST FastAPI → serviços de aplicação e domínio → repositórios → PostgreSQL. Cada fonte externa fica isolada na sua fronteira, com destinos fixos e dados normalizados. Rotas validam entrada e traduzem respostas HTTP; regras de negócio permanecem testáveis fora delas. Criar módulos conforme necessidades reais, sem camadas vazias ou microserviços prematuros.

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

Toda funcionalidade deve considerar validação, autenticação e autorização, senhas protegidas, tratamento seguro de erros, testes automatizados, migrations, logs estruturados, observabilidade, performance, acessibilidade e resiliência. Verificar também timeout, rate limit, resposta inválida, oferta removida, preço ausente, duplicidade, concorrência e falhas de banco. Funcionar apenas no cenário ideal não basta para concluir uma entrega.

O agente atua como engenheiro responsável pela evolução de um produto real: analisa a arquitetura e dependências antes de codificar, explica decisões relevantes, propõe mudanças incrementais e preserva partes funcionais. Prioriza simplicidade, custo, confiabilidade, segurança e manutenção, sem abstrações sem necessidade ou soluções temporárias apresentadas como definitivas.

Mudanças de comportamento seguem `/spec` → `/plan` → `/implement` com TDD → `/verify`. Este contexto orienta o backlog; não aprova antecipadamente contratos, modelagem detalhada ou implementações.

## Próximas decisões a detalhar em specs

1. Condição para ligar o cadastro de contas. Em 31/12/2026, a decisão foi mantê-lo desligado por enquanto (0099).
2. Fonte autorizada de ofertas: direitos de uso, cobertura, custo e revisão da exigência de API oficial da 0013 (#469).
3. Etapas da retirada do monitoramento (#531 a #536).
4. Busca do Assistente nas ofertas em vigor e descontinuação do comparador.
5. Homologação da vitrine em Stage, com limites e reversão (#471).
6. Operação DEV/STAGE/PROD, observabilidade, recuperação e critérios de liberação para usuários reais.
