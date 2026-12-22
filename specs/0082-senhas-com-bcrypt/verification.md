# Verificação — 0082

Branch: `feature/0082-issue-450-bcrypt-senhas` · Issue #450 · PR #452
Worktree: `.worktrees/feature-0082-issue-450-senhas-bcrypt`
QA local: 2026-12-17 (worktree confirmada; `git rev-parse --abbrev-ref HEAD` → branch acima)

## Critérios de aceite

| Critério | Resultado | Evidência |
|----------|-----------|-----------|
| AC01 — Hash no cadastro/provisionamento | aprovado | `test_add_account_creates_normalized_user_with_bcrypt_hash` (hash `$2b$12$`, senha ausente do valor, `verify_password` OK); `test_provision_user_normalizes_email_and_rejects_duplicate` (`verify_password` após provision). Suite focada inclui `test_signup_http.py`. |
| AC02 — Redefinição pela operação | aprovado | `test_ac01_new_password_replaces_the_old_one`: `verify_password(NEW)` e `not verify_password(OLD)` após `reset_password`. Também `tests/test_password_reset_integration.py` na suite focada. |
| AC03 — Limites 12–1024 | aprovado | `test_password_length_bounds` (11/12/1024/1025); `test_hash_password_accepts_1024_character_password`; `test_ac04_limits_are_inclusive` (reset). Mensagens PT inalteradas em account rules / signup / provision / reset. |
| AC04 — Custo constante na falha | aprovado | `test_every_credential_failure_runs_exactly_one_bcrypt_of_equal_cost` (senha errada, e-mail sem conta, senha/e-mail longos → 401 e exatamente 1 `verify_password` com `$2b$12$`); `test_dummy_hash_uses_the_same_bcrypt_parameters_as_real_hashes`. |
| AC05 — Hash legado scrypt não autentica | aprovado | `test_legacy_scrypt_hash_does_not_authenticate`: `verify_password` retorna `False` para prefixo `scrypt$…`. |
| AC06 — Contrato HTTP inalterado | aprovado | Diff `origin/develop...HEAD`: sem alterações em `frontend/`; `backend/app/auth/routes.py` só muda docstring (scrypt→bcrypt). Rotas/schemas de login/cadastro intocados; suite `test_signup_http.py` + `test_login_http.py` verdes. |

## Comandos executados nesta sessão QA

```text
# Suite focada (auth / senha / provision / reset)
cd backend
uv run pytest tests/test_login_http.py tests/test_account_rules.py \
  tests/test_signup_privacy_integration.py tests/test_password_reset.py \
  tests/test_password_reset_integration.py tests/test_signup_http.py \
  tests/test_user_provision.py -q --tb=short
→ 133 passed, 9 skipped, 1 warning in 44.58s

# Nodeids alinhados aos ACs
uv run pytest \
  tests/test_account_rules.py::test_add_account_creates_normalized_user_with_bcrypt_hash \
  tests/test_account_rules.py::test_hash_password_accepts_1024_character_password \
  tests/test_account_rules.py::test_password_length_bounds \
  tests/test_login_http.py::test_every_credential_failure_runs_exactly_one_bcrypt_of_equal_cost \
  tests/test_login_http.py::test_dummy_hash_uses_the_same_bcrypt_parameters_as_real_hashes \
  tests/test_login_http.py::test_legacy_scrypt_hash_does_not_authenticate \
  tests/test_password_reset.py::test_ac01_new_password_replaces_the_old_one \
  tests/test_password_reset.py::test_ac04_limits_are_inclusive \
  tests/test_user_provision.py::test_provision_user_normalizes_email_and_rejects_duplicate \
  -v --tb=short
→ 13 passed, 1 warning in 13.86s
```

## Portões

| Fonte | Resultado |
|-------|-----------|
| Suite focada local (acima) | **133 passed**, 9 skipped — executada nesta sessão |
| `node .agents/scripts/gates.mjs --scope backend` | **não reexecutado** nesta sessão QA (evita duplicar ~720 testes; ver CI) |
| PR #452 checks (`gh pr checks 452`, 2026-12-17) | Observado: `quality / Backend` pass, `quality / Frontend` pass, `quality / Automation` pass, agregador `CI` pass |

## Revisão independente

- `arch-reviewer` (2026-12-17): **aprovado**, sem bloqueantes. Achado baixo: `bcrypt.checkpw` em hash `scrypt$…` falha rápido (~ms) vs dummy (~centenas de ms) — esperado sem dual-verify (AC05); não bloqueia merge.

## CI (PR #452)

Run [50159834839](https://github.com/SamiaLuvanice/bestprice/actions/runs/50159834839): **success**.
Todos os checks: `quality / Backend`, `Frontend`, `Automation`, `PR policy`, `Commit policy`, `Secrets`, agregador `CI`, Cloudflare Pages.

## Integração

- PR #452 **MERGED** em `develop` em 2026-12-17 (`b8bd20f`). Issue #450 fechada.
- Spec marcada `implementada` (chore #453).

## Pendências operacionais

- Contas locais com hash `scrypt$…` precisam ser recriadas ou redefinidas (sem migração automática — esperado pela spec).
- Branch órfã `feature/0082-issue-450-senhas-bcrypt` (PR #451) pode ser removida com confirmação explícita (`-D` / delete remoto).
