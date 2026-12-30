---
numero: 0093
titulo: Agendamento confiável do monitoramento em Stage
tipo: melhoria
prioridade: P2
status: pronta
toca: [infraestrutura]
depende_de: [0067]
issue: https://github.com/SamiaLuvanice/bestprice/issues/516
---

# 0093 — Agendamento confiável do monitoramento em Stage

## Problema e público

A operação precisa verificar em Stage que o monitoramento funciona sem intervenção. Na ocorrência
da issue #507, o worker ficou 11h06 sem execução registrada. Na amostra de 22 a 28/12/2026,
o worker e o alerta tiveram 28 disparos agendados cada, com todos os intervalos acima de
90 minutos. O alerta por issue depende do mesmo agendador e também atrasou.

## Comportamento esperado

O worker e a checagem operacional rodam a cada 30 minutos, com 15 minutos entre seus horários.
O monitor independente avisa por e-mail quando passa 90 minutos sem confirmação de um ciclo
bem-sucedido. Um novo ciclo que grava seu heartbeat confirma a recuperação. A operação pode
trocar o agendador, pausar e executar os workflows manualmente.

## Critérios de aceite

- [ ] **AC01 — Disparo externo.** O worker é disparado às :17 e :47 UTC. A checagem é disparada
  às :02 e :32 UTC. Ambos executam o código implantado em Stage com as credenciais do ambiente.
- [ ] **AC02 — Troca de agendador.** Após comprovar os disparos externos, retirar os agendamentos
  antigos. Cada horário tem um único agendador ativo. O disparo manual e a pausa são preservados.
- [ ] **AC03 — Confirmação do ciclo.** Um ciclo bem-sucedido que gravou o heartbeat confirma atividade.
  Um ciclo pulado, com falha ou com erro na gravação deixa de confirmar atividade.
- [ ] **AC04 — Aviso e recuperação.** Em uma interrupção simulada, o monitor independente avisa
  por e-mail após 90 minutos sem confirmação e registra a recuperação no ciclo seguinte.
- [ ] **AC05 — Operação.** A checagem continua abrindo, atualizando e fechando a issue de alerta.
  O primeiro ciclo externo fica registrado. Uma janela de sete dias é acompanhada com o objetivo
  de nenhum intervalo superior a 90 minutos fora do teste de interrupção.
- [ ] **AC06 — Runbook.** A configuração, a pausa, a reversão e a rotação da credencial ficam
  documentadas. O serviço usa os planos gratuitos.

## Escopo

Workflows e observabilidade operacional de Stage. O comportamento de consulta ao Mercado Livre,
os dados de monitoramento e as demais implantações seguem suas respectivas specs.

## Dependências

A ativação depende de acesso à conta Cloudflare, de um token de disparo restrito ao
repositório e de um check Healthchecks.io com e-mail configurado. A janela de sete dias
começa após a troca de agendador e fora do teste de interrupção.
