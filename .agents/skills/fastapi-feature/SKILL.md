---
name: fastapi-feature
description: Implementar endpoint, regra, persistência PostgreSQL ou testes no backend FastAPI desta aplicação.
---

# Feature FastAPI

Leia spec, plan (contrato pela skill `api-contract`) e as regras architecture, backend,
errors, datetime-pipeline e testing antes do código. Siga a skill `tdd`: o teste novo
falha pela razão esperada antes da implementação.

## Endpoint e regra

- Organize por domínio em `backend/app/<domínio>/`, seguindo os módulos existentes.
  Crie módulo novo só quando a responsabilidade não couber em nenhum deles.
- Modelo Pydantic para payload. Handler fino: valida entrada e traduz a saída HTTP. A
  regra fica em função ou serviço testável.
- Banco, relógio e serviços externos entram por parâmetro ou `Depends`. A configuração
  vem do ambiente.
- Erro conhecido vira o status e o corpo do contrato, sem detalhe interno (ver errors.md).

## Persistência

- Modelos SQLAlchemy no `models.py` do domínio. Um módulo de modelos novo é importado
  em `backend/alembic/env.py`, senão a migração não o enxerga.
- Use a sessão de `app/db.py` (`get_session`). Conexão dedicada só com motivo registrado,
  sempre com context manager: a trava advisory de `products/locking.py` e o health de
  `health.py` são os casos existentes.
- Toda mudança de esquema é uma revisão Alembic nova em `backend/alembic/versions/`, com
  `revision` e `down_revision` explícitos e `downgrade` implementado. A exceção é
  downgrade que reabriria acesso, como o de RLS, que falha de propósito com justificativa.
  Tabela nova habilita Row Level Security, como as anteriores (ver `docs/database.md`).
  Não edite revisão já aplicada.
- Dinheiro é `NUMERIC` com escala definida, e instante é `timestamptz` (ver
  datetime-pipeline). Use transação quando a regra exigir atomicidade. Trate duplicidade
  com restrição única no banco, não só com verificação no código. Para concorrência,
  bloqueie a linha com `with_for_update` ou use trava advisory da transação
  (`pg_advisory_xact_lock`), como nos módulos existentes. O trabalho sobre uma publicação
  compartilhado entre requisições e worker usa `listing_lock` de `products/locking.py`.
- Consulta textual só com parâmetros. Nunca use dados de um volume pessoal como fixture.

## Testes

- `TestClient` para status, headers e JSON do contrato, com sucesso e erro principal. O
  dublê fica na fronteira (banco, relógio, cliente do marketplace) e não no meio da regra.
- Persistência nova, migração ou regra de concorrência exige um teste de integração com
  PostgreSQL real, isolado por `TEST_DATABASE_URL`, cobrindo também a falha controlada de
  conexão ou consulta quando a rota depende do banco. Sem essa variável o teste é pulado,
  e teste pulado não é evidência: não trate ausência de banco como skip silencioso do
  portão; rode com o banco e registre o teste executado com a contagem.
- Rode os portões do escopo com `node .agents/scripts/gates.mjs --scope backend`
  (inclui complexidade; ver skill `quality-gates`) e registre o resultado em
  `verification.md`.
