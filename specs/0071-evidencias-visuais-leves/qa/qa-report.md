# 0071 — Relatório de QA

Data: 05/12/2026. Papel: `.agents/agents/qa.md`. Worktree `feature-0071-issue-409-evidencias-visuais-leves`.

A branch recebeu commits durante a validação. Cada verificação informa o SHA testado:

| SHA | O que foi testado nele |
|---|---|
| `8efd79c` | primeira rodada do AC02 (hook, commit real, CI simulado), `--all`/`--report` na worktree, links (AC05), pixels das referências, legibilidade da amostra, portões de automação |
| `f637ded` (worktree limpa, frontend igual ao de `dcf5c88`) | suíte visual completa (AC05) |
| `558a254` (clone limpo) | segunda rodada do AC02, `--report` final (AC04), links (AC05), testes unitários do verificador |
| `origin/develop` = `9470977` | linha de base do `--report`, links e o teste visual que falhou |

As saídas brutas estão em `qa/raw/`. Os scripts de apoio estão em `qa/tools/`. Os caminhos locais foram trocados por `~`. As imagens de comparação não foram versionadas, de acordo com a própria regra da spec, e ficaram no scratchpad da sessão.

## Veredito por critério

| AC | Veredito | Resumo |
|---|---|---|
| AC01 | não verificado por este QA | Fora do escopo pedido. Os portões `automation:harness` passaram (`sync --check` e `diagnose`). |
| AC02 | **aprovado** (local); CI **não verificado** em execução real | Hook recusa >500 KB com a alternativa, aceita ≤500 KB e aceita referência isenta. O passo de CI existe e o mesmo comando sai com 1 quando a imagem está versionada. |
| AC03 | não verificado por este QA | Fora do escopo pedido. |
| AC04 | **aprovado** | 105,9 → 46,6 MiB em `558a254` (−56,0 %), com o mesmo comando. |
| AC05 (links) | **aprovado** | Nenhum link quebrado novo. Os 7 quebrados são iguais aos de `origin/develop` e são exemplos de código em skills de terceiros. |
| AC05 (testes visuais) | **aprovado com ressalva** | 321 passaram, 4 falharam e 488 foram pulados. As 4 falhas (`brand.spec.ts` › `sessao-erro`) também ocorrem em `origin/develop`, então não vêm desta spec. As 42 referências são idênticas pixel a pixel às de `develop`. |
| AC06 | não verificado por este QA | Fora do escopo pedido. |
| Legibilidade | **aprovado** | 7 imagens de 5 specs e do `designsystem/`, vistas em recortes 1:1. O texto principal continua legível. |

## AC02 — hook local e CI

Comando, rodado em clone descartável (`git clone --no-hardlinks` da worktree, branch `qa/descartavel`, no scratchpad). `pre-commit` 4.6.2 estava instalado, então o fallback não foi necessário.

```
pre-commit run image-budget --files <arquivo>
```

As PNGs foram geradas com ruído (`qa/tools/mkpng.py`) para não comprimirem:

| Caso | Arquivo | Tamanho | Resultado em `8efd79c` | Resultado em `558a254` |
|---|---|---|---|---|
| Nova acima do limite | `specs/0071-…/qa-grande.png` | 600 648 B (587 KB) | Failed, exit 1, com a mensagem de alternativas | igual |
| Nova dentro do limite | `specs/0071-…/qa-pequena.png` | 90 243 B | Passed, exit 0 | igual |
| Referência visual atualizada | `frontend/tests/visual/__screenshots__/viewport-1280/public-pages.spec.ts/landing-dark.png` (sobrescrita) | 768 698 B | Passed, exit 0 | igual |

A mensagem do caso recusado cita as duas alternativas: anexar a evidência ao PR ou registrar o nó e a versão do Figma no `verification.md`, e otimizar com `node frontend/scripts/optimize-images.mjs <arquivo>`. As saídas estão em `raw/ac02-hook.txt` e `raw/ac02-hook-558a254.txt`.

Também testei um commit real no clone, com `pre-commit install` e `git commit` só da `qa-grande.png`. O hook `image-budget` falhou, o commit não foi criado (HEAD continuou em `8efd79c`) e os outros hooks passaram (`raw/ac02-commit-real.txt`).

CI:
- `.github/workflows/quality.yml` tem, no job de automação, o passo "Imagens dentro do limite", que roda `node .agents/scripts/image-budget.mjs --all` (linhas 97–98).
- `harness.yaml` declara `automation_images_command` com o mesmo comando. O `gates.mjs` executou esse portão (abaixo).
- Simulação: no clone, com a `qa-grande.png` adicionada ao índice, `--all` saiu com 1 e com a mesma mensagem (`raw/ac02-ci-sim.txt`). No estado limpo, `--all` sai com 0 na worktree (`8efd79c`, `raw/all-worktree.txt`) e no clone (`558a254`).
- Limite: o CI não rodou no GitHub. Não há execução real do workflow como evidência. Isso é simulação local do mesmo comando.

Testes e portões:
- `node --test .agents/scripts/image-budget.test.mjs`: 8/8 em `8efd79c` e 11/11 em `558a254`, sem falhas.
- `node .agents/scripts/gates.mjs --scope automation` (em `8efd79c`): `automation:test` com 85 testes e 85 aprovados, `automation:harness` e `automation:images` verdes, exit 0 (`raw/gates-automation.txt`).
- Os portões de backend e frontend não rodaram: a spec não altera código de aplicação.

## AC04 — peso total

Comando: `node .agents/scripts/image-budget.mjs --report`. Para medir a base com o mesmo comando, copiei o script e o `harness.yaml` da branch para um clone de `origin/develop` (`9470977`) e depois desfiz a cópia.

| Medição | Imagens | Total | Isentas | Fora das isenções | Acima de 500 KB |
|---|---|---|---|---|---|
| `origin/develop` `9470977` | 516 | 105,9 MiB | 15,1 MiB | 90,8 MiB | 59 |
| branch `8efd79c` | 516 | 45,8 MiB | 14,3 MiB | 31,5 MiB | 0 |
| branch `558a254` (após restaurar os assets) | 516 | **46,6 MiB** | 14,3 MiB | 32,3 MiB | 0 |

Redução: 105,9 → 46,6 MiB, ou 44,0 % do original. A meta de pelo menos metade foi atingida.

Observações:
- O script escreve "MB", mas divide por 1024², então os valores estão em MiB. Os 102 MB da spec e os 105,9 MiB vêm de recortes e unidades diferentes. Comparado com o mesmo comando, o resultado passa nos dois casos.
- O coordenador informou 46,4 MiB. Medi 46,6 MiB em `558a254`. Depois de `dcf5c88`, `frontend/scripts/assets/favicon-source.png` mudou de 379 777 para 491 539 B.
- O plano contava 496 imagens. O `git ls-files` de `9470977` dá 516.

## AC05 — links para imagem nos Markdown

Script `qa/tools/imglinks.mjs`, sobre os `.md` de `git ls-files`. Ele considera `![]()`, `[](…png|jpg|jpeg|webp|gif|svg)`, definições de referência e `<img src>`, com caminhos relativos ao `.md`.

| Árvore | `.md` | Links locais de imagem | Quebrados |
|---|---|---|---|
| `origin/develop` | 491 | 51 | 7 |
| `8efd79c` | 494 | 51 | 7 |
| `558a254` | 494 | 51 | 7 |

As listas de links quebrados são idênticas nas três árvores. Os 7 são exemplos dentro de skills de terceiros (`.agents/skills/huashu-design/…`, `.agents/skills/impeccable/…`), como `hero.webp` e `png/x.png`. Não são links reais.

Checagem extra: caminhos de imagem entre crases (`qa/tools/codepaths.mjs`). São 261 ou 263 ocorrências, e 204 não resolvem. A lista é idêntica à de `develop`, porque são nomes sem pasta ou caminhos de saída de teste. Nenhum desses casos vem desta spec.

`git diff --name-status -M origin/develop...HEAD` mostra só `M` nas imagens: 464 em `8efd79c` e 456 em `558a254`. Nenhuma imagem foi renomeada ou apagada (`raw/diff-image-status.txt`).

## AC05 — testes visuais

Referências: as 42 PNGs de `__screenshots__` são idênticas pixel a pixel (RGBA) às de `origin/develop` (`qa/tools/pixcmp.cjs`, `raw/screenshots-pixel-compare.txt`). A recompressão foi sem perda. `git diff --stat 8efd79c HEAD -- frontend/tests/visual/__screenshots__` não tem saída em `dcf5c88` nem em `558a254`, então as referências não mudaram nos commits da revisão.

Comando, rodado em `frontend/` conforme `docs/apps/frontend.md`. O Playwright sobe o Vite sozinho e intercepta a API, então não precisa de backend.

```
npm run test:visual -- --workers=4 --output <scratchpad>/pw-branch
```

- Primeira tentativa: 611 testes falharam e 202 foram pulados, todos por `browserType.launch: Executable doesn't exist … chromium_headless_shell-1248`. É um problema de ambiente, não da spec (`raw/visual-branch-sem-navegador-resumo.txt`). Instalei o navegador da versão travada com `npx playwright install chromium-headless-shell` (Playwright 1.64.1, revisão 1248). A instalação foi no cache do usuário, fora do repositório.
- Rodada válida, iniciada às 11:33, depois de `f637ded` (11:32) e com a worktree limpa: **321 passaram, 4 falharam e 488 foram pulados** em 7,7 min (`raw/visual-branch.txt`). Os pulados são exclusões por projeto e as specs de evidência 0049 e 0050, que só rodam com `EVIDENCE_*`. Os commits seguintes (`dcc3477`, `dcf5c88`) não mexem em `frontend/`.
- As 4 falhas são `brand.spec.ts:46` › "marca sessao-erro: identidade e logo persistem", nos projetos 390, 320, 768 e 1280. O erro é `expect(getByRole('alert')).toBeVisible()`, com o elemento não encontrado. É uma asserção de comportamento, não uma comparação de imagem.
- O mesmo teste em `origin/develop` (`9470977`, clone com `node_modules` ligado por junção) teve **4 falhas iguais** (`raw/visual-develop-brand-sessao-erro.txt`). Rodado isolado na branch, também deu 4 falhas (`raw/visual-branch-brand-sessao-erro-isolado.txt`). A falha já existia e não é regressão desta spec. Vale abrir uma Issue própria.
- Nenhuma referência foi atualizada.

Limite: a suíte depende das fontes da máquina e não roda no CI, conforme a documentação.

## Legibilidade da amostra

Recortes 1:1 (1000×700 px, do topo e do meio nas páginas longas) gerados com o `sharp`:

| Imagem | Dimensões (antes → depois) | Peso (antes → depois) | Texto principal |
|---|---|---|---|
| `specs/0050-…/evidence/app/desktop-pagina-inteira.png` | 1440×8201 → 1000×5695 | 1 697 768 → 456 385 B | legível, incluindo navegação, valores R$ e texto monoespaçado pequeno |
| `specs/0050-…/evidence/figma/desktop-pagina-inteira.png` | 1440×8268 → 1000×5742 | 2 492 514 → 484 653 B | legível, incluindo títulos, corpo e selo pequeno |
| `designsystem/area-usuario-monitoramento.png` | 1312×1199 (igual) | 1 504 263 → 337 004 B | legível, incluindo cards e rótulos |
| `specs/0049-…/evidence/figma/cadastro-3-desktop.png` | 1440×1040 | → 245 825 B | legível |
| `specs/0048-…/evidence/0048-figma-cadastro-erros-falha-de-rede-desktop.png` | 1440×1040 | → 245 522 B | legível |
| `specs/0042-…/before/desktop-login.png` | 1440×1040 | → 243 340 B | legível |
| `specs/0070-…/after/desktop-proposta-futura-0041.jpg` | 1100×891 | → 75 259 B | legível, incluindo a tabela e o eixo do gráfico em fonte pequena |

As duas páginas inteiras da 0050 foram reduzidas de 1440 para 1000 px de largura, com `--max-width`, para ficarem abaixo de 500 KB. O texto continua legível nesse tamanho, mas as páginas deixam de corresponder 1:1 aos quadros de 1440 px do Figma.

## `assistant-robot.png` (pedido do coordenador)

`frontend/src/assets/research/assistant-robot.png`: 1 100 760 B em `origin/develop` e 165 165 B em HEAD. Os dois têm 1254×1254 e alfa. A versão de HEAD usa paleta.

Onde aparece:
- `AssistantPage`: `--robot-size` de 144 px, ou 88 px abaixo do breakpoint móvel.
- `EmptyState`: `w-24`, que dá 96 px.

Mesmo com DPR 2, o maior tamanho renderizado é cerca de 288 px, 4,4 vezes menor que o arquivo.

Métricas (`qa/tools/robot.cjs`, `raw/robot-metricas.txt`):
- Sobre fundo branco e sobre `#f4f4f5`, como a imagem aparece na tela: PSNR de 38,2 dB, diferença máxima de 58 em um canal e só 0,62 % dos canais com diferença acima de 16.
- Em RGBA cru, o PSNR é de 11,5 dB. A diferença está quase toda no RGB de pixels totalmente transparentes, que não aparecem.

Inspeção visual:
- Lado a lado em 96, 144 e 288 px: não vi diferença perceptível nas bordas, no brilho rosa e verde, nem no rosto.
- Com zoom de 2× no tamanho nativo: na borda superior do capacete e no degradê escuro do visor, a versão de HEAD mostra pontilhado e granulação leves, típicos da redução para 256 cores. O brilho do sorriso continua liso.
- Esse artefato só aparece com ampliação. Nos tamanhos em que a imagem é exibida, a perda não é perceptível.

Os testes visuais que incluem as telas do assistente e os estados vazios (`assistant*.spec.ts`, `redesign.spec.ts`) passaram em `f637ded`, com essa versão do arquivo. O robô não aparece nas referências de `__screenshots__`, então esses testes não comparam os pixels dele.

## Ocorrências durante a validação

- A worktree recebeu alterações de outra sessão enquanto o QA rodava, inclusive arquivos ainda no índice e não commitados (`.agents/scripts/image-budget.test.mjs`, `designsystem/logo-bestprice.png`, `frontend/scripts/assets/favicon-source.png`). O QA não alterou esses arquivos. As medições finais foram refeitas num clone limpo de `558a254`.
- O QA escreveu só em `specs/0071-evidencias-visuais-leves/qa/`. Os clones, os commits descartáveis (que não chegaram a ser criados) e as imagens de comparação ficaram no scratchpad.
