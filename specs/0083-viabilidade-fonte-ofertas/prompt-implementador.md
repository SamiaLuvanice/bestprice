# Prompt do implementador — spec 0083

Atue como responsável pela decisão de produto conforme `.agents/agents/product-owner.md`,
com verificação de evidências conforme `.agents/agents/qa.md`. Trabalhe somente
na worktree `.worktrees/feature-0083-issue-459-viabilidade-fonte-ofertas`,
branch `feature/0083-issue-459-viabilidade-fonte-ofertas` criada de
`origin/develop` para a [#459](https://github.com/SamiaLuvanice/bestprice/issues/459).
Leia AGENTS.md, git-worktree-required.md, a [spec](spec.md), a
[análise](fontes.md), o épico #458 e as specs 0013, 0026 e 0031. Antes de
executar, revise a spec com spec-reviewer. Leia plan.md e tasks.md quando
existirem. Sem plano, execute /plan 0083 para a validação documental.

Confronte AC01–AC08 com as fontes primárias vigentes. Confira o custo, refaça
as contas e revise a minuta sem enviá-la. Não aceite termos, compre plano,
ative chaves, faça scraping ou consulte ofertas reais sem autorização.
Sem amostra autorizada, preserve a cobertura como não medida. Havendo
evidência autorizada, reporte apenas agregados e referência sanitizada.
Reavalie cada uso separadamente e mantenha o piloto desligado enquanto
faltarem as condições da spec. Registre o efeito sobre #469 e #471 sem
iniciar essas tarefas ou alterar o monitoramento por URL.

O escopo é documental, sem contrato novo ou código. TDD por comportamento
fica para specs futuras que alterem o produto. Marque tarefas só com evidência,
rode os portões aplicáveis de quality-gates e docs-impact.mjs e registre
comandos, resultados e limites em verification.md. Encaminhe a decisão e o
diff a arch-reviewer e QA antes de concluir. Na entrega posterior, inclua
`Refs #459` nos commits e `Closes #459` no PR para `develop`. Preserve o épico
e as demais issues abertas.
