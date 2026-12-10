# 0073 — Plano

## Medição de partida (07/12/2026, `develop` em `62195e9`)

Comando (o mesmo para antes e depois, AC08):

```bash
git ls-tree -r -l HEAD .agents/skills | awk '{t+=$4} END {printf "%.1f MB\n", t/1048576}'
```

| Recorte | Peso |
|---|---|
| `.agents/skills/` inteiro | 41,9 MB |
| `huashu-design` | 36,0 MB (26,9 MB em 43 MP3) |
| `ui-ux-pro-max` | 3,4 MB |
| `solid-principles`, `fastapi-templates`, `fastapi-persistence`, `fastapi-testing` | < 0,1 MB |

Estimativa depois da poda: cerca de 2,5 MB, abaixo da meta de 3 MB.

## Decisões

1. **A skill consolidada de backend mantém o nome `fastapi-feature`.** É a mais citada
   (agente `backend` e skill `fastapi-templates`), então manter o nome reduz as edições.
   `fastapi-persistence` e `fastapi-testing` viram seções dela e são apagadas. A
   alternativa, um nome novo como `fastapi-backend`, obrigaria a renomear todas as
   referências sem ganho.
2. **Fonte única do procedimento de spec: `spec-driven`.** O passo a passo do comando
   `/spec` (número, modelo, spec de referência, ambiguidade, "como" fora, revisão ao
   terminar) passa para uma seção "Criar uma spec" da `spec-driven`. O comando fica
   com o pedido (`$ARGUMENTS`) e uma linha apontando para a skill. A `po-intake` fica
   com a entrevista (quem é afetado, comportamento atual e esperado, severidade, partes
   tocadas, dependências), o vínculo com a Issue e o `reference.md`. O agente
   `product-owner` mantém o próprio papel (especifica, não implementa; entrega o prompt
   para o implementador) e aponta para as duas skills, sem repetir as regras de critério
   e de "como".
   - Descartado: transformar o comando em fonte única. Os comandos não são carregados
     pelos agentes delegados, e as skills são.
3. **`solid-principles` entra em `architecture.md` só no que falta.** Entram duas
   orientações: abstração só com mais de uma implementação ou teste que controle a
   fronteira, e o relógio entre as dependências injetadas. A frase "nem ORM para um
   health check" sai. A regra não vira sempre ativa (decisão da spec, AC03).
4. **O resto da 0007 sai das instruções ativas** (AC04):
   - `api-contract`: troca a frase do health 0007 por uma orientação geral (o corpo de
     erro segue `errors.md` e o status e o corpo de cada erro ficam no contrato do plan).
   - `fastapi-feature`: persistência descrita como SQLAlchemy, migração Alembic com
     revisão nova, RLS nas tabelas novas (ver `docs/database.md`), transação quando a
     regra exigir atomicidade e teste de integração com PostgreSQL real.
   - `backend.md` descreve a rota `/api/health` real (ela existe e consulta `SELECT 1`).
     Isso é fato do sistema, não modelo de persistência, e fica como está. A frase "Não
     adicione tabela, ORM ou migração sem requisito de persistência" também fica.
5. **Portões citados, não comandos** (AC06). Os agentes `backend` e `frontend` e as skills
   `fastapi-feature` e `react-feature` passam a citar
   `node .agents/scripts/gates.mjs --scope backend|frontend`. Os comandos `radon` da
   skill `cyclomatic-complexity` são ferramentas de diagnóstico, não portões, e ficam.
6. **Design.** Em `designsystem/agent-guidelines.md`, saem os blocos de `ui-ux-pro-max`
   e `huashu-design`. Em `brand-spec.md` e em `prototypes/README.md`, "skill
   `huashu-design` e equivalentes" vira "ferramentas de design conversacional", e o
   item dos scripts de rede da `huashu-design` sai. Em `docs/apps/frontend.md`, a lista
   de skills de design fica `frontend-design`, `impeccable` e `shadcn`. Os artefatos em
   `prototypes/` não mudam.
7. **Índices.** `modules.yaml`, `.agents/AGENTS.md`, `skills-lock.json` e
   `docs/harness-modules.md` perdem as quatro skills, mais `fastapi-persistence` e
   `fastapi-testing`. `docs/HARNESS-CHANGES.md` ganha a seção da spec 0073.
   `.agents/sources.md` não cita as skills removidas e fica como está.
8. **Projeções.** `.claude/skills` e `.cursor/skills` são links para a pasta inteira, e a
   remoção chega a eles sozinha. `.opencode/generated/agents` é regenerado pelo
   `sync.mjs`.

## Verificação planejada

| AC | Como |
|---|---|
| AC01 | `git grep -n -E "huashu-design\|ui-ux-pro-max\|solid-principles\|fastapi-templates" -- . ':!specs' ':!docs/PROGRESS.md' ':!docs/HARNESS-CHANGES.md' ':!designsystem/prototypes'` vazio, mais `git grep` no `designsystem/prototypes/README.md` vazio |
| AC02 | Mesma busca, no recorte de design |
| AC03 | Trecho de `architecture.md` citado em `verification.md` |
| AC04 | Checklist com o trecho de `fastapi-feature` por item; `git grep -n -E "0007\|SELECT 1\|conexão curta" -- .agents` sem uso como modelo |
| AC05 | Tabela de antes e depois em `verification.md` |
| AC06 | `git grep -n -E "ruff check\|pytest -q\|npm run (lint\|build)\|npm test" -- .agents/agents .agents/skills/fastapi-feature .agents/skills/react-feature .agents/skills/api-contract` vazio |
| AC07 | Comparação por script das skills de `modules.yaml` com a lista do `.agents/AGENTS.md` |
| AC08 | Comando da medição de partida |
| AC09 | `node .agents/scripts/sync.mjs --check`, `node .agents/scripts/diagnose.mjs`, `node .agents/scripts/gates.mjs --scope automation` |

Não há contrato REST nem código de aplicação. TDD não se aplica: a mudança não altera
comportamento observável do produto. Os testes existentes do harness são a rede de
segurança (AC09).

## Riscos

- **Links quebrados para skills apagadas** em documentos não mapeados. A busca do AC01
  cobre todo o repositório versionado.
- **Um agente perder um passo do `/spec`.** A tabela do AC05 mitiga.
- **Difícil de reverter:** nada. A remoção é um commit; as skills voltam por `git revert`.
