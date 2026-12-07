# 0073 — Verificação

Data: 07/12/2026. Branch `feature/0073-issue-419-poda-skills-harness`, HEAD `afd10d5`, base
`origin/develop` em `62195e9`. Os comandos abaixo foram rodados de novo no HEAD final. A QA
(agente `qa`) rodou os mesmos no commit `6793e3c` e chegou ao mesmo resultado nos nove critérios.
Os commits seguintes só mexeram em `fastapi-feature` e `spec-driven`, por causa da revisão.

A mudança é só de harness e documentação. Não há código de aplicação, então TDD não se aplica.
Os testes do harness são a rede de segurança (AC09).

## AC01 — Skills removidas fora dos índices

```bash
git grep -c -E "huashu-design|ui-ux-pro-max|solid-principles|fastapi-templates" -- . ':!specs' ':!docs/PROGRESS.md' ':!docs/HARNESS-CHANGES.md' ':!designsystem/prototypes'
git grep -c -E "<mesmo padrão>" -- designsystem/prototypes/README.md
```

Os dois comandos não acharam nada (exit 1). Fora das exceções, as únicas ocorrências estão em
`docs/PROGRESS.md:824` e em `designsystem/prototypes/2026-10-27-bestprice-ai-audit.md:52,133`,
ambos registros históricos. `git diff --name-status origin/develop..HEAD -- specs` mostra só os
arquivos novos da 0073. **Passou.**

## AC02 — Orientações de design

- **`designsystem/agent-guidelines.md`:** a seção "Skills de design instaladas" ficou com
  `frontend-design`, `impeccable` e `shadcn`. As regras 2 e 4 passaram a citar como origem as
  specs 0025 e 0049.
- **`brand-spec.md` e `prototypes/README.md`:** falam em "ferramentas de design conversacional".
- **`docs/apps/frontend.md`:** lista `frontend-design`, `impeccable` e `shadcn`.

O Brand Asset Protocol continua descrito em `designsystem/brand-spec.md`. **Passou.**

## AC03 — `architecture.md`

> Não crie camadas vazias. Dependências externas (banco, relógio e serviços externos) entram por
> parâmetros ou Depends do FastAPI para permitir testes focados. Extraia abstração (classe base,
> interface, protocolo) só quando houver mais de uma implementação ou um teste que precise
> controlar a fronteira; não crie camada ou padrão apenas para cumprir um modelo.

As duas orientações que faltavam entraram sem repetir texto, e a frase "nem ORM para um health
check" saiu. **Passou.**

## AC04 — Skill única de backend

Checklist de `.agents/skills/fastapi-feature/SKILL.md`:

| Item | Trecho |
|---|---|
| Endpoint | §"Endpoint e regra", l.12–20: Pydantic, handler fino, regra em serviço, `Depends`, erro conforme `errors.md` |
| Persistência: esquema | l.24–25: modelos no `models.py` do domínio, importados em `alembic/env.py`; l.26–28: sessão `get_session` e conexão dedicada só com motivo |
| Persistência: migração | l.29–33: revisão Alembic nova, `revision` e `down_revision`, `downgrade` (com a exceção do RLS) e RLS em tabela nova |
| Persistência: transação | l.34–39: transação para atomicidade, restrição única, `with_for_update`, `pg_advisory_xact_lock` e `listing_lock` |
| Testes com PostgreSQL real | l.46–50: integração com `TEST_DATABASE_URL`, falha controlada e proibição de skip silencioso; l.44: `TestClient` com sucesso e erro |

Resíduos da 0007 (`git grep -n -E "0007|SELECT 1|conexão curta"` nos `.md` de `.agents`, fora das
skills de terceiros):

| Ocorrência | Como modelo? |
|---|---|
| `.agents/rules/backend.md:9`: a rota `/api/health` consulta `SELECT 1` | Não. Descreve a rota real (decisão 4 do plano). |
| `.agents/skills/po-intake/reference.md:9,24` | Não. São exemplos de numeração e de slug. |

`api-contract` e `architecture.md` não citam mais o health da 0007. Nenhum arquivo cita
`fastapi-persistence` ou `fastapi-testing` fora de `specs/`. **Passou.**

## AC05 — Fonte única do procedimento de spec

Legenda: SD = `spec-driven`, seção "Criar uma spec"; PI = `po-intake/SKILL.md`;
REF = `po-intake/reference.md`; PO = agente `product-owner`; CMD = comando `/spec`.

| Instrução | Antes (`origin/develop`) | Depois |
|---|---|---|
| Número sequencial, quatro dígitos, nunca reusado | CMD, PI, SD, REF | REF (SD passo 2 aponta) |
| Spec abandonada vira `descartada` e fica | SD | REF |
| Partir do modelo | CMD, SD | SD passo 3 |
| Ler uma spec implementada como referência | CMD, SD | SD passo 3 |
| Problema, comportamento, fora de escopo, perguntas | CMD | SD passo 4 |
| Critérios verificáveis (exemplo do e-mail/400) | CMD, PI, PO | SD passo 5 |
| "Como" fora da spec | CMD, PI, PO, SD | SD passo 6 (o "O que vai em cada arquivo" só aponta) |
| Perguntar quando a ambiguidade muda o resultado; senão registrar a suposição | CMD | SD passo 1 |
| Quem é afetado, severidade, partes tocadas, dependências | PI | PI passo 1 |
| Bug exige reprodução | REF | REF; reforço em PI passo 1 |
| Vincular a Issue; Project; não presumir sincronização | PI | PI passo 3 |
| Cabeçalho, numeração, slug, tipo, prioridade, agente | PI → REF | REF (PI passo 2 aponta) |
| Prompt para o implementador | PO | PI passo 4 (template existente) |
| Sugerir `spec-reviewer` ao terminar | CMD | SD passo 7 |

- Nenhuma instrução ficou sem destino.
- CMD só tem `$ARGUMENTS` e dois ponteiros.
- PO só tem o papel, as skills e a linha-resumo.
- Nenhuma instrução aparece ao mesmo tempo em SD e PI.

**Passou.**

## AC06 — Portões no lugar de comandos

```bash
git grep -n -E "ruff check|pytest -q|npm run (lint|build)|npm test" -- .agents/agents .agents/skills/fastapi-feature .agents/skills/react-feature .agents/skills/api-contract
```

Não achou nada (exit 1). Os agentes `backend` e `frontend` e as skills `fastapi-feature` e
`react-feature` citam `gates.mjs --scope`. A busca ampliada a todas as skills do perfil achou só:

- `uv run radon` em `cyclomatic-complexity`, que é diagnóstico (decisão 5);
- `npm ci` em `monorepo-navigation`, igual ao portão de instalação.

**Passou.**

## AC07 — Índice igual à declaração de módulos

Um script lê as listas `skills:` de `modules.yaml`, as pastas de `.agents/skills` e os nomes no
`.agents/AGENTS.md`:

```
modules: 19 pastas: 19 no índice: 19
modules sem pasta: [] | pasta fora de modules: [] | modules fora do índice: []
```

**Passou.**

## AC08 — Peso

```bash
git ls-tree -r -l <rev> .agents/skills | awk '{t+=$4} END {printf "%.1f MB\n", t/1048576}'
```

| Revisão | Peso |
|---|---|
| `origin/develop` (`62195e9`) | 41,9 MB |
| HEAD (`afd10d5`) | 2,4 MB |

**Passou** (meta ≤ 3 MB).

## AC09 — Sync, diagnóstico e portões

| Comando | Resultado |
|---|---|
| `node .agents/scripts/sync.mjs --check` | "Projeções em dia." |
| `node .agents/scripts/diagnose.mjs` | "Harness válido". Os avisos de pastas órfãs 0050 e 0069 são alheios à spec (#420). |
| `node .agents/scripts/gates.mjs --scope automation --skip-install` | `automation:test` com 88 testes: 88 aprovados, 0 falhas, 0 pulados; `harness` ✔; `images` ✔ |

`.claude/skills` e `.opencode/skills` são links para `.agents/skills` e não expõem nenhuma skill
removida. **Passou.**

## Revisão independente

O `arch-reviewer` fez três rodadas:

1. **Primeira rodada:** um achado médio (M1, "não abra conexão por fora da sessão" era falso) e
   cinco baixos (B1 `env.py`, B2 downgrade de RLS, B3 teste de falha do banco, B4 duplicação na
   `spec-driven` e B5, anterior à spec). Os quatro primeiros foram corrigidos em `a099425`. O B5
   foi para a #420.
2. **Segunda rodada:** um achado médio (N1, concorrência generalizada para `listing_lock`),
   corrigido em `afd10d5`.
3. **Terceira rodada:** aprovado sem achados abertos.

A QA apontou duas ressalvas: o skip silencioso, corrigido em `f3e752c`, e a duplicação na
`spec-driven`, corrigida em `a099425`.

## Limites

- Os portões de backend e frontend não rodaram, porque nenhum código de aplicação mudou.
- O CI roda no PR.
- A lista de skills das sessões abertas no checkout principal só muda depois do merge.

## Encerramento

O PR [#421](https://github.com/SamiaLuvanice/bestprice/pull/421) foi integrado em `develop` em
07/12/2026 (merge `9661d20`) e passou em todos os checks obrigatórios. Os critérios de aceite estão
comprovados acima, e a revisão independente foi concluída. A spec passa a **implementada**.

Na primeira execução do CI, o job agregador foi marcado como `cancelled`, mesmo com todos os passos
em `success` e sem nenhum run mais novo que o substituísse. Rodado de novo, passou. A causa não
aparece nos registros disponíveis.

Limpeza:

- as branches local e remota da tarefa foram removidas;
- a worktree saiu do registro do Git, mas a pasta
  `.worktrees/feature-0073-issue-419-poda-skills-harness/` ficou no disco, porque o Windows
  recusou apagá-la ("Directory not empty"), provavelmente por um processo com o diretório aberto.
  O conteúdo é o commit `78b237e`, já integrado, mais as projeções geradas. A pasta pode ser
  apagada à mão.

Pendências:

- [#420](https://github.com/SamiaLuvanice/bestprice/issues/420): endurecer o diagnóstico, incluindo
  o achado B5 da revisão;
- o Project sync tem `startup_failure` em `pull_request_target` em todos os PRs recentes, sem
  relação com esta spec.
