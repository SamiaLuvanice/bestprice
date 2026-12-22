# Plano — 0082

Spec: [spec.md](spec.md) · Issue #450 · Branch `feature/0082-issue-450-senhas-bcrypt`

Troca o armazenamento de senhas de `hashlib.scrypt` (formato `scrypt$salt$digest`) para
a biblioteca `bcrypt`, com pré-hash SHA-256 da senha em UTF-8 antes de `hashpw`/`checkpw`,
para preservar o limite de 12–1024 caracteres sem o teto de 72 bytes do bcrypt.

## Contrato REST

Sem mudança de rotas, status, códigos de erro ou mensagens. Login, cadastro e reset
continuam iguais do ponto de vista HTTP. A coluna `users.password_hash` (VARCHAR 255)
já comporta o hash bcrypt ASCII (`$2b$12$…`, ~60 caracteres).

## Decisões caras de reverter

1. **bcrypt + SHA-256 pré-hash.** `digest = sha256(password.encode("utf-8")).digest()`
   (32 bytes) entra no bcrypt. Mantém AC03 sem reduzir o máximo. Alternativa descartada:
   cortar o máximo em 72 caracteres (quebraria validação e textos do frontend).
2. **Sem dual-verify / sem rehash no login.** Ambiente de teste (decisão 1C): hashes
   `scrypt$…` deixam de autenticar (AC05). Alternativa descartada: aceitar scrypt e
   migrar no sucesso (mais código e risco de timing assimétrico).
3. **Custo `rounds=12`.** Padrão usual do `bcrypt.gensalt`; o dummy hash na importação
   usa os mesmos parâmetros para AC04.
4. **API pública inalterada.** `hash_password` / `verify_password` /
   `DUMMY_PASSWORD_HASH` / `DUMMY_PASSWORD` permanecem o ponto único; call sites só
   trocam comentários que citam scrypt.

## Camadas e arquivos

| Camada | Arquivo | Mudança |
|--------|---------|---------|
| Dependência | `backend/pyproject.toml` | adicionar `bcrypt` |
| Segurança | `backend/app/auth/security.py` | scrypt → SHA-256 + bcrypt |
| Comentários | `backend/app/auth/routes.py`, `reset_password.py` | “scrypt” → bcrypt |
| Testes | `test_login_http.py`, `test_account_rules.py`, `test_signup_privacy_integration.py` | asserções de formato |
| Docs | `docs/apps/backend.md` | descrever bcrypt + pré-hash e timing |

## Riscos

- Contas de teste locais param de entrar até recriação/reset — esperado e documentado.
- Importar `bcrypt` na partida torna o `DUMMY_PASSWORD_HASH` um pouco mais lento na
  importação do módulo; aceitável e já ocorria com scrypt.
- Versões recentes de `bcrypt` recusam senha > 72 bytes; o pré-hash evita isso.

## Ordem

Testes Red que exigem formato bcrypt → `security.py` + dependência → Green → comentários
e docs → gates backend → `doc-sync-onboarding`.
