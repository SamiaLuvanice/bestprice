# Verificação da spec 0089

[Spec](spec.md) · [Plano](plan.md) · [Tarefas](tasks.md) · [#465](https://github.com/SamiaLuvanice/bestprice/issues/465)

Execução em 23/12/2026, Windows 11, Python 3.13 e PostgreSQL 17 (`postgres:17-alpine`) descartável em
contêiner local. Só dados fictícios, sem rede externa nem credencial real.

## Integração

O [PR #496](https://github.com/SamiaLuvanice/bestprice/pull/496) foi integrado em `develop` no commit `50655ac`, com o CI verde, e fechou a
[issue #465](https://github.com/SamiaLuvanice/bestprice/issues/465). O
[CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/51427752031) passou. A spec passou a `implementada` na
[issue #497](https://github.com/SamiaLuvanice/bestprice/issues/497).

## Portões

| Portão | Resultado |
| --- | --- |
| `backend:lint`, `backend:complexity` | ok. No diff, 30 blocos rank A antes dos ajustes da revisão; portão repetido e verde depois |
| `backend:test` | **1180 aprovados, 4 pulados** |
| `frontend:lint`, `frontend:build` | ok |
| `frontend:test` | **1052 aprovados** em 71 arquivos |
| `automation:test`, `harness`, `images` | ok, 125 testes |

`backend:test` e `frontend:test` não rodaram pelo `gates.mjs`. O backend foi dividido em cinco grupos
paralelos cobrindo os 78 arquivos, cada um com seu banco e `uv run --no-sync pytest -q <arquivos>`. O
frontend rodou com `npx vitest run`. Os pulados são os mesmos da 0088: dois do script POSIX de Stage e
dois da variante SQLite de um teste de plano. As dependências foram instaladas à parte, com
`uv sync --locked --extra dev` e `npm ci`.

**Falha observada.** Com backend, build e frontend ao mesmo tempo, dois testes do frontend
(`detail.test.tsx` e `routes.test.tsx`, não alterados) passaram do limite de 15 s. A suíte inteira,
repetida sem essa carga, passou.

## Critérios de aceite

Em `backend/`, com `TEST_DATABASE_URL`:
`uv run pytest -q tests/test_discovery_offers_http.py tests/test_discovery_offers_integration.py`,
113 aprovados. **H** = HTTP sem banco, **I** = HTTP com sessão real e PostgreSQL, **F** = Vitest
(`npx vitest run src/features/discovery`, 35 aprovados).

| AC | Observado |
| --- | --- |
| AC01 | I: lista e detalhe iguais a `list.json` e `detail.json`, escritos a partir do contrato e não da saída. Sem cookie, cookie desconhecido e sessão vencida dão 401. Nenhum campo interno no corpo. |
| AC02 | I: 60 ofertas com muitos empates, quatro ordens, páginas de 1, 7, 20 e 50: mesma sequência, sem repetição. |
| AC03 | H e I: limites, faixa invertida, parâmetro desconhecido, NUL, chave malformada e cursor de outra consulta. O valor recebido não é repetido. |
| AC04 | I: B visível às 10h59min59s; às 11h00 some da lista e o detalhe dá 410 só com código e mensagem. Inexistente, malformado ou fora da forma canônica dá 404. |
| AC05 | I: faixa inclusiva nas duas pontas. D, com cupom, só aparece sem faixa nem ordem por preço. |
| AC06 | I: três conjuntos aleatórios, mais casos-limite de arredondamento e série não confiável, na mesma ordem de `rank_opportunities`. |
| AC07 | I: `PORTÁTIL` encontra "portátil"; `100%` e `a_b` não funcionam como curinga. |
| AC08 | I: `empty`, `no_match` e 503 com coleta falhada ou interrompida. H: 503 com banco indisponível e com a vitrine desligada, inclusive com parâmetro inválido. |
| AC09 | I: com ofertas fictícias gravadas e a demonstração ligada, `stage` e `production` dão 503 `disabled`. |
| AC10 | I: sem direito a histórico, só os fatos da fonte. Preços observados só com cobertura. |
| AC11 | I: hash de todas as tabelas igual antes e depois. Quatro consultas ao banco (duas da sessão, página e séries) com 30 e 600 ofertas, limite 1 e 50. |
| AC12 | F: exemplos aceitos, cada erro com código, campo e mensagem, 19 respostas de lista fora do contrato recusadas. |

**Serviços reais.** Uvicorn e PostgreSQL migrado: 401 sem sessão, login, lista `empty`, coleta pela rota
da 0087, duas páginas com as quatro ofertas, oportunidades, detalhe com dois preços e os erros 404 e 422.
A SPA não participou: nenhuma tela usa o cliente ainda.

## Medição

Mediana de 7 leituras de página com 50 ofertas, 20 preços por oferta, sem HTTP, banco local:

| Ofertas | `recent` | `price_asc` | `opportunity` |
| --- | --- | --- | --- |
| 100 | 15 ms | 11 ms | 16 ms |
| 10.000 | 19 ms | 18 ms | 143 ms (máximo 389) |

Duas consultas em todos os casos, fora a sessão. Nenhum índice novo se justifica nesse volume.

## TDD e revisão

- **Red.** Com um esqueleto neutro, os testes de API e do cliente falharam. No backend passaram quatro que
  só verificavam ausências; no cliente, um. Um deles foi reforçado.
- **Revisão independente (`arch-reviewer`).** Sem bloqueador. Conferiu a ordem de 677 oportunidades e 1.500
  combinações de parâmetros, sem nenhum 500.
- **Corrigidos, com Red de 3 falhas no backend e 4 no cliente:** identificador fora da forma canônica
  devolvia 200; o cliente aceitava instante não ISO, frete e evidência desconhecidos e cursor sem itens.
- **Cobertos por teste:** 503 antes de 422 e renovação do cookie de sessão em resposta de erro.
- **AC03 reescrito:** dizia que todo cursor adulterado é recusado. O cursor não é assinado, e um valor bem
  formado só muda o ponto de leitura de dados que a pessoa já pode ver.

## Documentação

`docs-impact.mjs` apontou `docs/apps/backend.md`, `docs/apps/frontend.md` e `docs/architecture.md`, os três
atualizados nesta sessão, sem delegar ao agente `doc-sync-onboarding`. `AGENTS.md` e `CLAUDE.md` não são afetados.

## Limites

Nada foi executado em Stage, onde a resposta esperada é `disabled` até a #469. A medição não cobre acesso
concorrente nem históricos longos, que a avaliação lê por inteiro.
