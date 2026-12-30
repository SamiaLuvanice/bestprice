---
numero: 0094
titulo: Sonda de Stage tolerante ao despertar da API
tipo: melhoria
prioridade: P2
status: implementada
toca: [infraestrutura]
depende_de: [0067, 0093]
issue: https://github.com/SamiaLuvanice/bestprice/issues/523
---

# 0094 — Sonda de Stage tolerante ao despertar da API

Na [ocorrência #522](https://github.com/SamiaLuvanice/bestprice/issues/522), o health público terminou
em HTTP 429 e a prontidão do banco passou. O alerta registrou somente o último código HTTP.
A execução automática seguinte confirmou a recuperação. A causa exata do 429 original ficou
indeterminada porque a resposta não foi registrada com os cabeçalhos de diagnóstico.

## Critérios de aceite

- [x] **AC01.** Um HTTP 429 seguido de 200 no mesmo ciclo não abre alerta de API.
- [x] **AC02.** Um HTTP 429 persistente mantém o alerta de API após até quatro tentativas com
  espera progressiva. Um `Retry-After` válido adia a tentativa ou encerra o ciclo se ultrapassar
  a janela de espera.
- [x] **AC03.** Cada tentativa registra status, duração e os valores reconhecidos de
  `x-render-routing` e `Retry-After`, sem expor URL, corpo ou outros cabeçalhos.
- [x] **AC04.** O próximo disparo automático após a integração executa a sonda revisada em Stage
  com os planos gratuitos existentes.

O agendamento, os sinais do banco e o contrato de `/api/health` seguem as specs existentes.
