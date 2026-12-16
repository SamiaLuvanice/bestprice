# Plano 0080

## Contrato preservado

POST /api/ai/chat e /api/ai/chat/stream recebem request_id, message e conversation_id opcional. POST /api/comparisons/{id}/analyze recebe request_id e version. Autenticação e verificação de propriedade permanecem obrigatórias. Sucesso mantém HTTP 200 com JSON ou SSE. Recusa antes da reserva devolve HTTP 422 JSON com error.code ai_guardrail_blocked e error.message em português, antes de abrir o fluxo. Falha interna mantém 503 ai_guardrail_unavailable.

## Sequência e riscos

1. Em backend/tests/test_research_http.py e test_research_stream.py exercitar dados sintéticos, auditoria e ausência de efeitos. Preservar e-mail e consultas legítimas.
2. Em backend/app/research/guardrails.py reutilizar o detector da saída após normalização, antes de mascarar. Bloquear evita encaminhamento parcial. Em service.py identificar histórico na chamada de entrada para orientar recuperação. Sem migração ou alteração do frontend.
3. Cobrir falso positivo em token físico e anúncio MLB. Os padrões reconhecem formatos conhecidos, sem garantia universal. Conferir gates, documentação, revisão e QA.
