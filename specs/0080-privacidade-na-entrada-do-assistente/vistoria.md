# Vistoria da spec 0078 em d5a08d9

Em backend, python -B -m pytest -q tests/test_research_guardrails.py -p no:cacheprovider passou nos 31 casos. Sondagens locais adicionais com dados fictícios, política padrão, UUID novo e saída sem instruções de sistema deram os resultados abaixo.

| Ordem | Cenário | Observação | Melhoria sugerida |
|---|---|---|---|
| 1 | Entrada com token fictício reconhecido pelo detector de saída | input_text devolveu a mensagem intacta. Em research/service.py, linhas 188–226, o contexto antecede a reserva de cota. | Aplicar o aceite da spec 0080 antes da reserva. |
| 2 | Estoque não confirmado. Preço de R$ 100. | output_text não acrescentou aviso. Com estoque confirmado, bloqueou a saída. | Em research/guardrails.py, linhas 150–162, associar a qualificação ao preço. Testar também duas ofertas com qualificações diferentes. |
| 3 | Quanto custa uma estação com previsão do tempo? | input_text recusou por assunto. | Distinguir recurso do produto de pedido de previsão. Manter a recusa para a previsão isolada. |

Os itens 2 e 3 são propostas independentes. A primeira observação indica risco de envio e persistência pelo fluxo de código, sem comprovar incidente. Sem acesso a conversas reais, provedor, banco ou Stage. Os testes existentes não demonstram o aceite futuro.
