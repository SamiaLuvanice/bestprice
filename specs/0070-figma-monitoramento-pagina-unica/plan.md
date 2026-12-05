# 0070 — Plano

## Abordagem

A edição usa o Plugin API do Figma (`figma`) no console da página do arquivo
BestPrice IA, aberta no Chrome com a sessão autenticada da responsável. O MCP do
Figma não estava conectado nesta sessão; nas specs 0042 e 0043 ele também esbarrou
na cota do plano Starter. O Plugin API dá precisão e repetibilidade sem depender
dessa cota.

1. Salvar um marco no histórico ("0070 — antes da atualização do Monitoramento") e
   capturar os quadros 0041 e 06 (desktop e mobile) em `before/`.
2. Reaproveitar a casca dos quadros 0041: barra lateral, barra superior, logo e
   navegação inferior no mobile. Remover o conteúdo e redimensionar a casca com
   `resizeWithoutConstraints` para a altura do conteúdo.
3. Montar o conteúdo com auto layout, estilos de texto do arquivo (Display/S, Heading/H3,
   Body/*, Mono/*) e variáveis de cor (`color/*`). Usar instâncias de Button, Badge,
   Input e Chip de variação do design system.
4. Criar "0070 · Monitoramento · Desktop" com os mesmos seis produtos de
   `0063/design/desktop.png`, os estados vazio, erro e carregamento, e os quadros
   mobile (com produtos e vazio).
5. Renomear 0041 para "Proposta futura —" e 06 para "Legado —", com um rótulo âmbar
   visível em cada quadro.
6. Buscar no arquivo os termos do AC02, capturar `after/` e salvar a versão
   "0070 — Monitoramento página única".

## Entrega

A entrega são a spec, o plano, as tarefas, as evidências e uma frase em
`docs/apps/frontend.md` apontando os novos nós. Ela vai num PR para `develop` com
`Closes #355`. Não há código, então lint, testes e build não se aplicam.
