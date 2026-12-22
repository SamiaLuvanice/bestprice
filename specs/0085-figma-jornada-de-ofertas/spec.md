---
numero: 0085
titulo: Jornada de descoberta e detalhe de ofertas no Figma
tipo: feature
prioridade: P1
status: implementada
toca: [frontend]
depende_de: [0039, 0063, 0070, 0084]
issue: https://github.com/SamiaLuvanice/bestprice/issues/461
agente_sugerido: frontend
---

# 0085 — Jornada de descoberta e detalhe de ofertas no Figma

[Tarefa #461](https://github.com/SamiaLuvanice/bestprice/issues/461) ·
[Épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458) · Etapa 03

## Problema

Quem procura uma oferta ainda precisa conhecer um anúncio e informar seu link.
Uma vitrine ajuda a descobrir o que vale conferir e permite entender as
condições antes de abrir o anúncio. Preços condicionados, observações iniciais
e ofertas vencidas exigem indicação clara para que a pessoa decida com os dados
que o BestPrice possui.

## Comportamento esperado

A pessoa autenticada entra em **Ofertas** pela navegação do BestPrice. Ela pode
buscar, filtrar, ordenar e abrir um resultado para ler o preço, o vendedor,
a origem da observação, a validade, o frete, as condições e o motivo da
posição na lista. Ao voltar, encontra a mesma consulta e posição. O
Monitoramento continua oferecendo a entrada por link.

O desenho demonstra o contrato da [0084](../0084-contrato-ofertas-lotes-sinteticos/spec.md).
O preço com cupom aparece com a condição escrita e fica fora de ordenação e
faixa de preço comparável. A confirmação de preço anterior observado habilita
a indicação de queda. A primeira observação, ainda que acompanhada de
referência comercial, fica sem selo de queda. Quando a validade acaba entre
lista e detalhe, o detalhe sinaliza o vencimento e oferece voltar à lista.

A vitrine é utilizável com os dados do contrato. Favoritos e explicação por
IA são incrementos opcionais. Cada um ocupa uma região que pode ser omitida
e salvar um favorito é uma ação distinta de monitorar um anúncio. Salvar ou
remover um favorito preserva a explicação exibida ou o aviso de indisponibilidade.

## Critérios de aceite

- [x] **AC01** — A referência Figma registra arquivo, versão, nós, rotas e dimensões desktop e mobile. Os exemplos usam nomes e imagens fictícios.
- [x] **AC02** — Em ambos os formatos, a pessoa aplica filtros, abre uma oferta, inspeciona as condições e volta à lista com os filtros e a posição preservados. A entrada por link é acessível pela navegação de Monitoramento.
- [x] **AC03** — Há exemplos de carregamento, vitrine vazia, busca sem resultados, oferta vencida, erro com nova tentativa, IA indisponível, imagem ausente e título longo.
- [x] **AC04** — A condição do preço aparece em texto. A primeira observação fica sem selo de queda e a referência comercial se distingue do preço anterior. O desenho indica foco, ordem de teclado, rótulos e requisitos de contraste. Origem, horário, validade, motivo da ordenação e eventual atribuição têm lugar definido.
- [x] **AC05** — O handoff identifica a aprovação de design ou registra a aprovação como pendente e indica os quadros para revisão.
- [x] **AC06** — Em desktop e mobile, salvar ou remover um favorito mantém o estado atual da explicação por IA. Com explicação disponível, o mesmo resumo permanece visível. Com IA indisponível, o aviso permanece visível.

## Fora de escopo

Alterações na SPA, ingestão, remodelagem do Assistente, coleta de ofertas reais,
publicação externa do protótipo e implementação de favoritos ou IA.

## Design aprovado

A responsável pelo produto aprovou em 22/12/2026 a versão Figma
`2435811645034021788` do BestPrice IA, com a entrada **Ofertas** como quarto
destino no desktop e no mobile. A [verificação](verification.md) registra os
quadros aprovados e os fluxos interativos. No exemplo do Figma, C aparece
antes de B ao ordenar pelo menor preço. Na implementação, o empate segue
por ID crescente, conforme o [contrato 0084](../0084-contrato-ofertas-lotes-sinteticos/plan.md).

A linha de atribuição só aparece quando a fonte fornecer o texto. Na
referência aprovada, a origem é sintética e os horários são exibidos em
Brasília.

[Prompt do implementador](prompt-implementador.md)
