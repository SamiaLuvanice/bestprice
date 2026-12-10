# 0074 — Verificação

Branch `feature/0074-issue-420-endurece-diagnose-binarios`, worktree
`.worktrees/feature-0074-issue-420-endurece-diagnose-binarios`, base `origin/develop` em `4e1fc27`.
Comandos rodados em 07/12/2026, no Windows 11 com Node 22.18.0 e Git Bash.

## Red antes do Green

- `node --test .agents/scripts/*.test.mjs`, antes da implementação, deu 3 falhas pelo motivo
  esperado. `diagnose.test.mjs` e `image-budget.test.mjs` não importavam porque `branchFromSlug` e
  `budgetsFrom` ainda não existiam. O teste do Cursor falhou porque o sync regravava
  `.cursor/mcp.json` com o Cursor desligado.
- Depois da revisão, os 5 testes novos falharam antes da correção: licença no cabeçalho, projeções
  ignoradas inteiras, regra pessoal do Cursor, `.git` próprio e a sintaxe do teste sem cópia. O teste
  do link pessoal passou a ser coberto com a mesma correção.

## Portões

| Comando | Resultado |
|---|---|
| `node --test .agents/scripts/*.test.mjs` | 57 testes, 57 passaram |
| `node .agents/scripts/gates.mjs --scope automation` | `automation:test` com 116 testes passando, `automation:harness` e `automation:images` verdes |
| `node .agents/scripts/sync.mjs --check` | "Projeções em dia." |
| `node .agents/scripts/diagnose.mjs` | "Harness válido", exit 0, com 3 avisos (ver AC06) |
| `node .agents/scripts/image-budget.mjs --report` | 0 imagens acima de 500 KB e 0 binários acima de 1024 KB |
| hooks de pre-commit e commit-msg | passaram em todos os commits da branch |

Backend e frontend não foram tocados, então os portões desses escopos não se aplicam. A complexidade
(radon) também não se aplica, porque nenhum arquivo Python mudou.

## Critérios de aceite

| AC | Evidência |
|---|---|
| AC01 | Testes de `image-budget.test.mjs`: binário acima e dentro do limite, isenção, padrões, mensagem e o script com arquivo real; o filtro do hook é comparado com `harness.yaml`. Manual: um `trilha.mp3` de 1126 KB saiu com exit 1, com arquivo, tamanho, limite e as três alternativas. |
| AC02 | Teste "skill declarada não tem pasta" (a checagem já existia e ganhou teste). |
| AC03 | Testes de pasta não declarada (erro) e de skill de perfil inativo (sem erro). |
| AC04 | Testes de `LICENSE.md` na pasta e de `license:` no cabeçalho fora do lock (erro), e da mesma skill registrada no lock (sem erro). |
| AC05 | Teste de skill ausente do índice `.agents/AGENTS.md`. |
| AC06 | Testes de aviso sem erro, de citação na própria skill (não conta) e de citação em outra skill (conta). No repositório saem avisos para `react-vite-performance`, `impeccable` e `seo-audit`. |
| AC07 | Teste de termo da stack em arquivo de apoio de skill do núcleo. `po-intake/reference.md`, `po-intake/templates/prompt-implementador.md` e `tdd/mocking.md` foram reescritos e o diagnose passa. |
| AC08 | Testes de `inspectOrphan`: pasta limpa; alteração e `.env`; branch inexistente; projeções `.opencode/` e `.cursor/` geradas; regra pessoal; link pessoal; `.git` próprio. Também há teste de que o aviso aponta `--orphans`. Sondagem só de leitura contra a worktree real da 0026: só o `.env` local apareceu como alteração, em cerca de 2 s. A revisão confirmou que o hash do `.git/index` real não muda. A seção "Pastas órfãs" está na `task-cleanup`. |
| AC09 | Testes do sync: com o Cursor desligado, a cópia antiga fica intocada, o `--check` não acusa e nenhum arquivo é criado sem cópia prévia; ligado ou com `--with-cursor`, o arquivo é gerado e conferido. `.cursor/mcp.json` saiu do Git e o `.gitignore` ignora `.cursor/`. |
| AC10 | Portões acima. |

## Revisão independente

O `arch-reviewer` fez duas rodadas.

- **Primeira rodada:** aprovado com ressalvas, sem bloqueante. Os achados foram corrigidos em
  `0f5608e` e `06ca2e8`:
  - falso "alterada" em projeções ignoradas;
  - `.git` próprio dado como limpo;
  - licença no cabeçalho não reconhecida;
  - saída do status sem `-z`;
  - filtro do hook sem teste;
  - teste do Cursor sem cópia;
  - documentação do Cursor.
- **Segunda rodada:** aprovado. A sugestão sobre links pessoais e junctions foi aplicada em
  `06ca2e8`: o link passa a ser listado e a remoção usa `rmdir /s /q`, que não segue junctions.

A `spec-reviewer` revisou a spec antes do plano. Os pontos dela foram incorporados: a definição de
pasta limpa, os perfis inativos, a cópia local do Cursor, o que conta como citação, o destino do
conteúdo do núcleo e as isenções de binários.

## Documentação

`node .agents/scripts/docs-impact.mjs` apontou `AGENTS.md`, `CLAUDE.md`, `docs/HARNESS-CHANGES.md`,
`docs/harness-customization.md`, `docs/harness-modules.md` e `docs/harness-setup.md`. O agente
`doc-sync-onboarding` atualizou esses arquivos e também `docs/apps/infraestrutura.md` e
`docs/github-workflow.md`, no commit `4eb98c1`. `CLAUDE.md` e `.agents/AGENTS.md` foram conferidos e
não precisaram mudar.

## Limites e pendências

- O CI em Linux ainda não rodou: depende do PR.
- O hook `image-budget` não foi disparado com um binário real no commit, só via script e teste do
  filtro.
- Quem usa o Cursor perde o `.cursor/mcp.json` versionado no pull e precisa rodar
  `node .agents/scripts/sync.mjs --with-cursor`. Isso está registrado em `docs/harness-setup.md` e
  em `docs/HARNESS-CHANGES.md`.
- Os avisos de skill sem citação (`react-vite-performance`, `impeccable` e `seo-audit`) ficam para
  decisão da dona do projeto, fora do escopo.
- Uma skill com nome de termo comum pode contar como citada (AC05/AC06). Esse risco foi aceito na
  spec.

## Encerramento

O PR [#423](https://github.com/SamiaLuvanice/bestprice/pull/423) foi integrado em `develop` em
07/12/2026 (merge `b12141b`). Todos os checks passaram na primeira execução, inclusive o
`quality / Automation` em Linux, o que fecha o limite "CI em Linux" registrado acima. Os critérios
de aceite estão comprovados e a revisão independente foi concluída. A spec passa a **implementada**.

Limpeza:

- A worktree foi removida com `git worktree remove`, sem `--force`. Antes, conferi que ela estava
  limpa. O único arquivo ignorado era `.cursor/mcp.json`, idêntico à fonte `.agents/mcp.json`.
- A branch local foi removida com `git branch -d`.
- A branch remota foi removida. Antes, conferi que a ponta `a03803a` estava contida em
  `origin/develop`.
- Nenhuma stack Compose foi iniciada nesta tarefa.

Pendências:

- Decidir se ficam as skills `react-vite-performance`, `impeccable` e `seo-audit`, que o diagnose
  aponta como sem citação.
- Quem usa o Cursor deve rodar `node .agents/scripts/sync.mjs --with-cursor` depois do pull.
