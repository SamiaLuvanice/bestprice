---
name: po-intake
description: Transformar uma demanda em uma spec verificável em specs/. Use quando o usuário relata uma feature, melhoria ou bug e é preciso esclarecer o pedido antes de implementar.
---

# Intake de demanda

Esta skill cobre a entrevista, a Issue e o cabeçalho. O passo a passo de escrever a spec é a
seção "Criar uma spec" da skill `spec-driven`.

1. **Entrevista.** Antes de escrever, esclareça quem é afetado, o comportamento atual e o
   esperado, o escopo, a severidade, as partes tocadas (backend/frontend/contrato) e as
   dependências. Bug exige reprodução passo a passo; sem ela, pergunte.
2. **Spec.** Escreva a spec seguindo `spec-driven`. Cabeçalho, numeração, slug, tipo,
   prioridade e agente sugerido seguem [reference.md](reference.md).
3. **Issue.** Registre ou vincule uma GitHub Issue para a tarefa; o GitHub Project organiza
   prioridade e andamento conforme `docs/github-workflow.md`. Não presuma sincronização se
   faltar permissão ou credencial.
4. **Entrega.** Gere o prompt do implementador a partir de
   [templates/prompt-implementador.md](templates/prompt-implementador.md).
