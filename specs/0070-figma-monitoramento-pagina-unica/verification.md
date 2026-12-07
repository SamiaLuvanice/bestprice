# 0070 — Verificação

Data: 05/12/2026. Arquivo: [BestPrice IA](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA).
A edição foi feita pelo Plugin API (`figma`) no console do arquivo, aberto no Chrome com a
sessão autenticada (plano gratuito). O MCP do Figma não estava conectado na sessão.

## AC04 — Quadros e nós

| Quadro | Página | Nó | Situação |
|---|---|---|---|
| 0070 · Monitoramento · Desktop | 01 Desktop | [325-1395](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=325-1395) | novo, 1440×1855 |
| 0070 · Monitoramento · Vazio · Desktop | 01 Desktop | [325-2022](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=325-2022) | novo, 1440×1040 |
| 0070 · Monitoramento · Erro · Desktop | 01 Desktop | [325-2299](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=325-2299) | novo, 1440×1040 |
| 0070 · Monitoramento · Carregamento · Desktop | 01 Desktop | [325-2563](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=325-2563) | novo, 1440×1040 |
| 0070 · Monitoramento · Mobile | 02 Mobile | [325-2837](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=325-2837) | novo, 390×2489 |
| 0070 · Monitoramento · Vazio · Mobile | 02 Mobile | [325-3187](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=325-3187) | novo, opcional |
| Proposta futura — 0041 · Monitoramento · Desktop | 01 Desktop | [151-11](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=151-11) | renomeado, com rótulo "Proposta futura · não implementada" |
| Proposta futura — 0041 · Monitoramento · Mobile | 02 Mobile | [152-312](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=152-312) | renomeado, com rótulo |
| Legado — 06 · Monitoramento · Desktop | 01 Desktop | [59-254](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=59-254) | arquivado por nome e rótulo "Legado · substituído" |
| Legado — 06 · Monitoramento · Mobile | 02 Mobile | [59-752](https://www.figma.com/design/LZVtUEAycEzfbwL0H5YL3r/BestPrice-IA?node-id=59-752) | arquivado por nome e rótulo |

Nenhum quadro foi apagado.

## AC01 — Com produtos

`after/desktop.jpg` e `after/mobile.jpg` foram comparados lado a lado com
`0063/design/desktop.png` e `mobile.png`. Conferido:

- título, frase, "Ver alertas" e um único sino;
- quatro cartões com os valores 6, 1, 1 e 0 e os rótulos e complementos da captura;
- "Produtos monitorados (6)" e "Adicionar anúncio +";
- colunas Produto, Último preço, Variação, Menor preço, Situação, Última leitura e Ações;
- os seis produtos com as situações Em queda, Em alta, Sem alteração, Indisponível, Sem preço
  e Sem variação conhecida;
- linha secundária com preço anterior, maior preço, disponibilidade, última consulta e
  última alteração;
- "Alerta em R$ 12.700,00", a nota de menor e maior preço e "Atualizações recentes".

No mobile, os itens estão empilhados com seta e a navegação inferior (Assistente, Histórico,
Monitorar) fica no rodapé, sem sobrepor o conteúdo.

Diferenças conhecidas:

- os selos usam as variantes do componente Badge do arquivo, que têm ícone, como o "↓" em
  "Em queda", enquanto a aplicação mostra só texto;
- o avatar herdado da casca mostra "S";
- a miniatura é um marcador neutro;
- no mobile, o título quebra em duas linhas com o estilo Mobile/Display M.

## AC02 — Busca no arquivo

A busca percorreu todos os nós de texto das três páginas, procurando "Loja", "Sem estoque",
"Visão dos produtos", "7 dias", "30 dias" e "Buscar produto". Ocorrências por quadro:

- Proposta futura — 0041 · Desktop: Sem estoque (5), 7 dias (1), 30 dias (1), Buscar
  produto (1), Loja (2), Visão dos produtos (1). Inclui o texto do próprio rótulo.
- Proposta futura — 0041 · Mobile: Sem estoque (3), 30 dias (1), Visão dos produtos (1),
  Buscar produto (1), Loja (1).
- 00 · 2 · Componentes shadcn/ui: Sem estoque (2). É a biblioteca de componentes, não uma
  tela do Monitoramento.
- 01 · Nota · Demonstração: 30 dias (1). É a nota da landing, outra tela.

Nenhum quadro "0070 · Monitoramento" contém esses termos. O anel, o período, o gráfico
agregado, os filtros e o aviso do robô só existem nos quadros "Proposta futura —".

## AC03 — Estados

- Vazio (`after/desktop-vazio.jpg`): confere com `0063/design/empty-desktop.png`. Tem
  título, frase, rótulo, campo, "Monitorar preço →" e a dica, sem cartões nem tabela.
- Erro (`after/desktop-erro.jpg`): "Não foi possível carregar o painel.", "Tentar
  novamente" e "Adicionar anúncio +", conforme `AccountArea.tsx` (o formulário compacto
  quando a lista não está vazia).
- Carregamento (`after/desktop-carregamento.jpg`): quatro blocos no lugar dos cartões,
  quatro linhas na lista e três em atualizações, sem campo de link, conforme
  `Skeletons.tsx`.

## AC05 — Versões e capturas

- Marco anterior: "0070 — antes da atualização do Monitoramento" (id 2429479459321563604).
- Versão final: "0070 — Monitoramento página única" (id 2429481336216739321).
- `before/` tem 0041 desktop, 06 desktop e o par 06/0041 mobile.
- `after/` tem desktop, vazio, erro, carregamento, a proposta futura com rótulo e o mobile.

As capturas são do canvas, em JPEG, com 516 KB no total. Em 05/12/2026 a responsável
trocou a exigência de PNG exportado por capturas leves, alinhada à issue #409 (spec 0071).

## Revisão e limites

- A entrega é só de design e não altera código. Lint, testes e build não se aplicam.
- `docs-impact.mjs`: ver o handoff.
- O arquivo continua estático: não comprova interação, teclado ou leitor de tela.
- Validação visual: a responsável aprovou as telas em 05/12/2026 (T8).

## Encerramento

O PR [#408](https://github.com/SamiaLuvanice/bestprice/pull/408) foi integrado em `develop`
em 05/12/2026 (merge `818a9dd`). Todos os critérios de aceite estão comprovados acima, e a
validação visual da responsável serviu de revisão. A spec passa a **implementada**. A worktree
e a branch da tarefa foram removidas.
