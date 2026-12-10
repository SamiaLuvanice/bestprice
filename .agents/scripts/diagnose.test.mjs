// Testes do inventário de skills, da varredura do núcleo e das pastas órfãs (spec 0074).
import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdirSync, mkdtempSync, symlinkSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { test } from "node:test";
import { branchFromSlug, diagnose, inspectOrphan, orphanChanges } from "./diagnose.mjs";

function write(root, file, content) {
  mkdirSync(dirname(join(root, file)), { recursive: true });
  writeFileSync(join(root, file), content);
}

function run(root, ...args) {
  return execFileSync("git", args, { cwd: root, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
}

/**
 * Harness mínimo e válido: núcleo com `spec-driven`, perfil com `api-contract` (citada pelo
 * agente `qa`). `overrides` troca ou acrescenta arquivos; valor null apaga do fixture.
 */
function fixture(overrides = {}) {
  const root = mkdtempSync(join(tmpdir(), "diagnose-"));
  const files = {
    "harness.yaml": [
      "profile:",
      "  name: perfil",
      "diagnose:",
      "  core_forbidden_terms: [postgresql]",
      "",
    ].join("\n"),
    "AGENTS.md": "# harness\n",
    "CLAUDE.md": "@AGENTS.md\n",
    ".agents/AGENTS.md": "Skills: spec-driven e api-contract.\n",
    ".agents/modules.yaml": [
      "core:",
      "  agents: [qa]",
      "  skills: [spec-driven]",
      "profiles:",
      "  perfil:",
      "    skills: [api-contract]",
      "",
    ].join("\n"),
    ".agents/agents/qa.md": "Use a skill api-contract.\n",
    ".agents/skills/spec-driven/SKILL.md": "---\nname: spec-driven\n---\nFluxo.\n",
    ".agents/skills/api-contract/SKILL.md": "---\nname: api-contract\n---\nContrato.\n",
    ...overrides,
  };
  for (const [file, content] of Object.entries(files)) if (content !== null) write(root, file, content);
  run(root, "init", "-q");
  return root;
}

test("diagnose aceita harness com inventário coerente", () => {
  assert.deepEqual(diagnose(fixture()), { errors: [], warnings: [] });
});

test("diagnose falha quando skill declarada não tem pasta (AC02)", () => {
  const { errors } = diagnose(fixture({ ".agents/skills/api-contract/SKILL.md": null }));
  assert.ok(errors.some((error) => error.includes("item do perfil ativo ausente: .agents/skills/api-contract/SKILL.md")), errors.join("\n"));
});

test("diagnose falha quando pasta de skill não está declarada (AC03)", () => {
  const { errors } = diagnose(fixture({ ".agents/skills/esquecida/SKILL.md": "---\nname: esquecida\n---\n" }));
  assert.ok(errors.includes("skill sem declaração em modules.yaml: .agents/skills/esquecida"), errors.join("\n"));
});

test("diagnose falha quando skill com licença própria está fora de skills-lock.json (AC04)", () => {
  const licensed = { ".agents/skills/api-contract/LICENSE.md": "MIT\n" };
  const { errors } = diagnose(fixture(licensed));
  assert.ok(errors.includes("skill de terceiros (com licença) fora de skills-lock.json: api-contract"), errors.join("\n"));
  const locked = fixture({ ...licensed, "skills-lock.json": JSON.stringify({ skills: { "api-contract": {} } }) });
  assert.deepEqual(diagnose(locked).errors, []);
});

test("diagnose falha quando skill declarada falta no índice do harness (AC05)", () => {
  const { errors } = diagnose(fixture({ ".agents/AGENTS.md": "Skills: spec-driven.\n" }));
  assert.deepEqual(errors, ["skill ausente do índice .agents/AGENTS.md: api-contract"]);
});

test("diagnose avisa, sem falhar, skill do perfil que ninguém cita (AC06)", () => {
  const { errors, warnings } = diagnose(fixture({ ".agents/agents/qa.md": "Sem citações.\n" }));
  assert.deepEqual(errors, []);
  assert.deepEqual(warnings, ["skill do perfil sem citação em agentes, comandos, regras ou outras skills: api-contract"]);
});

test("citação dentro da própria skill não conta como uso; citação em outra skill conta (AC06)", () => {
  const own = fixture({
    ".agents/agents/qa.md": "Sem citações.\n",
    ".agents/skills/api-contract/extra.md": "Veja api-contract.\n",
  });
  assert.equal(diagnose(own).warnings.length, 1);
  const other = fixture({
    ".agents/agents/qa.md": "Sem citações.\n",
    ".agents/skills/spec-driven/apoio.md": "Depois, use api-contract.\n",
  });
  assert.deepEqual(diagnose(other).warnings, []);
});

test("diagnose varre todos os arquivos de texto das skills do núcleo (AC07)", () => {
  const { errors } = diagnose(fixture({ ".agents/skills/spec-driven/reference.md": "Banco PostgreSQL.\n" }));
  assert.deepEqual(errors, ["núcleo cita termo da stack (postgresql) em .agents/skills/spec-driven/reference.md"]);
});

test("branchFromSlug desfaz a regra de slug da worktree", () => {
  assert.equal(branchFromSlug("feature-0050-issue-1-tela-x"), "feature/0050-issue-1-tela-x");
  assert.equal(branchFromSlug("fix-issue-9-bug"), "fix/issue-9-bug");
  assert.equal(branchFromSlug("semhifen"), null);
});

test("orphanChanges ignora o lado do índice e artefatos regeneráveis", () => {
  const lines = [
    "M  arquivo-do-head.md",
    " M alterado.py",
    "?? novo.txt",
    "!! node_modules/",
    "!! backend/.venv/",
    "!! .env",
    "!! .claude/skills",
  ];
  assert.deepEqual(orphanChanges(lines), [" M alterado.py", "?? novo.txt", "!! .env"]);
});

function repoWithOrphan() {
  const root = fixture({ ".gitignore": ".worktrees/\nnode_modules/\n.env\n" });
  run(root, "config", "user.email", "teste@example.com");
  run(root, "config", "user.name", "Teste");
  run(root, "add", "-A");
  run(root, "commit", "-q", "-m", "base");
  run(root, "branch", "feature/0001-x");
  const orphan = join(root, ".worktrees", "feature-0001-x");
  mkdirSync(orphan, { recursive: true });
  run(root, "--work-tree", orphan, "checkout", "feature/0001-x", "--", ".");
  run(root, "reset", "-q"); // o checkout acima só serve para materializar a cópia
  return { root, orphan };
}

test("inspectOrphan dá pasta igual à branch como limpa e não apaga nada (AC08)", () => {
  const { root, orphan } = repoWithOrphan();
  write(orphan, "node_modules/pacote/index.js", "regenerável\n");
  const result = inspectOrphan(root, orphan);
  assert.equal(result.branch, "feature/0001-x");
  assert.equal(result.state, "limpa");
  assert.deepEqual(result.changes, []);
});

test("inspectOrphan aponta alterações, inclusive arquivo ignorado com dado local (AC08)", () => {
  const { root, orphan } = repoWithOrphan();
  write(orphan, "AGENTS.md", "# alterado\n");
  write(orphan, ".env", "SEGREDO=local\n");
  const result = inspectOrphan(root, orphan);
  assert.equal(result.state, "alterada");
  assert.deepEqual(result.changes.sort(), [" M AGENTS.md", "!! .env"]);
});

test("inspectOrphan não dá como segura pasta cuja branch não existe (AC08)", () => {
  const { root } = repoWithOrphan();
  const other = join(root, ".worktrees", "feature-0002-y");
  write(other, "AGENTS.md", "# harness\n");
  assert.equal(inspectOrphan(root, other).state, "sem-branch");
});

test("pasta de skill declarada só num perfil inativo não é erro (AC03)", () => {
  const modules = [
    "core:",
    "  agents: [qa]",
    "  skills: [spec-driven]",
    "profiles:",
    "  perfil:",
    "    skills: [api-contract]",
    "  outro:",
    "    skills: [de-outro]",
    "",
  ].join("\n");
  const root = fixture({ ".agents/modules.yaml": modules, ".agents/skills/de-outro/SKILL.md": "x\n" });
  assert.deepEqual(diagnose(root).errors, []);
});

test("diagnose avisa a pasta órfã e aponta o --orphans e a task-cleanup (AC08)", () => {
  const { root } = repoWithOrphan();
  const { warnings } = diagnose(root);
  assert.ok(warnings.some((warning) => /pasta sem worktree registrada: .*feature-0001-x — rode diagnose\.mjs --orphans/.test(warning)), warnings.join("\n"));
});

test("diagnose reconhece skill de terceiros pela licença no cabeçalho (AC04)", () => {
  const skill = "---\nname: api-contract\nlicense: MIT\n---\nContrato.\n";
  const { errors } = diagnose(fixture({ ".agents/skills/api-contract/SKILL.md": skill }));
  assert.ok(errors.includes("skill de terceiros (com licença) fora de skills-lock.json: api-contract"), errors.join("\n"));
});

function repoWithProjections() {
  const { root, orphan } = repoWithOrphan();
  write(root, ".gitignore", ".worktrees/\nnode_modules/\n.env\n.opencode/\n.cursor/\n");
  run(root, "add", ".gitignore");
  run(root, "commit", "-q", "-m", "ignora projeções");
  run(root, "--work-tree", orphan, "checkout", "feature/0001-x", "--", ".");
  run(root, "reset", "-q");
  run(root, "branch", "-f", "feature/0001-x", "HEAD");
  run(root, "--work-tree", orphan, "checkout", "feature/0001-x", "--", ".");
  run(root, "reset", "-q");
  write(orphan, ".opencode/generated/agents/qa.md", "gerado\n");
  write(orphan, ".cursor/mcp.json", "{}\n");
  write(orphan, ".cursor/rules/.harness-generated", "git.mdc\n");
  write(orphan, ".cursor/rules/git.mdc", "gerado\n");
  return { root, orphan };
}

test("inspectOrphan trata projeções geradas de pastas inteiras ignoradas como regeneráveis (AC08)", () => {
  const { root, orphan } = repoWithProjections();
  assert.deepEqual(inspectOrphan(root, orphan).changes, []);
});

test("inspectOrphan aponta regra pessoal dentro de pasta de projeção ignorada (AC08)", () => {
  const { root, orphan } = repoWithProjections();
  write(orphan, ".cursor/rules/minha.mdc", "pessoal\n");
  const result = inspectOrphan(root, orphan);
  assert.equal(result.state, "alterada");
  assert.deepEqual(result.changes, ["!! .cursor/rules/minha.mdc"]);
});

test("inspectOrphan nunca dá como limpa pasta com repositório Git próprio (AC08)", () => {
  const { root, orphan } = repoWithOrphan();
  mkdirSync(join(orphan, ".git"), { recursive: true });
  const result = inspectOrphan(root, orphan);
  assert.equal(result.state, "alterada");
  assert.ok(result.changes.some((change) => change.includes(".git/")), result.changes.join("\n"));
});

test("inspectOrphan aponta link pessoal dentro de pasta de projeção ignorada (AC08)", (t) => {
  const { root, orphan } = repoWithProjections();
  const target = mkdtempSync(join(tmpdir(), "alvo-"));
  try {
    symlinkSync(target, join(orphan, ".cursor", "pessoal"), process.platform === "win32" ? "junction" : "dir");
  } catch {
    t.skip("sem permissão para criar link neste sistema");
    return;
  }
  assert.deepEqual(inspectOrphan(root, orphan).changes, ["!! .cursor/pessoal (link)"]);
});
