# Protótipo visual BestPrice

## Design system 2026 — spec 0049

Referência: Figma BestPrice IA (`LZVtUEAycEzfbwL0H5YL3r`), página "00 · BestPrice IA — Design
system", versão de histórico "Design system 2026 · shadcn/ui" (07/11/2026).

- **Tokens:** o snapshot [`tokens/figma-variables-2026-11.json`](tokens/figma-variables-2026-11.json)
  (68 variáveis, 22 estilos de texto, 7 efeitos) é o contrato com `frontend/src/styles.css`;
  `frontend/src/tokens.figma.test.ts` compara os dois. Mudanças: `--card` `#f5f5f7` → `#ffffff`
  e `--action-hover` `#65ff48` → `#2fe80c` (o Figma prevalece sobre a 0039). Novos:
  `--surface`, `--surface-raised`, `--chart-1..5`, `--sidebar-*`, `--night-*`, `--status-*`,
  `--radius-xl/2xl`, `--space-5/10/20/30`, `--shadow-0..3`, `--shadow-action-glow`,
  `--ring-width`, `--blur-glass`, `--motion-base/enter`. Os tokens próprios antigos
  (`--color-down`, `--color-surface`...) apontam para os novos.
- **Tema:** claro fixo (0016). Os valores "Noite" valem só para superfícies escuras fixas
  (`--sidebar-*`, `--night-*`).
- **Cor solta:** `frontend/src/no-raw-colors.test.ts` impede `#hex`/`rgb()`/`hsl()` fora dos
  blocos `:root` (exceções justificadas no próprio teste).
- **Fontes:** títulos usam a pilha `--font-display` com `font-stretch: expanded` (SF Pro Expanded
  quando o aparelho a tem; largura normal nos demais; a fonte não é distribuída). Dados (preço,
  horário, MLB, contador) usam `--font-mono`: **Geist Mono**, empacotada por
  `@fontsource/geist-mono` (pesos 400/500/600, `woff2` no próprio build, sem serviço externo).
  Licença: **SIL Open Font License 1.1**, © 2024 The Geist Project Authors
  (texto integral com o aviso de copyright em [`licenses/GeistMono-OFL.txt`](licenses/GeistMono-OFL.txt),
  copiado do pacote `@fontsource/geist-mono`; origem https://github.com/vercel/geist-font). Só os
  subconjuntos latin e latin-ext são empacotados (`scripts/check-fonts.mjs`).
- **Estilos de texto:** utilitários `text-display-*`, `text-mobile-display-*`, `text-heading-h3/h4`,
  `text-body-*`, `text-button-m/s`, `text-label-m`, `text-data-price-xl/m`, `text-mono-*` e
  `data-mono` (só família mono + `tabular-nums`).
- **Button — correspondência Figma → código:** `action` → `default` (verde, texto preto);
  `default` → `brand` (rosa); `secondary`, `outline`, `ghost`, `link`, `destructive` iguais.
  Tamanhos: `default` 44 px, `sm` 36 px (alvo de toque de 44 px por área invisível), `lg` 52 px,
  `icon` 44 px; pílula; estado `loading` (`aria-busy`, indicador). No máximo uma ação
  `default` (verde) visível por tela (`frontend/src/primaryAction.test.tsx`).
- **Substitui a spec 0042, AC05:** a direção "ação principal rosa com texto branco" deixa de valer.
  O verde `--action` é a ação principal; o rosa `--primary` fica para leitura, links, itens ativos
  e foco. Com isso, a Issue #222 (0042) é fechada junto com a 0049.
- **Badge — status de preço (nomes em inglês, regra `naming.md`):** queda → `down`, alta → `up`,
  estável → `stable`, alvo → `target`, desatualizado → `stale`, não verificado → `unverified`. Cada
  status tem ícone decorativo e texto, porque a cor não é o único sinal. Também existem `default`,
  `secondary`, `destructive` e `outline`.
- **Componentes:** a biblioteca da seção 2 está em `frontend/src/components/ui/`. Os 16 componentes
  da CLI do shadcn foram instalados sem sobrescrever os existentes, sem as variáveis CSS do registry
  e sem `next-themes`. O `sonner.tsx` foi escrito à mão (`theme="light"`). Os rótulos do registry
  foram traduzidos para o português. O catálogo local fica em `/dev/design-system`, só no servidor
  de desenvolvimento.
- **Sem divergência de token:** `--color-brand-strong: #a0004c` (hover de link, 8,1:1 sobre
  branco) era a única exceção aprovada só no código. Desde a #271 ela é a variável
  `color/brand-strong` do Figma e está no snapshot; a lista `colorLiteralExceptions` de
  `frontend/src/tokens.figma.test.ts` ficou vazia. Os demais tokens próprios derivam de variáveis
  do Figma; `--color-danger-bg` usa o alias `--destructive-soft`.
- **Divergências de tela aprovadas (AC08, 07/11/2026):**
  - títulos na pilha de sistema sem SF Pro Expanded (fonte substituta);
  - aviso do Google dentro do campo do assistente, alça de redimensionar e "Conversas recentes" no
    topo no mobile;
  - texto de erro de e-mail atual e senhas apagadas após 409, 429 ou falha de rede (0048);
  - "Excluir" no card do histórico mobile;
  - estrutura do estado vazio e densidade da tabela do monitoramento;
  - "Tentar novamente" em texto no monitoramento (AC07);
  - indisponibilidade como aviso "Preço desatualizado" na linha;
  - elementos sem comportamento omitidos: indicadores, busca, filtros, seletor de período e resumo
    por situação.

  O registro par a par fica em `specs/0049-design-system-2026-no-codigo/verification.md`.
- **Verificação contínua:**
  - `node scripts/token-table.mjs` (em `frontend/`) gera a tabela 1:1 do snapshot;
  - `tests/visual/ds-measures.spec.ts` mede raio, sombra, foco, durações e contraste;
  - `npm run build:check` confere que o catálogo não vai para `dist/` e que as fontes só incluem
    latin e latin-ext, sem base64.

## Landing pública — specs 0050 e 0099

Referência atual: Figma BestPrice IA, quadros desktop (412:754), mobile (412:1705) e menu aberto
(412:2208), aprovados em 31/12/2026 ([versão e nós](../specs/0099-landing-de-ofertas/figma.md)).
As notas de movimento continuam sendo as da 0050 (238:745 a 238:776).

- **Snapshots versionados:**
  - `landing/figma-landing-texts-2026-12.json`: textos por seção, desktop, mobile e menu,
    com as respostas da FAQ.
  - `landing/figma-landing-metrics-2026-12.json`: tamanho, entrelinha, peso e
    espaçamento de cada texto e contêiner.
  - Os dois foram conferidos por hash contra o Figma. Os testes da landing comparam a
    página com eles, então uma mudança de texto ou medida no Figma exige atualizar o
    snapshot.
- **Robô BestPrice (componente 237:35):** tem quatro estados:
  - Neutro (ler);
  - Escaneando (procurar);
  - Oferta salva (coração);
  - Encontrou (selo "menor preço" ou, no Assistente, "ofertas").

  Os quatro usam a mesma arte original do assistente; só as decorações mudam (brilho, anéis,
  feixe, pulso e selos, em CSS). Na landing, a arte é um WebP de 480 × 480 px
  (`assistant-robot-480.webp`, 22 KB), recodificado sem redesenho. O assistente continua
  com o PNG original.
- **Cores:** assistente em rosa (leitura) e ofertas em verde (ação). As faixas escuras
  usam os valores Noite, e o tema continua claro fixo (0016).
- **Ícones diferentes do quadro da 0099:** coração no passo 3, em "Oferta salva" e em "Ofertas
  salvas" (o quadro herdou sino e alvo); lupa em "Buscar: smartphone" e calendário em "Data da
  observação" (o quadro herdou o elo de link). Os ícones herdados representam funções retiradas.
- **Divergências aprovadas pela responsável em 08/11/2026:**

  | Figma | Produto | Motivo |
  |---|---|---|
  | Logo de 32 px | 34 px | Mínimo da marca (0029) |
  | Título do hero com fade | Só sobe 12 px em 400 ms, sempre visível | Título e ações nunca esperam animação (AC15) |
  | Cabeçalho (não especificado) | Rola com a página | O quadro só mostra a navegação no topo do hero |
  | Textos `#424245` e amarelo das abas | `--muted-foreground` e o token de atenção | Sem cor solta: só tokens |
  | SF Pro Expanded nos títulos | Fonte do sistema quando ela não existe | Fonte substituta, já aceita na 0049 |

## Histórico de conversas (spec 0045)

Referência: BestPrice IA no Figma, frames 59:204 e 59:716, exportações identificadas
da spec 0043 em 31/10/2026. O histórico usa cards brancos de raio 16 px, altura
mínima 128 px e intervalos de 24 px desktop/16 px mobile, margem desktop 32 px e
mobile 16 px (título recuado mais 4 px). Busca de 48 px com botão de ícone nomeado;
Continuar usa Button outline e Excluir usa Button link, com alvos de 44 px.
Reutilizam-se tokens existentes, Brand, Input, Button e Search. Bordas de controles
mantêm o token acessível em vez da borda decorativa clara do desenho. Datas reais,
exclusão mobile e prazo de 90 dias preservam as funções existentes. Não há novo
token nem imagem estática; o aviso de exemplos do desenho não entra na aplicação.
MCP indisponível por cota: alterações remotas posteriores não foram verificadas.

O Figma é a ferramenta oficial de UI/UX e a referência visual principal desde a
spec 0039. O fluxo é Figma → Codex → Implementação → Validação visual, com
evolução gradual das telas. Consulte o
[procedimento de implementação](../docs/apps/frontend.md#fluxo-oficial-de-design--figma)
para frames, desktop/mobile, reutilização e exportações quando o MCP não estiver
disponível. Os assets e protótipos locais abaixo permanecem preservados.

## Vitrine de ofertas (spec 0090)

Referência: BestPrice IA no Figma, versão `2435811645034021788`, quadros de ofertas da spec 0085 em
1440 × 1040 e 390 × 844. Sem token novo nem imagem estática.

- **Página:** margem de 40 px no desktop e 16 px abaixo de 960 px; título de 40 px e 32 px.
- **Cartão da lista:** imagem de 112 × 92 px (64 × 72 no mobile), preço em Geist Mono e etiqueta
  `Badge` com texto, nunca só cor. O cartão inteiro é a área de clique de um único link.
- **Detalhe:** duas colunas, com preço e procedência em até 420 px à direita. No mobile a ordem é
  imagem, preço, histórico e procedência.
- **Avisos:** condição do preço e vencimento usam `--color-amber-soft` com `--color-amber`. O verde
  fica só na ação principal: “Abrir no Mercado Livre” ou “Aplicar filtros”.
- **Diferenças do quadro:** listadas na [spec](../specs/0090-vitrine-de-ofertas/spec.md).

### Favoritos (spec 0091)

O bloco Favoritos do detalhe segue os quadros 357:423, 357:3397 e 357:2129. O coração do cartão e a página
Salvas não existem no Figma: foram autorizados em 25/12/2026 como composição do que já havia, sem token novo.

- **Coração:** `Button` ghost de 44 × 44 px, contorno em `--color-text-muted`; salvo, preenchido em
  `--color-brand`. O nome acessível diz a ação e a oferta. No desktop fica depois de “Ver oferta”; no
  mobile, no topo da coluna direita.
- **Vencida e indisponível:** o cartão da lista sem preço nem link, com `Badge` `stale` ou `secondary`.
- **Barra da vitrine:** “Salvas” é um botão de contorno à direita, sem novo destino no menu.

## Harmonização do Figma em revisão — spec 0042

Em 29/10/2026, a pessoa responsável solicitou alinhar todas as telas do Figma às
propostas recentes de Assistente 0040 e Monitoramento 0041. Na proposta Figma,
ações principais equivalentes passam a usar rosa `#c7005e` com texto branco;
verde `#39ff14` permanece na marca/ilustração e situações favoráveis têm tinta
verde escura legível. Isso resolve a concorrência entre CTAs verdes antigos e
rosas recentes. Não altera os tokens executáveis da SPA nesta etapa.

A composição em revisão usa header interno de 80 px, sidebar de 240 px, margem
desktop de 32 px e margem mobile de 16–20 px. Títulos internos têm 30 px no
desktop e 24 px no mobile; controles têm altura mínima de 44 px, raio 12 px e
superfícies de seção com raio 16–20 px. IA permanece menor e elevada, junto do
nome BestPrice, com a logo original preservada. A navegação mobile mostra
Assistente, Comparar, Histórico e Monitorar, com ícone e rótulo.

As superfícies afetadas são landing, entrada, páginas internas, estados e
referências de componentes do mesmo arquivo Figma. A implementação e a aprovação
visual continuam independentes desta harmonização; ver
[spec 0042](../specs/0042-telas-figma-padrao-consistente/spec.md).

## Extensão BestPrice AI em preparação — spec 0034

A direção A, “Conversa em primeiro plano”, foi escolhida em 26/10/2026. Reutiliza
logo, Brand, tema claro e tokens existentes; AI é uma indicação textual adjacente,
sem alterar o desenho da logo. A pergunta de compra é a ação principal; categorias
são atalhos editáveis e nenhum preço ou histórico ilustrativo é dado de aplicação.

Composição original: sidebar desktop 248px, cabeçalho 88px, conteúdo com padding
48px por 56px e intervalos de 32px; título 48/54px desktop e34/39px mobile,
tracking até -.035em; compositor com padding24px e raio18px, ações de48px.
Em telas estreitas, padding20px e navegação de quatro entradas; menu acessível
contém destinos restantes. São referências de composição, adaptáveis para manter
320px sem overflow. As famílias tipográficas e pesos da marca seguem Brand.

Landing, dashboard, conversa e comparador compartilham superfícies neutras,
verde para ação principal e rosa para links/foco. Reutilizar tokens de controle
e bordas em vez de introduzir novos hex. Estado vazio exige resposta válida da
API; integração ausente ou falha tem mensagem de indisponibilidade própria.
Respostas de IA são texto identificado como não verificado; tabela de comparação
mostra apenas informações fornecidas pela pessoa. Retenção90dias e processamento
externo são informados antes do primeiro envio. Estados de envio, erro, limite,
exclusão e dado expirado devem permanecer operáveis por teclado.

`index.html` é uma página de demonstração do design system da BestPrice. Ela reúne tokens de cor e tipografia, componentes interativos e uma proposta de dashboard. Os produtos, preços e indicadores exibidos são exemplos, sem dados de lojas.

O arquivo veio do protótipo local `designsystem/index.html` do checkout principal. Sua autoria e a origem dos trechos que ele descreve como tokens Apple ainda precisam ser esclarecidas antes de reutilizar esses trechos em outro produto.

## Uso na aplicação

Desde a spec 0039, o Figma aprovado governa a referência visual.
`index.html` preserva o catálogo de origem da spec 0015; `login.html` é uma
referência histórica de composição. `logo-bestprice.png` é a logo oficial
fornecida, preservada sem redesenho ou distorção. Consulte a skill
`frontend-design` e a regra ativa `.agents/rules/frontend.md` antes de criar ou
alterar uma tela. Divergências que alterem a identidade exigem esclarecimento.

A partir da spec 0025, `agent-guidelines.md` publica as regras automatizáveis
obrigatórias para agentes (toque 44 × 44 px, HTML semântico, contraste AA/AAA) e os
comandos das skills de design instaladas; `brand-spec.md` é o Brand Asset Protocol
lido pelas ferramentas de geração visual; `prototypes/` recebe os artefatos
gerados, fora do código da SPA.

Esta orientação rege a SPA da spec 0015. O protótipo continua separado da aplicação.
Produtos, preços, gráficos e controles da demonstração não autorizam novos recursos.
Os contratos e a acessibilidade da aplicação continuam obrigatórios.

### Registro de extensões

Antes de aplicar uma extensão, registrar aqui o token/componente/regra, o motivo,
as superfícies afetadas e a spec responsável.

| Extensão da spec 0015 | Motivo | Superfícies |
|---|---|---|
| Rosa de leitura `#c7005e` no claro e `#ff3ea5` no escuro; verde de ação `#39ff14` com texto preto | Preservar a identidade de `index.html` e dar contraste a texto, foco e ações nos dois temas | Links, títulos de destaque, estados, botões e foco |
| Cores semânticas próprias para queda, alta, aviso e erro; bordas de controles mais fortes | Distinguir significado de preço e erro sem depender apenas da cor e manter limites visíveis | Painel, produtos, histórico, alertas e formulários |
| Superfície sólida sob o vidro, base escura `rgba(29,29,31,.96)` e desfoque apenas quando suportado | Manter leitura sem `backdrop-filter`; a base escura preserva contraste do rosa mesmo composta sobre branco | Cabeçalho, menus e diálogos |
| Fontes do sistema com alternativas sans-serif | Evitar distribuir fonte sem licença confirmada e manter a hierarquia tipográfica da referência | Toda a SPA |

| Extensão da spec 0017 | Motivo | Superfícies |
|---|---|---|
| Vidro também na casca de entrada (`.login-card`), com `-webkit-backdrop-filter` antes de `backdrop-filter` para o minificador do Vite manter a forma sem prefixo: superfície sólida `--color-glass` por padrão; dentro de `@supports`, `backdrop-filter` com o novo token `--color-glass-translucent` (`rgba(251,251,253,.78)`) | Seguir a composição de `login.html` sem perder leitura em navegadores sem desfoque | Área de login da tela de visitante |
| Brilhos ambientes verde e rosa como `radial-gradient` que esmaece até transparente dentro da própria caixa, com os novos tokens `--color-glow-action` (`rgba(57,255,20,.28)`) e `--color-glow-primary` (`rgba(199,0,94,.16)`); decorativos (`aria-hidden`) e contidos num contêiner com `overflow: hidden` | Reproduzir a atmosfera de `login.html` sem gerar rolagem horizontal nem competir com o texto | Área de login da tela de visitante |
| Botão pílula de largura total (`.btn-pill`), reaproveitando `.primary-button` e os tokens `--color-action`, `--color-action-text` e `--color-action-hover` | Dar destaque à ação única do formulário sem criar uma cor nova | Botão "Entrar" |
| Card ilustrativo de vidro sem dados (ícone e frase de benefício, sem produto, preço, percentual, contagem ou horário); superfície sólida por padrão e `--color-glass-translucent` com desfoque só em `@supports` | `login.html` mostra produto e preços fictícios; a aplicação não pode exibir dados ilustrativos (`frontend.md`, AC29 da 0012) | Coluna visual da área de login |

| Extensão da spec 0020 | Motivo | Superfícies |
|---|---|---|
| Anel de foco dos campos (`outline: 2px solid var(--color-focus)` com recuo de 2px), além da cor da borda | Indicador de foco com contraste mínimo de 3:1, sem depender só da cor da borda | Campos E-mail e Senha do login |
| Mensagem de validação em texto (`.field-error`, `--color-danger-text`, 14px) e borda `--color-danger-text` no campo inválido (`aria-invalid`), sem `role="alert"` | Substituir o balão nativo por texto associado ao campo (`aria-describedby`), mantendo o alerta do servidor como único `alert` | Login |
| Botão em envio com `aria-disabled`/`aria-busy`, fundo `--color-surface`, texto `--color-muted` e cursor de progresso | Aparência distinta sem usar `disabled`, que tira o foco do botão | Botão "Entrar" |
| Logo reduzida (`.login-brand-compact`, mesma imagem oficial sem distorção) acima do título, só até 840px; altura original de 32px e superfície sólida sem desfoque nem brilhos | A coluna visual some em telas estreitas e a marca ficaria ausente | Login em até 840px na spec 0020; altura atualizada pela 0023 |

| Extensão da spec 0023 | Motivo | Superfícies |
|---|---|---|
| Arte `imagem-lateral.png` fornecida pelo responsável (histórico: substituída por `assets/redesign/login-left.webp` e removida do repositório na 0028), sem logo, texto ou card sobrepostos; imagem de fundo com escala `cover` e prioridade ao topo apenas acima de 840px | Preservar a marca e a mensagem incorporadas à peça no recorte de janelas largas e baixas sem baixar a arte em telas estreitas | Metade esquerda do login acima de 840px |
| Composição em duas metades com formulário sobre branco; em até 840px, arte oculta e logo oficial compacta antes do título | Aproximar a entrada da referência de composição sem criar controles de cadastro, recuperação ou Google | Login responsivo da spec 0023 |

| Extensão da spec 0024 | Motivo | Superfícies |
|---|---|---|
| Fundo branco, superfície `#f8fafc`, texto `#0b172b`, apoio `#64748b`, verde de ação `#39ff14` com texto escuro, verde de leitura `#087c1e` e rosa de destaque `#c7005e`; tipografia sans do sistema | Reaproveitar a identidade oficial e manter texto e ações legíveis nas artes fornecidas; correção de contraste da revisão independente (5,37:1 sobre branco e 5,11:1 no selo, conforme cálculo local) | Landing pública em `/` |
| Hero em duas colunas com recorte CSS do lado ilustrado de `hero.webp` (histórico: `assets/landing/` foi removida na 0028 e `assets/redesign/hero-person.webp` na 0050, que substituiu esta landing); texto, CTA e navegação em React | Evitar duplicar o texto incorporado à arte e preservar conteúdo selecionável e acessível | Hero desktop e versão empilhada móvel |
| Faixa de benefícios com `scroll-margin-top: 94px`, sequência de quatro passos, sete cartões de categorias e banner panorâmico com arte WebP | Traduzir a referência visual fornecida para superfícies responsivas sem dados fictícios de produto da API e manter a âncora `#funcionalidades` visível sob o cabeçalho fixo | Seções públicas da landing |
| Menu móvel com estado expandido, link para pular ao conteúdo, foco visível e movimento reduzido | Manter navegação operável em teclado e telas estreitas | Cabeçalho e toda a landing |

As peças da 0024 contêm produtos e preços **ilustrativos**; os cartões de categoria
não consultam anúncios nem funcionam como filtros. A ação “Criar conta gratuita”
apresenta aviso local enquanto o cadastro público não existir; “Entrar” abre o
login existente.

As regras de vidro, brilhos e card ilustrativo das specs 0017 e 0020 acima foram substituídas **somente no login** pela spec 0023. A logo compacta passa a 40px na entrada estreita. Os produtos, preços e percentuais da arte são ilustração estática, sem vínculo com anúncios reais ou com a conta da pessoa.

## Abrir o protótipo

Abra `index.html` diretamente no navegador, ou execute `python -m http.server 8000` nesta pasta e acesse `http://localhost:8000/`. A página usa CSS e JavaScript embutidos e não precisa da API, do banco nem de dependências de rede para a demonstração.

Este protótipo é uma referência visual separada da aplicação em `frontend/` (React e TypeScript). Alterações aqui não atualizam a interface da aplicação.

Referência visual externa: [Nudge Portfolio Template](https://nudge-folio.framer.website/). A cópia baixada desse site não faz parte desta tarefa.


## Extensões da spec 0027 — redesign aprovado

Referência: [Figma BestPrice](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice),
com fontes editáveis em `prototypes/2026-10-21-bestprice-figma/`. O usuário aprovou
implementar essa composição com shadcn/ui e Recharts/shadcn Charts.
O Figma aprovado passa a ser a referência principal (spec 0039); verde, rosa,
fonte do sistema e logo original continuam preservados na identidade existente.

| Token/componente | Motivo | Superfícies |
|---|---|---|
| Grafite `#18171b`, texto sobre grafite `#fff`, grade `#49474f` e rótulos `#d2d2d7` | Reproduzir o gráfico aprovado com contraste legível | Histórico real no detalhe; ilustração pública de preço |
| Tokens shadcn `background/foreground/card/primary/secondary/muted/accent/destructive/border/input/ring` mapeados à identidade existente | Reutilizar código oficial dos controles sem adotar outra marca | Button, Input, Card, Badge, Table, Skeleton, Separator e Chart |
| Conteúdo de até 1248 px, superfícies planas, linhas de produtos e navegação inferior até 700 px | Seguir os quadros desktop/mobile e manter o foco na tarefa | Área autenticada |
| Recharts com série em degraus, pontos reais, tooltip decimal exato e tabela textual expansível | Não sugerir preços intermediários ou completude de histórico paginado | Detalhe; mais registros ampliam o período |
| Artes fornecidas `hero-person`, `footer-phone` (ambas removidas da SPA na 0050), `login-left` (versões incorporadas ou referenciadas pelos SVGs dos protótipos; na SPA, WebP redimensionado pela spec 0028); prévias de preço e do painel identificadas como ilustração (SVG rasterizado em WebP pela 0028, para a captura não variar com o esquema de cor) | Reproduzir as peças aprovadas sem preencher a conta com dados de demonstração | Landing e login |

A landing da 0027 substitui a composição da 0024: os CTAs levam a `/login`;
nenhum botão promete cadastro público. Os sete cartões de categorias e o aviso
local de cadastro pertencem à versão anterior. Ilustrações públicas são estáticas
com identificação de exemplo; a conta sempre depende da API.

## Marca compartilhada na SPA (spec 0029)

`frontend/src/components/Brand.tsx` reúne a logo oficial e o nome “BestPrice” nas
telas públicas, autenticadas e nos estados de verificação/erro de sessão.
O nome usa a família de display do catálogo: `SF Pro Display`, `SF Pro Icons`,
`Helvetica Neue`, Helvetica, Arial, sans-serif, peso 600 e tracking `-.011em`.
O token `--font-display` em `frontend/src/styles.css` fixa essa escolha; a fonte
efetivamente disponível depende do sistema, sem download adicional.

O conjunto mantém alinhamento horizontal e nome sem quebra. A imagem é quadrada,
com `object-fit: contain` e sem encolher; os tamanhos por superfície continuam
permitidos (44 px na landing, 48 px como base, com reduções responsivas existentes).
No login estreito, o conjunto horizontal substitui o empilhamento causado pelo
antigo `display: block` da marca compacta. As referências históricas de tamanho
das specs 0020/0023 acima não definem os valores atuais da SPA.

A apresentação autônoma tem nome acessível “BestPrice” no contêiner; imagem e
texto internos são decorativos. Em links “BestPrice — Início” e na arte nomeada
do login, `Brand decorative` deixa o contêiner fornecer a identificação uma vez.

A [verificação da 0029](../specs/0029-identidade-bestprice-consistente/verification.md)
registra a comparação em 320, 390, 768 e 1280 px. A intermitência relatada da logo
não foi reproduzida em Chromium; a padronização corrige divergências observadas
de tipografia e composição, sem comprovar causa de falha em dispositivo real.

## Tokens da aplicação (spec 0028)

A SPA usa dois grupos de variáveis em `frontend/src/styles.css`, sem nomes repetidos com
significados diferentes. Antes da 0028, `--color-primary` era rosa no CSS próprio e verde
no tema shadcn, e `text-muted` pintava texto com a cor de superfície `#f5f5f7`.

**Tema shadcn/Tailwind** (gera os utilitários `bg-*`, `text-*`, `border-*`):

| Token | Valor | Uso | Utilitários |
|---|---|---|---|
| `--primary` / `--primary-foreground` | `#c7005e` / `#fff` | Rosa da marca: links, títulos de destaque, foco, seleção | `bg-primary`, `text-primary`, `text-primary-foreground` |
| `--action` / `--action-foreground` / `--action-hover` | `#39ff14` / `#000` / `#65ff48` | Verde das ações principais; variante `default` do `Button` | `bg-action`, `text-action-foreground`, `hover:bg-action-hover` |
| `--muted` | `#f5f5f7` | **Superfície** discreta | `bg-muted` |
| `--muted-foreground` | `#626267` | Texto secundário | `text-muted-foreground` e `text-muted` |
| `--accent` | `#fce9f2` | Fundo rosa-claro de hover e seleção | `bg-accent` |
| `--destructive` | `#b42318` (texto branco) | Ação destrutiva ("Parar de monitorar") | `bg-destructive` |
| `--border` / `--input` / `--ring` | `#d2d2d7` / `#86868b` / `#c7005e` | Bordas, bordas de controle e anel de foco | `border-border`, `border-input`, `ring-ring` |

`text-muted` produz o texto secundário `#626267`, igual a `text-muted-foreground`: o tema
declara `--text-color-muted: var(--muted-foreground)`, namespace do Tailwind v4 que vale
só para utilitários `text-*`, e `bg-muted` continua a superfície `#f5f5f7`. Os testes
`frontend/src/tokens.test.ts` e a sonda de cores de `frontend/tests/visual/redesign.spec.ts`
protegem esse contrato e recusam regras que corrigem a cor de variantes do `Button`.

**CSS próprio** (classes legadas e componentes da aplicação): `--color-brand`,
`--color-brand-strong`, `--color-brand-soft`, `--color-text`, `--color-text-muted`,
`--color-surface`, `--color-surface-raised`, `--color-border-soft`, `--color-control-border`,
cores semânticas `--color-down`, `--color-up`, `--color-amber`, `--color-danger-*` e os tokens
do gráfico. Eles derivam do tema quando o significado é o mesmo
(`--color-brand: var(--primary)`, `--color-text-muted: var(--muted-foreground)`).
Só `--color-border` e `--color-action` repetem um nome do tema, com o mesmo valor
(`var(--border)`, `var(--action)`).

Decisão: `--primary` passou a ser o rosa da marca e o verde virou um token próprio de
ação. Assim `text-primary` e a variante `link` ficam legíveis sem regra corretiva, e o
botão principal continua verde com texto preto, como no visual aprovado. As cores de
elementos (`a`, `button`, `input`) ficam em `@layer base`, para que os utilitários do tema
vençam sem `!important`.

Largura de página: `--page-width` (1248 px) e `--page-gutter` (32 px; 20 px até 700 px)
formam `--page-inline`, usado por cabeçalho, conteúdo e landing, que compartilham a
mesma margem lateral.
# Consolidação de superfícies (spec 0030)

Correção de revisão: o rodapé público usa preto (`--color-footer-bg: #000`) e
texto branco existente (`--color-on-graphite`), com links verdes. O banner final
exibe a arte em sua proporção natural, sem `cover` ou altura fixa. A marca do
login pertence à coluna do formulário, inclusive no desktop; seu ícone preserva
o canal alpha original com fundo CSS transparente. A arte lateral é decorativa.

Mantém a paleta e a tipografia oficiais. A escala agora nomeia espaçamentos de 48 e
64 px (`--space-12`, `--space-16`), duração curta de 160 ms (`--motion-fast`) e
curva de saída (`--ease-out`). Bordas suaves separam conteúdo; bordas de controle
mantêm contraste próprio. A revisão adicionou apenas o token preto do rodapé;
a tipografia e as demais cores foram preservadas.

Início usa introdução e formulário lado a lado a partir de 1101 px, empilhados em
tablet/mobile; indicadores têm número e rótulo alinhados verticalmente. Navegação
ativa usa superfície rosa clara e foco mantém anel rosa. Listas conservam linhas
compactas e o detalhe conserva gráfico escuro e tabela acessível. Login limita o
formulário a uma coluna legível; landing preserva as artes, com título neutro e
sequência mais discreta. As transições compartilhadas se limitam a cor/borda;
o feedback de pressão já existente no login permanece. Movimento reduzido
desativa transições e shimmer. Veja a [auditoria](../specs/0030-experiencia-visual-consistente/audit.md).

## Assistente IA — spec 0040

A tela adota o robô original fornecido, sem edição, em PNG com transparência.
O shell interno usa sidebar de 240 px, header de 80 px e marca IA elevada.
A navegação segue a revisão 0043 e, desde a 0098, tem três destinos: Ofertas, Assistente IA e Histórico.
O Button oferece a variante `brand` com `--primary` e `--primary-foreground`,
para o envio rosa aprovado; o padrão verde das outras ações é preservado.
As luzes junto ao personagem usam os tokens existentes `--color-brand-soft` e
`--color-down-soft`; fundos, texto e controles continuam usando tokens oficiais.
Sugestões editáveis e avisos reais complementam o protótipo estático para manter
as informações necessárias antes do envio. Não são acrescentados anexos ou voz.

## Cadastro self-service — spec 0048

Quadros aprovados em `specs/0048-cadastro-self-service-usuarios/design/figma-frames.md`.
Sem token ou cor nova: o cadastro reaproveita a composição, os campos, o botão pílula e
os tokens do login.

| Extensão da spec 0048 | Motivo | Superfícies |
|---|---|---|
| Dica e aviso curtos (`.login-hint`, 14 px, `--color-text-muted`, sem margem própria); a dica da senha some quando o erro do campo aparece | Seguir o espaçamento dos quadros 02b e não repetir a mesma regra em dois textos | Cadastro |
| Ícone circular "!" decorativo (`::before` com `--color-danger-text` e `--color-bg`, texto alternativo vazio) antes do erro de campo e do alerta | O erro não depende só da cor; o texto continua carregando o significado | Cadastro |
| Atalho entre telas (`.login-switch`, 24 px abaixo do botão) com link em negrito `--color-brand`, **sublinhado** e área de toque de 44 px sem alterar a linha | O Figma mostra o link sem sublinhado; o axe (`link-in-text-block`) exige distinção além da cor dentro do texto | Login ("Criar conta") e cadastro ("Entrar") |
| Envio com o botão do login (`aria-busy`, `--color-surface`) e valores dos campos em `--color-text-muted` | O quadro usa 45% de opacidade, que derruba o contraste do texto; mantém a regra AA do login (0020/AC10) | Cadastro |
| "Criar conta" na landing contornado em `--color-brand` (1,5 px, 13 px negrito, mínimo 128 × 44); à esquerda de "Entrar" no desktop (por `order`) e abaixo dele no menu móvel | Seguir os quadros `16:2` e `224:2` sem alterar a ordem do DOM, que já corresponde ao menu móvel | Cabeçalho da landing |
