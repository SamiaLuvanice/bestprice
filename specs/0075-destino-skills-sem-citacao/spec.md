---
numero: 0075
titulo: Destino das skills do perfil sem citação
tipo: melhoria
prioridade: P3
status: implementada
toca: [harness, docs]
depende_de: [0074]
issue: https://github.com/SamiaLuvanice/bestprice/issues/425
agente_sugerido: frontend
---

# 0075 — Destino das skills do perfil sem citação

Issue: https://github.com/SamiaLuvanice/bestprice/issues/425

## Problema e público

A mudança afeta os agentes que trabalham no frontend e quem mantém o harness.

Desde a spec 0074, `node .agents/scripts/diagnose.mjs` avisa quando uma skill do perfil ativo
não é citada por nenhum agente, comando, regra ou outra skill. Em `develop` (`d9610bf`) saem
três avisos:

| Skill | Peso | Onde aparece fora da própria pasta |
|---|---|---|
| `react-vite-performance` | 4 KB | Só no índice `.agents/AGENTS.md`, em `modules.yaml` e nas specs do harness. Nenhuma spec de produto a usou. |
| `impeccable` | 2,3 MB | `designsystem/agent-guidelines.md`, `designsystem/brand-spec.md`, `docs/apps/frontend.md` e várias specs de UI (0025, 0027–0030, 0034, 0044, 0045 e 0071). |
| `seo-audit` | 88 KB | `docs/apps/frontend.md`, `.agents/sources.md` e a spec 0051. |

Sem um ponto de entrada no agente ou na regra que o agente lê, a escolha da skill depende de
o agente casar a descrição por acaso. Severidade: P3. Nada está bloqueado.

## Decisões

| Skill | Decisão | Motivo |
|---|---|---|
| `impeccable` | Ligar | Tem uso real e recente (até a spec 0071) e é a referência de crítica de design desde a 0073. O detector local já é passo obrigatório em `designsystem/agent-guidelines.md`, mas a regra `frontend.md`, que o agente lê, não o cita. |
| `seo-audit` | Ligar | A landing, `/login` e `/cadastro` são públicas e precisam de indexação. A spec 0051 usou a skill para o diagnóstico que originou as correções de SEO. O peso (88 KB) é pequeno, e a skill só diagnostica, sem mexer em código. |
| `react-vite-performance` | Ligar | O conteúdo já é específico da BestPrice (SPA Vite, sem Next.js) e cabe em 4 KB, então mantê-la custa quase nada. Faltava a situação de uso: mudança com custo perceptível ou suspeita de regressão de desempenho. Removê-la deixaria o agente sem orientação local justamente nesse caso. |

Nenhuma skill é removida, então `modules.yaml`, `skills-lock.json` e `.agents/sources.md` não
mudam.

## Resultado esperado

A regra `frontend.md` e o agente `frontend` citam as três skills pelo nome, cada uma com a
situação em que deve ser usada. O `diagnose` deixa de emitir avisos de skill sem citação.

## Critérios de aceite

- **AC01** — Esta spec registra a decisão e o motivo de cada uma das três skills.
- **AC02** — `impeccable`, `seo-audit` e `react-vite-performance` são citadas pelo nome em
  `.agents/rules/frontend.md` ou em `.agents/agents/frontend.md`, cada uma com a situação de uso:
  - `impeccable`: criar ou alterar markup ou estilo, com o detector local sobre o que mudou;
  - `seo-audit`: auditar ou alterar o que afeta a indexação das páginas públicas, só para
    diagnóstico;
  - `react-vite-performance`: mudança com custo perceptível ou evidência de regressão de
    desempenho.
- **AC03** — Nenhuma skill é removida; `modules.yaml`, `skills-lock.json` e o índice
  `.agents/AGENTS.md` continuam coerentes, e as projeções ficam em dia
  (`node .agents/scripts/sync.mjs --check`).
- **AC04** — `node .agents/scripts/diagnose.mjs` termina sem o aviso "skill do perfil sem
  citação".
- **AC05** — `node .agents/scripts/gates.mjs --scope automation` passa, com contagem de testes
  maior que zero.

## Fora de escopo

- Mudar a regra do aviso no `diagnose`.
- Revisar outras skills ou o conteúdo das três skills.
- Reescrever o histórico do Git.

## Dependências

- Spec 0074 (#420), já integrada.
