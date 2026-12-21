# Verificação da spec 0084

## Revisão de escopo · 21/12/2026

- `gh issue view 460 --json state,title,body,url` confirmou a tarefa aberta
  e o caminho da spec. `gh issue develop 460 --list` confirmou o vínculo da branch.
- Após `git fetch origin`, `git rev-parse HEAD origin/develop` confirmou a base
  comum `7d518f6` na worktree da #460.
- A revisão independente da spec considerou o escopo apto para plano.
  Conferiu as 12 entradas, 7 recusas e 3 ofertas visíveis ao final, 2 comparáveis.
  A ressalva sobre AC06, AC08 e AC11 foi incorporada ao aceite. Contratos
  exemplificam concorrência, permissão e isolamento. Os serviços futuros
  precisarão demonstrar essas propriedades em execução.
- `node .agents/scripts/docs-impact.mjs` não indicou documentos mapeados nesta etapa.

## Validação offline · 21/12/2026

Em `backend/`, após `uv sync --locked --extra dev`, executei
`uv run --offline --no-sync pytest -q tests/test_discovery_contract.py`.
Resultado final de **19 testes aprovados**. O comando não precisa de
PostgreSQL, conta de fornecedor ou conexão com o marketplace.
`uv run --offline --no-sync ruff check tests/test_discovery_contract.py` passou.

### Ciclos de teste e revisão

Com o Python da worktree e `-m pytest -q backend/tests/test_discovery_contract.py`,
o modelo inicial aceitou dinheiro malformado (1 falha). O formato decimal
passou nesse caso. Os testes de moeda, data, procedência e campo extra
deram 5 falhas e 2 aprovações antes da validação estrita, depois 7 aprovações.
Os três tipos de condição ainda admitiam um valor comparável indevido
(3 falhas e 10 aprovações). A validação de contexto os recusou e a primeira
conferência completa passou em 17 casos. Erros transitórios na ordem e
na edição das definições impediram duas coletas e foram corrigidos.
Esses erros de coleta não contam como evidência de comportamento.

A revisão independente detectou que o teste escolhia a primeira campanha
e dividia a página sem consumir o cursor. Três regressões falharam e 16
testes passaram. A correção prioriza oferta livre e depois ID, mantendo a
ordem original da resposta. A página seguinte usa a chave de B para obter
C. Após os 19 testes verdes, a segunda revisão aprovou as correções.

### Aceite e QA independente

QA conferiu `git status --short -uall --branch`, `git diff --name-only origin/develop`,
`Get-Content` e executou uma conferência independente com `node -`,
`node:assert/strict`, centavos inteiros e relógio fixo. O ensaio conferiu
os oito arquivos JSON, quatro permutações de campanha, as três condições
e os resultados de cada lote. O teste pytest acima reproduz as verificações
do contrato no repositório.

| Critério | Resultado observado |
| --- | --- |
| AC01 | Os documentos v1 distinguem origem, campanha, catálogo, publicação, variante, loja, vigência e evidência. A não tem imagem e B tem. |
| AC02 | A2 é duplicata de A. B e C permanecem distintas. Catálogo isolado e link curto recebem duas recusas. Seleção repetida da 0031 resolve uma publicação, conflito é recusado localmente. |
| AC03 | BRL decimal positivo e UTC com Z validados nos exemplos. J tem preço nulo e não gera observação. |
| AC04 | A passa de R$ 100,00 para R$ 80,00 mantendo a referência comercial de R$ 150,00. D é visível com cupom e fica fora da faixa e da ordenação comparáveis. Pix e benefício pessoal também não admitem preços derivados. |
| AC05 | Lote 1 com 12 entradas, 3 observações iniciais, 1 condicionada, 1 duplicata e 7 recusas. [Motivos individuais](examples/v1/result-1.json) reconciliados. [Lote 2](examples/v1/result-2.json) com uma mudança e uma conferência sem mudança. |
| AC06 | O [roteiro](examples/v1/scenario.json) repete o primeiro resultado sem renovar as observações. Há duas execuções em três envios. A série totaliza 3, 3, 4 e 4 registros. O contrato prevê 409 em caso de conflito. |
| AC07 | Exemplos de 100 e 101 itens, 262144 e 262145 bytes, 50 e 51 resultados e versão incompatível. Quinze códigos e respectivos status conferidos em [erros](examples/v1/errors.json). |
| AC08 | Contrato separa sessão, permissão de serviço, proibição da origem fictícia no contexto real e recurso desativado. Exemplos de 401, 403 e 503 distintos. |
| AC09 | Lista e detalhe de D coincidem. As páginas ordenadas por preço trazem A e B, depois C, sem repetição. O par visíveis e comparáveis evolui de 4/3 para 4/3, 4/3 e 3/2. B expira às 11h00, com exemplo de 410 sem destino. |
| AC10 | Validação offline aprovada. Os casos inválidos apontam para o campo esperado, inclusive preço numérico, moeda, evidência, campo extra e datas ausentes de fuso ou impossíveis. |
| AC11 | Diff restrito à documentação, exemplos e testes. Sem alteração de aplicação, consulta externa, fluxo por URL, vínculo, preço oficial, IA, alerta ou notificação. |

O aceite vale para o contrato e a simulação. Não foram executados serviços
de descoberta, autenticação de serviço, gravação concorrente, integração
real, orquestração n8n ou telas. #469 e #471 seguem bloqueadas.

## Portões e revisão do diff

O [CI de 4282120](https://github.com/SamiaLuvanice/bestprice/actions/runs/50806003284)
aprovou a revisão que contém os testes e os exemplos. `gh run view 50806003284 --log`
confirmou 866 testes de backend aprovados, 2 pulados e 2 avisos, 1.017
testes de frontend aprovados em 70 arquivos e 117 testes de automação
aprovados (59 + 58). Os pulados não entram no total de aprovações.

- `node .agents/scripts/gates.mjs --scope frontend,automation` passou na
  instalação, lint, build, 117 testes de automação, harness e binários.
  O npm informou 13 vulnerabilidades nas dependências existentes (8 moderadas,
  3 altas e 2 críticas) e o build avisou sobre tamanho de pacote.
  Nenhuma dependência ou aplicação foi alterada.
- No Windows, a primeira execução do Vitest teve 1.005 aprovações e 12
  falhas, incluindo 10 estouros de tempo. Com `VITEST_MAX_WORKERS=3` e
  `node .agents/scripts/gates.mjs --scope frontend --only test`, 1.016
  passaram e um teste de detalhe excedeu 15 segundos. Em `frontend/`,
  `npm test -- --run src/dashboard/detail.test.tsx --maxWorkers=1` aprovou
  os 27 testes do arquivo isolado sem mudar o limite. Após encerrar a
  suíte de backend, repeti o portão completo com `VITEST_MAX_WORKERS=4`.
  Os 1.017 testes passaram em 70 arquivos, com o mesmo limite de tempo.
- A primeira execução de `node .agents/scripts/gates.mjs --scope backend`
  começou durante a edição dos testes. Lint falhou na versão intermediária.
  Pytest teve 859 aprovações, 4 pulos e 3 falhas. Duas ocorreram porque
  o endereço temporário usava o prefixo de SQLAlchemy, incompatível com
  psycopg direto. Na terceira, o servidor simulado excedeu o tempo antes
  do primeiro fragmento de resposta. Repeti o mesmo comando com o prefixo
  PostgreSQL do CI e um novo banco temporário PostgreSQL 18 em localhost.
  Instalação e lint passaram. O pytest registrou 864 aprovações, 4 pulos
  (2 de plano de consulta e 2 de inicialização POSIX) e 2 avisos de
  depreciação. O portão de complexidade passou com 7 testes e 364 blocos
  analisados, nenhum de classe D ou pior. Ambos os bancos foram encerrados.
- `git diff --check` e `node .agents/scripts/docs-impact.mjs` passaram.
  Nenhum documento mapeado foi impactado. Os hooks locais passaram após
  excluir da sessão do commit a configuração Git temporária de autenticação,
  cujo valor vazio se perdia nos subprocessos. Nenhum hook foi desabilitado.

Na revisão `1edf40e`, a edição da descrição do PR acionou outro CI e
cancelou a execução disparada pelo push. O
[CI da edição](https://github.com/SamiaLuvanice/bestprice/actions/runs/50808076660)
passou. A execução cancelada deixou um check de falha na mesma revisão.
O registro final foi publicado em um commit documental separado para
obter uma execução única de CI no novo SHA.

## Integração em develop · 21/12/2026

O [CI do PR #473](https://github.com/SamiaLuvanice/bestprice/actions/runs/50855035277)
passou após a saída do rascunho. A revisão independente e a QA já estavam
registradas acima. `gh pr view 473` confirmou a integração em `develop`
no commit `497d83f`. `gh issue view 460` confirmou o fechamento da tarefa.
O [CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/50855985060)
passou nesse commit. Após o merge, a worktree e as branches da #460 foram removidas.

A [#474](https://github.com/SamiaLuvanice/bestprice/issues/474) registra o
encerramento documental da spec. O aceite da #460 cobre o contrato, os
lotes fictícios e a validação offline.
