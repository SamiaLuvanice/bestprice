# Verificação — 0094

## Evidência local com Node 22.18.0

- **AC01.** O teste simula 429 com `Retry-After: 45`, observa a espera de 45 s no relógio
  simulado e recebe 200 na segunda tentativa. O sincronizador recebe 200 e não abre issue.
- **AC02.** Quatro respostas 429 abrem um alerta de API, com três esperas de 20, 40 e 60 s.
  Os testes também verificam os formatos de data HTTP e a interrupção quando respeitar o
  próximo `Retry-After` excederia a janela. Com a política anterior, os quatro testes falharam
  pelas diferenças de espera e de resultado.
- **AC03.** Os testes conferem status, duração e os cabeçalhos de diagnóstico. O CLI real
  executou um GET em um servidor HTTP local e escreveu `status=200` em `GITHUB_OUTPUT`. A
  saída não continha o corpo da resposta, a URL ou o cookie do dublê.

`node --test .github/scripts/stage-api-health.test.cjs .github/scripts/ops-alert.test.cjs .github/scripts/stage-ops-scheduler.test.cjs`
passou com 19 testes, também sob `TZ=America/Sao_Paulo`. A execução de
`node .agents/scripts/gates.mjs --scope automation` com acesso aos diretórios temporários
das suítes de Git passou com 135 testes, projeções e limites de binários. A revisão
independente confirmou o CLI e aprovou depois da inclusão dos formatos legados de data HTTP.

## Stage

**AC04 confirmado em 30/12/2026.** O [PR #524](https://github.com/SamiaLuvanice/bestprice/pull/524)
entrou em `develop` às 12:05:57 UTC, no commit `47c2453`. O
[CI pós-merge](https://github.com/SamiaLuvanice/bestprice/actions/runs/52746412116)
passou. O [primeiro disparo automático](https://github.com/SamiaLuvanice/bestprice/actions/runs/52750725567)
veio do Cloudflare às 12:32:52 UTC, executou o commit descendente `5e84583` e terminou com sucesso.

```text
Tentativa 1/4: HTTP 200, duração 1250 ms, x-render-routing=-, retry-after=-
Health público: 200
READINESS_EXIT_CODE: 0
Sinais com falha: nenhum; ação: none
```

O ciclo usou os mesmos serviços gratuitos. As respostas 429 transitória e persistente foram
simuladas nos testes locais e no CI, sem provocar erros na API de Stage.
