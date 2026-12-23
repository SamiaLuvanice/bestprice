---
numero: 0088
titulo: Quedas e mínimos de ofertas com histórico comparável
tipo: feature
prioridade: P1
status: implementada
toca: [backend]
depende_de: [0013, 0081, 0084, 0086]
issue: https://github.com/SamiaLuvanice/bestprice/issues/464
agente_sugerido: backend
---

# 0088 — Quedas e mínimos de ofertas com histórico comparável

[Tarefa #464](https://github.com/SamiaLuvanice/bestprice/issues/464) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 06

## Problema

Uma promoção anunciada pode estar acima de um preço que o BestPrice já observou.
Quem compra vê "de R$ 150,00 por R$ 100,00" e não tem como saber se o valor
realmente caiu, nem se já esteve mais baixo. A [0086](../0086-ingestao-lotes-ofertas/spec.md)
guarda os preços comparáveis, mas nada os interpreta.

## Comportamento esperado

Para cada oferta guardada, o BestPrice produz uma avaliação que separa três fatos:
o desconto que a fonte anuncia, a variação em relação ao último preço diferente
observado e a posição diante do menor preço observado antes do atual. A avaliação
traz motivos estruturados, os valores e uma explicação curta em português. É a
base da API da vitrine (#465), que ainda não existe.

**O que é comparável.** A comparação ocorre só dentro da mesma oferta: mesma origem,
publicação, vendedor e variante, uma unidade, em BRL, com frete fora do preço, sem
cupom, Pix ou benefício pessoal. Outro vendedor, outra variante ou outro anúncio do
mesmo produto de catálogo tem histórico próprio. Um histórico agregado por produto
nunca serve de base para um anúncio.

**Cobertura.** Começa na observação comparável mais antiga guardada e termina na
última conferência da oferta. As observações dentro dela não perdem validade enquanto
a oferta existir. O registro guarda mudanças, não cada conferência, então pode haver
lacunas: um preço praticado entre duas conferências não é conhecido. Nenhuma lacuna é
preenchida ou estimada, e a explicação fala sempre em preço observado, nunca em menor
preço do mercado ou de todos os tempos.

**Contas.** O preço atual nunca entra na própria base. O preço anterior é o último
valor diferente do atual. O mínimo anterior é o menor valor observado antes do atual.
Os percentuais têm duas casas, arredondados uma única vez, com meio para cima, como
no acompanhamento por link. A variação permanece a mesma até a próxima mudança de
preço e informa quando ocorreu.

**Oportunidades.** Só ocupa posição a oferta comparável cujo preço caiu. A ordem é:
novo mínimo primeiro, depois maior queda percentual publicada, depois mudança mais
recente, depois identificador crescente.

**Direitos da fonte.** Uma fonte sem autorização de histórico mostra só o que ela
mesma anuncia. Nenhum anterior, mínimo, variação, cobertura ou desconto calculado
aparece. Fonte desconhecida é tratada como não autorizada.

## Critérios de aceite

- [x] **AC01** — Com 379,00, 500,00 e 400,00 observados nessa ordem, a avaliação indica queda de 20,00% (100,00 a menos) e 21,00 acima do mínimo anterior de 379,00. Com 950,00, 1.000,00 e 900,00, indica queda de 10,00% e novo mínimo, 50,00 abaixo do anterior.
- [x] **AC02** — A primeira observação não traz anterior, queda nem mínimo, mesmo com referência comercial da fonte. Repetir o preço em novas conferências não cria mudança nem altera valores, percentuais ou instante da mudança já existentes.
- [x] **AC03** — Voltar exatamente ao mínimo anterior indica empate, não novo mínimo. Um centavo abaixo é novo mínimo e um centavo acima não é. Uma alta é indicada como alta e não ocupa posição de oportunidade.
- [x] **AC04** — Sem preço anterior, com valor zero no histórico ou com histórico que não contém o preço atual, não há percentual, queda nem mínimo, e o motivo informa a causa.
- [x] **AC05** — No instante exato do fim da validade a oferta deixa de ser comparável; um segundo antes ainda é. Oferta com cupom, Pix ou benefício pessoal, indisponível, com frete desconhecido ou com publicação igual ao catálogo não é comparável. Nenhuma delas ocupa posição de oportunidade.
- [x] **AC06** — O desconto da fonte vem em campo próprio, com referência, diferença e percentual, e nunca altera anterior, mínimo ou ordem. Referência ausente, igual ou menor que o preço não produz desconto.
- [x] **AC07** — Mudar o vendedor ou a variante inicia outra base: a nova oferta não herda anterior nem mínimo, mesmo com o mesmo produto de catálogo. Uma observação atrasada não altera a avaliação.
- [x] **AC08** — Os valores são decimais exatos, com metade de centésimo de ponto percentual arredondada para cima em módulo. Com os mesmos dados e o mesmo instante informado, o resultado e a ordem são idênticos, qualquer que seja a ordem de entrada, inclusive nos empates.
- [x] **AC09** — Para fonte sem autorização de histórico, a avaliação traz só o preço atual e o motivo da restrição, sem ler o histórico guardado. Vale também para fonte desconhecida. As exclusões do AC05 têm precedência: nelas nem o preço comparável aparece.
- [x] **AC10** — Após os dois lotes de referência da [0084](../0084-contrato-ofertas-lotes-sinteticos/plan.md), às 10h30, o preço comparável e o anterior de A, B, C e D coincidem com os da lista publicada no contrato. Às 11h00, B não é mais comparável.
- [x] **AC11** — Avaliar não grava nada: ofertas, histórico, acompanhamentos, alertas e notificações ficam idênticos. O resultado não depende de IA nem de rede.

## Fora de escopo

Rota, lista e detalhe (#465), interface (#466), IA (#468) e fonte real (#469). Sem
alterar os indicadores pessoais do dashboard, sem eleger o menor preço da internet e
sem usar modelo para aritmética. Sem mudança no que a ingestão guarda.

## Perguntas em aberto

Suposições assumidas, sem dúvida impeditiva:

- A Issue pede arredondamento "acordado". Adota-se o que já vale no acompanhamento por link.
- A Issue pede desempate estável sem fixar a ordem principal. A ordem acima foi
  confirmada pela responsável pelo produto em 23/12/2026. A #465 hoje só prevê ordenar por
  recência e preço, e precisa incluí-la.
- A cobertura não informa quantas conferências houve, porque isso não é guardado.
  Medir lacunas exigiria mudar a ingestão, e só faz sentido com a fonte real (#469).
- **Limite herdado da 0086:** se a fonte avisa depois que o item ficou indisponível, sem preço
  ou com frete desconhecido, a ingestão recusa essa entrada e mantém a oferta anterior. A
  avaliação não tem como saber e a oferta segue comparável até vencer. O AC05 vale para o que
  está guardado. Refletir a indisponibilidade exige mudar a ingestão antes da fonte real (#469).
- A retenção apaga uma oferta vencida há mais de 7 dias. Se ela voltar, começa sem histórico.
- A única fonte atual é a fictícia, com histórico permitido. A #469 define os direitos da
  fonte real e também se ela pode ser guardada, o que esta spec não decide.

[Plano](plan.md) · [Tarefas](tasks.md) · [Verificação](verification.md)
