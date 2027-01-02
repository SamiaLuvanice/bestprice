---
numero: 0067
titulo: Prontidão e alertas operacionais da API e do worker
tipo: melhoria
prioridade: P1
status: implementada
toca: [backend, infraestrutura]
depende_de: [0013, 0018]
issue: https://github.com/SamiaLuvanice/bestprice/issues/130
---

# 0067 — Prontidão e alertas operacionais da API e do worker

> **Revista pela [0101](../0101-codigo-compartilhado-e-prontidao/spec.md):** a prontidão deixa de verificar worker,
> atraso das consultas e integração, e seus limites saem. Banco, migrações, API e alerta por Issue permanecem.

Issue: https://github.com/SamiaLuvanice/bestprice/issues/130

## Problema e público

Afeta a operação do BestPrice (hoje, a responsável pelo produto) e, indiretamente, toda pessoa
que depende do acompanhamento automático: se o monitoramento para, os preços envelhecem sem que
ninguém perceba.

Hoje `GET /api/health` só confirma que o PostgreSQL responde. Nada mostra se as migrations estão
aplicadas, se o worker está vivo, se há consultas atrasadas ou se a integração com o Mercado Livre
falha repetidamente. Em stage, o worker nem é executado (o Render gratuito não oferece processo de
fundo e o serviço web dorme sem tráfego), e não existe nenhum alerta.

Severidade: P1 — sem os sinais, a proposta central (acompanhamento automático) pode falhar em
silêncio.

## Decisões do responsável (03/12/2026)

- **Worker em stage:** roda como ciclo único agendado no GitHub Actions contra o banco Stage, sem
  novo serviço pago no Render.
- **Canal de alerta:** Issue no GitHub, aberta na falha, atualizada quando os sinais com falha
  mudam e fechada na recuperação (a pessoa recebe a notificação do próprio GitHub).

## Resultado esperado

Uma checagem de prontidão operacional informa, sem expor segredos, o estado de cada sinal: API,
banco, migrations, worker, atraso das consultas e falhas consecutivas da integração. Em stage, o
worker roda periodicamente e uma verificação agendada transforma qualquer sinal com falha em uma
Issue de alerta com instruções de resposta, que é fechada quando tudo volta ao normal.

## Escopo

- Inclui:
  - sinais de prontidão e seus limiares configuráveis;
  - registro de atividade (heartbeat) do worker a cada ciclo, inclusive quando a integração ainda
    não está autorizada;
  - execução de ciclo único do worker, usada pelo agendamento de stage;
  - agendamento do worker e da verificação de prontidão em stage, com alerta por Issue;
  - runbook com limiares e instruções de resposta.
- Não inclui: mudança no contrato de `GET /api/health` (continua sendo o health check do Render),
  novo endpoint público, telas, métricas em serviço externo, DEV/PROD, ligar a consulta real de
  anúncios em stage (o flag `MERCADOLIVRE_THIRD_PARTY_VALIDATED` continua sob decisão separada).

## Sinais e limiares

| Sinal | Saudável | Falha |
|---|---|---|
| API | `GET /api/health` responde 200 (dentro do tempo de despertar do Render) | Sem resposta ou status diferente de 200 |
| Banco | Conexão e consulta simples respondem | Conexão ou consulta falham |
| Migrations | Versão aplicada no banco é a head do código implantado | Versão diferente da head ou ausente |
| Worker | Último ciclo registrado há no máximo o limite configurado | Nenhum ciclo registrado, ou último ciclo mais antigo que o limite, ou último ciclo terminou em erro |
| Atraso das consultas | Nenhum produto com vínculo ativo vencido há mais que o atraso máximo | Ao menos um produto com vínculo ativo vencido há mais que o atraso máximo |
| Integração | Nenhum produto com vínculo ativo com falhas consecutivas no limite ou acima | Ao menos um produto com vínculo ativo com falhas consecutivas no limite ou acima |

Quando a integração não está configurada (flag desligado ou variáveis OAuth ausentes), o worker
registra o ciclo como "aguardando integração": isso conta como worker vivo e é informado, mas não
é falha. Nesse estado, produtos atrasados são informados como "pausado", sem alerta, porque nada
os consultaria. Com o flag ligado, qualquer outro impedimento (conta operadora não autorizada,
renovação de token bloqueada) exige ação e é ciclo com falha. *(Decisão registrada após a
revisão independente.)*

## Critérios de aceite

- [x] **AC01 — Relatório sem segredos:** a checagem de prontidão produz um relatório com o estado
  de cada sinal (banco, migrations, worker, atraso, integração), os números que justificam o
  estado (idade do último ciclo, quantidade de produtos atrasados, maior atraso, quantidade de
  produtos com falhas consecutivas) e os limiares usados; não contém URL de banco, usuário, senha,
  token, e-mail nem payload da integração.
- [x] **AC02 — Saudável:** com banco acessível, migrations na head, ciclo do worker recente e
  nenhum produto atrasado ou com falhas consecutivas, todos os sinais são saudáveis e a checagem
  termina com sucesso.
- [x] **AC03 — Banco indisponível:** com o banco inacessível, o relatório indica banco
  indisponível, a checagem termina com falha e nenhuma mensagem da exceção de conexão é exibida.
- [x] **AC04 — Migration pendente:** com a versão aplicada diferente da head, o sinal de migrations
  falha e o relatório mostra as duas versões.
- [x] **AC05 — Worker parado:** sem ciclo registrado, com o último ciclo mais antigo que o limite
  ou com o último ciclo terminado em erro, o sinal do worker falha; um ciclo novo bem-sucedido ou
  "aguardando integração" o recupera.
- [x] **AC06 — Heartbeat do worker:** cada ciclo do worker, inclusive o de ciclo único e o que
  aguarda a integração, registra início, fim, resultado e quantidade de anúncios consultados; uma
  falha no ciclo é registrada como erro sem interromper o worker contínuo; conta operadora ausente
  com o flag ligado é erro.
- [x] **AC07 — Atraso das consultas:** produto com vínculo ativo vencido além do atraso máximo faz
  o sinal falhar; produto sem vínculo ativo ou vencido dentro do atraso não faz; consultá-lo
  recupera o sinal.
- [x] **AC08 — Falhas consecutivas da integração:** produto com vínculo ativo com falhas
  consecutivas no limite ou acima faz o sinal falhar; abaixo do limite não; uma consulta
  bem-sucedida (que zera as falhas) recupera o sinal.
- [x] **AC09 — Limiares configuráveis e validados:** idade máxima do worker, atraso máximo e limite
  de falhas consecutivas vêm do ambiente com padrões documentados; valor inválido faz a checagem
  falhar com mensagem clara.
- [x] **AC10 — Ciclo único:** o worker pode executar exatamente um ciclo e terminar, com código de
  saída de sucesso quando o ciclo conclui (inclusive aguardando a integração) e de falha quando o
  ciclo falha ou o heartbeat não pôde ser gravado.
- [x] **AC11 — Worker agendado em stage:** um workflow agendado executa o ciclo único com o código
  de `stage` contra o banco Stage, sem sobreposição de execuções, com o flag da integração lido de
  configuração do repositório (padrão desligado); enquanto o código de `stage` ainda não tem o ciclo
  único, a execução é pulada sem falhar.
- [x] **AC12 — Alerta por Issue:** uma verificação agendada checa a API pública de stage e a
  prontidão do banco Stage; na primeira falha abre uma Issue de alerta com os sinais em falha e o
  link do runbook; enquanto a falha persiste sem mudança não cria Issue nova nem comentário
  repetido; quando os sinais em falha mudam, comenta; na recuperação, comenta e fecha a Issue.
- [x] **AC13 — Runbook:** a documentação de infraestrutura descreve cada sinal, limiar, padrão de
  stage e o que fazer quando ele falha, inclusive como pausar os agendamentos e a limitação dos
  workflows agendados do GitHub (atrasos e desativação por inatividade).
- [x] **AC14 — Demonstração controlada:** `verification.md` registra, em PostgreSQL local, os
  estados saudável, falhas controladas (banco parado, migration atrás, worker parado, atraso e
  falhas consecutivas) e a recuperação de cada um, e registra a decisão de alerta (abrir, manter,
  comentar, fechar) para cada transição. A execução em stage é registrada após a promoção, ou fica
  como pendência explícita.

## Dependências

Specs 0013 (worker, backoff e `failure_count`) e 0018 (topologia de stage: Render, Supabase,
Cloudflare). O agendamento em stage depende dos segredos já existentes do environment
`stage-validation` e da promoção do código para `stage`.
