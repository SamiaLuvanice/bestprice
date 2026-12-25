# Verificação da spec 0090

[Spec](spec.md) · [Plano](plan.md) · [Tarefas](tasks.md) · [#466](https://github.com/SamiaLuvanice/bestprice/issues/466)

Execução em 25/12/2026, Windows 11, Node 22.18, Python 3.13 e PostgreSQL 17 (`postgres:17-alpine`)
descartável em contêiner local. Só dados fictícios e contas criadas para o teste, sem rede externa.

## Integração

O [PR #501](https://github.com/SamiaLuvanice/bestprice/pull/501) foi integrado em `develop` no commit `a93ca17`, com o CI verde, e fechou a
[issue #466](https://github.com/SamiaLuvanice/bestprice/issues/466). O
[CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/51830790364) passou. A spec passou a `implementada` na
[issue #502](https://github.com/SamiaLuvanice/bestprice/issues/502).

## Portões

| Portão | Resultado |
| --- | --- |
| `frontend:lint`, `frontend:build` | ok |
| `frontend:test` | **1133 aprovados** em 74 arquivos |
| `automation:test`, `automation:harness`, `automation:images` | ok |
| `backend:lint`, `backend:complexity` | ok, nenhum bloco com rank D ou pior |
| `backend:test` | **1180 aprovados, 4 pulados**, com PostgreSQL real; mesma contagem da 0089, porque o backend não mudou |

`frontend:test` rodou fora do `gates.mjs`, em duas metades paralelas (`npx vitest run --shard=1/2` e
`2/2`), que cobrem os 74 arquivos. `backend:test` rodou em cinco grupos paralelos, com os 78 arquivos e um
banco por grupo (`uv run --no-sync pytest -q <arquivos>`).

**Falhas observadas no caminho.** Com o Playwright rodando ao mesmo tempo, quatro testes não alterados
(`detail.test.tsx` e `routes.test.tsx`) falharam por tempo; sem essa carga, passaram.

O CI do PR falhou duas vezes, cada uma em um teste novo que dependia da velocidade da máquina. Para achar
os demais, a suíte da vitrine rodou com os quadros de animação atrasados em 0, 60 e 250 ms. Isso expôs
outros seis testes frágeis e **um defeito da tela**: se as ofertas chegassem antes do primeiro quadro, o
foco inicial ia para a contagem, e não para o título. O teste do defeito falhou seis vezes em seis sem a
correção e passou seis em seis com ela. Os 73 testes passaram com os três atrasos e em seis repetições sob
carga. O `/verify` foi refeito por inteiro depois disso.

## Critérios de aceite

**V** = Vitest (`npx vitest run src/features/discovery/offers`, 73 aprovados). **N** = navegador com API
simulada (`npx playwright test offers.spec.ts`, 56 aprovados). **R** = fluxo real, descrito abaixo.

| AC | Observado |
| --- | --- |
| AC01 | V: ordem do menu nos dois formatos e retorno do login. R: login leva à lista e ao detalhe pedido. |
| AC02 | V: endereço, consulta e erro no campo. R: `?q=fone&category=Áudio&max_price=99.90&sort=price_asc` enviado e respondido pela API. |
| AC03 | V: resposta tardia não troca a lista nem o anúncio. R: busca atrasada em 3 s chega depois da nova e é ignorada. |
| AC04 | V: repetidas descartadas, falha e cursor recusado. R: 25 ofertas em duas páginas, sem repetição, foco na 21ª. |
| AC05 | V: pelo link, por voltar e por avançar e voltar. N: posição igual, até 1 px. R: 2848 px antes e depois, sem nova consulta. |
| AC06 | V e N: cada estado com seu texto. R: vitrine vazia, desligada, sem conexão com recuperação e sessão encerrada. |
| AC07 | V: cupom, Pix e benefício pessoal, sem preço anterior, histórico insuficiente e não autorizado. |
| AC08 | V: motivo por ordem, omitido no endereço direto. R: procedência e dois preços observados. |
| AC09 | V: `http`, domínio parecido, credencial e porta não viram link. |
| AC10 | V: antes de abrir, com o detalhe aberto, com relógio adiantado e atrasado e na volta à aba. R: oferta de 9 s venceu na tela, perdeu preço e link e saiu da lista. |
| AC11 | N: axe sem violação em 14 telas e percurso só com teclado, na ordem do handoff. V: foco e regiões anunciadas. |
| AC12 | N: 320, 390, 640 (equivale a 200% de 1280), 768, 1280 e 1440 px, sem rolagem horizontal, com título longo e sem espaços. Alvos de 44 px. |
| AC13 | R: a SPA só escreveu em `/api/auth/*`. Produtos, vínculos, alertas e notificações com zero linhas ao final. |
| AC14 | R: desligada por `DISCOVERY_ENABLED=false`; Monitoramento, Histórico e Assistente abrem. Troca de conta sem recarregar a página: nova consulta, posição 0 e foco no título. |

## Fluxo real

Uvicorn, PostgreSQL migrado do zero e a SPA pelo proxy do Vite, em Chromium. As quatro ofertas vieram da
coleta fictícia pela rota da 0087; outras 26, de lotes enviados à rota da 0086. O roteiro passou em
**15 de 15** passos, mais a troca de conta e **3 de 3** com a vitrine desligada, depois da última
correção de comportamento.

O roteiro teve erros próprios, corrigidos antes: lote fora do contrato e duas esperas que não provavam o
que diziam. Nenhum era defeito da tela.

## Visual

Referência: Figma BestPrice IA, versão `2435811645034021788`, quadros da 0085. As capturas em 1440 e
390 px foram comparadas com eles. As diferenças estão na spec. O anexo das imagens ao
[PR #501](https://github.com/SamiaLuvanice/bestprice/pull/501) está pendente: exige arrastar os arquivos no GitHub. O quadro de erro
(357:942 e 357:2663) está coberto por outro no Figma; o estado foi composto com o cartão dos demais.

Os specs visuais existentes da área autenticada passaram com o quarto destino: 145 aprovados e 27
pulados por viewport. Eles rodaram antes das correções da revisão, que só tocaram a descoberta. As 42
imagens de referência são de páginas públicas, sem menu, e não mudaram.
O detector do `impeccable` não apontou nada.

## TDD e revisão

- **Red.** 67 testes falharam antes do código, por falta da rota, da tela e dos utilitários.
- **Só o navegador achou:** no Chrome atual `scrollTo` devolve uma promessa, e um efeito a retornava ao
  React, o que derrubava o detalhe. O apoio de testes passou a imitar isso.
- **Revisão independente (`arch-reviewer`).** Sem bloqueador; quatro achados importantes e cinco menores,
  todos corrigidos, com Red de 17 falhas:
  - avançar e voltar perdia foco e posição;
  - oferta inexistente e fim do carregamento não eram anunciados;
  - o foco se perdia ao limpar ou tentar de novo;
  - relógio atrasado ou aba suspensa mantinham o link de oferta vencida;
  - a lista restaurada mostrava ofertas já vencidas;
  - categoria com espaços repetidos não era enviada como a fonte a escreve;
  - uma importação circular e três testes que não provavam o que diziam. Dois deles foram conferidos por mutação.
- As correções não passaram por uma segunda revisão independente.

## Documentação

`docs-impact.mjs` apontou `docs/apps/frontend.md`, atualizado nesta sessão com `designsystem/README.md`,
sem delegar ao agente `doc-sync-onboarding`. `AGENTS.md` e `CLAUDE.md` não são afetados.

## Limites

- Sem leitor de tela, celular físico, Safari ou Firefox. O zoom de 200% foi medido pela largura equivalente.
- Nenhuma oferta real: a fonte e os endereços da loja são da #469. O link foi conferido, não aberto.
- Em Stage e Produção a página mostrará “As ofertas não estão disponíveis” até a #471.
- O filtro de categoria só oferece as que a pessoa já viu na visita. A lista completa exige mudar a API.
- Uma lista parada na tela não retira sozinha o que vence; ao abrir a oferta, a tela avisa.
- Sessão que expira na lista volta a `/app/ofertas` sem os filtros, porque o retorno do login não leva parâmetros.
