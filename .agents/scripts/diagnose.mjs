#!/usr/bin/env node
// Diagnóstico do harness, multiplataforma e usado também no CI:
//   - arquivos obrigatórios, imports do CLAUDE.md e itens do perfil ativo existem;
//   - skills travadas em skills-lock.json existem;
//   - inventário de skills: pasta ↔ modules.yaml ↔ índice .agents/AGENTS.md, e skill de
//     terceiros (com LICENSE) registrada em skills-lock.json; aviso de skill do perfil sem uso;
//   - projeções MCP em dia (mesma checagem de sync.mjs --check);
//   - nenhuma referência proibida (harness.yaml → diagnose.forbidden_refs);
//   - nenhum segredo aparente em arquivos versionáveis;
//   - avisa worktrees cuja branch já foi integrada (limpeza pendente).
//
//   node .agents/scripts/diagnose.mjs            # diagnóstico (CI e portão de automação)
//   node .agents/scripts/diagnose.mjs --orphans  # estado de cada pasta órfã em .worktrees/ (só leitura)
import { execFileSync } from "node:child_process";
import { existsSync, lstatSync, mkdtempSync, readFileSync, readdirSync, rmSync, statSync } from "node:fs";
import { tmpdir } from "node:os";
import { basename, join, relative } from "node:path";
import { pathToFileURL } from "node:url";
import { ROOT, asList, git, globToRegExp, loadHarness, parseYaml } from "./lib.mjs";
import { sync } from "./sync.mjs";

const REQUIRED = ["harness.yaml", "AGENTS.md", "CLAUDE.md", ".agents/AGENTS.md", ".agents/modules.yaml"];
const TEXT_FILE = /(\.(md|mdc|ya?ml|json|py|ps1|sh|cjs|mjs|js|jsx|ts|tsx|toml|txt|html|css|env\.example)|Dockerfile)$/i;
const ALWAYS_IGNORED = /(^|\/)(node_modules|\.venv|__pycache__|\.pytest_cache|dist|coverage|archive|\.worktrees)(\/|$)/;

export const SECRET_PATTERNS = [
  { name: "chave privada PEM", regex: /-----BEGIN (RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----/ },
  // Valor literal na mesma linha; placeholders (${VAR}, {env}, <...>, [...]) não contam.
  { name: "senha literal", regex: /(?:password|passwd|senha)\s*[:=]\s*["'][^"'$\s{<[][^"'\n]{5,}["']/i },
  // Valor com cara de token: sem espaços/colchetes, com ao menos um dígito.
  { name: "segredo literal", regex: /(?:secret|api[_-]?key|token)\s*[:=]\s*["'](?=[^"']*\d)[A-Za-z0-9_\-+/=.]{12,}["']/i },
  { name: "JWT", regex: /\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}/ },
  { name: "token GitHub", regex: /\b(gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{60,})\b/ },
  { name: "chave AWS", regex: /\bAKIA[0-9A-Z]{16}\b/ },
  { name: "chave Resend", regex: /\bre_[A-Za-z0-9]{8,}_[A-Za-z0-9]{16,}\b/ },
  { name: "chave OpenAI/Anthropic", regex: /\bsk-(ant-)?[A-Za-z0-9_-]{32,}\b/ },
];

// Marcador por linha para valor fictício intencional (o mesmo aceito pelo gitleaks).
const ALLOW_MARKER = /gitleaks:allow|harness:allow-secret/;

export function findSecrets(content) {
  const lines = content.split(/\r?\n/).filter((line) => !ALLOW_MARKER.test(line));
  return SECRET_PATTERNS.filter((pattern) => lines.some((line) => pattern.regex.test(line))).map(
    (pattern) => pattern.name,
  );
}

/** Termos como palavra inteira, sem diferenciar maiúsculas (ex.: "react" não casa "reactive"). */
export function findTerms(content, terms) {
  return terms.filter((term) => {
    const escaped = term.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
    return new RegExp(`(^|[^\\p{L}\\p{N}_])${escaped}($|[^\\p{L}\\p{N}_])`, "iu").test(content);
  });
}

function claudeImports(root) {
  const text = readFileSync(join(root, "CLAUDE.md"), "utf8");
  return [...text.matchAll(/^@(\S+)\s*$/gm)].map((match) => match[1]);
}

function loadModules(root) {
  return parseYaml(readFileSync(join(root, ".agents/modules.yaml"), "utf8"));
}

function profileItems(root, harness, { coreOnly = false } = {}) {
  const modules = loadModules(root);
  const profile = coreOnly ? {} : (modules.profiles?.[harness.profile?.name] ?? {});
  const pick = (kind) => [...asList(modules.core?.[kind]), ...asList(profile[kind])];
  return [
    ...pick("rules").map((name) => `.agents/rules/${name.endsWith(".md") ? name : `${name}.md`}`),
    ...pick("skills").map((name) => `.agents/skills/${name}/SKILL.md`),
    ...pick("agents").map((name) => `.agents/agents/${name}.md`),
  ];
}

function versionableFiles(root, ignoreGlobs) {
  const listed = git(["ls-files", "--cached", "--others", "--exclude-standard"], { cwd: root }) ?? "";
  const ignored = ignoreGlobs.map(globToRegExp);
  return listed
    .split("\n")
    .filter(Boolean)
    .filter((file) => TEXT_FILE.test(file) && !ALWAYS_IGNORED.test(file))
    .filter((file) => !ignored.some((regex) => regex.test(file)))
    .filter((file) => existsSync(join(root, file)) && statSync(join(root, file)).isFile());
}

/** Arquivos de texto sob `dir`, recursivo, como caminhos relativos a `root` com "/". */
function textFilesUnder(root, dir) {
  const start = join(root, dir);
  if (!existsSync(start)) return [];
  const found = [];
  const walk = (path) => {
    for (const entry of readdirSync(path, { withFileTypes: true })) {
      const full = join(path, entry.name);
      if (entry.isDirectory()) walk(full);
      else if (entry.isFile() && TEXT_FILE.test(entry.name)) found.push(relative(root, full).replace(/\\/g, "/"));
    }
  };
  walk(start);
  return found;
}

const skillDir = (name) => `.agents/skills/${name}`;

/** Inventário de skills (spec 0074): erros de declaração, índice e registro; avisos de uso. */
function skillInventory(root, harness) {
  const errors = [];
  const warnings = [];
  const modules = loadModules(root);
  const coreSkills = asList(modules.core?.skills).map(String);
  const activeProfile = asList(modules.profiles?.[harness.profile?.name]?.skills).map(String);
  const anyProfile = Object.values(modules.profiles ?? {}).flatMap((profile) => asList(profile?.skills).map(String));
  const declared = new Set([...coreSkills, ...anyProfile]);
  const skillsRoot = join(root, ".agents/skills");
  const folders = existsSync(skillsRoot)
    ? readdirSync(skillsRoot, { withFileTypes: true }).filter((entry) => entry.isDirectory()).map((entry) => entry.name)
    : [];

  for (const name of folders) {
    if (!declared.has(name)) errors.push(`skill sem declaração em modules.yaml: ${skillDir(name)}`);
  }

  const indexPath = join(root, ".agents/AGENTS.md");
  const index = existsSync(indexPath) ? readFileSync(indexPath, "utf8") : "";
  for (const name of [...coreSkills, ...activeProfile]) {
    if (findTerms(index, [name]).length === 0) errors.push(`skill ausente do índice .agents/AGENTS.md: ${name}`);
  }

  const lockPath = join(root, "skills-lock.json");
  const locked = new Set(existsSync(lockPath) ? Object.keys(JSON.parse(readFileSync(lockPath, "utf8")).skills ?? {}) : []);
  for (const name of folders) {
    const skillFile = join(skillsRoot, name, "SKILL.md");
    const header = existsSync(skillFile) ? (readFileSync(skillFile, "utf8").match(/^---\r?\n([\s\S]*?)\r?\n---/)?.[1] ?? "") : "";
    const licensed =
      readdirSync(join(skillsRoot, name)).some((file) => /^licen[cs]e/i.test(file)) || /^license\s*:/m.test(header);
    if (licensed && !locked.has(name)) errors.push(`skill de terceiros (com licença) fora de skills-lock.json: ${name}`);
  }

  // Uso: o nome citado em agentes, comandos, regras ou arquivos de outra skill. O índice
  // .agents/AGENTS.md não conta (lista tudo), nem o texto da própria skill.
  const sources = [".agents/agents", ".agents/commands", ".agents/rules", ".agents/skills"].flatMap((dir) =>
    textFilesUnder(root, dir).map((file) => ({ file, text: readFileSync(join(root, file), "utf8") })),
  );
  for (const name of activeProfile) {
    const own = `${skillDir(name)}/`;
    const cited = sources.some(({ file, text }) => !file.startsWith(own) && findTerms(text, [name]).length > 0);
    if (!cited) warnings.push(`skill do perfil sem citação em agentes, comandos, regras ou outras skills: ${name}`);
  }
  return { errors, warnings };
}

/** Desfaz a regra de slug de git-worktree-required.md: o primeiro "-" volta a ser "/". */
export function branchFromSlug(slug) {
  const index = slug.indexOf("-");
  return index > 0 && index < slug.length - 1 ? `${slug.slice(0, index)}/${slug.slice(index + 1)}` : null;
}

// Ignorados que podem ser recriados sem perda: dependências, caches e projeções do sync
// (mesma lista da skill task-cleanup). Regras do Cursor só contam pelo manifesto do sync.
const REGENERABLE =
  /(^|\/)(node_modules|\.venv|venv|__pycache__|\.pytest_cache|\.ruff_cache|\.mypy_cache|\.uv-cache|dist|coverage|test-results|playwright-report)(\/|$)|^\.claude\/(agents|skills|commands)(\/|$)|^\.opencode\/(generated|agent|skills|command)(\/|$)|^\.cursor\/(skills|commands|mcp\.json|rules\/\.harness-generated)(\/|$)/;

/**
 * Entradas `XY caminho` de `git status --porcelain --ignored` que representam dado da pasta:
 * alteração no working tree, arquivo não rastreado ou ignorado que não é artefato regenerável.
 * A coluna do índice é ignorada porque o índice temporário só existe para a comparação.
 */
export function orphanChanges(lines) {
  return lines.filter(Boolean).filter((line) => {
    const path = line.slice(3);
    if (line.startsWith("!! ")) return !REGENERABLE.test(path);
    if (line.startsWith("?? ")) return true;
    return line[1] !== " ";
  });
}

/** Entradas de `git status --porcelain -z`; renomeações trazem o caminho de origem em seguida. */
function parseStatusZ(output) {
  const tokens = output.split("\0");
  const entries = [];
  for (let i = 0; i < tokens.length; i += 1) {
    const token = tokens[i];
    if (token.length < 4) continue;
    entries.push(token);
    if (token[0] === "R" || token[0] === "C") i += 1;
  }
  return entries;
}

/**
 * Pasta inteira ignorada (`!! .cursor/`) vira uma entrada por arquivo, sem seguir links e sem
 * descer em pasta regenerável, para separar projeção gerada de dado pessoal.
 */
function expandIgnored(dir, entries) {
  const manifest = join(dir, ".cursor/rules/.harness-generated");
  const generatedRules = new Set(
    existsSync(manifest) ? readFileSync(manifest, "utf8").split(/\r?\n/).filter(Boolean).map((name) => `.cursor/rules/${name}`) : [],
  );
  const expanded = [];
  const walk = (path) => {
    if (REGENERABLE.test(path) || REGENERABLE.test(`${path}/`) || generatedRules.has(path)) return;
    const full = join(dir, path);
    const stat = lstatSync(full);
    if (stat.isSymbolicLink()) {
      // Os links que o sync recria já saíram pelo REGENERABLE; outro link é escolha pessoal.
      expanded.push(`!! ${path} (link)`);
      return;
    }
    if (!stat.isDirectory()) {
      expanded.push(`!! ${path}`);
      return;
    }
    for (const name of readdirSync(full)) walk(`${path}/${name}`);
  };
  for (const entry of entries) {
    if (entry.startsWith("!! ") && entry.endsWith("/")) walk(entry.slice(3, -1));
    else expanded.push(entry);
  }
  return expanded;
}

function resolveBranch(root, branch) {
  for (const ref of [`refs/heads/${branch}`, `refs/remotes/origin/${branch}`]) {
    const sha = git(["rev-parse", "--verify", "--quiet", `${ref}^{commit}`], { cwd: root, allowFailure: true });
    if (sha) return sha;
  }
  return null;
}

/**
 * Compara uma pasta órfã de .worktrees/ com a ponta da branch de origem, sem alterar nada:
 * um índice temporário recebe a árvore da branch e o status roda com a pasta como work tree.
 * Estados: "limpa", "alterada" (com `changes`) ou "sem-branch".
 */
export function inspectOrphan(root, dir) {
  const branch = branchFromSlug(basename(dir));
  const commit = branch ? resolveBranch(root, branch) : null;
  if (!commit) return { path: dir, branch, state: "sem-branch", changes: [] };
  const scratch = mkdtempSync(join(tmpdir(), "orphan-index-"));
  try {
    const env = { ...process.env, GIT_INDEX_FILE: join(scratch, "index") };
    const run = (args) =>
      execFileSync("git", ["-c", "core.quotepath=false", ...args], {
        cwd: root,
        env,
        encoding: "utf8",
        maxBuffer: 64 * 1024 * 1024,
        stdio: ["ignore", "pipe", "pipe"],
      });
    run(["read-tree", commit]);
    const output = run(["--work-tree", dir, "status", "--porcelain", "-z", "--untracked-files=all", "--ignored=matching"]);
    const changes = orphanChanges(expandIgnored(dir, parseStatusZ(output)));
    // O status nunca lista o .git da raiz: um repositório próprio pode guardar commits locais.
    const gitPath = join(dir, ".git");
    if (existsSync(gitPath) && lstatSync(gitPath).isDirectory()) {
      changes.unshift("!! .git/ (repositório próprio — pode ter commits e stashes só locais)");
    }
    return { path: dir, branch, state: changes.length > 0 ? "alterada" : "limpa", changes };
  } finally {
    rmSync(scratch, { recursive: true, force: true });
  }
}

/** Pastas em .worktrees/ do checkout principal sem worktree registrada. */
function orphanFolders(root) {
  const output = git(["worktree", "list", "--porcelain"], { cwd: root, allowFailure: true }) ?? "";
  const paths = output
    .split("\n")
    .filter((line) => line.startsWith("worktree "))
    .map((line) => line.slice(9));
  const registered = new Set(paths.map(normalizePath));
  // A primeira entrada é sempre o checkout principal, mesmo rodando dentro de uma worktree.
  const container = join(paths[0] ?? root, ".worktrees");
  if (!existsSync(container)) return [];
  return readdirSync(container)
    .map((name) => join(container, name))
    .filter((path) => statSync(path).isDirectory() && !registered.has(normalizePath(path)));
}

const normalizePath = (path) => path.replace(/\\/g, "/").replace(/\/$/, "").toLowerCase();

/** Worktrees cuja branch já foi integrada e pastas em .worktrees/ sem worktree registrada. */
function worktreeWarnings(root, base, keepBranches) {
  const output = git(["worktree", "list", "--porcelain"], { cwd: root, allowFailure: true }) ?? "";
  const merged = new Set(
    (git(["branch", "--merged", base, "--format=%(refname:short)"], { cwd: root, allowFailure: true }) ?? "")
      .split("\n")
      .filter(Boolean),
  );
  const entries = [];
  for (const line of output.split("\n")) {
    if (line.startsWith("worktree ")) entries.push({ path: line.slice(9), branch: null });
    if (line.startsWith("branch ") && entries.length > 0) {
      entries.at(-1).branch = line.slice(7).replace("refs/heads/", "");
    }
  }
  const linked = entries.slice(1); // a primeira entrada é sempre o checkout principal
  const warnings = [];
  for (const { path, branch } of linked) {
    if (branch && merged.has(branch) && !keepBranches.includes(branch)) {
      warnings.push(`worktree com branch já integrada em ${base}: ${branch} (${path}) — aplicar task-cleanup`);
    }
  }
  for (const path of orphanFolders(root)) {
    warnings.push(
      `pasta sem worktree registrada: ${normalizePath(path)} — rode diagnose.mjs --orphans e siga a seção "Pastas órfãs" da skill task-cleanup`,
    );
  }
  return warnings;
}

export function diagnose(root = ROOT) {
  const errors = [];
  const warnings = [];
  for (const file of REQUIRED) if (!existsSync(join(root, file))) errors.push(`arquivo ausente: ${file}`);
  if (errors.length > 0) return { errors, warnings };

  const harness = loadHarness(root);
  for (const file of claudeImports(root)) {
    if (!existsSync(join(root, file))) errors.push(`CLAUDE.md importa arquivo inexistente: ${file}`);
  }
  for (const file of profileItems(root, harness)) {
    if (!existsSync(join(root, file))) errors.push(`item do perfil ativo ausente: ${file}`);
  }
  const inventory = skillInventory(root, harness);
  errors.push(...inventory.errors);
  warnings.push(...inventory.warnings);
  const lockPath = join(root, "skills-lock.json");
  if (existsSync(lockPath)) {
    const lock = JSON.parse(readFileSync(lockPath, "utf8"));
    for (const name of Object.keys(lock.skills ?? {})) {
      if (!existsSync(join(root, ".agents/skills", name, "SKILL.md"))) {
        errors.push(`skill travada em skills-lock.json sem pasta: .agents/skills/${name}`);
      }
    }
  }
  try {
    sync({ root, check: true, log: () => {} });
  } catch (error) {
    errors.push(error.message);
  }

  const config = harness.diagnose ?? {};
  const forbidden = asList(config.forbidden_refs).map(String);
  const ignoreGlobs = ["harness.yaml", ".agents/scripts/*.test.mjs", ...asList(config.ignore_paths)];
  for (const file of versionableFiles(root, ignoreGlobs)) {
    const content = readFileSync(join(root, file), "utf8");
    for (const value of forbidden) {
      if (content.includes(value)) errors.push(`referência proibida "${value}" em ${file}`);
    }
    for (const kind of findSecrets(content)) errors.push(`possível segredo (${kind}) em ${file}`);
  }

  // Núcleo agnóstico: arquivos de `core` em modules.yaml não podem citar termos da stack. Nas
  // skills do núcleo vale todo arquivo de texto da pasta, não só o SKILL.md (spec 0074).
  const coreTerms = asList(config.core_forbidden_terms).map(String);
  if (coreTerms.length > 0) {
    const coreFiles = profileItems(root, harness, { coreOnly: true }).flatMap((file) =>
      file.endsWith("/SKILL.md") ? textFilesUnder(root, file.slice(0, -"/SKILL.md".length)) : [file],
    );
    for (const file of coreFiles) {
      if (!existsSync(join(root, file))) continue;
      const content = readFileSync(join(root, file), "utf8");
      const hits = findTerms(content, coreTerms);
      if (hits.length > 0) errors.push(`núcleo cita termo da stack (${hits.join(", ")}) em ${file}`);
    }
  }

  const base = `origin/${harness.git?.default_base ?? "main"}`;
  const keepBranches = [harness.git?.default_base ?? "main", ...asList(harness.git?.protected_branches)];
  warnings.push(...worktreeWarnings(root, base, keepBranches));
  return { errors, warnings };
}

const ORPHAN_LABEL = {
  limpa: "sem alterações em relação à branch — pode ser removida com confirmação",
  alterada: "com alterações — não remover",
  "sem-branch": "branch de origem não encontrada — conferir à mão, não remover",
};

function reportOrphans(root) {
  const folders = orphanFolders(root);
  if (folders.length === 0) {
    console.log("Nenhuma pasta órfã em .worktrees/.");
    return;
  }
  for (const folder of folders) {
    const { branch, state, changes } = inspectOrphan(root, folder);
    console.log(`${normalizePath(folder)} (${branch ?? "branch desconhecida"}): ${ORPHAN_LABEL[state]}`);
    for (const change of changes.slice(0, 20)) console.log(`    ${change}`);
    if (changes.length > 20) console.log(`    ... e mais ${changes.length - 20}`);
  }
  console.log('Remoção: siga a seção "Pastas órfãs" de .agents/skills/task-cleanup/SKILL.md.');
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  if (process.argv.includes("--orphans")) {
    reportOrphans(ROOT);
    process.exit(0);
  }
  const { errors, warnings } = diagnose();
  for (const warning of warnings) console.warn(`aviso: ${warning}`);
  if (errors.length > 0) {
    for (const error of errors) console.error(`erro: ${error}`);
    process.exit(1);
  }
  console.log(`Harness válido: ${ROOT}`);
}
