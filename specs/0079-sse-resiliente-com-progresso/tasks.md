# Tarefas da 0079

[Issue #441](https://github.com/SamiaLuvanice/bestprice/issues/441) · [Spec](spec.md) · [Plano](plan.md)

## Definição

- [x] Registrar Issue, worktree, público, escopo e critérios de aceite.
- [x] Fixar o contrato SSE e de consulta, incluindo privacidade, limites e erros. Registrar o parecer de revisão e QA documental em [verification.md](verification.md).

## Implementação com TDD

Registrar Red pelo motivo previsto e Green por comportamento antes de marcar cada item.

- [x] **T01 · AC01–03, AC11.** Com provedor e relógio controlados, testar e publicar etapas, ping, reset com e sem tempo para nova geração, bloqueio tardio e falha de persistência. Comparar o JSON com o contrato anterior.
- [x] **T02 · AC04–08.** Testar e implementar a consulta autenticada. Cobrir 200, 202, 401, 404, 422, os dois tipos de 503, erros salvos e limites exatos de 90 s e 24 h. Conferir ausência de alterações de tentativa e cota em leituras concorrentes com PostgreSQL isolado.
- [x] **T03 · AC12.** Testar os quatro resultados de diagnóstico com dados sintéticos e marcadores de conteúdo proibido. Conferir a ausência desses marcadores nos registros.
- [x] **T04 · AC01–03, AC10–11.** Testar e implementar leitura dos eventos com e sem progresso, etapas desconhecidas, dados inválidos, espera visual e anúncios. Verificar o contrato anterior nos dois sentidos.
- [x] **T05 · AC04–09.** Testar e implementar recuperação cancelável com relógio simulado. Cobrir falta de cabeçalhos, silêncio, pings, interrupção após salvar, 202, espera mínima, indisponibilidade, 404, identificadores divergentes, prazo global, saída, troca de sessão e reenvio manual.
- [x] **T06a · Fluxo local.** Exercitar navegador, proxy local, API e PostgreSQL com provedor controlado. Pausar etapas e interromper a rede em cada ponto. Comparar o resultado com o histórico, a quantidade de gerações, mensagens e cota com e sem queda.
- [ ] **T06b · AC10.** Validar anúncio também com leitor de tela real e identificar a ferramenta.

## Entrega

- [x] Executar portões e relatório de complexidade. Anotar comandos, contagens, evidências por AC e limitações em verification.md.
- [x] Solicitar revisão independente do código e QA do fluxo. Corrigir achados e repetir as verificações afetadas.
- [x] Atualizar docs/PROGRESS.md, rodar docs-impact e sincronizar os documentos indicados.
- [ ] Confirmar CI do [PR #442](https://github.com/SamiaLuvanice/bestprice/pull/442), finalizar AC10 e conferir a revisão antes de integrar.
