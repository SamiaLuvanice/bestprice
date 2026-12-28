# Verificação da spec 0091

[Spec](spec.md) · [Plano](plan.md) · [Tarefas](tasks.md) · [#467](https://github.com/SamiaLuvanice/bestprice/issues/467)

Execução em 28/12/2026, Windows 11, Node 22.18, Python 3.13 e PostgreSQL 17 (`postgres:17-alpine`)
descartável em contêiner local. Só dados fictícios e contas criadas para o teste, sem rede externa.

## Integração

O [PR #508](https://github.com/SamiaLuvanice/bestprice/pull/508) foi integrado em `develop` no commit `caab376`, com o CI verde, e fechou a
[issue #467](https://github.com/SamiaLuvanice/bestprice/issues/467). A spec passou a `implementada` na
[issue #509](https://github.com/SamiaLuvanice/bestprice/issues/509).

O [CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/52319754559) falhou em um teste de foco de
Salvas, com o mesmo código aprovado no PR. O teste acionava “Tentar novamente” antes do primeiro quadro de
animação, que leva o foco ao título. No navegador isso não ocorre, porque o quadro roda antes de o botão ser
desenhado: era fragilidade do teste, não defeito da tela. A causa foi provada controlando os quadros, e a
correção, só no teste, entrou pelo [PR #511](https://github.com/SamiaLuvanice/bestprice/pull/511) (`a88c6ba`). O
[CI de `develop`](https://github.com/SamiaLuvanice/bestprice/actions/runs/52348625083) passou depois dela.

## Portões

| Portão | Resultado |
| --- | --- |
| `frontend:lint`, `frontend:build` | ok |
| `frontend:test` | **1195 aprovados** em 75 arquivos, depois da última correção |
| `automation:test`, `automation:harness`, `automation:images` | ok |
| `backend:lint`, `backend:complexity` | ok, nenhum bloco com rank D ou pior |
| `backend:test` | **1218 aprovados, 4 pulados**, com PostgreSQL real: 1217 na passada em paralelo e um repetido isolado (ver abaixo) |

`backend:test` rodou fora do `gates.mjs`, em cinco grupos paralelos com um banco cada (`uv run --no-sync
pytest -q <arquivos>`); `frontend:test`, em duas metades (`npx vitest run --shard=1/2` e `2/2`).

**Falhas observadas no caminho.** Na primeira passada do Vitest, com o pytest rodando ao mesmo tempo e pouca
memória livre, quatro testes não alterados falharam em `dashboard/` e `navigation/`, três deles por tempo.
Isolados, os quatro arquivos passaram (78 de 78), e a passada final, sem outra carga, está na tabela.

Na passada final do backend, `test_research_provider.py::test_total_cap_holds_against_a_silent_or_dribbling_server`
(caso `silence`) falhou uma vez: ele mede em tempo real o teto da chamada ao assistente, e cinco suítes disputavam
a máquina. A 0091 não toca esse código. Isolado, passou nas quatro repetições.

## Critérios de aceite

**B** = pytest com PostgreSQL (`tests/test_offer_favorites_integration.py`). **V** = Vitest
(`offers.favorites.test.tsx`). **N** = navegador com API simulada (`npx playwright test offers.spec.ts`,
96 aprovados em 320, 390, 768 e 1280 px). **R** = fluxo real, descrito abaixo.

| AC | Observado |
| --- | --- |
| AC01 | B, V e R: salvar no cartão ou no detalhe marca os três lugares, continua após recarregar, e remover em Salvas desmarca lista e detalhe. |
| AC02 | B: pedidos simultâneos e repetidos. R: duas ondas de 20 pedidos simultâneos deixaram um favorito com a data do primeiro; remover duas vezes respondeu 204. |
| AC03 | B e R: a segunda conta recebe `favorite: false`, lista vazia e a mesma resposta 204 para favorito alheio ou inexistente; a linha da primeira não muda. Sem sessão, 401 nas três rotas. |
| AC04 | B: 23 favoritos com empates e datas a 1 µs, em quatro tamanhos de página. R: 25 favoritos, 22 com data repetida, uma vez cada na API e na tela; 50 aceito; 0, 51 e parâmetro desconhecido `invalid_field`; cursor inválido `invalid_cursor`. |
| AC05 | B: no instante exato do fim. R: oferta de 45 s venceu; a resposta perdeu preço, endereço e avaliação, e a tela mostrou quando venceu, sem preço nem link. Salvar vencida 410, inexistente 404. |
| AC06 | B: vitrine desligada, fonte não liberada, `stage` e `production`. R: a limpeza periódica real apagou a oferta e Salvas mostrou “Oferta indisponível”. Desligada: salvar 503 `disabled`, listar e remover funcionam, sem dado da oferta. |
| AC07 | B e R: contagem e hash de produtos, acompanhamentos, histórico, alertas, notificações e eventos iguais antes e depois; ofertas iguais após salvar, listar e remover; favoritos iguais após a limpeza. |
| AC08 | B: o número de consultas não muda com o tamanho da página. V: nenhuma chamada por cartão. |
| AC09 | V: seis falhas, com o motivo ao lado, a marca anterior e nova tentativa; cliques repetidos geram um pedido. R: com a vitrine desligada, a tela explicou e não marcou. |
| AC10 | V: consulta antiga que chega depois, e envio que termina em outra tela. R: com a gravação atrasada em 1,5 s, a oferta só apareceu em Salvas depois de confirmada. |
| AC11 | V: envio que termina depois da troca de conta. R: sessão apagada no banco levou ao login, e a outra conta não viu marca nem favorito. |
| AC12 | N: axe sem violação, percurso só com teclado, Enter mantido remove uma só e Tab mantido não para no coração. V: foco ao remover e ao voltar, e nomes diferentes para variantes. |
| AC13 | N: 320, 390, 640 (equivale a 200% de 1280), 768, 1280 e 1440 px, sem rolagem horizontal, alvos de 44 px; o coração não abre a oferta e o restante do cartão abre. |
| AC14 | V e N: carregando, vazia, banco indisponível, sem conexão e resposta fora do contrato, com nova tentativa. |

## Fluxo real

Uvicorn, PostgreSQL migrado do zero e a SPA pelo proxy do Vite, em Chromium, com duas contas criadas pelo
cadastro e 28 ofertas fictícias enviadas à rota da 0086. O roteiro passou em **14 de 14** passos, já com as
correções da revisão. Uma segunda API com `DISCOVERY_ENABLED=false`, sobre o mesmo banco, exercitou a vitrine
desligada. Para testar a retenção, o vencimento de uma oferta foi recuado no banco antes de rodar
`python -m app.research.cleanup`.

As duas primeiras execuções do roteiro falharam por erros dele: uma contagem antes de a lista chegar e um
botão procurado sem nome exato. Nenhum era defeito da tela.

## Visual

O bloco Favoritos do detalhe segue o Figma BestPrice IA, versão `2435811645034021788`. O coração e a página
Salvas não têm quadro: foram conferidos nas capturas contra os cartões, avisos e tokens da vitrine.
As capturas, só com dados fictícios, ainda precisam ser anexadas à mão ao PR, porque a linha de comando do GitHub
não envia imagens.

Os specs visuais da área autenticada passaram: 153 aprovados e 123 pulados. Destes, 111 fixam a largura e
rodam em um só projeto, e 12 são capturas opcionais da 0050. As páginas públicas não foram repetidas, porque
não carregam o código alterado.

## TDD e revisão

- **Primeira revisão independente (`arch-reviewer`).** Sem bloqueador. Corrigidos, com Red antes:
  - Tab, setas e PageDown mantidos paravam no coração (confirmado no navegador);
  - a oferta que vencia com o detalhe aberto não recebia o foco na volta a Salvas;
  - a lista que chegava tarde tirava o foco de quem já tinha se movido;
  - variantes com o mesmo título e vendedor tinham o mesmo nome acessível;
  - `docs/database.md` citava uma cascata que não existe, e outros três textos divergiam do código.
- **Testes reforçados:** cursor com microssegundos, identificador malformado com a vitrine desligada, remoção
  em Salvas refletida na lista e cursor compartilhado. Três defeitos plantados de propósito foram detectados.
- **Segunda revisão independente**, só das correções: aprovada, sem achado de código aberto.

O Red da implementação inicial, de 25/12/2026, não foi registrado na época.

## Documentação

`docs-impact.mjs` apontou `docs/apps/backend.md`, `docs/apps/frontend.md`, `docs/architecture.md` e
`docs/database.md`, todos atualizados com `designsystem/README.md`, sem delegar ao agente
`doc-sync-onboarding`. `AGENTS.md` e `CLAUDE.md` não são afetados.

## Limites

- **Variantes iguais para quem enxerga.** O cartão não mostra a variante, como no Figma da 0090: duas
  variantes com o mesmo título e vendedor só se distinguem no detalhe ou pelo leitor de tela.
- Oferta removida em outra aba continua marcada na lista guardada até a próxima consulta à vitrine.
- O último anúncio (“Oferta salva…”) continua legível por leitor de tela no fim da página até a próxima ação.
- Salvas aberta enquanto uma oferta vence mostra a situação de quando foi aberta, como diz a spec.
- Sem leitor de tela, celular físico, Safari ou Firefox. O zoom de 200% foi medido pela largura equivalente.
- Nenhuma oferta real (#469). Em Stage e Produção, a vitrine e o salvar seguem desligados até a #471, e a
  migração não foi aplicada lá.
- `pagination.py` também atende produtos, histórico e notificações: um cursor com data que não cabe em UTC
  passa de erro 500 a 422 nas três rotas. A prova é o teste direto do cursor e a rota de favoritos.
