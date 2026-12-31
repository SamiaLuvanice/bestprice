# 0099 — Verificação

Execução em 31/12/2026, sobre `892b02e` de `develop`. API simulada nos testes; sem rede externa.

| Critério | Resultado | Evidência |
|---|---|---|
| AC01 | Aprovado | [figma.md](figma.md): versão, nós e aprovação da responsável em 31/12/2026, antes do código |
| AC02 | Aprovado, com os desvios de ícone abaixo | `LandingPage.content.test.tsx` e `landing-metrics.spec.ts` contra o snapshot 2026-12; capturas em 1440 e 390 px |
| AC03 | Aprovado | `LandingPage.content.test.tsx`; busca da QA em seis larguras, sem ocorrência |
| AC04 | Aprovado, com API simulada | `LandingPage.test.tsx`, `landing.spec.ts` e percursos da QA |
| AC05 | Aprovado | Testes de afirmações proibidas e do rótulo "ilustrativo" por bloco |
| AC06 | Aprovado | `App.test.tsx`; QA em `/login`, `/cadastro` e endereço inexistente, seis larguras |
| AC07 | Aprovado | `pageMeta.test.tsx`, `staticSeo.test.ts`; imagem de 1200 × 630 px e 51,5 KB, conferida |
| AC08 | Aprovado | `sessionStorage` vazio na landing e ao fim dos percursos |
| AC09 | Aprovado | `landing.spec.ts` (AC12 e AC13): axe sem violações, 44 px, sem rolagem lateral, menu |
| AC10 | Aprovado | 42 referências alteradas, só de `public-pages` e `signup`, todas vistas; claro e escuro são idênticos |

## Red e Green

- Red: 9 arquivos do Vitest falharam por textos, destinos, preços e nós antigos. O total de testes dessa
  execução não foi registrado.
- Red do menu móvel: `landing.spec.ts` AC12 falhou em 320, 390 e 768 px, com a seção a mais de 3.300 px do topo.
- Green: 1216 testes em 75 arquivos.

## Comandos

- `gates.mjs --skip-install --scope frontend`: lint, 1216 testes e build aprovados.
- `gates.mjs --skip-install --scope automation`: três portões aprovados, 135 testes.
- Playwright em `landing`, `landing-metrics`, `public-pages`, `signup`, `brand`, `login-footer` e
  `review-corrections`: 137 aprovados, 148 pulados e 3 falhas. As três eram o limite de 60 px do teste novo
  do menu, menor que a posição normal da âncora (112 a 128 px). Com o limite corrigido, AC12 e AC13: 11 aprovados,
  13 pulados. A suíte inteira não foi repetida depois disso.
- Na primeira execução, "A1 — selo menor preço" falhou por tempo; passou sozinho e nas execuções seguintes.
- Playwright em `redesign`, `offers` e `wide-titles` (QA): 172 aprovados, 36 pulados, nenhuma falha. Rodou antes
  da correção do menu.
- `impeccable detect`: um aviso, já conhecido, no fundo em grade da landing.

## Revisão independente e QA

O `arch-reviewer` não achou bloqueadores. Aplicados: mais afirmações proibidas no teste do AC05, selo do robô do
hero como "menor observado", estilo sem uso removido, comentários atualizados e gráfico do hero coerente com as
observações do cartão.

A QA achou um defeito anterior à spec: no celular, as âncoras do menu fechavam o painel sem levar à seção, porque
a devolução do foco rolava a página ao topo. Corrigido em `LandingHeader.tsx`. As correções foram conferidas
pelos testes, sem nova rodada dos revisores.

## Desvios do quadro

Ícones que o quadro herdou de funções retiradas: coração no passo 3, em "Oferta salva" e em "Ofertas salvas";
lupa em "Buscar: smartphone"; calendário em "Data da observação".

A responsável aprovou os ícones em 31/12/2026.

## Datas do exemplo

O início mostrava R$ 1.949 "sem mudança" em 19 e 24 nov, dias em que a Demonstração mostra mudanças de preço. Com
aprovação da responsável em 31/12/2026, passaram a 25 e 26 nov no Figma, no snapshot e na página. O teste de
textos falhou antes da troca. Nas suítes das páginas públicas, 139 testes passaram, 148 foram pulados e um falhou:
a captura do login em 1280 px, tela que não mudou. Ela passou em 6 de 6 repetições; a causa não foi confirmada.

## Pendências

- **Cortes visuais.** Já existiam: em 320 px, o botão do menu passa 3 px da tela e dois balões e o aviso são
  cortados; em 768 e 1280 px, "Observações recentes" fica parcialmente coberto ou cortado. Não comparados com a
  versão anterior: a sobreposição em 1024 px e o corte de "10,8%" entre 1024 e 1100 px.
- `evidence-0050.spec.ts`, pulado por padrão, gravaria a landing nova na evidência da 0050 se fosse ligado.
- O preço riscado do hero não tem contexto para leitor de tela.

## Não conferido

Backend, banco e Stage reais; Firefox, Safari, aparelho físico e leitor de tela. Os portões de backend não rodaram
localmente, pois nada em `backend/` mudou.

## Integração

O [PR #541](https://github.com/SamiaLuvanice/bestprice/pull/541) entrou em `develop` em 31/12/2026 (`8966c43`), e o
[CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/52971647457) passou.
