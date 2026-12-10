# 0075 — Verificação

Branch `feature/0075-issue-425-destino-skills-sem-citacao`, worktree
`.worktrees/feature-0075-issue-425-destino-skills-sem-citacao`, base `origin/develop` em `d9610bf`.
Comandos rodados em 08/12/2026, no Windows 11 com Git Bash.

## Antes

`node .agents/scripts/diagnose.mjs` sobre `d9610bf`: "Harness válido", exit 0, com três avisos
"skill do perfil sem citação em agentes, comandos, regras ou outras skills" para
`react-vite-performance`, `impeccable` e `seo-audit`.

Não há código novo nem teste novo: a checagem já é coberta pelos testes da spec 0074. A evidência
é a saída do `diagnose` antes e depois.

## Portões (depois da última alteração)

| Comando | Resultado |
|---|---|
| `node .agents/scripts/gates.mjs --scope automation` | `automation:test` (116 testes, 116 passaram), `automation:harness` e `automation:images` verdes |
| `node .agents/scripts/sync.mjs --check` | "Projeções em dia." |
| `node .agents/scripts/diagnose.mjs` | "Harness válido", exit 0, sem nenhum aviso |
| hooks de pre-commit e commit-msg | passaram nos commits da branch |

Backend e frontend da aplicação não foram tocados; os portões desses escopos e a complexidade
(radon) não se aplicam.

## Critérios de aceite

| AC | Evidência |
|---|---|
| AC01 | Tabela "Decisões" de `spec.md`: as três skills ficam ligadas, cada uma com o motivo. |
| AC02 | `.agents/rules/frontend.md`: `impeccable` na identidade visual (criar ou alterar markup ou estilo, com o detector local); seção "Desempenho e SEO" com `react-vite-performance` (custo perceptível ou regressão) e `seo-audit` (páginas públicas e indexação, só diagnóstico). `.agents/agents/frontend.md` aponta para as três e para a regra. |
| AC03 | Nenhuma skill removida: `git diff origin/develop -- .agents/modules.yaml skills-lock.json .agents/AGENTS.md .agents/sources.md` vazio; `sync.mjs --check` em dia. |
| AC04 | `diagnose.mjs` sem o aviso "skill do perfil sem citação". |
| AC05 | Portões de automação verdes com 116 testes. |

## Revisão

O `arch-reviewer` aprovou o commit `e727781` sem achados bloqueantes. As três sugestões foram
incorporadas: o plano deixou de dizer que o `fullstack` aplica a regra frontend; a frase da
`impeccable` passou a dizer que o detector varre `frontend/src` e que se tratam os achados do
markup novo ou alterado; `/cadastro` só entra na auditoria de SEO com o cadastro ligado.

## Documentação

`docs-impact.mjs` listou `AGENTS.md`, `CLAUDE.md`, `docs/HARNESS-CHANGES.md`,
`docs/harness-modules.md` e `docs/harness-setup.md`. O `doc-sync-onboarding` alterou
`docs/HARNESS-CHANGES.md` (entrada da spec 0075) e `docs/harness-modules.md` (inclui
`react-vite-performance` na lista do perfil, que faltava, e diz onde as três skills são citadas).
`AGENTS.md`, `CLAUDE.md` e `docs/harness-setup.md` não citam as skills nem o conteúdo da regra
frontend e não mudaram.

## Encerramento

O PR [#426](https://github.com/SamiaLuvanice/bestprice/pull/426) foi integrado em `develop` em
08/12/2026 (merge `d28803e`). Todos os checks passaram, inclusive `quality / Automation`. Os
critérios de aceite estão comprovados e a revisão independente foi concluída. A spec passa a
**implementada**.

Limpeza:

- Antes da remoção, a worktree estava limpa; os únicos ignorados eram as projeções `.claude/` e
  `.opencode/`. Nenhuma stack Compose foi iniciada nesta tarefa.
- `git worktree remove`, sem `--force`, tirou a worktree do registro, mas falhou com "Directory
  not empty": a pasta ficou parcialmente apagada. `diagnose.mjs --orphans` a classifica como "com
  alterações" por causa dos arquivos apagados. Os 1289 arquivos que sobraram, fora o ponteiro
  `.git` e as projeções, foram comparados por hash com o commit final `ac81766` e são idênticos.
  A remoção da pasta aguarda confirmação de quem pediu a limpeza, conforme a `task-cleanup`.
- A branch local foi removida com `git branch -d`, e a remota depois de conferir que `ac81766`
  está contido em `origin/develop`.

Pendências: nenhuma da spec.
