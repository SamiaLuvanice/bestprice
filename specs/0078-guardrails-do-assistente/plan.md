# Plano

POST /api/ai/chat, sua variante SSE e POST /api/comparisons/{id}/analyze conservam autenticação e respostas de sucesso. O envelope ApiError existente transporta a recusa em português (422 ai_guardrail_blocked) e falha interna de verificação (503). No SSE já iniciado, o erro usa o evento terminal existente.

O serviço verifica mensagens e contexto antes da reserva de cota, preserva a identidade original para idempotência e confere a geração final antes de gravar ou emitir texto. Avisos integram a resposta textual existente. A análise não altera os dados manuais da comparação.

guardrails.py fornece input_text(text, request_id) -> str e output_text(text, request_id, prompts) -> str, com marcador de PII e aviso constante. A validação compartilhada de URLs fica em grounding.py (https_host). O adaptador Gemini distingue bloqueios e aplica safetySettings também no fallback. Conferir metadados e HTML de sugestões antes da saída. Testar com transporte controlado, sem chamadas reais ao Gemini.

No histórico e no replay, validar novamente as URLs e o HTML de sugestões gravados por versões anteriores. O iframe do React usa CSP para bloquear recursos externos. PostgreSQL deve liberar a transação antes de qualquer chamada ao Gemini. A seleção de histórico respeita o orçamento de caracteres antes de analisar cada mensagem.
