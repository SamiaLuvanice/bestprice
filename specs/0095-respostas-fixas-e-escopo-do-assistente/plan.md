# Plano 0095

## Contrato

Sem mudança em rotas, corpos, eventos SSE ou códigos de erro. A resposta fixa sai como resposta normal do assistente, com `grounding` nulo. A promessa falsa usa o `ai_guardrail_blocked` (422) existente.

## Desenho

- `backend/app/research/fixed_answers.py` (novo): textos e regras em ordem; a primeira que reconhece a pergunta responde.
- `service.py`: consulta a resposta fixa na reserva (para não gastar cota) e no lugar da chamada ao Gemini, nas rotas JSON e SSE. Idempotência, gravação e verificações de saída continuam as mesmas.
- `guardrails.py`: regra `scope_claim`, conferida por oração, com exceção para negação e condição. Vale também para a análise de comparação.

## Decisões

- **Regras em vez de classificador por IA:** custo zero e resultado previsível. A perda é não reconhecer paráfrases, que seguem para a IA como hoje.
- **Mensagem longa ou com duas perguntas vai para a IA:** melhor gastar uma chamada do que ignorar parte do pedido.
- **Sem consumo de cota:** não há chamada externa. A gravação extra é comparável à de salvar comparações, que já não tem cota.
- **Bloquear em vez de reescrever a promessa:** reescrever poderia mudar o sentido do restante da resposta.
- **Histórico fora da regra:** bloquear mensagens antigas inutilizaria conversas existentes.

## Riscos

Falso positivo em pergunta de compra ou em recusa correta: coberto por testes e pela conferência nas respostas reais do estudo.
