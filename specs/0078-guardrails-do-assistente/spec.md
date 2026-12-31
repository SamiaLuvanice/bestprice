---
numero: 0078
titulo: Guardrails do assistente
tipo: feature
prioridade: P1
status: implementada
toca: [backend, frontend, contrato]
depende_de: [0034, 0047]
issue: https://github.com/SamiaLuvanice/bestprice/issues/354
agente_sugerido: fullstack
---
# Guardrails do assistente

> **Revisada pela [0100](../0100-assistente-sem-monitoramento/spec.md)** em 31/12/2026: o Assistente não orienta mais a monitorar preços nem a criar alertas.

Pessoas que pesquisam compras podem compartilhar dados pessoais inadvertidamente ou receber conteúdo inseguro vindo do modelo ou da pesquisa web.

## Critérios de aceite

- Normalizar Unicode e remover controles, bloquear instruções de troca de papel ou revelação de prompt e pedidos claramente fora de escopo antes da cota.
- Mascarar CPF, cartão válido por Luhn, e-mail e telefone antes do envio e avisar a pessoa. Delimitar dados externos e verificar histórico reutilizado.
- Antes da persistência e exibição, proteger trechos de instruções internas, segredos e dados pessoais. Só admitir links HTTPS públicos válidos. Exibir texto como texto.
- Aplicar segurança explícita no Gemini. Bloqueio de segurança termina a tentativa com erro em português e sem texto parcial.
- Identificar preços sem fonte como não verificados. No SSE, liberar conteúdo somente após conferir a geração completa.
- Centralizar políticas configuráveis, falhar de modo fechado e auditar decisões com identificador da solicitação, regra e ação sem conteúdo.
- Demonstrar casos adversariais e compras legítimas em pytest e documentar limites e extensão.

## Fora de escopo

Moderação paga, revisão humana, troca de provedor e alterações em fluxos sem IA.

## Perguntas em aberto

O grounding nativo ocorre dentro do Gemini. O aplicativo pode delimitar seu próprio contexto e inspecionar o resultado retornado.
