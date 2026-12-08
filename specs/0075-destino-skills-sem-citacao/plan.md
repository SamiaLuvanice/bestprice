# 0075 — Plano

## Medição de partida (08/12/2026, `develop` em `d9610bf`)

`node .agents/scripts/diagnose.mjs` sai com "Harness válido" e três avisos de skill do perfil sem
citação: `react-vite-performance`, `impeccable` e `seo-audit`.

## Abordagem

1. A regra `.agents/rules/frontend.md` é o ponto de entrada: o agente `frontend` já a lê, e
   `fullstack` e `arch-reviewer` também a aplicam. A seção de identidade visual cita
   `impeccable` ao lado de `frontend-design`. Um parágrafo novo, "Desempenho e SEO", diz quando
   usar `react-vite-performance` e `seo-audit`.
2. O agente `frontend` ganha uma frase que aponta para as três skills e para a regra, sem repetir
   as situações de uso.
3. `node .agents/scripts/sync.mjs` regenera as projeções.
4. Sem código novo, não há TDD: a checagem do `diagnose` já tem testes (spec 0074). A evidência é
   a saída do `diagnose` antes e depois.
