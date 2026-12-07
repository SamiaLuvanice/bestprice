# 0071 — Verificação

Data: 05/12/2026. Branch `feature/0071-issue-409-evidencias-visuais-leves`. Relatório completo da QA,
com as saídas brutas: [`qa/qa-report.md`](qa/qa-report.md).

## AC01 — Regra do harness

A seção "Evidência visual (spec 0071)" de `.agents/rules/evidencia.md`, que já era sempre ativa, define:

- o destino de cada tipo de imagem;
- os formatos aceitos (PNG, JPEG, WebP e GIF);
- o limite `images.max_kb` de 500 KB e a isenção `images.exempt` para as referências de teste
  visual, que só podem ser compactadas sem perda;
- que assets do produto e da marca só recebem `--lossless`;
- o aviso de privacidade, porque o repositório é público.

Conferências:

- `AGENTS.md` lista `image-budget.mjs` entre os scripts do núcleo.
- `CLAUDE.md` importa `evidencia.md` e não precisou mudar.
- `node .agents/scripts/sync.mjs --check` respondeu "Projeções em dia".
- `node .agents/scripts/diagnose.mjs` respondeu "Harness válido", com dois avisos de pastas antigas
  em `.worktrees/` (0050 e 0069) que não são desta tarefa.

## AC02 — Hook e CI

A QA rodou `pre-commit run image-budget --files <arquivo>` (pre-commit 4.6.2) num clone de
`8efd79c` e repetiu em `558a254`:

| Caso | Resultado |
|---|---|
| PNG nova de 587 KB em `specs/` | recusada (exit 1); a mensagem cita o anexo no PR, o nó e a versão do Figma e o otimizador |
| PNG de 90 KB | aceita (exit 0) |
| referência em `__screenshots__` sobrescrita com 768 KB | aceita (exit 0) |
| `git commit` real com a imagem grande | bloqueado pelo hook; o HEAD não mudou |

No CI, o passo "Imagens dentro do limite" é o último do job Automation e roda `--all`. A simulação
local deu exit 1 com a imagem grande no índice e exit 0 no estado limpo. Antes do PR, o workflow não
tinha rodado no GitHub.

Testes do núcleo, com `node --test .agents/scripts/*.test.mjs`: 29 de 29 passaram no Windows em
`558a254`. Os testes do verificador são 11, e o Red registrado foi `ERR_MODULE_NOT_FOUND` antes de o
script existir. `gates.mjs --scope automation` passou em `8efd79c`, com `automation:test` em 85/85,
`automation:harness` e `automation:images`.

## AC03 — Documentação

A seção "Evidências visuais" de `docs/github-workflow.md` cobre:

- como anexar a imagem ao PR;
- como registrar o anexo, ou o nó e a versão do Figma, no `verification.md`;
- quando uma imagem pode ficar no repositório;
- o otimizador e suas opções;
- o `--report`;
- o que nunca deve ser anexado.

`docs/apps/frontend.md` orienta como regravar as evidências da 0049 e da 0050. O
`doc-sync-onboarding` atualizou `docs/HARNESS-CHANGES.md`, `docs/harness-customization.md`,
`docs/harness-setup.md` e `docs/apps/infraestrutura.md`. `config/harness.example.yaml` ganhou o
bloco `images`.

## AC04 — Peso

Comando: `node .agents/scripts/image-budget.mjs --report`. O script divide por 1024², então os
valores são MiB, embora apareça "MB". A base foi medida pela QA num clone de `origin/develop`
(`9470977`).

| Medição | Imagens | Total | Acima de 500 KB fora das isenções |
|---|---|---|---|
| `origin/develop` | 516 | 105,9 MiB | 59 |
| HEAD (`a3201db`) | 516 | 46,6 MiB | 0 |

A redução é de 56%, e a meta era de pelo menos 50%. Os 102 MB da spec vinham de outra contagem;
a comparação acima usa o mesmo comando nos dois lados.

## AC05 — Links e testes visuais

Links:

- `origin/develop`, `8efd79c` e `558a254` têm os mesmos 51 links locais de imagem nos Markdown.
- Os mesmos 7 estão quebrados nos três. São exemplos de código em skills de terceiros, não links
  reais.
- O diff só contém imagens modificadas, sem renomeação e sem remoção.

Testes visuais:

- As 42 referências são idênticas pixel a pixel às de `develop`.
- `npm run test:visual` rodou em `f637ded`: 321 passaram, 4 falharam e 488 foram pulados (exclusões
  por projeto e specs `EVIDENCE_*`).
- As 4 falhas são `brand.spec.ts:46`, "marca sessao-erro", nos projetos 390, 320, 768 e 1280. O
  `getByRole('alert')` não é encontrado. O mesmo teste falha da mesma forma em `origin/develop`, então
  não é regressão desta spec.

## AC06 — Instruções do harness

Busquei em `.agents/agents`, `.agents/commands`, `.agents/rules` e nas skills do projeto. Nenhuma
instrução mandava gravar capturas no repositório. Os únicos geradores de evidência versionada são
`evidence-0049.spec.ts` e `evidence-0050.spec.ts`. A nota sobre eles em `docs/apps/frontend.md`
manda anexar ao PR, ou otimizar se a imagem precisar ser versionada.

## Revisão independente

O `arch-reviewer` fez duas rodadas.

- **Primeira rodada:** nenhum bloqueador. Encontrou:
  - **I1:** os assets do produto e da marca tinham recebido compressão com perda;
  - **I2:** as opções do otimizador não estavam documentadas;
  - **I3:** faltava o aviso de privacidade dos anexos;
  - **M1 a M9:** achados menores.
- **Segunda rodada:** todos resolvidos, exceto o M3, que ficou como pendência. Apareceu um
  bloqueador novo:
  - **B1:** um teste usava a raiz `C:` e quebraria no Linux.
- **Correções da segunda rodada:**
  - B1 corrigido em `558a254`, com uma raiz absoluta portável. Não rodei em Linux localmente; a
    confirmação é o CI do PR.
  - M-a e M-c corrigidos em `bd59399`.
  - M-b corrigido em `a3201db`.

## Decisões e limites

- **`assistant-robot.png`**:
  - recomprimido com perda, de 1.100.760 para 165.165 bytes;
  - é exibido com 96 a 144 px (até cerca de 288 px com DPR 2);
  - PSNR de 38,2 dB sobre fundo branco e `#f4f4f5`;
  - nos tamanhos exibidos, sem diferença perceptível;
  - com zoom de 2×, aparece um pontilhado leve na borda e no visor.
- **Os demais assets do produto e da marca** são o arquivo exato de `develop`.
- **As duas páginas inteiras da 0050** passaram de 1440 para 1000 px. Continuam legíveis, mas deixam
  de corresponder 1:1 aos quadros do Figma.
- **`specs/0043-*/evidence-manifest.json`**: os SHA-256 desse arquivo não batem mais com as imagens
  recomprimidas. O arquivo não foi editado.
- **SVG** continua fora do verificador (M3). Os protótipos de `designsystem/` têm SVGs de 650 a
  735 KB.
- **Histórico do Git**: o peso antigo continua, porque reescrever o histórico estava fora do escopo.

## Encerramento

O PR [#411](https://github.com/SamiaLuvanice/bestprice/pull/411) foi integrado em `develop` em
05/12/2026 (merge `fc412ff`). Ele passou em todos os checks obrigatórios, inclusive no job
Automation, que foi a primeira execução dos testes do verificador em Linux. Os critérios de aceite
estão comprovados acima, e a revisão independente foi concluída. A spec passa a **implementada**.
A worktree e a branch da tarefa foram removidas.

As pendências viraram issues:

- [#412](https://github.com/SamiaLuvanice/bestprice/issues/412): a falha antiga de
  `brand.spec.ts` "marca sessao-erro";
- [#413](https://github.com/SamiaLuvanice/bestprice/issues/413): o SVG fora do verificador.
