---
numero: 0095
titulo: Respostas fixas e escopo do assistente
tipo: melhoria
prioridade: P1
status: implementada
toca: [backend]
depende_de: [0034, 0080]
issue: https://github.com/SamiaLuvanice/bestprice/issues/525
agente_sugerido: backend
---

# 0095 — Respostas fixas e escopo do assistente

> **Revisada pela [0100](../0100-assistente-sem-monitoramento/spec.md)** em 31/12/2026: o Assistente não orienta mais a monitorar preços nem a criar alertas.

## Problema

Perguntas sobre o próprio BestPrice vão para a IA, que não conhece as regras do produto e pode inventar. No teste de 25/12/2026, ela disse que um monitoramento “foi criado com sucesso” sem nada ter sido criado e garantiu sigilo sem conhecer a política de privacidade. A pessoa pode ficar esperando um aviso que nunca virá.

## Comportamento esperado

Perguntas conhecidas sobre o produto recebem um texto fixo, sem IA. São elas: como monitorar, link recusado, preço ausente, alerta que não veio, pedido para criar alerta, outras lojas, pedido de compra, garantia de cupom ou frete e privacidade. As demais continuam indo para a IA.

Se a IA afirmar ou oferecer uma ação que o chat não executa, a resposta não é exibida e a pessoa recebe uma orientação.

## Critérios de aceite

- [x] Dadas as sete perguntas do estudo que dispensam IA, quando enviadas ao chat, então a resposta é o texto fixo correspondente, a IA não é chamada e a cota diária não muda.
- [x] Dada uma pergunta sobre quem vê ou por quanto tempo ficam as conversas, então a resposta fixa informa o acesso restrito à conta, o processamento pelo Google, os 90 dias e os registros sem o texto das mensagens.
- [x] Dadas perguntas de compra com palavras parecidas, então elas continuam indo para a IA.
- [x] Dada uma mensagem longa ou com mais de uma pergunta, então ela vai para a IA, para nenhuma parte ficar sem resposta.
- [x] Dada uma resposta da IA que afirma ou oferece compra, monitoramento, alerta, cupom ou frete garantido, então a API devolve 422 `ai_guardrail_blocked` com orientação e nada é salvo na conversa.
- [x] Dada uma recusa correta, como “não consigo criar alertas”, então ela é exibida.
- [x] Conversas antigas com uma promessa falsa continuam utilizáveis.
- [x] O formato da API não muda e a resposta fixa funciona igual nas rotas JSON e SSE.

## Fora de escopo

Consultar o estado real do alerta da pessoa, mudar prompt, modelo ou tela e responder com texto fixo quando a IA estiver desligada.

## Perguntas em aberto

- O texto de privacidade repete os avisos que já estão na tela. Aprovado pela responsável pelo produto em 30/12/2026.
- As regras reconhecem expressões conhecidas. Paráfrases ainda podem chegar à IA ou passar pelo bloqueio.
