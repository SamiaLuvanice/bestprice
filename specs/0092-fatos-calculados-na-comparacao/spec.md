---
numero: 0092
titulo: Fatos calculados na comparação
tipo: melhoria
prioridade: P2
status: implementada
toca: [backend]
depende_de: [0034]
issue: https://github.com/SamiaLuvanice/bestprice/issues/517
agente_sugerido: backend
---

# 0092 — Fatos calculados na comparação

## Problema

Na análise de uma comparação, a IA às vezes inverte números que a própria pessoa informou. No teste de 25/12/2026, disse que uma mochila de R$ 159 era mais cara que a de R$ 219 e que um drone de 1.200 g pesava menos que o de 1,1 kg. Quem confia na síntese pode comprar o produto errado.

## Comportamento esperado

O sistema ordena os preços e converte massas e volumes escritos em unidades diferentes. A IA recebe esses resultados prontos e é orientada a seguir essas ordens e números, podendo fazer outras contas que o uso peça. Quando a descrição é ambígua, o sistema não calcula nada.

## Critérios de aceite

- [x] Dados dois ou três preços, quando a análise é pedida, então a IA recebe os produtos do menor para o maior preço, com empates e produtos sem preço identificados.
- [x] Dadas medidas de massa ou de volume em unidades diferentes, então a IA recebe os valores na mesma unidade e em ordem.
- [x] Dadas medidas contraditórias, embalagens múltiplas, faixas, taxas ou números de leitura dupla, então nenhuma conversão é enviada.
- [x] Termos como "5G" e "8 GB" não são lidos como massa.
- [x] O texto digitado pela pessoa não aparece fora da área de dados não confiáveis.
- [x] Os dados salvos e o formato da resposta da API não mudam.

## Fora de escopo

Preço por quilo ou litro, outras grandezas, exibir os cálculos na tela, corrigir a resposta da IA depois de gerada, chat e instruções de sistema.

## Perguntas em aberto

- Os cálculos orientam a IA, mas não garantem que ela os siga. No teste de 30/12/2026 não houve erro de ordem nem de unidade; ver `verification.md`.
