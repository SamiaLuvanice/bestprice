---
numero: 0073
titulo: Poda e consolidação das skills do harness
tipo: melhoria
prioridade: P2
status: implementada
toca: [harness, docs]
depende_de: []
issue: https://github.com/SamiaLuvanice/bestprice/issues/419
agente_sugerido: fullstack
---

# 0073 — Poda e consolidação das skills do harness

Issue: https://github.com/SamiaLuvanice/bestprice/issues/419

## Problema e público

A mudança afeta os agentes que escolhem skills para trabalhar e quem clona o repositório,
cria worktrees ou roda o CI.

Uma varredura do harness, feita em 07/12/2026, cruzou cada skill do perfil ativo com as
referências em agentes, comandos, regras, documentação e specs. Ela encontrou quatro
tipos de problema.

**Skills sem uso e pesadas.** Os pesos abaixo são os versionados no `develop`:

| Skill | Peso | Uso registrado |
|---|---|---|
| `huashu-design` | 36,0 MB, dos quais 26,9 MB são 43 arquivos de áudio de trilha de vídeo | Instalada na spec 0025 e só citada na 0071 |
| `ui-ux-pro-max` | 3,4 MB | Specs 0025 e 0030 |
| `solid-principles` | 1 KB | Nenhum agente, comando, regra ou spec a cita |
| `fastapi-templates` | 4 KB | Só na spec 0009 |

A `huashu-design` declara não servir a aplicações de produção com backend, que é o caso
da BestPrice. Ela é voltada a slides, vídeo e animação, e concorre com o Figma, que é a
referência principal de UI. A `ui-ux-pro-max` cobre o mesmo terreno de duas skills de
design que continuam em uso.

**Skills sobrepostas.**

- As três skills de backend (feature, persistência e testes) têm uma linha de conteúdo
  cada e nenhuma spec as cita pelo nome.
- O procedimento de criar uma spec está descrito em quatro lugares: o comando de spec, a
  skill de intake, a skill de fluxo orientado a spec e o agente product-owner.

**Instruções desatualizadas.** As skills de persistência e de testes de backend ainda
descrevem a base da spec 0007: um health check com `SELECT 1` em conexão curta. A skill
de contrato REST usa o health da 0007 como modelo de contrato, e a regra de arquitetura
fala em não criar ORM "para um health check". Hoje o backend tem domínios próprios, ORM e
migrações versionadas, e essas instruções não dizem como tratar esquema e migração. Um
agente que as siga recebe orientação errada justamente na parte mais cara de corrigir.

**Índices e comandos divergentes.**

- A lista de skills do índice do harness não bate com a declaração de módulos: a
  `solid-principles` aparece só na segunda.
- Agentes e skills de backend e frontend repetem os comandos de lint, teste e build em vez
  de apontar para os portões declarados. Um dos comandos já divergiu: o agente de frontend
  manda rodar o build comum, e o portão roda a checagem de build.

Severidade: P2. Nada está bloqueado, mas cada sessão de agente carrega skills inúteis ou
erradas, e cada clone ou worktree nova baixa cerca de 39 MB que ninguém usa.

## Resultado esperado

- O perfil ativo lista só skills em uso, cada uma com uma responsabilidade clara.
- As skills removidas somem de todos os índices, inventários e documentos que as
  apresentam como ativas. As specs históricas e os artefatos de protótipo já gerados que
  as citam ficam como estão, porque registram o que foi feito na época.
- O conteúdo útil da `solid-principles` que ainda não está na regra de arquitetura (como
  só criar abstração quando houver mais de uma implementação, e injetar o relógio) passa
  para essa regra, sem duplicar o que ela já diz.
- O backend tem uma única skill de implementação, que cobre endpoint, persistência com
  migrações e testes, coerente com o backend atual. Nenhuma instrução ativa usa a base da
  0007 como modelo.
- O procedimento de criação de spec tem uma fonte única, a skill de fluxo orientado a
  spec. A skill de intake fica com o que não é passo de criação: a entrevista com quem pediu,
  o vínculo com a Issue e a referência de cabeçalho, numeração e prioridade. O comando de
  spec e o agente product-owner só apontam para as duas.
- Agentes e skills de cada camada mandam rodar os portões do próprio escopo, sem repetir
  comandos.
- As skills de design que ficam são `frontend-design`, `impeccable` e `shadcn`, e a
  orientação de design do repositório passa a citar só essas. A `impeccable` substitui a
  `ui-ux-pro-max` como referência de crítica de design, porque foi usada até a spec 0071,
  enquanto a outra só foi usada até a 0030.

## Critérios de aceite

- **AC01** — `huashu-design`, `ui-ux-pro-max`, `solid-principles` e `fastapi-templates` não
  existem mais como skills nem aparecem na declaração de módulos, no índice do harness, no
  inventário de skills de terceiros ou nas fontes do projeto. Uma busca pelos quatro nomes
  nos arquivos versionados retorna zero ocorrências, exceto nos registros históricos:
  - as specs;
  - o registro de progresso;
  - o registro de mudanças do harness;
  - os artefatos já gerados em `designsystem/prototypes/` (o README dessa pasta não é
    exceção).

  As specs anteriores à 0073 ficam sem alteração.
- **AC02** — As orientações de design do repositório (diretrizes para agentes, brand spec,
  README de protótipos e documentação do frontend) não mandam usar as skills removidas.
  O Brand Asset Protocol continua descrito como regra local do design system.
- **AC03** — A regra de arquitetura do perfil passa a conter, sem repetição, as duas
  orientações da `solid-principles` que ela ainda não tem: só criar abstração quando
  houver mais de uma implementação ou um teste que precise controlar a fronteira, e
  injetar o relógio junto com banco e serviços externos.
- **AC04** — O backend tem uma única skill de implementação que cobre endpoint,
  persistência (esquema, migração e transação) e testes com PostgreSQL real.
  - `verification.md` traz um checklist que aponta o trecho da skill para cada um desses
    itens.
  - Nenhuma skill, regra ou agente ativo usa a base da spec 0007, o health com `SELECT 1`
    ou a conexão curta como modelo de persistência ou de contrato. Isso inclui a skill de
    contrato REST e a regra de arquitetura.
  - Agentes e skills que citavam as skills antigas apontam para a nova.
- **AC05** — O comando de spec e o agente product-owner apontam para as skills de fluxo e
  de intake e não repetem nenhuma instrução delas. Nenhuma instrução aparece nas duas
  skills ao mesmo tempo.
  - `verification.md` traz uma tabela de antes e depois. Ela lista cada instrução que os
    quatro pontos de entrada dão hoje e mostra onde ela ficou: na skill de fluxo, se é
    passo de criação, ou na skill de intake, se é entrevista, Issue ou cabeçalho.
  - Nenhuma instrução da tabela fica sem destino. A tabela inclui pelo menos:
    - número sequencial;
    - partir do modelo;
    - ler uma spec implementada como referência;
    - critérios verificáveis;
    - "como" fora da spec;
    - perguntar quando a ambiguidade muda o resultado ou registrar a suposição;
    - quem é afetado, severidade e partes tocadas;
    - vincular a Issue;
    - cabeçalho, numeração e prioridade;
    - prompt para o implementador;
    - sugerir a revisão da spec.
- **AC06** — Os agentes e as skills do perfil de backend e frontend indicam os portões do
  próprio escopo e não repetem comandos de lint, teste ou build. Uma busca nos agentes e
  nas skills do perfil não encontra comando de portão diferente do declarado.
- **AC07** — A lista de skills do índice do harness coincide com a declaração de módulos.
  A conferência foi feita por comando, e o resultado está registrado.
- **AC08** — O peso dos arquivos versionados na pasta de skills do harness cai de 41,9 MB
  (medido no HEAD de `develop` em 07/12/2026) para no máximo 3 MB. Antes e depois são
  medidos pelo mesmo comando e sobre o mesmo recorte, e o comando fica registrado.
- **AC09** — Depois do sync, as projeções para cada ferramenta não têm link para skill
  removida, `diagnose` e a checagem de sync passam, e os portões de automação passam com
  contagem de testes maior que zero.

## Fora de escopo

- Reescrever o histórico do Git para recuperar espaço do pacote. A remoção só alivia
  checkouts, worktrees e clones rasos.
- Endurecer o diagnóstico: conferência automática de inventário, aviso de skill sem uso,
  limite para binários que não são imagem, worktrees órfãs e configuração do Cursor. Isso
  é a Issue #420.
- O SVG no limite de imagens, que é a Issue #413.
- Remover `seo-audit`, `impeccable`, `shadcn`, `frontend-design`,
  `react-vite-performance` ou `cyclomatic-complexity`. Todas têm uso recente ou um portão
  que depende delas.
- Mudar o fluxo /spec → /plan → /implement → /verify ou os status de spec.
- Alterar artefatos já gerados em `designsystem/prototypes/`. O README da pasta muda
  (AC02).
- Revisar regras temáticas além dos resquícios da 0007 citados no AC04.

## Dependências

- Nenhuma spec precisa ser concluída antes desta.
- A Issue #420 depende desta spec: a conferência automática de inventário que ela propõe
  falharia hoje, porque a lista de skills do índice diverge da declaração de módulos.

## Perguntas em aberto

- **Agente sugerido:** a tabela do intake não tem linha para mudança só de harness.
  Suposição: `fullstack`, porque a mudança reescreve instruções do backend e do frontend
  e precisa manter as duas coerentes. A revisão fica com `arch-reviewer`, que já revisa o
  harness.
- **O Brand Asset Protocol depende da `huashu-design`?** Suposição: não. O protocolo está
  descrito no próprio design system, e a remoção só tira a citação à skill. Os scripts
  opt-in de rede citados no brand spec deixam de existir com ela.
