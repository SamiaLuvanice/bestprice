# Verificação 0080

## Contrato e revisão

A revisão da spec aprovou o contrato 422 e pediu orientação de recuperação para histórico. A revisão independente do diff aprovou a arquitetura. A complexidade de _check_intent passou de 3 para 5, ainda no rank A. QA confirmou 80 testes em test_research_http.py e test_research_guardrails.py, incluindo mascaramento de e-mail e bloqueio na saída.

## Reprodução com provedor simulado

Em backend, python -m pytest -q tests/test_research_http.py tests/test_research_stream.py -k input_credential --tb=short demonstrou seis respostas 200 onde se esperava 422, no chat, SSE e nos quatro campos da comparação. Após bloquear credenciais, os cinco casos HTTP passaram. Os dois novos testes de histórico falharam pela ausência da orientação para iniciar nova conversa, antes da diferenciação do histórico.

A cobertura verifica auditoria sem conteúdo, ausência de chamada ao provedor, consumo de cota e persistência indevidos, e recuperação com mensagem legítima. Nenhum dado real ou chamada externa de IA foi usado.
Após a orientação específica para histórico, a execução focada passou nos oito casos, incluindo SSE com resposta JSON antes da abertura do fluxo. Houve aviso de depreciação do cliente de testes Starlette.

## Portões e documentação

Em node .agents/scripts/gates.mjs com PostgreSQL 18 temporário, passaram lint, complexidade (7 testes, nenhum bloco D+), frontend (1.017 testes e build), automações (117 testes), harness e limite de imagens. No backend, 818 passaram, 4 foram pulados e o cenário silence de test_total_cap recebeu timeout antes do primeiro trecho. No sandbox, os três cenários de temporização falharam. Fora dele, com conexão direta ao servidor local, python -m pytest tests/test_research_provider.py -k total_cap -q passou nos três, sem alterar limites ou testes.

O mapa docs-impact indicou docs/apps/backend.md e docs/architecture.md. A revisão documental atualizou ambos com o momento da recusa e a recuperação. Instruções do harness permanecem iguais.

Na repetição com PostgreSQL 18 isolado, NO_PROXY para loopback e PYTEST_ADDOPTS=-rs, node .agents/scripts/gates.mjs --scope backend --skip-install aprovou lint, complexidade e pytest. Foram 819 passes e 4 skips (duas variantes de plano de execução exclusivas do PostgreSQL e dois testes POSIX no Windows). Os dois servidores temporários foram encerrados.
