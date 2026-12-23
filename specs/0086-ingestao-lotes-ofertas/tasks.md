# Tarefas 0086

- [x] T1 · Subir PostgreSQL descartável, apontar `TEST_DATABASE_URL` e rodar o `pytest` do backend. A execução prévia sobrepôs-se às minhas edições, então não vale como linha de base limpa (ver verificação).
- [x] T2 · Regras puras (`rules.py`) com testes que reproduzem os dois lotes da 0084: Green e Refactor, com mutação no lugar do Red inicial, que não foi capturado. Verifica: AC01 (contagens), AC04, AC06 (sem banco).
- [x] T3 · Migration, modelos e teste de migração em banco vazio e com dados, subida e descida. Verifica: AC10.
- [x] T4 · Serviço e repositório com PostgreSQL: lote 1, reenvio, lote 2, retenção. Verifica: AC01, AC02, AC04, AC05, AC06, AC07.
- [x] T5 · Concorrência: mesma chave simultânea e chaves diferentes na mesma identidade. Verifica: AC02, AC03.
- [x] T6 · Rota, configuração, credencial de serviço, limite de pedidos, tamanho e erros planos, com testes HTTP. Verifica: AC08, AC09, AC11.
- [x] T7 · Ligar a retenção ao `purge_database` e a configuração à partida da API. Verifica: AC07, AC08.
- [x] T8 · Portões do backend (`gates.mjs --scope backend`, inclui ruff e complexidade) com contagem positiva (969 aprovados, 4 pulados que não são da descoberta).
- [x] T9 · Revisão independente (arch-reviewer) e QA independente feitas, com os achados corrigidos; `docs-impact`, `verification.md` e `docs/PROGRESS.md` sincronizados; [PR #482](https://github.com/SamiaLuvanice/bestprice/pull/482) integrado em `develop` (`0c2153e`) com CI verde.

Fora desta entrega: lista e detalhe, indicadores, n8n, interface e fonte real.
