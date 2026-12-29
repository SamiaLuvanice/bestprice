# Plano — 0093

## Fronteiras

- `automation/stage-ops-scheduler/` contém o Cloudflare Worker e os dois horários UTC. O Worker
  reconhece a expressão que recebeu e envia um POST ao endpoint fixo de dispatch do workflow
  correspondente. O contrato envia `ref: develop` e `inputs.source: cloudflare`. Resposta 2xx
  indica aceite do disparo. Erros são registrados com contexto fixo e sem corpo da resposta.
- Os workflows de `.github/workflows/` aceitam as origens `manual` e `cloudflare`. O modo padrão
  conserva o cron nativo. `STAGE_OPS_SCHEDULER=cloudflare` habilita o disparo externo e impede a
  execução dos jobs nativos durante a transição. Em ambos, a pausa tem precedência e a branch
  de disparo continua `develop`. Os grupos de concorrência continuam serializando cada job.
- O workflow do worker envia um ping HTTPS após o passo de ciclo único terminar com sucesso.
  O processo já retorna sucesso apenas quando o ciclo conclui e grava o heartbeat, inclusive
  enquanto aguarda a integração. Usar o segredo `STAGE_WORKER_HEALTHCHECKS_PING_URL` do
  ambiente Stage e reportar falhas de entrega sem imprimir a URL.

## Ativação

1. Integrar o suporte mantendo o agendador atual. Configurar o check, o e-mail e os segredos
   nos serviços correspondentes.
2. Publicar o Worker e confirmar a criação dos dois runs externos no GitHub. Antes da troca,
   o job do run externo fica pulado. O teste comprova a autorização e a rota de disparo.
3. Selecionar o Cloudflare e acompanhar o primeiro ciclo, o ping e o alerta operacional.
   Reverter a variável se a execução de Stage falhar na troca.
4. Fazer uma interrupção controlada, verificar os e-mails e acompanhar sete dias. Com a
   validação registrada, retirar os dois gatilhos `schedule` e as condições de transição.

## Falhas e verificação

- Timeout ou resposta não 2xx do GitHub falha o evento no Cloudflare. Um POST com resultado
  ambíguo não é repetido automaticamente, pois o GitHub pode já ter criado um run.
- A falta de confirmação é observada fora do GitHub Actions. O monitor recebe só o ping HTTP.
  A checagem detalhada e a issue de operações permanecem no GitHub.
- Exercitar os dois dispatches e os erros com dublês HTTP e verificar a configuração dos
  cron triggers. Validar os workflows com testes de estrutura e actionlint, reutilizar a
  evidência do registro real do heartbeat em PostgreSQL isolado e rodar os portões.
