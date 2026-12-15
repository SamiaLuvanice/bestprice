# Prompt do implementador — spec 0079

Siga `.agents/agents/fullstack.md` na worktree
`.worktrees/feature-0079-issue-441-sse-resiliente-com-progresso` da [Issue #441](https://github.com/SamiaLuvanice/bestprice/issues/441).
Leia as regras sempre ativas, inclusive git-worktree-required, as regras das camadas,
[spec.md](spec.md), [plan.md](plan.md) e [tasks.md](tasks.md).

Execute /implement 0079 com TDD por comportamento. Comece pelo contrato e pelos testes de
serviço e persistência. Depois cubra cliente, interface e integração. Preserve a validação
integral da 0078, a acessibilidade da 0069 e a compatibilidade da 0068. Na recuperação,
consulte somente a tentativa original. Demonstre que uma queda não aumenta a cota.

Registre Red, Green, portões de quality-gates e resultados por critério em [verification.md](verification.md).
Atualize tarefas e docs/PROGRESS.md com evidências reais. Siga a regra de docs-impact e
encaminhe o código para arch-reviewer e QA. Use `Refs #441` nos commits e `Closes #441` no
PR de implementação para develop. Mantenha a spec pronta até a integração verificada.
