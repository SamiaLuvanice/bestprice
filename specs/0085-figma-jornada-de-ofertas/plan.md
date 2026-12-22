# Plano 0085 — Jornada de ofertas no Figma

[Spec](spec.md) · [Tarefas](tasks.md) · [Contrato 0084](../0084-contrato-ofertas-lotes-sinteticos/plan.md)

## Escopo e referência

Design editável no arquivo oficial BestPrice IA, nas páginas Desktop e Mobile.
Apoiar a composição nos quadros 0070 do Monitoramento, nos fundamentos da 0039
e nos componentes locais Marca/Logo BestPrice, Button, Input, Badge e Sidebar.
Usar SF Pro na interface, Geist Mono nos dados e tokens semânticos existentes.

Rotas propostas: `/app/ofertas` e `/app/ofertas/:id`. A rota existente do
Monitoramento é `/produtos`. O contrato REST continua na 0084. A etapa entrega
frames, navegação de protótipo e documentação, sem código de aplicação.

## Fluxo e conteúdo

- Na lista, busca por termo, categoria e filtro de preço comparável. O exemplo
  usa Áudio e a faixa de R$ 80,00 a R$ 100,00. D aparece com cupom na lista
  geral. Ao ordenar por menor preço comparável, o contrato 0084 determina A,
  B e C. O protótipo aprovado exibe A, C e B e ilustra o desempate por recência
  no detalhe. A SPA deve usar ID crescente no empate e explicar a ordem exibida.
- O detalhe usa a sequência título, preço, condição, validade, link externo e
  procedência, com histórico quando houver observações comparáveis. Uma
  referência comercial aparece como informação da fonte. A saída do protótipo
  é simulada e preserva o destino do exemplo. Nenhuma loja real será aberta.
- A volta restaura busca, categoria, faixa, ordem, cursor, rolagem e foco no
  acionador. O protótipo demonstra uma consulta fixa com ações nativas do Figma.
- A e C demonstram ausência de imagem. B usa uma imagem fictícia do fone preto
  e fica sem queda na primeira observação. B também demonstra expiração entre
  lista e detalhe. D demonstra cupom e ausência de histórico comparável.
- O carregamento preserva o local dos resultados. O vazio geral se distingue
  da busca sem resultados. A falha mantém a consulta para nova tentativa.
- Favoritos é uma ação opcional separada no detalhe. A explicação da IA usa uma
  região opcional abaixo dos dados. O protótipo tem quatro combinações por
  plataforma. A ação de salvar ou remover liga quadros com o mesmo conteúdo de
  IA e preserva a rolagem. A atribuição, quando exigida, fica junto à procedência
  e usa texto da fonte.

## Riscos e verificação

Em mobile, o quarto destino precisa caber com rótulo e área de toque. O título
longo deve quebrar sem empurrar o preço para fora do cartão. Validar os pontos
de partida da jornada e de favoritos, os quadros, as transições e as dimensões.
A ordem por teclado e a semântica da aplicação serão verificadas quando a SPA for implementada. A evidência do
Figma fica em [verification.md](verification.md) com o status da aprovação.
