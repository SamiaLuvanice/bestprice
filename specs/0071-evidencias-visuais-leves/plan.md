# 0071 — Plano

## Medição de partida (05/12/2026, `develop` em `9470977`)

| Área | Imagens | Peso | Acima de 500 KB |
|---|---|---|---|
| `specs/` | 327 | 68,7 MB | 53 (40,7 MB) |
| referências de teste visual (`frontend/tests/visual/__screenshots__/`) | 42 | 15,1 MB | 16 (13,8 MB) |
| `.agents/` | 114 | 10,4 MB | 0 |
| `designsystem/` | 5 | 6,4 MB | 4 (5,9 MB) |
| `frontend/` (fora das referências) | 8 | 1,6 MB | 1 (1,0 MB) |
| **Total** | **496** | **≈ 102 MB** | |

Formatos: 390 PNG, 104 JPG e 2 WebP.

Prova com Pillow, fora do repositório, nas imagens de `specs/`, `designsystem/` e `frontend/` acima de
150 KB, reduzidas a no máximo 1600 px de largura:

- PNG com paleta de 256 cores e JPEG com qualidade 80: 65,0 MB viraram 13,8 MB;
- referências de teste visual, sem perda: 15,1 MB viraram 14,4 MB.

Estimativa depois da otimização: cerca de 50 MB, contra a meta de no máximo 51 MB (AC04).

## Decisões

1. **Os nomes e os formatos ficam como estão.** Cada imagem é recomprimida no lugar: o PNG
   continua PNG e o JPEG continua JPEG. Assim nenhum link muda, o AC05 vale por construção, e
   nenhuma spec antiga precisa ser editada. Converter para WebP pouparia mais, mas obrigaria a
   reescrever centenas de links.
2. **Limite de 500 KB por imagem** (`png`, `jpg`, `jpeg`, `webp`, `gif`). A exceção são as
   referências de teste visual, que só podem ser compactadas sem perda. Uma captura de 1440 px
   otimizada fica bem abaixo de 500 KB, e a regra fica simples de explicar.
3. **O verificador é um script do núcleo, em Node e sem dependências**, configurado no
   `harness.yaml`. O mesmo script roda em três lugares:
   - no pre-commit, sobre os arquivos que estão entrando no commit;
   - no CI, no job Automation, sobre todos os arquivos versionados;
   - no `gates.mjs`, no escopo de automação.
4. **O otimizador usa o `sharp`**, que já é devDependency do frontend e é usado por
   `generate-brand-assets.mjs`. Ele é gratuito e roda no Windows e no Linux. Nenhuma ferramenta
   nova entra no projeto.
5. **A regra entra em `.agents/rules/evidencia.md`**, que já é sempre ativa. A lista de regras do
   `AGENTS.md` não muda.
6. **Fora de escopo, conforme a spec:**
   - a reescrita do histórico;
   - o Git LFS;
   - o limite do `check-added-large-files`, que continua em 10 MB para os binários que não são
     imagem;
   - os hashes de `specs/0043-*/evidence-manifest.json`, que deixam de bater depois da
     recompressão. Isso é registrado como limite e o arquivo não é editado.

## Contrato

### `harness.yaml`

```yaml
# Lido por .agents/scripts/image-budget.mjs (spec 0071).
images:
  max_kb: 500
  extensions: [png, jpg, jpeg, webp, gif]
  # Só compactação sem perda; ver .agents/rules/evidencia.md.
  exempt:
    - "frontend/tests/visual/__screenshots__/**"
```

`quality.automation_images_command: node .agents/scripts/image-budget.mjs --all` entra depois
de `automation_harness_command`.

### `.agents/scripts/image-budget.mjs`

O script não pode usar dependências nem citar termos de `core_forbidden_terms`.

- **`node .agents/scripts/image-budget.mjs <arquivos...>`**
  - Verifica os arquivos recebidos.
  - Ignora o que não tem extensão de imagem, o que está em `exempt` e o que não existe (um
    arquivo removido do commit, por exemplo).
  - Sai com 0 quando tudo está dentro do limite.
  - Sai com 1 quando algum arquivo passa do limite. Nesse caso, imprime em português cada
    arquivo com o tamanho em KB e o limite, e explica a alternativa:
    - anexar a evidência ao PR, ou registrar o nó e a versão do Figma no `verification.md`;
    - se a imagem precisar ficar no repositório, otimizar com
      `node frontend/scripts/optimize-images.mjs <arquivo>`.
- **`--all`**: verifica todos os arquivos de `git ls-files`.
- **`--report`**: imprime a quantidade e o peso total das imagens versionadas, com e sem as
  isenções, e sai com 0. É o comando de medição do AC04.
- **Função pura exportada:** `findOversized(files, { maxKb, extensions, exempt, sizeOf })`
  devolve `[{ file, kb }]`. Ela aceita extensões em maiúsculas e minúsculas, e os globs de
  `exempt` usam `globToRegExp` de `lib.mjs`.
- **Testes** em `.agents/scripts/image-budget.test.mjs`, com `node --test` e fazendo antes o Red
  esperado:
  - acima do limite falha;
  - dentro do limite passa;
  - isento passa;
  - extensão em maiúsculas é verificada;
  - arquivo que não é imagem é ignorado;
  - arquivo inexistente é ignorado;
  - a mensagem cita a alternativa.

### `.pre-commit-config.yaml`

Um hook novo em `repo: local`:

```yaml
- id: image-budget
  name: imagens dentro do limite (spec 0071)
  entry: node .agents/scripts/image-budget.mjs
  language: system
  files: '(?i)\.(png|jpe?g|webp|gif)$'
```

### CI

No job Automation de `.github/workflows/quality.yml`, o passo "Imagens dentro do limite" roda
`node .agents/scripts/image-budget.mjs --all`.

### `frontend/scripts/optimize-images.mjs`

O script usa o `sharp`. Para rodar da raiz é preciso ter feito `npm ci` em `frontend/`.

- **`node frontend/scripts/optimize-images.mjs [--lossless] [--min-kb N] <arquivos ou pastas...>`**
- **Modo padrão, com perda, para evidência:**
  - largura máxima de 1600 px, sem aumentar imagens menores;
  - PNG com `palette: true`, `quality: 80`, `effort: 10` e `compressionLevel: 9`;
  - JPEG com `mozjpeg: true` e `quality: 80`;
  - WebP com `quality: 80`.
- **`--lossless`:** PNG com `compressionLevel: 9` e `adaptiveFiltering`, sem paleta e sem
  redimensionar. É o único modo aceito dentro de `__screenshots__`: o modo com perda recusa
  esses caminhos e sai com 1.
- **Regras gerais:**
  - mantém o nome e o formato;
  - só grava quando o resultado é menor;
  - pula arquivos abaixo de `--min-kb` (padrão 150);
  - imprime "antes → depois" de cada arquivo e o total.

## Sequência

1. **Verificador (TDD):** testes em Red, depois o script em Green, depois `harness.yaml`,
   pre-commit e CI.
2. **Otimizador:** escrever `frontend/scripts/optimize-images.mjs`.
3. **Otimização em massa, num commit separado:**
   - medir com `--report`;
   - rodar com perda em `specs/`, `designsystem/`, `frontend/` fora de `__screenshots__` e
     `.agents/`;
   - rodar sem perda em `frontend/tests/visual/__screenshots__/`;
   - medir de novo com `--report` e confirmar que `--all` sai com 0.
4. **Documentação:**
   - regra em `evidencia.md`;
   - seção "Evidências visuais" em `docs/github-workflow.md`;
   - nota em `docs/apps/frontend.md` sobre os specs de evidência 0049 e 0050, que gravam PNG em
     tamanho cheio e precisam passar pelo otimizador antes do commit;
   - `sync.mjs` e `docs-impact.mjs`.
5. **Revisão e aceite:**
   - revisão independente com `arch-reviewer`;
   - QA com os três casos do hook, links de imagem nos Markdown, testes visuais com as
     referências compactadas e legibilidade de uma amostra;
   - registro em `verification.md` e `docs/PROGRESS.md`.

## Papéis e arquivos

| Papel | Arquivos exclusivos |
|---|---|
| implementador (`.agents/agents/fullstack.md`) | `.agents/scripts/image-budget*.mjs`, `harness.yaml`, `.pre-commit-config.yaml`, `.github/workflows/quality.yml`, `frontend/scripts/optimize-images.mjs`, imagens otimizadas |
| orquestração, documentação | `.agents/rules/evidencia.md`, `docs/github-workflow.md`, `docs/apps/frontend.md`, `specs/0071-*/`, `docs/PROGRESS.md` |
| `arch-reviewer` | revisão do diff, sem editar |
| `qa` | `specs/0071-*/qa/` |

O verificador e a documentação podem andar em paralelo, porque não mexem nos mesmos arquivos.
A otimização em massa só começa depois que o otimizador existir.

## Ajustes durante a execução

1. **`--max-width` e `--quality` no otimizador.** Com os valores padrão (1600 e 80), três imagens
   ficavam acima de 500 KB. Todas partiram do original, e a legibilidade foi conferida:
   - a arte de `specs/0023-*/imagem-lateral.png`, com 1024 px de largura e sem redimensionamento,
     recebeu `--max-width 1200 --quality 70`;
   - as duas capturas de página inteira da 0050 receberam `--max-width 1000 --quality 60`.
2. **`--min-kb 0` nas evidências.** Com o padrão de 150 KB, o total ficava em 57,4 MiB, acima da
   meta de 52,9 MiB (metade dos 105,9 MiB medidos pelo `--report`). Os mesmos parâmetros foram
   aplicados às evidências menores.
3. **Assets do produto e da marca ficam sem perda** (revisão I1):
   - `designsystem/logo-bestprice.png`, `frontend/scripts/assets/`, `frontend/public/` e
     `frontend/src/assets/` voltaram ao blob exato de `develop`. Daqui em diante só recebem
     `--lossless`;
   - a exceção é `frontend/src/assets/research/assistant-robot.png`, que tinha 1075 KB e foi
     recomprimido com perda para 161 KB. A spec passa a tocar `frontend`, e a QA confere a
     imagem visualmente.
4. **SVG fica fora do verificador** (revisão M3). Os protótipos em
   `designsystem/prototypes/` têm SVGs de 650 a 735 KB, e o otimizador não trata SVG. Fica
   registrado como pendência.
