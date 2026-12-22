# Verificação da spec 0086

[Spec](spec.md) · [Plano](plan.md) · [Tarefas](tasks.md) · [#462](https://github.com/SamiaLuvanice/bestprice/issues/462)

Execução em 22/12/2026, Windows 11, Python 3.13, PostgreSQL 17 (`postgres:17-alpine`) descartável
em contêiner local, nomeado `bp0086-pg`, acessível em `127.0.0.1:55486`, banco `bp_test`. Os testes
de integração usam `TEST_DATABASE_URL` apontando para esse banco e recusam qualquer banco que não
seja local e de nome `*test*`, porque esvaziam as tabelas da descoberta. Nenhuma credencial real,
fonte externa ou rede foi usada.

## Resultado dos portões

`node .agents/scripts/gates.mjs --scope backend` com `TEST_DATABASE_URL` definida, depois das correções da revisão do `arch-reviewer` e do QA:

| Portão | Resultado |
| --- | --- |
| `backend:install` | ok |
| `backend:lint` (`ruff check .`) | ok |
| `backend:test` | **969 aprovados, 4 pulados, 0 falhas** (247 s) |
| `backend:complexity` | ok. Nenhum bloco novo acima de rank B nos arquivos alterados |

Os 4 pulados também eram 4 antes desta mudança. Dois são `test_stage_start.py` (script POSIX, o
ambiente é Windows). Os outros dois não foram identificados individualmente. Nenhum é da descoberta.
A execução completa anterior à mudança (864 aprovados, 4 pulados) **não vale como linha de base
limpa**: rodou enquanto eu criava a migração e os testes novos no mesmo banco.

Um teste existente precisou mudar: `test_operational_readiness.py` fixa a revisão head do código
(`HEAD`), que passou de `20261203workerheartbeat` para `20261222discoveryingest`. A mudança é
a esperada de qualquer migração nova, sem afrouxar o teste. O teste de RLS ganhou as cinco tabelas novas.

## Integração · 22/12/2026

O [PR #482](https://github.com/SamiaLuvanice/bestprice/pull/482) foi integrado em `develop` no commit `0c2153e`, com todos os checks do CI verdes na versão final (`dc51b70`), e fechou a [issue #462](https://github.com/SamiaLuvanice/bestprice/issues/462). O [CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/51147500953) de `develop` passou. A spec passou a `implementada` na [issue #483](https://github.com/SamiaLuvanice/bestprice/issues/483). Continuam pendentes, sem evidência: exercitar a rota, a migração e a purga em Stage, e a integração com a fonte real (#469).

## `/verify` final · 22/12/2026

`TEST_DATABASE_URL=… node .agents/scripts/gates.mjs`, todos os portões do `harness.yaml`, com PostgreSQL real, sobre o código final:

| Portão | Resultado |
| --- | --- |
| `backend:install`, `backend:lint` | ok |
| `backend:test` | 969 aprovados, 4 pulados (nenhum da descoberta), 0 falhas |
| `backend:complexity` | ok; 413 blocos, nenhum rank >= D |
| `frontend:install`, `frontend:lint`, `frontend:build` | ok |
| `frontend:test` | 70 arquivos, 1017 testes aprovados, 0 pulados |
| `automation:test`, `automation:harness`, `automation:images` | ok |

`complexity_report.py --changed origin/develop`: 29 blocos nos arquivos alterados, 26 rank A e 3 rank B, nenhum rank C ou pior. A primeira versão de `evaluate` ficou em rank C (14) e foi refatorada antes da entrega.

O frontend não foi alterado; seus portões só confirmam que nada quebrou. O fluxo atravessa API e banco reais nos testes `*_integration.py` (HTTP com `TestClient`, PostgreSQL 17 e relógio fixo). Não há interface nem serviço externo nesta etapa.

Revisão de arquitetura, erros seguros, segredos e datas: feita pelo `arch-reviewer` e pelo QA (seções abaixo). Dinheiro usa `Decimal` criado de string e `NUMERIC(12,2)`; instantes são UTC e `timestamptz`. `docs-impact` listou três documentos, todos sincronizados.

## Testes novos

| Arquivo | Prova | Banco |
| --- | --- | --- |
| `test_discovery_rules.py` (23) | Regras puras: os dois lotes da 0084 contra `result-1/2.json`, reenvio, `stale`, `unchanged`, condições, ordem de recusa e desempate | não |
| `test_discovery_http.py` (50) | Autorização, ordem das verificações, limites de corpo (262144/262145, também em fluxo sem `Content-Length`), JSON, versão, esquema, NUL, sintético, 429, 503, logs com valores sentinela e configuração | dublê |
| `test_discovery_ingestion_integration.py` (17) | Cenário completo, reenvio, conflito, isolamento do domínio pessoal, retenção, atomicidade, espera da retenção por lote em andamento | PostgreSQL |
| `test_discovery_concurrency_integration.py` (3) | 6 requisições simultâneas, mesma chave e chaves distintas | PostgreSQL |
| `test_discovery_http_integration.py` (9) | HTTP ponta a ponta, 31º pedido, janela deslizante, 503 real, consumo do limite, logs | PostgreSQL |
| `test_discovery_migration_integration.py` (3) | Banco novo vazio, com dados, subida e descida, tipos, RLS, ausência de FK pessoal | PostgreSQL |

## Critérios de aceite

| AC | Evidência |
| --- | --- |
| AC01 | `test_scenario_two_batches_and_resend_match_reference_results` e a versão HTTP comparam a resposta com `result-1.json` e `result-2.json`; 4 ofertas, 4 observações (3 + 1), D sem série; B vence às 11h00 e A, C, D seguem. |
| AC02 | Reenvio às 10h05 deixa o estado idêntico (hash por tabela); conflito 409 sem efeito; 6 requisições simultâneas com a mesma chave deixam 1 execução; falha de gravação não registra a execução e a mesma chave é processada depois. |
| AC03 | 6 chaves distintas e mesma identidade e instante: 1 `first` e 5 `duplicate`. Instantes distintos: oferta final é a do instante mais recente e a série não repete nem inverte. |
| AC04 | `unchanged` renova `last_observed_at` sem observação nem deslocar `last_changed_at`; `stale` não altera nada; condicional posterior marca a oferta condicionada e preserva a série. |
| AC05 | Contagens reconciliadas com 12 itens; reenvio integral sob nova chave devolve duplicatas e não altera ofertas nem série; recusas posteriores não alteram a oferta existente; falha de gravação devolve 503 `source_unavailable` sem registro. |
| AC06 | Casos construídos em memória para Pix, pessoal, frete desconhecido, observação futura; moeda `USD` devolve 422 `items.0.currency` e a chave segue livre; B e D permanecem após o lote 2. |
| AC07 | Hash de 8 tabelas pessoais idêntico antes e depois de ingestão, expiração e purga; corte inclusivo da retenção, cascata para observações e itens; execução purgada pode ser reenviada com segurança. |
| AC08 | Ordem 503, 401, 403, 429, 413/400/422, 403 sintético conferida; nada é gravado nos recusados antes do limite; cada recusa depois dele consome uma unidade (413, 400, 422 duas vezes → 4). Descoberta ligada sem token falha na partida. |
| AC09 | 262144 aceito e 262145 recusado, também em fluxo; 100 itens aceitos, 0 e 101 recusados; 31º pedido com `Retry-After`; janela deslizante libera exatamente 1 minuto depois; JSON truncado, versão 2, campo extra, preço numérico e instante sem fuso. |
| AC10 | Banco novo vazio e banco com dados: tabelas, `NUMERIC(12,2)`, `timestamptz`, RLS sem política; `downgrade` remove só as 5 tabelas e os dados pessoais ficam idênticos; nenhuma FK para o domínio pessoal. |
| AC11 | Logs de pedidos aceito, 401, 403, 429 e 422 sem token, título nem destino sentinela; um único registro por lote com `run_id`, origem e contagens. |

## Limites e pendências explícitas

- **Red→Green.** Para NUL e JSON aninhado (achados da revisão), o Red foi observado: 7 falhas antes da correção, 65 aprovados depois. Para as regras e o restante, escrevi testes e código na mesma etapa e **não capturei um Red anterior**. Compensei com mutação: inverter `>=` de duplicata/`stale` (5 falhas), inverter a comparação do preço da série (3), inverter a prioridade de condição (2), remover o lock de escrita (2 de 3 testes de concorrência falham), remover a autorização (7), remover a recusa sintética (3), tornar o limite do corpo inclusivo (1), remover o lock da retenção (1). O teste de concorrência de mesmo instante e preço passa mesmo sem o lock, então sozinho não o prova.
- **Revisão independente.** `arch-reviewer` não achou bloqueador. Achou NUL virando 503 (corrigido), purga sem o lock (corrigido), configuração da descoberta derrubando a limpeza (corrigido: lê só a retenção), `Content-Length` não ASCII e `RecursionError` (corrigidos) e testes fracos de log e de consumo do limite (reforçados). Os testes de integração dele não rodaram por falta de `TEST_DATABASE_URL`; os desta verificação rodaram.
- **`.env.example` e Compose** receberam as cinco variáveis `DISCOVERY_*` depois do primeiro PR, a pedido da responsável pelo produto, sem tocar no `.env` real. O `render.yaml` não as define: Stage segue com a descoberta desligada. `POSTGRES_PASSWORD=ficticia docker compose config` validou o Compose: os padrões saem desligados (`DISCOVERY_ENABLED=false`, token vazio) e `DISCOVERY_ENABLED=true DISCOVERY_SERVICE_TOKEN=x` chega ao serviço. Nenhum contêiner do backend foi iniciado com a descoberta ligada.
- **Stage.** A rota, a migração e a purga não foram exercitadas em Stage nem em outro ambiente. Sem integração externa, n8n, interface ou fonte real; #463, #464, #465 e #469 seguem separadas.
- **QA independente (agente `qa`).** Rodou os 8 arquivos de teste (116 aprovados, 0 pulados) e 6 scripts descartáveis que tentaram quebrar a entrada. Não achou corrupção de dados, falha de concorrência nem vazamento. Confirmou AC01–AC06 e AC09–AC11. Apontou AC07 e AC08 como parciais e quatro desvios, tratados assim:
  - **Corrigidos, com Red observado (6 falhas antes, 0 depois):** `version: true` e `1.0` passavam no esquema; a entrada aceitava UTF-16, UTF-32 e BOM (agora só UTF-8 puro, senão 400); o nome do campo extra era devolvido sem limite (agora até 200 caracteres).
  - **Lacunas de teste fechadas:** o `purge_database` real tem teste de fiação (removendo a chamada, o teste falha); a semente do isolamento agora cobre `price_history`, `product_events` e `notifications`; a recusa por origem sintética consome uma unidade do limite; uma chave recusada com 422 pode ser reutilizada com o lote corrigido.
  - **Decisão registrada, sem mudança:** a mensagem de `invalid_field` é sempre a genérica "Valor inválido ou ausente." e não a do exemplo `errors.json` ("Preço inválido."). O contrato fixa código, status e campo, e uma mensagem genérica evita ecoar a causa. O teste confere o campo.
  - **Por desenho, registrado:** depois que uma execução é purgada pela retenção, a mesma chave com outro conteúdo deixa de dar 409 e vira execução nova; se a oferta ainda vigora, o reenvio sai como `duplicate`. `expires_at` muito distante (ano 9999) é aceito e adia a retenção, porque o cliente é um serviço confiável e a origem é sintética.
  - **Não corrigidos:** nada de cobertura sobre falha da primeira de duas requisições simultâneas com a mesma chave (só a versão sequencial está testada); o isolamento HTTP concorrente foi observado só pelos scripts do QA, não por teste versionado.
  - **Não reproduzido pelo QA:** os 959 da execução anterior (agora 969). O QA rodou só os arquivos da descoberta.
- **Concorrência.** Garantida por um lock de escrita único; vazão limitada a um lote por vez, aceito pelo limite de 30 pedidos por minuto. Sem teste de carga.
- **Banco de dados real.** Os testes de integração usaram PostgreSQL 17 local descartável. Nenhum banco compartilhado foi usado.
- `node .agents/scripts/docs-impact.mjs` apontou `docs/apps/backend.md`, `docs/architecture.md` e `docs/database.md`. O agente `doc-sync-onboarding` os atualizou. `AGENTS.md` e `CLAUDE.md` não mudaram.
