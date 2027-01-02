# Plano 0101

[Spec](spec.md) · backend, frontend e operação · sem mudança de contrato HTTP, dependência ou migração

## Arquivos

| Arquivo | Mudança |
|---|---|
| `backend/app/auth/models.py` | Recebe `User` e `UserSession`, vindos de `products/models.py` |
| `backend/app/products/models.py`, `discovery/favorite_models.py`, `research/models.py` | Importam o módulo de contas, dono de `users`, para a chave estrangeira sempre resolver |
| `backend/app/pagination.py` | Vem de `products/pagination.py`, sem mudança no código |
| `backend/app/operations/readiness.py` | Só `database` e `migrations`; saem limites, savepoint por sinal e `thresholds` |
| `frontend/src/components/AccountMenu.tsx`, `Icons.tsx` | Vêm de `dashboard/` |
| `frontend/src/App.tsx`, `features/research/ResearchArea.tsx` | `App` monta a página de monitoramento e a entrega à área logada |
| `.github/workflows/stage-operational-alerts.yml` | Só comentário: os limites ficam até Stage receber esta versão |
| `.github/scripts/ops-alert.test.cjs` | Casos com o novo relatório; o script não muda |

## Relatório de prontidão

`{"status": "ok" | "alert", "checked_at": "…Z", "signals": {"database": {"status"}, "migrations": {"status", "applied", "expected"}}}`

Sem banco, `signals` traz só `database`. Saída 0 = saudável e 1 = alerta. O código 2 indicava limite inválido e deixa de ser emitido pela checagem.

## Decisões

- **Sem reexportar `User` em `products.models`.** Um atalho esconderia dependências que a #535 precisa encontrar.
- **Manter `OPS_*` no workflow.** O workflow vem de `develop`, mas executa o código de `stage`. Sem as variáveis, a checagem antiga usaria 900 s em vez de 5400 s e abriria alertas falsos entre ciclos de 30 minutos. A checagem nova as ignora; saem na #535.
- **Manter `paused` no script do alerta.** A checagem antiga ainda o emite.
- **Injetar a página de monitoramento pelo `App`.** Assim a casca das telas mantidas não a importa, e a #535 só remove uma propriedade.
- **Guardas por teste.** No backend, cada módulo mantido é carregado em processo limpo. No frontend, um teste lê os imports.

## Riscos e reversão

- Chave estrangeira sem a tabela `users` carregada quebraria processos isolados, como worker e limpeza: coberto pelo teste em processo limpo.
- A #535 exige esta prontidão em Stage antes de desligar o worker.
- Reverter o PR restaura tudo; não há dado alterado.
