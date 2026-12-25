---
numero: 0090
titulo: Vitrine de ofertas com busca, filtros e detalhe
tipo: feature
prioridade: P1
status: implementada
toca: [frontend]
depende_de: [0034, 0063, 0085, 0089]
issue: https://github.com/SamiaLuvanice/bestprice/issues/466
agente_sugerido: frontend
---

# 0090 — Vitrine de ofertas

[Tarefa #466](https://github.com/SamiaLuvanice/bestprice/issues/466) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 08

## Problema

Para acompanhar um preço, a pessoa precisa já conhecer o anúncio e colar o link. O BestPrice guarda
ofertas e sabe avaliá-las ([0089](../0089-api-lista-e-detalhe-de-ofertas/spec.md)), e a jornada foi
aprovada no Figma ([0085](../0085-figma-jornada-de-ofertas/spec.md)), mas nenhuma tela mostra isso.

## Comportamento esperado

Quem tem sessão entra em **Ofertas** pelo menu, no desktop e no celular. A lista mostra o que está em
vigor, das observações mais recentes para as mais antigas. A pessoa busca por parte do nome, filtra
por categoria e faixa de preço, muda a ordem e pede mais ofertas quando houver.

Cada oferta traz título, vendedor, preço em reais, hora da observação, validade e a situação do preço:
queda, alta, primeira observação ou condição para pagar aquele valor. O detalhe acrescenta a
procedência, os preços observados, a explicação do cálculo e o motivo da posição na lista.

**Quem disse o quê.** O preço e a referência "de" são da fonte. A queda e os preços anteriores são do
que o BestPrice observou. A tela nunca mistura os dois.

**Voltar.** Ao voltar do detalhe ou dos filtros, a pessoa encontra a mesma lista, com busca, filtros,
ordem, ofertas já carregadas, posição e foco.

**Sair do BestPrice.** O endereço da loja só vira link se for reconhecido para aquela fonte, e a tela
avisa que ele abre em outra aba. Oferta vencida não mostra preço nem link.

**Demonstração.** Enquanto a fonte for fictícia, a lista e o detalhe dizem isso.

Favoritos e explicação por IA não aparecem. Os blocos do Figma foram desenhados para ser omitidos.

## Critérios de aceite

- [x] **AC01** — "Ofertas" é o terceiro dos quatro destinos do menu, no desktop e no celular, e abre a lista. Monitoramento, com a entrada por link, continua no menu e funciona como antes. Sem sessão, o endereço leva ao login e volta à lista ou ao detalhe depois de entrar.
- [x] **AC02** — Busca, categoria, faixa de preço e ordem produzem a consulta correspondente, ficam no endereço da página e sobrevivem a recarregar. Preço digitado como `80`, `80,00` ou `R$ 1.899,90` é aceito. Valor inválido, ou mínimo maior que o máximo, mostra o erro no campo e não consulta.
- [x] **AC03** — Se a pessoa muda o filtro antes de a resposta anterior chegar, só o resultado do último filtro aparece, em qualquer ordem de chegada.
- [x] **AC04** — "Mostrar mais ofertas" acrescenta a página seguinte sem repetir oferta e leva o foco à primeira nova. Se falhar, a lista continua na tela e há nova tentativa. Sem próxima página, o botão não existe.
- [x] **AC05** — Ao voltar do detalhe, pelo link da página ou pelo navegador, a lista reaparece sem nova consulta, com filtros, ofertas carregadas, posição da rolagem e foco na oferta aberta. Ao voltar dos filtros, o foco vai ao botão Filtros.
- [x] **AC06** — Têm textos próprios: carregamento, vitrine vazia, nenhum resultado, fonte indisponível, vitrine desligada, falha de conexão, resposta inválida e sessão expirada. Nova tentativa existe onde repetir pode resolver. Resposta fora do contrato nunca aparece como lista ou detalhe.
- [x] **AC07** — Preço com cupom, Pix ou benefício mostra a condição por escrito na lista e no detalhe. Sem preço anterior, a tela diz isso e não mostra queda. Histórico insuficiente ou não autorizado tem texto próprio. A referência da fonte aparece identificada como tal, separada do preço anterior observado e da queda.
- [x] **AC08** — O detalhe mostra origem, observação, validade no fuso da pessoa, frete e o motivo da posição conforme a ordem escolhida. Aberto por endereço direto, sem lista, omite o motivo da posição.
- [x] **AC09** — O link da loja só aparece para endereço seguro e reconhecido para a fonte, abre em nova aba e avisa isso antes do clique, também ao leitor de tela. Endereço não reconhecido mostra um aviso no lugar.
- [x] **AC10** — Oferta vencida, antes de abrir ou com o detalhe aberto, mostra que venceu, sem preço nem link, e some da lista ao voltar, assim como qualquer outra que tenha vencido no intervalo. Oferta inexistente tem texto próprio.
- [x] **AC11** — Lista, filtros e detalhe funcionam só com teclado, têm nomes acessíveis, anunciam contagem, progresso e erro, e passam na verificação automática de acessibilidade. O detalhe recebe o foco no título, e o foco nunca se perde quando o controle acionado some.
- [x] **AC12** — Em 320, 390, 768, 1280 e 1440 px, e com ampliação de 200%, não há rolagem horizontal, inclusive com título longo, sem espaços ou sem imagem. Alvos de toque têm pelo menos 44 × 44 px. Imagem ausente ou que não carrega mostra o marcador.
- [x] **AC13** — A demonstração é identificada na lista e no detalhe. Percorrer lista, filtros e detalhe só faz leituras: nada é monitorado, alertado ou gravado.
- [x] **AC14** — Com a vitrine desligada, a página explica e oferece o Monitoramento; Assistente, Histórico e Monitoramento seguem iguais. Trocar de conta não mostra lista, filtros ou posição da conta anterior.

## Fora de escopo

Favoritos (#467), explicação por IA (#468), fonte real e seus endereços (#469), Stage (#471),
notificações, landing page, mudança no contrato da API e cálculo de preço no navegador.

## Diferenças em relação ao Figma

A referência é a versão `2435811645034021788`, aprovada em 22/12/2026. O contrato publicado depois
prevalece nestes pontos:

- **Oferta vencida** aparece sem preço: a API responde só que ela expirou (0089, AC04).
- **Vendedor** aparece pelo identificador que a fonte envia. O contrato não tem nome de loja.
- **"Primeira observação"** só quando houve uma única conferência. Se o preço foi conferido de novo e
  não mudou, o texto é "Sem preço anterior".
- **Empate de preço** não promete a leitura mais recente primeiro: a ordem é fixa pelo identificador.
- **Horários** usam o fuso da pessoa, e o detalhe diz qual é, em vez de fixar Brasília.
- **A hora da observação** aparece também na lista, porque é ela que define a ordem padrão.
- **Total de ofertas** não existe na API. Com mais páginas, a tela diz quantas estão sendo mostradas.

## Perguntas em aberto

Suposições assumidas, sem dúvida impeditiva:

- **Categorias.** A API não publica a lista de categorias. O filtro oferece as que apareceram nas
  ofertas já carregadas nesta visita, e a tela diz isso. Uma lista completa exige mudar o contrato, a
  avaliar com a fonte real (#469).
- **Vitrine desligada.** "Ofertas" fica no menu mesmo desligada, como em Stage até a #471, e a página
  explica. Escondê-la exigiria uma consulta a mais em toda tela.
- **Link de parceiro.** Nenhuma fonte atual exige identificação e o contrato não tem campo para isso.
  O lugar fica reservado junto à origem; a #469 define o campo.
- **Oferta sem preço.** Não chega à vitrine: a ingestão recusa e a API sempre envia o valor. Uma
  resposta sem preço é inválida e cai no AC06, nunca em R$ 0,00.
- **Endereços reconhecidos.** Para a fonte fictícia, só o domínio do contrato 0084. Para qualquer
  outra, só o Mercado Livre Brasil, até a #469 definir os da fonte real.
- **Login após sessão expirada** volta à lista sem os filtros: o retorno seguro aceita só caminhos.

[Plano](plan.md) · [Tarefas](tasks.md) · [Verificação](verification.md)
