# Verificação da spec 0088

[Spec](spec.md) · [Plano](plan.md) · [Tarefas](tasks.md) · [#464](https://github.com/SamiaLuvanice/bestprice/issues/464)

Execução em 23/12/2026, Windows 11, Python 3.13 e PostgreSQL 17 (`postgres:17-alpine`) descartável em
contêiner local. Só dados fictícios, sem rede externa nem credencial real.

## Integração

O [PR #493](https://github.com/SamiaLuvanice/bestprice/pull/493) foi integrado em `develop` no commit `14d7b7a`, com o CI verde, e fechou a
[issue #464](https://github.com/SamiaLuvanice/bestprice/issues/464). O
[CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/51416655551) passou. A spec passou a `implementada` na
[issue #494](https://github.com/SamiaLuvanice/bestprice/issues/494).

## Portões

| Portão | Resultado |
| --- | --- |
| `backend:install`, `backend:lint`, `backend:complexity` | ok. Nos arquivos alterados, 13 blocos rank A e 2 rank B |
| `backend:test` | **1067 aprovados, 4 pulados** (ver abaixo) |
| `frontend:install`, `lint`, `test`, `build` | ok. Sem arquivo alterado; a contagem de testes não foi guardada |
| `automation:test`, `harness`, `images` | ok, 125 testes |

`backend:test` não rodou pelo `gates.mjs`: os 76 arquivos foram divididos em seis grupos paralelos, cada
um com seu banco e `uv run --no-sync pytest -q <arquivos>`, com a cobertura de todos os arquivos conferida.
Os pulados são dois de `test_stage_start.py` (script POSIX) e dois de `test_dashboard_queries.py`
(variante SQLite de um teste de plano do PostgreSQL). Nenhum é desta spec.

**Uma falha observada.** Na rodada final, `test_total_cap_holds_against_a_silent_or_dribbling_server[silence]`
(assistente Gemini, código não alterado) falhou uma vez. Ele depende de um teto de tempo real e a máquina
rodava seis grupos e o frontend juntos. Passou na rodada anterior, na repetição do grupo inteiro sem carga
(210 aprovados, 2 pulados, contagem usada no total) e em mais duas execuções isoladas.

## Critérios de aceite

Comando: `uv run pytest -q tests/test_discovery_assessment.py tests/test_discovery_assessment_integration.py`
com `TEST_DATABASE_URL`: 50 aprovados, 0 pulados. **P** = teste puro, **I** = PostgreSQL após ingestão real.

| AC | Observado |
| --- | --- |
| AC01 | P e I: 379, 500, 400 dá −20,00% e +21,00. 950, 1.000, 900 dá −10,00%, novo mínimo e −50,00. |
| AC02 | P: primeira observação com referência de 150,00 só traz o desconto da fonte. I: repetir o preço move o fim da cobertura, não a mudança. |
| AC03 | P: 378,99 é novo mínimo, 379,00 empata, 379,01 fica acima. Alta não entra na ordem. |
| AC04 | P: série vazia, sem o preço atual ou com zero devolve `incomplete_history`, sem números. |
| AC05 | P: comparável um segundo antes do fim e vencida no fim. Cupom, Pix, benefício, indisponível, frete desconhecido e publicação igual ao catálogo ficam fora. I: cupom suspende a comparação e não entra na base. |
| AC06 | P: a referência de 800,00 gera 50,00% em campo próprio e nada mais muda. Referência nula, igual ou menor não gera desconto. |
| AC07 | I: outro vendedor, variante ou publicação começa sem base. Observação atrasada (`stale`) não muda o resultado. |
| AC08 | P: 0,005% vira 0,01% nos dois sentidos. 20 embaralhamentos dão a mesma ordem, com empate total pelo identificador. |
| AC09 | P: só o preço atual, também para fonte desconhecida. I: nenhum SQL lê a tabela de observações. |
| AC10 | I: `comparable_price` e `previous_price` de A a D iguais aos de `list.json`. Às 11h00 B está `expired`. |
| AC11 | I: hash de todas as tabelas da descoberta e pessoais idêntico antes e depois. O módulo não importa IA nem cliente HTTP. |

## TDD e revisão

- **Red.** Com um esqueleto neutro, 32 dos 36 testes puros falharam por asserção. Os 4 que passaram só
  verificam ausências. Os testes de integração foram escritos com o código, sem Red próprio.
- **Revisão independente (`arch-reviewer`).** Sem bloqueador. Conferiu 60 séries aleatórias contra um cálculo
  próprio com frações exatas e fez 9 mutações, 8 detectadas pelos testes puros. A nona (corte por
  `last_observed_at`) só poderia ser pega pela integração, o que não foi confirmado.
- **Corrigidos, com Red de 9 falhas antes:** o texto dizia "neste anúncio" quando a base é o vendedor e a
  variante, sem condições; e "100,00% menor" para preço diferente de zero agora mostra o valor em reais.
  A precedência das exclusões foi explicitada no AC09.
- **Registrado, não corrigido:** um aviso posterior de indisponibilidade é recusado na ingestão da 0086, então
  a oferta segue comparável até vencer. Está nas perguntas em aberto da spec, como pendência para a #469.

## Documentação

`docs-impact.mjs` apontou `docs/apps/backend.md` e `docs/architecture.md`, ambos atualizados nesta sessão,
sem delegar ao agente `doc-sync-onboarding`. `AGENTS.md` e `CLAUDE.md` não são afetados.

## Limites

Não há rota nem tela: o cálculo só foi exercitado por testes até a #465. Nada foi executado em Stage, e
desempenho com muitas ofertas não foi medido.
