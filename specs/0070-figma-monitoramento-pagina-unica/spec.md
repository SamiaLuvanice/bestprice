---
numero: 0070
titulo: Quadros Figma do Monitoramento fiéis à página única
tipo: melhoria
prioridade: P3
status: implementada
toca: [design]
depende_de: [0063]
issue: https://github.com/SamiaLuvanice/bestprice/issues/355
agente_sugerido: frontend
---

# 0070 — Quadros Figma do Monitoramento fiéis à página única

Issue: https://github.com/SamiaLuvanice/bestprice/issues/355

## Problema e público

Afeta quem desenha e implementa telas do BestPrice. O Figma é a referência principal de
UI (`docs/apps/frontend.md`), então quem parte dele hoje recebe uma referência
diferente do produto.

A spec 0063 implementou o Monitoramento em página única como híbrido do quadro 0041
(nó 151-11) com o estado vazio do quadro 06 (nó 59-254). Ela usou apenas dados que a
API já fornece. Os quadros continuam mostrando elementos que não foram implementados
porque faltam dados ou contrato:

- anel "Visão dos produtos";
- gráfico agregado com seleção de período;
- busca;
- filtros com contagem;
- coluna Loja;
- indicador "Sem estoque";
- aviso com o robô.

Severidade: P3. Não afeta quem usa o produto. É uma divergência de referência que leva a
retrabalho e a pedidos de funcionalidades sem contrato.

## Resultado esperado

No arquivo Figma BestPrice IA, os quadros do Monitoramento (desktop, mobile e estados)
mostram a página implementada pela 0063. A referência são as capturas em
`specs/0063-monitoramento-pagina-unica/design/` (`desktop.png`, `mobile.png`,
`empty-desktop.png`).

### Com produtos (desktop e mobile)

- Cabeçalho com o título "Monitoramento de preços", a frase "Acompanhe seus anúncios e
  reconheça o melhor momento de comprar." e, ao lado, o link "Ver alertas" com um único
  sino. A página não tem a navegação interna Início / Produtos / Alertas.
- Quatro cartões, cada um com ícone, número e rótulo:
  - "Produtos monitorados";
  - "Baixaram de preço — nas últimas 24h";
  - "Alertas ativos";
  - "Preço-alvo atingido — no alvo agora".
- Seção "Produtos monitorados (N)" com a ação "Adicionar anúncio +".
- No desktop, tabela com as colunas Produto, Último preço, Variação, Menor preço,
  Situação, Última leitura e Ações. Cada produto tem uma linha secundária com preço
  anterior, maior preço, disponibilidade, última consulta e última alteração.
- Situação em texto. Pelo menos estes exemplos aparecem: "Em queda", "Em alta", "Sem
  alteração", "Indisponível", "Sem preço" e "Sem variação conhecida".
- Nota "Menor e maior preço desde o primeiro registro no BestPrice."
- Seção "Atualizações recentes" abaixo da lista.
- No celular, cada produto é um item empilhado com título, último preço, variação,
  situação, última leitura e seta de acesso. A navegação inferior fica com Assistente,
  Histórico e Monitorar, e Monitorar aparece ativo. A navegação fica no rodapé da tela e
  não sobrepõe o conteúdo. A sobreposição em `mobile.png` vem da captura de página
  inteira e não deve ser copiada.

### Estados

- **Vazio:** um cartão "Nenhum produto acompanhado" com a frase "Cole o link de um
  anúncio do Mercado Livre para começar.", o campo "Link do anúncio do Mercado Livre",
  o botão "Monitorar preço" e a dica "Copie o link do anúncio no Mercado Livre e cole
  aqui." O estado vazio não mostra cartões de indicador zerados nem a tabela.
- **Erro ao carregar:** o cabeçalho, a mensagem "Não foi possível carregar o painel."
  com a ação "Tentar novamente" e a ação compacta "Adicionar anúncio +", que abre o
  campo de link. O estado de erro não mostra cartões nem a tabela.
- **Carregamento:** o cabeçalho e marcadores de carregamento no lugar dos cartões, da
  lista e das atualizações. O campo de link não aparece durante o carregamento.

### Elementos sem suporte

Os elementos sem suporte listados no problema saem dos quadros de produto. Se forem
mantidos como ideia, ficam num quadro separado. O nome desse quadro começa com
"Proposta futura —" e um rótulo visível no próprio quadro diz que ele não está
implementado.

## Critérios de aceite

- **AC01** — Os quadros desktop e mobile do Monitoramento com produtos têm os textos, a
  ordem das seções e as colunas descritos em "Com produtos". A comparação lado a lado
  com `desktop.png` e `mobile.png` está registrada em `verification.md`.
- **AC02** — Nenhum quadro de produto do Monitoramento contém anel, seleção de período,
  gráfico agregado, busca, filtros com contagem, coluna Loja, "Sem estoque" ou aviso
  com robô. A busca no arquivo por "Loja", "Sem estoque", "Visão dos produtos", "7 dias"
  e "30 dias" só encontra esses termos em quadros "Proposta futura —" ou em outras
  telas. O resultado da busca está registrado.
- **AC03** — Existem quadros desktop para os estados vazio, erro e carregamento, com
  os textos de "Estados". O quadro vazio é comparado com `empty-desktop.png`.
- **AC04** — Em `verification.md` há uma tabela com o nome, o nó e o link de cada quadro
  criado ou alterado. A tabela informa também o que aconteceu com os nós 151-11 e
  59-254: substituídos, atualizados ou arquivados.
- **AC05** — Uma versão nomeada "0070 — Monitoramento página única" foi salva no
  histórico do arquivo. Há capturas "antes" e "depois", em formato leve como JPEG, em
  `specs/0070-figma-monitoramento-pagina-unica/`.

## Fora de escopo

- Implementar anel, busca, filtros, gráfico agregado, período ou "Sem estoque". Cada um
  exige spec e contrato próprios.
- Mudar código do frontend ou do backend, ou o comportamento da 0063.
- Redesenhar outras telas: Assistente, Histórico, detalhe, alertas e landing.
- Criar quadros mobile para os estados vazio, erro e carregamento. É desejável, mas não
  é obrigatório.

## Dependências e riscos

- Depende da 0063, já integrada.
- A edição exige acesso de escrita ao arquivo Figma. Nas specs 0042 e 0043, o MCP do
  Figma esbarrou na cota do plano Starter, e a edição foi feita pela interface
  autenticada no Chrome. Sem nenhuma das duas vias, a tarefa fica bloqueada e isso é
  registrado como pendência.
