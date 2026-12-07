#!/usr/bin/env node
// Verifica o peso das imagens versionadas contra o limite de harness.yaml (seção images).
// Sem dependências externas.
//
//   node .agents/scripts/image-budget.mjs <arquivos...>   # hook de pre-commit
//   node .agents/scripts/image-budget.mjs --all           # todos os arquivos versionados
//   node .agents/scripts/image-budget.mjs --report        # quantidade e peso total, sai com 0
//
// Ignora o que não tem extensão de imagem, o que casa com `exempt` e o que não existe
// (um arquivo removido no commit, por exemplo). Caminhos podem ser absolutos ou relativos ao
// diretório atual; `exempt` casa com o caminho relativo à raiz do repositório.
// Opção desconhecida sai com 2.
import { statSync } from "node:fs";
import { relative, resolve } from "node:path";
import { pathToFileURL } from "node:url";
import { ROOT, asList, git, globToRegExp, loadHarness } from "./lib.mjs";

const KB = 1024;

function normalize(file) {
  return String(file).replace(/\\/g, "/").replace(/^\.\//, "");
}

/** Caminho do repositório (relativo a `root`, com "/") para um arquivo absoluto ou relativo a `cwd`. */
export function toRepoPath(file, { cwd = process.cwd(), root = ROOT } = {}) {
  return normalize(relative(root, resolve(cwd, String(file))));
}

function extensionOf(file) {
  const match = normalize(file).match(/\.([^./]+)$/);
  return match ? match[1].toLowerCase() : "";
}

function matcher(extensions, exempt) {
  const allowed = new Set(asList(extensions).map((ext) => String(ext).toLowerCase()));
  const patterns = asList(exempt).map((glob) => globToRegExp(String(glob)));
  return {
    isImage: (file) => allowed.has(extensionOf(file)),
    isExempt: (file) => patterns.some((pattern) => pattern.test(normalize(file))),
  };
}

/** Lista as imagens acima de `maxKb`. `sizeOf(file)` devolve bytes ou null se não existir. */
export function findOversized(files, { maxKb, extensions, exempt = [], sizeOf }) {
  const { isImage, isExempt } = matcher(extensions, exempt);
  const oversized = [];
  for (const file of files) {
    if (!isImage(file) || isExempt(file)) continue;
    const bytes = sizeOf(file);
    if (bytes === null || bytes === undefined) continue;
    if (bytes > maxKb * KB) oversized.push({ file, kb: Math.round(bytes / KB) });
  }
  return oversized;
}

export function formatFailure(oversized, maxKb) {
  const lines = [`Imagens acima do limite de ${maxKb} KB por arquivo (spec 0071):`];
  for (const { file, kb } of oversized) lines.push(`  - ${normalize(file)}: ${kb} KB (limite ${maxKb} KB)`);
  lines.push(
    "",
    "Alternativas:",
    "  - anexe a evidência ao PR, ou registre o nó e a versão do Figma no verification.md da spec;",
    "  - se a imagem precisar ficar no repositório, otimize antes do commit com",
    "    node frontend/scripts/optimize-images.mjs <arquivo>",
  );
  return lines.join("\n");
}

function fileSize(root) {
  return (file) => {
    try {
      const stat = statSync(resolve(root, file)); // resolve aceita caminho absoluto (outra unidade)
      return stat.isFile() ? stat.size : null;
    } catch {
      return null;
    }
  };
}

function trackedFiles(root) {
  const output = git(["ls-files", "-z"], { cwd: root });
  return output.split("\0").filter(Boolean);
}

function megabytes(bytes) {
  return `${(bytes / (KB * KB)).toFixed(1).replace(".", ",")} MB`;
}

export function buildReport(files, { maxKb, extensions, exempt = [], sizeOf }) {
  const { isImage, isExempt } = matcher(extensions, exempt);
  const totals = { all: [0, 0], exempt: [0, 0], checked: [0, 0] };
  const areas = new Map();
  for (const file of files) {
    if (!isImage(file)) continue;
    const bytes = sizeOf(file);
    if (bytes === null || bytes === undefined) continue;
    const add = (key) => {
      totals[key][0] += 1;
      totals[key][1] += bytes;
    };
    add("all");
    add(isExempt(file) ? "exempt" : "checked");
    const area = normalize(file).split("/")[0];
    const current = areas.get(area) ?? [0, 0];
    areas.set(area, [current[0] + 1, current[1] + bytes]);
  }
  const oversized = findOversized(files, { maxKb, extensions, exempt, sizeOf });
  const lines = ["Imagens versionadas (spec 0071):"];
  for (const [area, [count, bytes]] of [...areas].sort((a, b) => b[1][1] - a[1][1])) {
    lines.push(`  ${area}: ${count} imagens, ${megabytes(bytes)}`);
  }
  lines.push(
    `Total com isenções: ${totals.all[0]} imagens, ${megabytes(totals.all[1])}`,
    `Isentas (só compactação sem perda): ${totals.exempt[0]} imagens, ${megabytes(totals.exempt[1])}`,
    `Total sem isenções: ${totals.checked[0]} imagens, ${megabytes(totals.checked[1])}`,
    `Acima de ${maxKb} KB fora das isenções: ${oversized.length}`,
  );
  return lines.join("\n");
}

function main(argv) {
  const harness = loadHarness(ROOT);
  const config = harness.images ?? {};
  const options = {
    maxKb: Number(config.max_kb ?? 500),
    extensions: asList(config.extensions ?? ["png", "jpg", "jpeg", "webp", "gif"]),
    exempt: asList(config.exempt),
    sizeOf: fileSize(ROOT),
  };
  const unknown = argv.filter((arg) => arg.startsWith("--") && arg !== "--all" && arg !== "--report");
  if (unknown.length > 0) {
    console.error(`image-budget: opção desconhecida: ${unknown.join(", ")} (use arquivos, --all ou --report)`);
    return 2;
  }
  const all = argv.includes("--all");
  const report = argv.includes("--report");
  const files = all || report ? trackedFiles(ROOT) : argv.map((arg) => toRepoPath(arg));

  if (report) {
    console.log(buildReport(files, options));
    return 0;
  }
  const oversized = findOversized(files, options);
  if (oversized.length === 0) return 0;
  console.error(formatFailure(oversized, options.maxKb));
  return 1;
}

if (import.meta.url === pathToFileURL(process.argv[1] ?? "").href) {
  process.exitCode = main(process.argv.slice(2));
}
