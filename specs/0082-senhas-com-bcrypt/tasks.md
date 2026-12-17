# Tarefas — 0082

Cada tarefa só fecha com evidência registrada em `verification.md`.

## Preparação

- [x] P1 — Issue #450, branch e worktree `feature/0082-issue-450-senhas-bcrypt` a partir de `origin/develop`.
- [x] P2 — Spec e plano com decisões 1C (sem migração) e 2A (SHA-256 + bcrypt, limite 12–1024).

## Backend

- [x] B1 — Dependência `bcrypt` em `backend/pyproject.toml` e instalação no ambiente da worktree.
- [x] B2 — Testes Red: asserções de formato/custo passam a exigir bcrypt (login, account rules, signup privacy).
- [x] B3 — `security.py`: `hash_password` / `verify_password` com SHA-256 + bcrypt (`rounds=12`); dummy hash na importação.
- [x] B4 — Comentários em `routes.py`, `reset_password.py` e `login_limiter.py` alinhados ao bcrypt.
- [x] B5 — Gates do backend: ruff e pytest com contagem positiva (720 passed, 129 skipped).

## Documentação e entrega

- [x] D1 — `docs/apps/backend.md` sem menções operacionais a scrypt para senhas de usuário.
- [x] D2 — `verification.md` com comandos e resultados reais.
- [ ] D3 — `doc-sync-onboarding` por último; PR para `develop` com `Closes #450`.
