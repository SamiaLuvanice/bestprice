# Verificação 0101

**02/01/2027.** Implementação da [#534](https://github.com/SamiaLuvanice/bestprice/issues/534), a partir de `develop` em `fa31600`.

## Critérios

| Critério | Evidência |
|---|---|
| AC01 | `alembic check` sem diferença antes e depois; `test_models_match_the_migrated_schema`. Uma sessão aberta na API anterior respondeu 200 na nova, com corpos idênticos em `/api/auth/me`, `/api/dashboard`, `/api/tracked-products` e `/api/notifications` |
| AC02 | `test_cursor_issued_before_the_move_is_still_valid`; um cursor de favoritos emitido pela API anterior trouxe a mesma segunda página na nova |
| AC03 | CSS gerado idêntico byte a byte ao de `develop`; testes de navegador e capturas de referência sem mudança |
| AC04 | `test_retained_modules.py` e `retainedImports.test.ts` |
| AC05 | `test_operational_readiness.py` e a execução real descrita abaixo |
| AC06 | `ops-alert.test.cjs` e o relatório real entregue ao script do alerta |
| AC07 | `test_stage_operations_workflows.py`; checagem de `develop` com ciclo de 1 h: saudável com a variável do workflow e alerta falso sem ela |
| AC08 | Portões abaixo; `openapi.json` idêntico entre as duas versões |

### Prontidão e alerta em PostgreSQL 17

| Estado | Saída | Ação do alerta |
|---|---|---|
| Saudável, sem ciclo do worker | 0 | nenhuma |
| Saudável, Issue aberta só por `worker` | 0 | fecha |
| Migração atrás | 1 | abre |
| Migração corrigida | 0 | fecha |
| Banco fora do ar | 1, sem URL nem senha | abre |

O GitHub foi simulado; nenhuma Issue real foi aberta.

## Comandos

- **Red:** dependências do backend, 3 falhas; prontidão, 11 falhas; imports do frontend, 1 falha com `LoginForm`, `SignupForm` e `ResearchArea`. **Green:** todos aprovados.
- **Backend:** suíte completa em oito partes, cada uma com seu banco PostgreSQL 17: 1.522 aprovados, 4 pulados (2 exigem Linux e 2 são variantes SQLite de testes do PostgreSQL). `ruff check` e complexidade aprovados.
- **Frontend:** lint, `build:check` e 1.218 testes aprovados.
- **Automação:** testes (137 aprovados), harness e imagens aprovados.
- **Navegador:** 235 aprovados e 117 pulados pelas próprias condições de largura, em `public-pages`, `signup`, `login-footer`, `offers`, `assistant`, `history`, `interaction` e `monitoring-*`. As duas suítes `monitoring-*` rodaram no servidor de desenvolvimento, e as demais, no build de produção.

## Revisão do diff

- Os modelos e a paginação mudaram de arquivo sem alteração de conteúdo. Contrato HTTP, dinheiro, datas e segredos não mudam.
- `User` não é reexportado por `products.models`. Os três módulos com chave para `users` importam contas, pois sem isso um processo isolado falharia.
- Não há revisão independente registrada. A responsável pelo produto integrou o PR.

## Limites

- Nada foi executado em Stage. A nova prontidão só chega lá com a promoção que espera a #469, e precisa ser confirmada antes da #535.
- As demais suítes de navegador não foram executadas. A SPA foi testada com API simulada, e a API real, por HTTP.
- `api.ts` e `navigation/pendingTrackLink.ts` ainda têm partes do monitoramento. Ficam fora de `dashboard/`, não o importam, e a limpeza cabe à #535.

## Documentação

`docs-impact` apontou `backend.md`, `frontend.md`, `infraestrutura.md` e `architecture.md`, atualizados, e `github-workflow.md`, conferido sem necessidade de mudança. `database.md` também mudou. `AGENTS.md` e `CLAUDE.md` não precisaram de edição.

## Integração

O [PR #548](https://github.com/SamiaLuvanice/bestprice/pull/548) entrou em `develop` em 02/01/2027 (`8fb3e9e`), e o
[CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/53301353397) passou.
