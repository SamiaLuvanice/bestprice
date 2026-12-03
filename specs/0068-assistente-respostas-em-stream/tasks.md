# Tarefas — 0068

- [x] Spec pronta (revisada por spec-reviewer), Issue #350, worktree a partir de origin/develop.
- [x] Plano com contrato fixado.
- [x] B1 — Conferir na doc oficial: formato de `streamGenerateContent?alt=sse`, grounding em
  stream no `gemini-2.5-flash-lite` e termos de exibição com busca. Registrar em
  backend-evidence.md.
- [x] B2 — Red/Green: provider em stream:
  - parsing de trechos e `thought`;
  - grounding no fim;
  - validação final;
  - 429/5xx;
  - limite de tamanho.
- [x] B3 — Red/Green: teto de 25 s por chamada e orçamento de 50 s com recomeço (`Reset`) e
  mínimo de 5 s.
- [x] B4 — Red/Green: rota `/api/ai/chat/stream`:
  - sucesso;
  - cabeçalhos;
  - erro durante o stream;
  - erros antes do stream;
  - tabela de repetição;
  - repetição entre as rotas;
  - cota.
- [x] B5 — Red/Green: queda de conexão conclui e salva; outra requisição responde com o
  produtor parado (AC12); `/ai/chat` segue verde.
- [x] B6 — Nginx local com `location` de stream sem buffering e sem gzip.
- [x] B7 — Ruff e pytest completo verdes, com contagem.
- [x] F1 — Red/Green: parser SSE (blocos partidos, `\r\n`, comentários, UTF-8).
- [x] F2 — Red/Green: `chatStream`:
  - erro HTTP antes do stream;
  - `done` validado;
  - `error` vira `ApiFailure`;
  - fim sem evento final vira falha de conexão.
- [x] F3 — Red/Green: AssistantPage:
  - incremental;
  - reset;
  - erro;
  - queda de conexão;
  - troca de conversa;
  - aria-live e aria-busy.
- [x] F4 — Lint, Vitest e build verdes, com contagem.
- [x] I1 — Ponta a ponta local com provedor simulado: `curl -N`, cabeçalhos e navegador.
- [x] R1 — Revisão independente (arch-reviewer) e QA de aceite.
- [x] D1 — verification.md, docs/PROGRESS.md e doc-sync-onboarding por último.
- [x] P1 — PR para develop com Closes #350.
- [x] AC13b — Stage depois da release: validado em 03/12/2026 (ver verification.md).
