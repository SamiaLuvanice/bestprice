# Verificação — 0082

Branch: `feature/0082-issue-450-senhas-bcrypt` · Issue #450
Worktree: `.worktrees/feature-0082-issue-450-senhas-bcrypt`

## Critérios de aceite

| Critério | Resultado | Evidência |
|----------|-----------|-----------|
| AC01 — Hash no cadastro/provisionamento | aprovado | `test_add_account_creates_normalized_user_with_bcrypt_hash`; hashes `$2b$12$`; login via suite de signup/provision |
| AC02 — Redefinição pela operação | aprovado | `tests/test_password_reset.py` + integração: `verify_password` com nova senha |
| AC03 — Limites 12–1024 | aprovado | `test_hash_password_accepts_1024_character_password`; regras existentes de account rules |
| AC04 — Custo constante na falha | aprovado | `test_every_credential_failure_runs_exactly_one_bcrypt_of_equal_cost`; `test_dummy_hash_uses_the_same_bcrypt_parameters_as_real_hashes` |
| AC05 — Hash legado scrypt não autentica | aprovado | `test_legacy_scrypt_hash_does_not_authenticate` |
| AC06 — Contrato HTTP inalterado | aprovado | Sem mudança de rotas/schemas; frontend não tocado |

## Portões

| Comando | Resultado |
|---------|-----------|
| `uv run ruff check .` (via `gates.mjs --scope backend`) | All checks passed |
| `uv run pytest -q` | **720 passed**, 129 skipped (reexecução após 1 falha flaky alheia em `test_research_provider` silence) |
| `backend:complexity` | OK — nenhum bloco rank ≥ D |

### Flake registrado (fora do escopo)

Na primeira passagem de `gates.mjs --scope backend`, `test_total_cap_holds_against_a_silent_or_dribbling_server[silence]` falhou (timeout antes do primeiro `Delta`). Reexecução isolada: 3 passed. Suite completa refeita: 720 passed. Não relacionado a bcrypt.

## Comandos de autenticação focados

```text
uv run pytest tests/test_login_http.py tests/test_account_rules.py \
  tests/test_signup_privacy_integration.py tests/test_password_reset.py \
  tests/test_password_reset_integration.py tests/test_signup_http.py \
  tests/test_user_provision.py -q
→ 133 passed, 9 skipped
```

## Pendências

- Contas locais com hash `scrypt$…` precisam ser recriadas ou redefinidas após o deploy desta branch.
- Revisão independente / merge em `develop` ainda pendentes.
