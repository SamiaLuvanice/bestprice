---
numero: 0101
titulo: Código compartilhado e prontidão sem monitoramento
tipo: melhoria
prioridade: P2
status: implementada
toca: [backend, frontend, infraestrutura]
depende_de: [0067, 0097, 0100]
---

# 0101 — Código compartilhado e prontidão sem monitoramento

[Issue #534](https://github.com/SamiaLuvanice/bestprice/issues/534) · etapa 5 de 7 da retirada do monitoramento · revisa a [0067](../0067-prontidao-alertas-operacionais/spec.md)

## Problema

Conta, favoritos, Assistente e a casca da área logada dependem de partes do monitoramento, que sai na #535.
Removê-lo hoje quebraria o que fica. A checagem de prontidão também exige um worker ativo: quando ele for
desligado, a operação receberia um alerta permanente sobre algo que deixou de existir.

## Comportamento esperado

Quem usa o BestPrice não percebe diferença. Sessões abertas, favoritos, endereços e aparência continuam iguais,
e o monitoramento segue funcionando até a #535.

Quem opera recebe um relatório de prontidão com dois sinais: banco e migrações. O alerta automático também
continua verificando a API pública. Worker parado, consultas atrasadas e falhas da integração deixam de gerar
alerta assim que Stage receber este código. Até lá, Stage executa a checagem antiga com os limites atuais.

## Critérios de aceite

- [x] **AC01 — Contas independentes:** conta e sessão pertencem à parte de contas do sistema. Tabelas, colunas e sessões existentes não mudam, e a comparação do esquema não gera migração.
- [x] **AC02 — Cursores compatíveis:** a paginação dos favoritos não depende do monitoramento, e um cursor emitido antes da mudança continua válido.
- [x] **AC03 — Interface compartilhada:** menu da conta, ícones e demais itens usados pelas telas mantidas não dependem do monitoramento e têm a mesma aparência.
- [x] **AC04 — Dependência em um só sentido:** autenticação, ofertas, favoritos, Assistente e prontidão funcionam sem carregar o monitoramento. Uma verificação automática acusa nova dependência.
- [x] **AC05 — Prontidão reduzida:** com banco acessível e migrações em dia, a checagem termina com sucesso mesmo sem ciclo do worker, com consultas atrasadas ou com falhas da integração. Banco indisponível ou migração diferente da esperada termina em falha, sem expor segredos.
- [x] **AC06 — Alerta:** com o novo relatório, a checagem abre a Issue `ops-alert` quando um sinal falha e a fecha na recuperação. Uma Issue aberta só por sinais retirados é fechada.
- [x] **AC07 — Transição em Stage:** enquanto Stage executa a checagem antiga, os limites configurados hoje continuam valendo.
- [x] **AC08 — Sem regressão:** os portões de backend e frontend passam, e as rotas do monitoramento continuam funcionando.

## Fora de escopo

- Remover telas, API, worker, OAuth ou o agendamento do worker (#535) e apagar dados (#536).
- Promover para Stage, que espera a fonte real (#469), ou mudar variáveis do repositório.
- Mudar o health check público da API.

## Decisões e suposições

- Revisa da 0067 os sinais de worker, atraso e integração e seus limites. API, banco, migrações, canal e regras de abertura e fechamento do alerta permanecem.
- Até a #535, um worker parado em Stage só será percebido pelo aviso externo da 0093 e pelas falhas do próprio workflow. Isso vale depois que Stage receber este código.
- O gráfico de histórico de preços é do monitoramento e fica com ele. O catálogo interno de componentes, que só existe em desenvolvimento, ainda o exibe; a #535 decide seu destino.
