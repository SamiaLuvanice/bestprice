# Verificação da spec 0078

| Critério | Evidência |
| --- | --- |
| Normalização, dados pessoais, intenção e compras legítimas | `test_research_guardrails.py` cobre NFKC, controles, dados sintéticos, cartão com Luhn, identificadores de produto e links. A revisão encontrou contato codificado em URL; o teste falhou com o endereço visível e passou após verificar a representação decodificada. |
| Quota, histórico e análise | `test_research_http.py` verifica recusa antes da reserva, máscara no contexto, título e replay, proteção dos delimitadores e preservação dos campos manuais. O teste da janela confirmou que mensagens antigas fora do contexto não impedem uma nova compra. |
| Resposta pública | Os testes de HTTP e SSE verificam que a saída bloqueada não cria mensagens nem libera texto parcial. A resposta com preço recebe rótulo de referência. A regressão de expansão Unicode verifica o limite do texto final. |
| Fontes e sugestões | `test_research_grounding.py` cobre hosts privados, esquemas, atributos e marcação inválida. `test_research_legacy_grounding.py` demonstrou em Red e Green a leitura de uma mensagem antiga com fonte HTTP. Testes de UI verificam iframe isolado, CSP, links e marcação literal em mensagens. |
| Gemini | Testes com transporte controlado conferem segurança explícita, rejeição no prompt ou no candidato e encerramento sem fallback por segurança. As respostas do provedor são simuladas. |
| Política e operação | Os testes de política verificam bloqueio por configuração, falha fechada com política inválida e logs com identificador, ação e regra. O guia do backend documenta formatos, limites e extensão. |
| Concorrência | Na primeira execução com PostgreSQL, três testes detectaram uma transação aberta durante HTTP. O serviço passou a usar o UUID já conhecido antes da chamada. A reexecução completa do backend passou. |

## Portões e revisão

- `node .agents/scripts/gates.mjs --skip-install` executou os portões após `uv sync --locked --extra dev` e `npm ci --offline --no-audit`. Passaram lint e build do frontend, 117 testes de automação, validação do harness e orçamento de imagens.
- A revisão independente identificou dados pessoais codificados em URLs, filtragem do histórico fora da janela e tratamento de HTML malformado. Cada ponto recebeu correção e teste de regressão.
- `node .agents/scripts/docs-impact.mjs --strict` confirmou as atualizações de README, arquitetura e guias de backend, frontend e infraestrutura. O fluxo do harness e suas instruções permanecem válidos.
- A validação utiliza PostgreSQL 18 descartável e transporte Gemini controlado. A qualidade da classificação em conversas reais e a aceitação de sugestões reais do Google permanecem fora desta execução.

- Frontend final com `npm test -- --run --maxWorkers=3`: 69 arquivos e 983 testes passaram. A primeira rodada tinha dois timeouts por arquivo sob alta concorrência e uma asserção que usava um matcher de DOM em um documento separado. A asserção passou a ler o atributo da meta tag diretamente.
- A segunda revisão independente conferiu as correções e o limite de saída, executou 118 testes focados e encerrou sem bloqueadores.
- Backend final com `node .agents/scripts/gates.mjs --scope backend --skip-install` e `TEST_DATABASE_URL` descartável: 798 testes passaram. Quatro foram pulados (dois planos de consulta na variante SQLite e dois testes de inicialização POSIX no Windows). Ruff e complexidade passaram, sem blocos de rank D ou superior.
- No primeiro CI Linux, o HTMLParser aceitou uma declaração marcada que a versão local rejeitava. A política agora recusa essa sintaxe explicitamente antes do parser. O teste de regressão é o mesmo nos dois ambientes.

## Integração em develop

Em 10/12/2026, o [PR #437](https://github.com/SamiaLuvanice/bestprice/pull/437) foi integrado pelo commit `6dcb183`, após a [execução final do CI](https://github.com/SamiaLuvanice/bestprice/actions/runs/48660309539) passar com a branch atualizada. A [issue #354](https://github.com/SamiaLuvanice/bestprice/issues/354) foi encerrada.
