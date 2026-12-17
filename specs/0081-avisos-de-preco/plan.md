# Plano

Manter entradas, respostas de sucesso e erros das rotas de chat, stream e análise. Bloqueio continua 422 ai_guardrail_blocked ou evento error no SSE iniciado.

Em backend/app/research/guardrails.py separar expressões explícitas de estoque antes de decidir sobre alegações de preço. Preservar bloqueio antes de considerar avisos. Identificar ressalvas gerais e adjacentes ao valor. Um aviso único no rodapé continua adequado quando nenhum preço tem rótulo. Com cobertura parcial, completar só os valores pendentes. Dividir apenas por frase confundiria ofertas na mesma frase e pontuação de moeda.

Riscos de linguagem ambígua e números formatados exigem exemplos em test_research_guardrails.py, test_research_http.py e test_research_stream.py. Sem persistência nova ou migração.
