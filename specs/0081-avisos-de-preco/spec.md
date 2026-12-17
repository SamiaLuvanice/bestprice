---
numero: 0081
titulo: Avisos de preço no assistente
tipo: melhoria
prioridade: P2
status: pronta
toca: [backend]
depende_de: [0078]
issue: https://github.com/SamiaLuvanice/bestprice/issues/448
agente_sugerido: backend
---

# Avisos de preço no assistente

## Problema

Quem compara ofertas pode receber preços sem ressalva ou perder a resposta quando o modelo informa a situação do estoque.

## Comportamento esperado

A pessoa deve distinguir estoque de preço e saber quais valores carecem de verificação.

## Critérios de aceite

- Preservar “Estoque confirmado.” e “Estoque não confirmado.” seguidos de “Preço de R$ 100.” e avisar sobre o preço.
- Em “Oferta A por R$ 100 (não verificado). Oferta B por R$ 120.”, marcar B uma vez e preservar A.
- Manter sem repetição um aviso que cobre todos os valores.
- Bloquear “Preço confirmado de R$ 100” mesmo com estoque não confirmado.
- Demonstrar os resultados em português no chat, SSE e análise de comparação sem expor conteúdo parcial bloqueado.

## Fora de escopo

Contrato de erros, novas fontes, provedor, monitoramento, filtro de assunto e interface.

## Perguntas em aberto

Sem dúvidas impeditivas. Assume-se que uma ressalva geral explícita em plural vale para toda a resposta.
