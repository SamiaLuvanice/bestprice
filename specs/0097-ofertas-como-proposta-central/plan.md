# 0097 — Plano

[Spec](spec.md) · [#530](https://github.com/SamiaLuvanice/bestprice/issues/530)

Entrega apenas documental: não há contrato, migração, tela nem TDD.

## Arquivos

- `docs/product-context.md`: nova proposta, direção do Assistente e resumo do monitoramento em retirada.
- `.agents/rules/workspace.md` e `AGENTS.md`: descrição do produto lida pelos agentes.
- `specs/0013-monitoramento-mercado-livre-brasil/spec.md`: aviso de revisão no início, sem reescrever o conteúdo.
- `README.md` e `docs/index.md`: apresentação e índice.
- `docs/PROGRESS.md`: registro da entrega.

## Decisões

- **Separar direção de estado atual.** O monitoramento segue no código até a #535. Os guias técnicos
  (`docs/architecture.md`, `docs/apps/`, `docs/database.md`) descrevem o que está implementado e mudam
  com cada etapa. Alterá-los agora os tornaria falsos.
- **Condensar o monitoramento no contexto do produto.** Os detalhes continuam na 0013 e no histórico
  do Git. Mantê-los na visão levaria agentes a implementar a direção antiga.
- **Manter o status da 0013.** O código dela ainda existe. O aviso delimita o que foi revisto.
- **Preservar `.agents/rules/architecture.md`.** A regra do cliente oficial vale até a spec da #469
  aprovar outra fonte ou a #535 retirar a integração.

## Reversão

Reverter o PR restaura a direção anterior. Nenhum dado é afetado.
