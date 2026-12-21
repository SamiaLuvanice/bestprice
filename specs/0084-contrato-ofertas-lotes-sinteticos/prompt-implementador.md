# Prompt do implementador — spec 0084

Atue conforme `.agents/agents/fullstack.md` na [#460](https://github.com/SamiaLuvanice/bestprice/issues/460)
do [épico #458](https://github.com/SamiaLuvanice/bestprice/issues/458).
Use a worktree existente `.worktrees/feature-0084-issue-460-contrato-ofertas-lotes-sinteticos`,
branch `feature/0084-issue-460-contrato-ofertas-lotes-sinteticos`, criada de
`origin/develop` em `7d518f6`. Confira a branch e preserve o trabalho local.

Leia `AGENTS.md`, as regras sempre ativas, inclusive `git-worktree-required.md`,
e as regras de arquitetura, backend, frontend, erros, nomenclatura, testes e
segurança. Leia a [spec](spec.md), a [decisão sobre fontes](../0083-viabilidade-fonte-ofertas/fontes.md),
as specs 0013, 0031, 0047 e 0081 e os artefatos de contrato, `plan.md` e
`tasks.md` que existirem. A revisão de escopo e verificabilidade foi concluída
antes do plano. Sem plano, execute `/plan 0084` conforme `spec-driven` e
`api-contract` antes de implementar.

1. Fixe primeiro no plano os exemplos de entrada interna, resultado por item e por execução, lista, detalhe e erros. Especifique métodos, rotas propostas, campos, nulabilidade, versão, permissões, limites, desativação, status e corpos seguros, inclusive 422. Defina chave de repetição, conflitos, desempate entre campanhas, motivos de recusa, filtros, ordem e cursor. Diferencie falha de esquema, recusa de negócio e falha do lote inteiro.
2. Use um único conjunto versionado de exemplos em português para backend, n8n e interface. Siga os dois lotes, reenvio e relógio da spec. Registre valores monetários como strings decimais em BRL, cálculos com `Decimal` de string e persistência futura com `NUMERIC` de escala explícita, quando aplicável. Use UTC com `Z`. Não crie persistência nesta tarefa.
3. Aplique `tdd` por comportamento à validação offline. Demonstre a falha esperada antes da correção, valide exemplos positivos e negativos e confira campos, motivos, totais, preços e estado final contra AC01–AC11. Separe o que a validação de exemplos prova do que ainda depende de integração futura.
4. Preserve a visibilidade de preços condicionados com ressalva e a exclusão de publicações ambíguas da vitrine. Não abra links, colete dados, faça scraping, habilite credenciais, gere custos ou use IA. Não implemente serviços, telas, fluxos n8n ou outras etapas do épico. Preserve monitoramento por URL, alertas e notificações existentes. Mantenha #469 e #471 bloqueadas.

Em `/verify 0084`, marque tarefas somente com evidência. Rode os portões
aplicáveis de `quality-gates` e registre em `verification.md` comandos,
contagens positivas, resultados de cada lote, falhas, itens pulados e
pendências. Após a revisão do diff, rode `node .agents/scripts/docs-impact.mjs`
e siga `task-done-criteria.md`. Encaminhe para `.agents/agents/arch-reviewer.md`
e `.agents/agents/qa.md`. Na entrega, inclua `Refs #460` nos commits e
`Closes #460` no PR para `develop`. Preserve o épico e as demais issues.
Só marque a spec implementada após aceite, revisão independente e integração.
