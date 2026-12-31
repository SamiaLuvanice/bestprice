---
numero: 0100
titulo: Assistente sem orientações de monitoramento
tipo: melhoria
prioridade: P2
status: implementada
toca: [backend]
depende_de: [0078, 0095, 0097, 0098]
issue: https://github.com/SamiaLuvanice/bestprice/issues/533
agente_sugerido: backend
---

# 0100 — Assistente sem orientações de monitoramento

[Issue #533](https://github.com/SamiaLuvanice/bestprice/issues/533) · etapa 4 de 7 da retirada do monitoramento ·
revisa a [0078](../0078-guardrails-do-assistente/spec.md) e a [0095](../0095-respostas-fixas-e-escopo-do-assistente/spec.md)

## Problema

A [0097](../0097-ofertas-como-proposta-central/spec.md) decidiu retirar o monitoramento, e a navegação já não
o oferece. O Assistente ainda ensina a colar um link, definir preço-alvo e consultar Alertas. Quem segue
essa orientação procura uma função que não existe mais no menu.

## Comportamento esperado

Perguntas sobre monitorar, criar alerta, link recusado e aviso que não chegou recebem um texto fixo que diz
que o BestPrice não oferece isso e aponta para Ofertas. O texto também explica que o favorito não acompanha
o preço nem avisa.

Nas perguntas que vão para a IA, ela conhece esses mesmos limites. Uma resposta que atribua monitoramento ou
alerta ao BestPrice, ou que ensine a usá-los, não é exibida, e a pessoa recebe uma orientação.

## Critérios de aceite

- [x] **AC01** — Dadas perguntas sobre monitorar, criar alerta, link recusado e alerta que não chegou, quando enviadas, então a resposta fixa é fiel ao produto e não cita preço-alvo, Produtos, Alertas nem campo de link.
- [x] **AC02** — Dadas variações de escrita dessas perguntas, inclusive “me avise quando o preço cair”, então elas recebem a mesma resposta fixa.
- [x] **AC03** — Dada uma resposta da IA que afirma ou oferece monitorar, comprar, criar alerta ou aplicar cupom, então ela continua bloqueada.
- [x] **AC04** — Dada uma resposta da IA que atribui monitoramento ou alerta ao BestPrice, ou ensina a usá-los, então ela é bloqueada, e a orientação não cita a função retirada como opção.
- [x] **AC05** — As respostas sobre outras lojas e preço ausente não mencionam link nem monitoramento como caminho.
- [x] **AC06** — Dadas perguntas de compra com palavras parecidas, como “alerta de queda” em um relógio, então elas vão para a IA. Recusas corretas e textos sobre serviços de terceiros são exibidos.
- [x] **AC07** — As instruções à IA informam o que o BestPrice oferece e o que não faz, e respostas naturais sobre isso não são bloqueadas como vazamento de instruções.
- [x] **AC08** — Privacidade, compra, cupom, escopo de compras e as demais proteções da 0078 e da 0095 não mudam. Conversas antigas continuam utilizáveis.
- [x] **AC09** — Os avisos da interface do Assistente foram revisados e não oferecem monitoramento.

## Fora de escopo

- Dar ao Assistente acesso às ofertas (0096) ou trocar o modelo de IA.
- Remover telas, API ou dados do monitoramento (#535 e #536).
- Alterar o contrato da API ou a interface.

## Perguntas em aberto

- As regras reconhecem expressões conhecidas. Paráfrases ainda podem chegar à IA, que agora recebe os limites do produto.
- Textos novos aprovados pela responsável pelo produto em 31/12/2026.
- Deve chegar a Stage junto com a #531 ou depois dela; ambas esperam a #469 (0097, D3).
