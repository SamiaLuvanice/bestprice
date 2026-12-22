---
numero: 0080
titulo: Privacidade na entrada do assistente
tipo: melhoria
prioridade: P2
status: pronta
toca: [backend]
depende_de: [0078]
issue: https://github.com/SamiaLuvanice/bestprice/issues/446
agente_sugerido: backend
---

# 0080 — Privacidade na entrada do assistente

## Problema

Quem cola uma oferta pode incluir uma credencial por engano. Hoje um texto que a proteção de saída reconhece como sensível pode passar intacto pela entrada e integrar o contexto enviado ao provedor.

## Comportamento esperado

Antes de gastar cota, o assistente recusa qualquer nova geração cujo contexto contenha uma credencial reconhecível pelas regras de saída. A pessoa recebe orientação em português para retirar o dado e tentar novamente.

## Critérios de aceite

- [x] No chat comum e no SSE, uma credencial fictícia reconhecida na mensagem atual causa 422 com ai_guardrail_blocked, sem texto parcial, consumo de cota ou chamada ao provedor.
- [x] Aplicar a mesma recusa ao histórico reutilizado e ao nome, detalhes, URL ou finalidade de uso de uma comparação enviada para análise. Se a credencial estiver no histórico, indicar uma nova conversa.
- [x] A recusa não cria título, mensagem ou análise. Resposta, registros novos e logs não contêm a credencial. A auditoria identifica solicitação, regra e ação.
- [x] A pessoa consegue reenviar a consulta corrigida em nova solicitação. Uma pergunta sobre preço de um token físico e um anúncio com identificador MLB continuam aceitos.
- [x] O mascaramento padrão de e-mail e o bloqueio de credenciais na saída permanecem ativos.

## Fora de escopo

Alterar dados antigos, impedir o cadastro manual de comparações, trocar o provedor, rever preços ou classificação de assunto e mudar o formato público de erros.

## Perguntas em aberto

Nenhuma. A revisão definiu bloqueio integral e orientação para iniciar nova conversa quando a credencial estiver no histórico.
