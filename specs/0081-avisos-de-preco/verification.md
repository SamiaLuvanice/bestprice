# Verificação 0081

## Reprodução e aceite

Em backend, python -m pytest -q tests/test_research_guardrails.py -k stock reproduziu o bloqueio de estoque confirmado e a ausência de ressalva no estoque não confirmado. Os dois passaram após separar o estado do estoque. Com -k unlabeled, a oferta B saiu sem aviso antes da correção e passou depois.

A QA executou python -m pytest -p no:cacheprovider tests/test_research_http.py tests/test_research_stream.py tests/test_research_guardrails.py -k "price_response or stock or unlabeled" -q --tb=short. Passaram 19 casos naquela revisão, incluindo os cinco exemplos em cada um dos três fluxos.

- Os dois estados do estoque e o valor de R$ 100 permaneceram no texto com uma ressalva geral.
- O aviso de A permaneceu intacto e B recebeu o rótulo depois de R$ 120.
- O aviso geral existente permaneceu idêntico.
- A confirmação de preço com estoque não confirmado gerou 422 ai_guardrail_blocked no chat e na comparação. No SSE houve apenas progresso e erro, sem delta, conclusão ou mensagem salva.

Provedor simulado, sem chamada externa. As regras reconhecem construções explícitas em português. Frases ambíguas podem receber aviso adicional ou bloqueio conservador.

## Revisão

A revisão independente encontrou uma confirmação conjunta em lista, um aviso direcional aplicado a ofertas posteriores e ressalvas coletivas duplicadas. Quatro regressões falharam antes da correção. Restringimos a exceção ativa de estoque a frases isoladas e distinguimos acima, abaixo e ambos. O revisor aprovou a nova versão após executar os 40 testes de test_research_guardrails.py. Sem alteração de persistência, contrato, logs ou cálculo monetário.

## Portões

Com node .agents/scripts/gates.mjs --only install e --scope frontend,automation --skip-install, passaram lint, 1.017 testes, build, 117 testes de automação, harness e orçamento de imagens. npm ci informou 13 vulnerabilidades na árvore existente. Nenhuma dependência foi alterada.

Na primeira execução de node .agents/scripts/gates.mjs --scope backend --skip-install com PostgreSQL 18 local, passaram lint, complexidade e 837 testes, com quatro skips. O caso silence de test_total_cap recebeu 504 antes do primeiro delta. A repetição usa outro banco temporário com o mesmo limite de tempo.

O relatório de complexidade com --changed origin/develop não apontou blocos de rank D ou superior. O script docs-impact.mjs indicou docs/apps/backend.md e docs/architecture.md. Ambos foram atualizados e as instruções de AGENTS.md e CLAUDE.md continuam válidas.

Na repetição final com PostgreSQL 18, lint e complexidade passaram (7 testes do relatório). O pytest registrou 843 passes e 4 skips, incluindo duas variantes de plano de consulta e dois testes POSIX no Windows. O teste de timeout passou sem ajustes. Os dois servidores temporários foram encerrados.
