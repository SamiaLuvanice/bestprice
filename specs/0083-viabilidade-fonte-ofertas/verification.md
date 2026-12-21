# Verificação da spec 0083 — 20 e 21/12/2026

O aceite documental da #459 não autoriza usar dados reais.
Branch vinculada à issue com `gh issue develop 459`.
Após `git fetch origin`, a base `origin/develop` e a nova branch apontavam
para `1ef7533`. Os hooks pre-commit e commit-msg já estavam presentes.

## Revisão e aceite

A revisão da spec não encontrou bloqueios. AC01 e AC06 passaram a exigir
explicitamente a separação de REST e MCP e o agendamento pelo n8n.
A revisão independente aprovou o diff documental, incluindo os limites da
0013, a evidência da 0026 e a identidade da 0031. Conferiu a documentação de
parceiros, termos de cópia e cláusulas 5.3 e 7.6. A página de ofertas foi
conferida por resultado indexado do Mercado Livre, sem coleta ou sessão.

QA conferiu o conteúdo preparado com `git show :<caminho>`,
`git diff --cached --name-only` e `git diff --cached --check` (saída 0).
As evidências abaixo estão em [fontes.md](fontes.md).

| Critério | Resultado | Demonstração |
| --- | --- | --- |
| AC01 | Aprovado | A contagem em PowerShell encontrou 14 capacidades × 5 canais e 70 classificações válidas. REST e MCP ocupam colunas distintas. |
| AC02 | Aprovado | A matriz trata uso, público, retenção, expurgo, derivados e IA também para vendedor direto, com ressalva sobre a origem. |
| AC03 | Aprovado | Com arredondamento para cima, 100 ofertas em páginas de 25 levam a 96, 384 ou 2.496 chamadas/dia nos cenários descritos. Com 101, a listagem horária exige 120. A hipótese do vendedor resulta em 72. Só o cenário sintético comprova custo adicional zero. |
| AC04 | Aprovado no caso sem permissão | A cobertura não foi medida. Há seis campos, interseção, denominador com incompletas e tratamento de amostra vazia. |
| AC05 | Aprovado | O exemplo separa promoção, catálogo, link e publicação. Dois IDs distintos invalidam a seleção. O cupom impede a comparação direta. |
| AC06 | Aprovado | A minuta cobre canais, direitos, limites, procedência e amostra. Nenhum envio ou gasto. |
| AC07 | Aprovado | Os três casos fictícios separam piloto, exibição restrita e demonstração sintética. Exibição isolada exclui série local, cálculo e IA. |
| AC08 | Aprovado | Sete arquivos Markdown. Sem alteração do fluxo por URL. #469 e #471 bloqueadas. O 403 vem da #127 e não foi reproduzido nem diagnosticado aqui. |

## Verificações locais

Em 21/12, a execução completa foi repetida por escopo porque a sessão de
20/12 terminou sem devolver o relatório final. Os 11 portões passaram.

- `node .agents/scripts/gates.mjs --scope backend` — PostgreSQL 18 temporário
  isolado em localhost, encerrado ao final. Instalação e Ruff passaram.
  Pytest com `PYTEST_ADDOPTS=-rs` registrou 845 aprovações, 4 testes pulados
  e 2 avisos de depreciação (TestClient e adaptador datetime). Dois casos
  de plano de execução só se aplicam ao PostgreSQL e dois de inicialização
  POSIX não rodam no Windows. Complexidade com 7 testes aprovados e 364
  blocos analisados, nenhum de classe D ou pior.
- `node .agents/scripts/gates.mjs --scope frontend,automation` — instalação,
  lint e build passaram. Vitest aprovou 1.017 testes em 70 arquivos.
  Automação aprovou 117 testes sem pulos, além dos portões de configuração
  e binários. O npm reportou 13 vulnerabilidades nas dependências existentes
  (8 moderadas, 3 altas e 2 críticas) e depreciação do ESLint instalado.
  Houve aviso de tamanho de pacote no build. Sem alteração de dependências.

### Conferências documentais e de automação

- `node .agents/scripts/gates.mjs --scope automation` — no sandbox, 112
  passaram, 4 falharam com EPERM ao criar links simbólicos temporários e 1
  foi pulado. A repetição de `--only test` confirmou a mesma causa. Fora do
  sandbox, os três portões passaram, com 117 testes aprovados, 0 falhas e
  0 pulados. O diagnóstico avisou sobre as worktrees 0076 e 0083. Naquele
  momento a 0083 ainda apontava para a base sem commits próprios.
- Conferência PowerShell com `Select-String` e `Test-Path` — oito critérios
  numerados, 70 classificações e 16 links relativos válidos na pasta da spec.
- `node .agents/scripts/docs-impact.mjs --strict` — nenhum documento mapeado
  impactado. O índice de progresso foi atualizado pelo fluxo da spec.
  Não se aplica TDD de comportamento ou teste de jornada entre camadas.
