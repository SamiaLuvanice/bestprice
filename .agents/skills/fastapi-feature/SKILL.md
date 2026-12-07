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

- Modelos SQLAlchemy no `models.py` do domínio, com sessão vinda de `app/db.py`. Não
  abra conexão por fora da sessão.
- Toda mudança de esquema é uma revisão Alembic nova em `backend/alembic/versions/`, com
  `revision` e `down_revision` explícitos e `downgrade` implementado. Tabela nova
  habilita Row Level Security, como as anteriores (ver `docs/database.md`). Não edite
  revisão já aplicada.
- Dinheiro é `NUMERIC` com escala definida, e instante é `timestamptz` (ver
  datetime-pipeline). Use transação quando a regra exigir atomicidade, e trate
  concorrência e duplicidade com restrição no banco, não só no código.
- Consulta textual só com parâmetros. Nunca use dados de um volume pessoal como fixture.

## Testes

- `TestClient` para status, headers e JSON do contrato, com sucesso e erro principal. O
  dublê fica na fronteira (banco, relógio, cliente do marketplace) e não no meio da regra.
- Persistência nova, migração ou regra de concorrência exige um teste de integração com
  PostgreSQL real, isolado por `TEST_DATABASE_URL`. Sem essa variável o teste é pulado,
  e teste pulado não é evidência: registre o teste executado com a contagem.
- Rode os portões do escopo com `node .agents/scripts/gates.mjs --scope backend`
  (inclui complexidade; ver skill `quality-gates`) e registre o resultado em
  `verification.md`.
