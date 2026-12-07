# 0074 — Plano

## Medição de partida (07/12/2026, `develop` em `4e1fc27`)

- Binários versionados fora das extensões de imagem: nenhum de áudio, vídeo, compactado, PDF ou
  fonte. O maior binário que não é texto é `impeccable/scripts/impeccable.cmd`, com 9 KB.
- `diagnose.mjs` passa sem avisos. As 19 pastas de `.agents/skills/` batem com `modules.yaml` e
  com o índice `.agents/AGENTS.md`.
- Skills de perfil sem citação em agentes, comandos, regras ou outras skills:
  `react-vite-performance`, `impeccable`, `shadcn` e `seo-audit`.
- Arquivos do núcleo fora de `SKILL.md` que citam termos da stack: `po-intake/reference.md`,
  `po-intake/templates/prompt-implementador.md` e `tdd/mocking.md`.
- `.cursor/mcp.json` está versionado (exceção em `.gitignore`) com `tools.cursor: false`.

## Decisões

1. **Binários no mesmo verificador das imagens.** `image-budget.mjs` passa a ler duas seções de
   `harness.yaml`: `images` (como hoje) e `binaries` (nova). Cada seção tem limite, extensões e
   mensagem própria. O nome do script fica, para não mexer no CI, no pre-commit e em cinco
   documentos só por causa do nome; o cabeçalho e a documentação dizem que ele cobre os dois.
   Alternativa descartada: um script novo, que duplicaria a listagem, o `--all` e o `--report`.
2. **Limite de binários: 1024 KB**, extensões `mp3, wav, ogg, flac, m4a, mp4, mov, webm, avi, mkv,
   zip, gz, tgz, 7z, rar, tar, pdf, ttf, otf, woff, woff2, eot`. Lista explícita, e não detecção de
   binário pelo conteúdo: o hook roda por extensão e a regra fica fácil de explicar.
3. **Inventário de skills em `diagnose.mjs`.** A declaração considerada é `core` mais o perfil
   ativo de `modules.yaml`.
   - Skill declarada sem `SKILL.md`: a checagem já existe ("item do perfil ativo ausente"); ganha
     teste.
   - Pasta em `.agents/skills/` não declarada no núcleo nem em nenhum perfil: erro (skill de perfil
     inativo é aceita, para o núcleo servir a outros projetos).
   - Skill do núcleo ou do perfil ativo que não aparece, como palavra inteira, em `.agents/AGENTS.md`: erro.
   - Skill de terceiros: pasta com arquivo `LICENSE*` ou `license:` no cabeçalho do `SKILL.md`. Se
     não estiver em `skills-lock.json`, erro.
     Skills de terceiros sem licença continuam dependendo do registro manual.
4. **Skill sem uso: aviso.** Skill do perfil (não do núcleo) cujo nome, como palavra inteira, não
   aparece em nenhum arquivo `.md` de `.agents/agents/`, `.agents/commands/`, `.agents/rules/` nem
   em arquivos de outras skills. O índice `.agents/AGENTS.md` não conta, porque lista tudo.
5. **Núcleo inteiro varrido.** A checagem de `core_forbidden_terms` passa a ler todos os arquivos
   de texto das pastas das skills do núcleo, não só o `SKILL.md`. Os três arquivos medidos acima
   são reescritos sem citar a stack: o exemplo de numeração usa um slug neutro, a tabela de agente
   sugerido fala em serviço e persistência, e o mocking fala em banco de dados.
6. **Pastas órfãs: `diagnose.mjs --orphans`, só leitura.** Para cada pasta em `.worktrees/` sem
   worktree registrada:
   - deduz a branch trocando o primeiro `-` do nome por `/` (o inverso da regra de slug de
     `git-worktree-required.md`) e procura `refs/heads/<branch>` e depois
     `refs/remotes/origin/<branch>`;
   - monta um índice temporário com `git read-tree <commit>` e roda `git status --porcelain
     -z --untracked-files=all --ignored=matching` com `--work-tree=<pasta>`. Só a coluna do working
     tree, os não rastreados e os ignorados que não são artefatos regeneráveis contam. Pasta
     inteira ignorada (`.cursor/`, `.opencode/`) é percorrida arquivo a arquivo, sem seguir links;
     regra do Cursor só é gerada se estiver no manifesto do sync. Um `.git/` como pasta (repositório
     próprio) sempre conta como alteração, porque o status não o lista e ele pode ter commits locais;
   - informa uma de três situações: sem alterações (pode remover após confirmação), com N
     alterações (não remover) ou branch não encontrada (conferir à mão).
   O procedimento de remoção, com confirmação de quem pediu, entra numa seção nova da
   `task-cleanup`, e o aviso do diagnóstico aponta para ela. Alternativa descartada: um modo que
   apaga, porque a skill já proíbe remoção sem confirmação humana.
7. **Cursor desligado é respeitado.** `sync.mjs` só gera e confere `.cursor/mcp.json` quando o
   Cursor está ligado ou forçado (`--with-cursor`); a regra "existe no disco" sai. O arquivo é
   removido do Git e a exceção em `.gitignore` sai; uma cópia local fica no disco, ignorada, e o
   sync não a apaga. `opencode.json` mantém a regra atual, fora
   do escopo da Issue.

## Contrato

### `harness.yaml`

```yaml
# Lido por .agents/scripts/image-budget.mjs (spec 0074): binários que não são imagem.
binaries:
  max_kb: 1024
  extensions: [mp3, wav, ...]
  exempt: []
```

Sem a seção, o verificador usa esses mesmos valores.

### Mensagens

- Binário acima do limite: lista `arquivo: N KB (limite 1024 KB)` e as alternativas — link para a
  origem externa, anexo no PR ou remoção do arquivo.
- `diagnose.mjs`: `skill sem declaração em modules.yaml: .agents/skills/<nome>`,
  `skill ausente do índice .agents/AGENTS.md: <nome>`,
  `skill de terceiros (com licença) fora de skills-lock.json: <nome>`; aviso
  `skill do perfil sem citação em agentes, comandos, regras ou outras skills: <nome>`.

## Arquivos

| Arquivo | Mudança |
|---|---|
| `.agents/scripts/image-budget.mjs` e `.test.mjs` | seção `binaries` |
| `.agents/scripts/diagnose.mjs` e `harness.test.mjs` | inventário, aviso de uso, núcleo inteiro, `--orphans` |
| `.agents/scripts/sync.mjs` e `harness.test.mjs` | Cursor só quando ligado |
| `harness.yaml`, `config/harness.example.yaml` | seção `binaries` |
| `.pre-commit-config.yaml` | filtro do hook com as novas extensões |
| `.gitignore`, `.cursor/mcp.json` | exceção e arquivo removidos |
| `.agents/skills/task-cleanup/SKILL.md` | seção de pastas órfãs |
| `.agents/skills/po-intake/*`, `.agents/skills/tdd/mocking.md` | sem termos da stack |
| `.agents/rules/evidencia.md` | uma linha sobre binários |
| docs do mapa `docs_impact` | conforme `docs-impact.mjs` |

## Riscos

- O índice temporário do `--orphans` relê todos os arquivos da pasta (cerca de 2 s numa worktree
  deste repositório). Aceitável num comando manual; por isso não entra no `diagnose` padrão do CI.
- Uma pasta órfã criada com outra regra de nome não acha a branch e cai em "conferir à mão", que
  é o lado seguro.
