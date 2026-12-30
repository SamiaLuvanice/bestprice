---
description: Índice do workspace e das decisões ativas.
alwaysApply: true
---

# Workspace

Stack: FastAPI (Python 3.13) em backend/, React + TypeScript em frontend/ e PostgreSQL. BestPrice é um produto de descoberta de ofertas do Mercado Livre Brasil (marketplace exclusivo desta fase) destinado a usuários reais. A [spec 0097](../../specs/0097-ofertas-como-proposta-central/spec.md) definiu Ofertas como proposta central e a retirada do monitoramento de preços. Priorize simplicidade, qualidade de produção e explicação das decisões.

Leia [docs/product-context.md](../../docs/product-context.md) antes de definir ou implementar comportamento. Preserve a proposta central: a pessoa encontra ofertas, entende o que se sabe sobre o preço e segue para a loja. Não crie nem amplie monitoramento, alertas ou notificações de preço; o código existente permanece até a #535 e só recebe correções necessárias. Não use dados fictícios em Stage ou Produção nem conecte fonte de ofertas sem autorização comprovada em spec. O contexto descreve a direção do produto; consulte a documentação técnica e o código para verificar o que já existe. Atue como engenheiro responsável por evolução incremental; prefira serviços gratuitos/free tier quando adequados, sem comprometer segurança e confiabilidade.

- Diagnóstico com evidência: evidencia.md.
- API e persistência: architecture.md, backend.md, errors.md.
- Interface: frontend.md. Contrato REST: skill api-contract.
- Identidade visual: Figma é a referência principal de UI/UX; siga o fluxo
  Figma → Codex → Implementação → Validação visual em `docs/apps/frontend.md`.
  Antes de alterar ou criar uma tela, siga `frontend.md`, consulte
  `designsystem/`, `designsystem/agent-guidelines.md` e a skill `frontend-design`.
  Skills de design apoiam o trabalho sem substituir o Figma ou autorizar novas
  interfaces. Preserve identidade, componentes, contratos e acessibilidade.
- Convenções: naming.md, testing.md, security.md e datetime-pipeline.md.
- Processo: git.md, git-worktree-required.md, implementation-handoff.md, task-done-criteria.md.
- Descoberta: skill monorepo-navigation. Gates: skill quality-gates.

Mudança de comportamento nasce de spec numerada: /spec → /plan → /implement com TDD → /verify. A skill agent-orchestration coordena os papéis quando há delegação. GitHub Issues, PRs e CI seguem docs/github-workflow.md; Project é opcional e implantação externa não está configurada.

Documentação: siga a regra única de sincronização em `task-done-criteria.md`.

Identificadores em inglês; documentação e mensagens para usuários em português. Segredos só por ambiente. Dinheiro usa Decimal no Python e NUMERIC no PostgreSQL; instantes UTC. Verifique testes e build antes da entrega.
