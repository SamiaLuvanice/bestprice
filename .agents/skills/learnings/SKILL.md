---
name: learnings
description: >-
  Captura de aprendizados, retrospectiva de sessão e evolução contínua do
  harness, boas práticas e design system. Use após qualquer bug fix, feature
  ou code review que revele atrito de execução, padrão novo, anti-pattern a
  evitar, ou regra que deva ser documentada ou automatizada. Também use ao
  receber pedido sobre "aprendizado", "retrospectiva", "retro", "boa prática",
  "design system" ou "documentar isso".
---

# learnings

Ao concluir uma tarefa, bug fix ou revisão, avalie o que **outros agentes precisarão saber** ou o que pode ser **automatizado** para evitar repetição:

1. **Erro mecânico verificável por máquina** (formato, tipagem, lint, contrato, validação de arquivo/commit) → transforme em checagem determinística (teste, linter, hook ou portão em `harness.yaml` / `gates.mjs`), em vez de apenas adicionar texto em regras.
2. **Atrito de navegação ou descoberta** (dificuldade para achar arquivos, dependências implícitas ou comandos) → atualize os ponteiros na skill `monorepo-navigation` ou em `.agents/rules/workspace.md`.
3. **Regra de julgamento recorrente** → adicione em `.agents/rules/<tema>.md` (fonte única; os adaptadores por ferramenta são symlinks e não precisam de cópia).
4. **Padrão de skill** → edite a skill relevante em `.agents/skills/<tema>/SKILL.md`.
5. **Aprendizado geral** → adicione em `docs/LEARNINGS.md` com data, contexto e princípio extraído.

## Retrospectiva de sessão (atrito e automação)

Antes de encerrar uma tarefa com retrabalho ou falhas evitáveis, revise três pontos:

- **Navegação:** onde o agente hesitou ou leu arquivos demais por falta de mapa explícito?
- **Checagens automáticas:** algum erro corrigido na revisão poderia ter sido barrado antes por teste, hook ou portão em `gates.mjs`?
- **Padrões vs. julgamento:** separe regras mecânicas (vão para automação) de escolhas de design/arquitetura (vão para `.agents/rules/` ou `docs/LEARNINGS.md`).

Não registre aprendizados especulativos nem duplique regras já cobertas por portões existentes; proponha apenas mudanças baseadas em atrito ou falha observada na sessão.

## Formato de entrada em `docs/LEARNINGS.md`

```markdown
## 2026-08-19 — Nome curto do aprendizado

**Contexto:** o que aconteceu (bug, code review, decisão de design).

**Princípio:** a regra generalizável.

**Anti-pattern:** o que **não** fazer.

**Referências:** PR #, tarefa T-*, arquivo:linha.
```

## Quando escalar para regra

- Aparece **≥ 2 vezes** em revisões diferentes.
- Corrige categoria de bug (não incidente isolado).
- Convenção que muda produto (UX, naming, contratos).

Nesse caso, editar o `.md` correspondente em `.agents/rules/` e adicionar linha em `workspace.md` se for cross-cutting.

## Fonte única (sem espelho)

Toda regra vive **apenas** em `.agents/rules/`. As ferramentas (Codex, Claude Code, OpenCode, Cursor) enxergam a mesma pasta via links criados por `node .agents/scripts/sync.mjs` — não existe cópia para manter em dia.
