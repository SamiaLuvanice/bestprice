# Verificação — 0093

## Evidência em 29/12/2026

| Critério | Observado | Limite |
|---|---|---|
| AC01 | Os dois horários disparam os endpoints fixos em `develop`. Respostas 200 e 204 aceitas. Cron desconhecido, credencial ausente, 403 e falha de rede foram exercitados. O Wrangler empacotou o Worker. | HTTP GitHub simulado. Cloudflare ainda sem autenticação na sessão. |
| AC02 | Os testes de configuração e o actionlint validaram os guards de branch, origem, pausa e troca. O cron nativo permanece habilitado por padrão e os disparos externos são aceitos para inspeção antes de liberar seus jobs. | Corte e remoção dos agendamentos nativos dependem da validação externa. |
| AC03 | O ciclo único gravou um heartbeat `waiting_integration` no PostgreSQL e retornou sucesso. Sem a tabela de heartbeat, retornou falha. O teste de estrutura liga o ping ao sucesso do passo. O shell simulado passou nos cenários URL ausente, host inválido, 200, 302, 403 e timeout, sem imprimir a URL. | Ping real depende do check configurado. |
| AC04 | O workflow liga a confirmação ao ciclo gravado. | Sessão sem check configurado. Temporização, e-mail de interrupção e e-mail de recuperação ainda pendentes. |
| AC05 | Os testes do sincronizador de issues passaram. No PostgreSQL local, um heartbeat de 91 minutos fez a prontidão falhar e o próximo ciclo a recuperou. O workflow continua lendo o código de `stage`. | Primeiro ciclo externo e janela de sete dias pendentes. |
| AC06 | O pacote do Worker foi validado com `deploy --dry-run`. O runbook cobre configuração, pausa, reversão e rotação. | Conta Cloudflare e check gratuito dependem de ativação. |

## Comandos executados

- `node --test .github/scripts/stage-ops-scheduler.test.cjs` deu Red com zero dispatches no
  teste inicial. A implementação passou os cinco testes.
- `pytest -q tests/test_stage_operations_workflows.py` deu Red com três falhas pelas condições
  e pelo passo de ping ausentes. Com as mudanças, a execução que incluiu esse arquivo,
  `test_operational_readiness.py`, `test_operational_readiness_integration.py` e
  `test_monitoring_worker.py` passou **40 testes** com PostgreSQL 18 local descartável.
- `node .agents/scripts/gates.mjs --skip-install --scope automation` passou **130 testes**,
  diagnóstico, projeções e orçamento de imagens. O primeiro teste sob sandbox teve falhas;
  a repetição com permissão para os subprocessos passou.
- `actionlint` 1.7.12 passou nos workflows.
- Em PostgreSQL descartável, `python -m app.monitoring.worker --once` falhou antes de
  `alembic upgrade head` e gravou o heartbeat depois da migração. Com limite de 5.400 segundos,
  `python -m app.operations.readiness` informou `ok`, `failed` após envelhecimento controlado
  do heartbeat e `ok` após o próximo ciclo.
- `node .agents/scripts/gates.mjs --skip-install --scope frontend` passou lint e build.
  Vitest teve 1.187 aprovações e oito falhas de espera em testes existentes. A entrega
  não altera o frontend.
- `npx --yes wrangler@4.172.1 deploy --dry-run` passou. `wrangler whoami` indicou sessão sem
  autenticação. A consulta de nomes dos segredos de `stage-validation` retornou os segredos do
  banco e OAuth, sem `STAGE_WORKER_HEALTHCHECKS_PING_URL`.

## Revisão do diff

O dispatch tem destino fixo, credencial isolada no provedor e erros com mensagem fixa ou status
HTTP. Os workflows mantêm concorrência por job e carregam o código de `stage`. O ping usa o
destino HTTPS do Healthchecks.io, verifica a resposta e depende do sucesso da persistência.

`node .agents/scripts/docs-impact.mjs` apontou `docs/github-workflow.md`,
`docs/apps/infraestrutura.md` e `automation/n8n/README.md`. Foram sincronizados os dois guias
de Stage. O n8n e as instruções do harness não foram afetados.

## Pendências de operação

Integrar o suporte em `develop`, autenticar o Cloudflare, configurar os dois segredos e
confirmar os disparos reais. Depois da troca, demonstrar interrupção e recuperação por e-mail
e acompanhar sete dias antes de retirar os gatilhos `schedule` do GitHub.

## Validação em Stage e correção do Worker em 29/12/2026

O [PR #520](https://github.com/SamiaLuvanice/bestprice/pull/520) integrou o suporte em
`develop`. A conta do Cloudflare estava em Workers Free e o check do Healthchecks.io
em Hobbyist. O [ciclo manual](https://github.com/SamiaLuvanice/bestprice/actions/runs/52529959505)
gravou o heartbeat e entregou o ping ao check.

O histórico de crons do Cloudflare registrou execuções dos dois horários com erro e sem
disparos correspondentes no GitHub. Uma cópia local com Wrangler 4.172.1 e credencial
fictícia identificou `TypeError: Invalid redirect value` antes do pedido HTTP.
Com a data de compatibilidade 2026-10-01, o Worker aceita `redirect: 'manual'`.
O código trata qualquer resposta fora de 2xx como falha e mantém o destino fixo.

- `node --test .github/scripts/stage-ops-scheduler.test.cjs` teve Red no caso de
  redirecionamento e passou os seis testes após a correção. O caso 302 comprova que
  não há segundo pedido.
- `wrangler dev --local --test-scheduled` reproduziu a exceção original. Com a
  correção, os dois horários chegaram ao GitHub e receberam HTTP 401 com a credencial
  fictícia. Nenhum job de Stage foi iniciado no teste local.
- `node .agents/scripts/gates.mjs --skip-install --scope automation` passou os
  131 testes, o diagnóstico, as projeções e o orçamento de imagens.

A seleção do agendador continua condicionada à comprovação dos dois disparos da
versão corrigida no Cloudflare.
