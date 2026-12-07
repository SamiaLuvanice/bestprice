---
numero: 0074
titulo: Diagnóstico do harness e limite de binários mais rígidos
tipo: melhoria
prioridade: P3
status: implementada
toca: [harness, docs]
depende_de: [0071, 0073]
issue: https://github.com/SamiaLuvanice/bestprice/issues/420
agente_sugerido: fullstack
---

# 0074 — Diagnóstico do harness e limite de binários mais rígidos

Issue: https://github.com/SamiaLuvanice/bestprice/issues/420

## Problema e público

A mudança afeta quem mantém o harness e os agentes que trabalham no repositório. A varredura
que originou a spec 0073 mostrou que vários desvios só aparecem em revisão manual, quando já
estão versionados:

- **Binários grandes passam sem alerta.** O limite da spec 0071 só vale para imagens. Foi assim
  que cerca de 27 MB de áudio de uma skill de terceiros entraram no repositório. Áudio, vídeo,
  fontes, PDFs e arquivos compactados não têm limite.
- **O inventário de skills não é conferido.** Nada cruza a declaração de módulos, as pastas de
  skills, o registro de skills de terceiros e o índice do harness. A divergência que a 0073
  corrigiu (uma skill declarada nos módulos e ausente do índice) só apareceu numa revisão.
- **Skills sem uso não dão sinal.** Uma skill do perfil que nenhum agente, comando, regra ou
  outra skill cita fica esquecida.
- **O núcleo só é varrido pela metade.** A checagem de termos da stack no núcleo lê apenas o
  arquivo principal de cada skill. Arquivos de apoio do núcleo citam a stack e passam sem aviso.
- **Pastas órfãs de worktree só geram aviso.** O diagnóstico aponta pastas sem worktree
  registrada, mas não diz se é seguro apagá-las nem há um procedimento documentado.
- **A opção de desligar o Cursor não é respeitada por inteiro.** Com o Cursor desligado na
  configuração, a projeção MCP do Cursor continua sendo gerada, conferida e versionada.

Severidade: P3. Nada está quebrado hoje, mas cada desvio desses custa uma revisão manual ou
fica no histórico do Git para sempre.

## Resultado esperado

Os desvios acima são detectados cedo, no pre-commit e no CI, com mensagens que dizem o que
fazer. O que é erro bloqueia; o que é só sinal de manutenção vira aviso. A limpeza de pastas
órfãs tem um caminho seguro e documentado. A configuração das ferramentas ativas vale para
todas as projeções.

## Critérios de aceite

- [ ] **AC01** — Ao versionar um binário que não é imagem (pelo menos áudio, vídeo, arquivo
  compactado, PDF e fonte) acima do limite configurado no harness, o hook de pre-commit e o
  portão de automação falham. A mensagem lista o arquivo, o tamanho, o limite e os destinos
  possíveis (link externo, anexo no PR ou remoção). Um binário dentro do limite passa. O limite,
  as extensões e uma lista de isenções são configuráveis; extensão fora da lista não é conferida.
- [ ] **AC02** — O diagnóstico falha quando uma skill declarada no núcleo ou no perfil ativo não
  tem pasta. (Já acontece hoje; passa a ter teste.)
- [ ] **AC03** — O diagnóstico falha quando uma pasta de skill não está declarada no núcleo nem em
  nenhum perfil. Skill de um perfil inativo não é erro.
- [ ] **AC04** — O diagnóstico falha quando uma skill de terceiros (que traz licença própria) não
  está no registro de skills de terceiros.
- [ ] **AC05** — O diagnóstico falha quando uma skill do núcleo ou do perfil ativo não aparece no
  índice da pasta de configuração dos agentes (não o arquivo de instruções da raiz).
- [ ] **AC06** — O diagnóstico emite aviso, sem falhar, para skill do perfil ativo que nenhum
  agente, comando, regra ou outra skill cita. Citação é o nome da skill como palavra inteira; o
  texto da própria skill e o índice não contam.
- [ ] **AC07** — A checagem de termos da stack cobre todos os arquivos de texto das skills do
  núcleo, e os arquivos do núcleo que hoje citam a stack são reescritos de forma agnóstica, sem
  perder a orientação.
- [ ] **AC08** — Há um caminho documentado para remover pastas órfãs de worktree com confirmação
  de quem pediu. Sob demanda, o diagnóstico informa para cada pasta órfã uma de três situações:
  - **limpa**: a branch de origem foi identificada pelo nome da pasta (desfazendo a regra de slug
    das worktrees) e nenhum arquivo difere da ponta dessa branch — local, ou a remota se não houver
    local. Arquivos ignorados contam, exceto artefatos regeneráveis (dependências instaladas,
    caches e links gerados); um arquivo de ambiente local conta como alteração;
  - **alterada**: há pelo menos uma diferença, listada;
  - **branch não encontrada**: nada é dado como seguro.
  O diagnóstico em si não apaga nada.
- [ ] **AC09** — Com o Cursor desligado na configuração, a sincronização não gera nem confere a
  projeção MCP do Cursor, e ela deixa de ser versionada. Com o Cursor ligado (ou forçado na linha
  de comando), a projeção continua sendo gerada e conferida. Uma cópia local que já exista fica
  como está, fora do Git, e a sincronização não a apaga.
- [ ] **AC10** — Cada comportamento novo tem teste automatizado de sucesso e de falha, o portão de
  automação passa e o diagnóstico do repositório atual termina sem erro.

## Fora de escopo

- SVG no limite de imagens (Issue #413).
- Remover ou consolidar skills (spec 0073). Os avisos de skill sem uso são só sinal: decidir se
  cada skill fica é outra tarefa.
- Reescrever o histórico do Git para recuperar espaço.
- Conferir o hash das skills de terceiros contra a origem.
- Apagar pastas órfãs automaticamente.

## Perguntas em aberto

- **Cursor:** a Issue aceita dois caminhos. Escolhido respeitar o Cursor desligado, que é o que a
  configuração declara hoje; quem usa o Cursor liga a opção ou força na linha de comando.
- **Skill de terceiros:** reconhecida por trazer licença própria na pasta ou no cabeçalho. Uma
  skill de terceiros sem licença (caso da `tdd` e da `impeccable`) só é conferida se já estiver
  no registro; o registro continua sendo a fonte de verdade.
- **Varredura completa do núcleo:** vem do comentário da revisão da 0073 na Issue #420. O arquivo
  de mocking da `tdd` já é uma adaptação local em português; a divergência da origem é aceita.
- **Citação por palavra:** um nome de skill igual a um termo comum pode contar como citação e
  esconder o aviso. Risco aceito: o aviso é sinal de manutenção, não bloqueio.
- **Agente sugerido:** o perfil não tem papel próprio de harness; segue a 0073 (`fullstack`).
- **Valor do limite de binários:** 1 MB por arquivo, o dobro do limite de imagens. Hoje nenhum
  binário versionado chega perto disso.
