# Instalação do harness

Pré-requisitos deste perfil: Python 3.13, uv, Node.js 22/npm, Docker Compose, Git e PowerShell no Windows (ou Bash em Unix). Clone o repositório, crie .env a partir de .env.example, instale backend com uv sync --locked --extra dev e frontend com npm ci. Para ferramentas que precisam projeção, execute `node .agents/scripts/sync.mjs` (os wrappers `.agents/sync.ps1` e `bash .agents/sync.sh` chamam o mesmo script). Instale os hooks com `pre-commit install --hook-type pre-commit --hook-type commit-msg`: o `commit-msg` aplica a política de `.agents/scripts/commit-msg.mjs` (branch protegida, Conventional Commits e autoria humana) e o pre-commit roda o gitleaks e o hook `image-budget`, que recusa imagem acima do limite de `images` e outros binários (áudio, vídeo, arquivos compactados, PDF e fontes) acima do limite de `binaries` em `harness.yaml` (regra em `.agents/rules/evidencia.md`). O OpenCode recebe .opencode/agent apontando para .opencode/generated/agents, gerado a partir de .agents/agents com o frontmatter convertido; rode o sync novamente após editar um agente. Codex lê AGENTS.md e .agents/ diretamente.

Rode `node .agents/scripts/diagnose.mjs` (ou o wrapper `scripts/diagnose-harness.ps1`) para conferir arquivos obrigatórios, itens do perfil, skills travadas, inventário de skills (pasta, declaração em `modules.yaml`, índice `.agents/AGENTS.md` e skill de terceiros em `skills-lock.json`; skill do perfil sem citação gera só aviso), projeções, referências proibidas, segredos aparentes, termos da stack em todos os arquivos das skills do núcleo e worktrees obsoletas; os valores ficam na seção `diagnose` de `harness.yaml`. `node .agents/scripts/diagnose.mjs --orphans` só lê e classifica cada pasta órfã de `.worktrees/`; a remoção segue a seção "Pastas órfãs" da skill `task-cleanup`. Os portões rodam com `node .agents/scripts/gates.mjs`. Não copie segredos, volumes ou arquivos .env para outro projeto. Se adaptar o harness, edite .agents/ e config/harness.example.yaml; os links gerados não são fonte.

A fonte de configuração é `.agents/mcp.json`. Após alterá-la, execute
`node .agents/scripts/sync.mjs --with-cursor --with-opencode` (ou os wrappers
`.agents/sync.ps1 -WithCursor -WithOpenCode` e `bash .agents/sync.sh --with-cursor --with-opencode`). O sync projeta
`.mcp.json` com `"type": "http"` nas entradas remotas — o Claude Code descarta
entradas com `url` sem tipo —, gera `opencode.json` e, só com `tools.cursor: true`
em `harness.yaml` ou `--with-cursor`, `.cursor/mcp.json`; não edite os arquivos
gerados. `.cursor/mcp.json` não é versionado (spec 0074): quem usa o Cursor roda
`node .agents/scripts/sync.mjs --with-cursor` depois do pull que remove a cópia
versionada antiga. O canônico permanece agnóstico, sem credenciais.
`node .agents/scripts/sync.mjs --check` (também executado pelo diagnóstico e no
CI) falha quando alguma projeção gerada diverge do canônico.

O perfil declara cinco servidores: `chrome-devtools` (local, via npx),
`mercadolibre-mcp-server` (`https://mcp.mercadolivre.com/devsite/v1/mcp`, OAuth;
não controla a ativação do monitoramento no produto),
`context7` (`https://mcp.context7.com/mcp/oauth`, OAuth para documentação de
bibliotecas), `figma` (`https://mcp.figma.com/mcp`, OAuth) e `paper`
(`http://127.0.0.1:29979/mcp`, Paper Desktop). O Paper permanece para uso
eventual conforme a spec 0039; não reativa a Paper Bridge nem substitui o Figma
como padrão de design. As demais integrações também são preservadas.

A autenticação é feita no cliente, não no repositório. No Claude Code, aprove o
`.mcp.json` na primeira sessão e conclua o login em `/mcp`; `claude mcp list`
mostra `Needs authentication` até a autorização. No OpenCode, use
`opencode mcp auth context7` e `opencode mcp auth figma` (os tokens ficam em
`~/.local/share/opencode/mcp-auth.json`). O Codex não lê o canônico: registre os
remotos com `codex mcp add context7 --url https://mcp.context7.com/mcp/oauth`,
`codex mcp add figma --url https://mcp.figma.com/mcp` e
`codex mcp add mercadolibre-mcp-server --url https://mcp.mercadolivre.com/devsite/v1/mcp`;
autentique com `codex mcp login <nome>` e abra uma nova sessão. No Cursor,
conecte cada servidor em Tools & MCP.

Para design, priorize o conector MCP oficial do Figma disponível e autorizado no
cliente. Verifique a autorização e o acesso ao arquivo/frame na tarefa que o
consultar; ferramentas listadas não comprovam acesso. O MCP do Figma acessa
apenas arquivos da conta e aplica limites por assento: até 20 chamadas de leitura
por mês em View/Collab e até 200 por dia em Full/Dev. Se o OAuth falhar ou o
limite for atingido, use as exportações locais, conforme o
[guia frontend](apps/frontend.md#fluxo-oficial-de-design--figma). O Context7 é a
fonte para documentação de bibliotecas quando a versão importar; se o OAuth não
funcionar em algum cliente, o endpoint `/mcp` aceita acesso anônimo com limite
menor. Nenhum token é gravado no repositório.
