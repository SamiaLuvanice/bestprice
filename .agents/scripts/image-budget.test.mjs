// Testes do verificador de peso de imagens (spec 0071): node --test .agents/scripts/
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, parse } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { ROOT, loadHarness } from "./lib.mjs";
import { budgetsFrom, findOversized, formatFailure, toRepoPath } from "./image-budget.mjs";

const SCRIPT = fileURLToPath(new URL("./image-budget.mjs", import.meta.url));

const KB = 1024;
// Raiz absoluta válida em qualquer sistema: "C:\repo" no Windows, "/repo" no Linux do CI.
const ROOT_FIXTURE = join(parse(process.cwd()).root, "repo");
const config = {
  maxKb: 500,
  extensions: ["png", "jpg", "jpeg", "webp", "gif"],
  exempt: ["frontend/tests/visual/__screenshots__/**"],
};

// Tamanhos em bytes; ausência no mapa = arquivo inexistente (sizeOf devolve null).
function sizes(map) {
  return (file) => (file in map ? map[file] : null);
}

test("findOversized aponta imagem acima do limite com o tamanho em KB", () => {
  const sizeOf = sizes({ "specs/0001/print.png": 812 * KB });
  assert.deepEqual(findOversized(["specs/0001/print.png"], { ...config, sizeOf }), [
    { file: "specs/0001/print.png", kb: 812 },
  ]);
});

test("findOversized aceita imagem dentro do limite, inclusive no limite exato", () => {
  const sizeOf = sizes({ "a.png": 120 * KB, "b.jpg": 500 * KB });
  assert.deepEqual(findOversized(["a.png", "b.jpg"], { ...config, sizeOf }), []);
});

test("findOversized ignora caminhos isentos", () => {
  const file = "frontend/tests/visual/__screenshots__/home.spec.ts/home-chromium.png";
  const sizeOf = sizes({ [file]: 900 * KB });
  assert.deepEqual(findOversized([file], { ...config, sizeOf }), []);
});

test("findOversized verifica extensão em maiúsculas", () => {
  const sizeOf = sizes({ "designsystem/Logo.PNG": 700 * KB, "specs/x/foto.JpEg": 600 * KB });
  const result = findOversized(["designsystem/Logo.PNG", "specs/x/foto.JpEg"], { ...config, sizeOf });
  assert.deepEqual(result.map((item) => item.file), ["designsystem/Logo.PNG", "specs/x/foto.JpEg"]);
});

test("findOversized ignora arquivo que não é imagem", () => {
  const sizeOf = sizes({ "docs/grande.pdf": 9000 * KB, "dados.json": 800 * KB });
  assert.deepEqual(findOversized(["docs/grande.pdf", "dados.json"], { ...config, sizeOf }), []);
});

test("findOversized ignora arquivo inexistente", () => {
  assert.deepEqual(findOversized(["specs/removido.png"], { ...config, sizeOf: sizes({}) }), []);
});

test("findOversized aceita caminho com barra invertida do Windows", () => {
  const file = "frontend\\tests\\visual\\__screenshots__\\a.png";
  const sizeOf = sizes({ [file]: 900 * KB });
  assert.deepEqual(findOversized([file], { ...config, sizeOf }), []);
});

test("a mensagem de falha cita arquivo, tamanho, limite e as alternativas", () => {
  const message = formatFailure([{ file: "specs/0001/print.png", kb: 812 }], 500);
  assert.match(message, /specs\/0001\/print\.png/);
  assert.match(message, /812 KB/);
  assert.match(message, /500 KB/);
  assert.match(message, /PR/);
  assert.match(message, /Figma/);
  assert.match(message, /verification\.md/);
  assert.match(message, /node frontend\/scripts\/optimize-images\.mjs/);
});

test("toRepoPath converte caminho relativo ao diretório atual e absoluto em caminho do repositório", () => {
  const root = ROOT_FIXTURE;
  const cwd = join(root, "frontend");
  assert.equal(toRepoPath("tests/visual/__screenshots__/a.png", { cwd, root }), "frontend/tests/visual/__screenshots__/a.png");
  assert.equal(toRepoPath(join(root, "specs", "x.png"), { cwd, root }), "specs/x.png");
  assert.equal(toRepoPath("specs/x.png", { cwd: root, root }), "specs/x.png");
});

test("isenção vale para caminho passado a partir de uma subpasta", () => {
  const root = ROOT_FIXTURE;
  const file = toRepoPath("tests/visual/__screenshots__/a.png", { cwd: join(root, "frontend"), root });
  const sizeOf = sizes({ [file]: 900 * KB });
  assert.deepEqual(findOversized([file], { ...config, sizeOf }), []);
});

test("opção desconhecida sai com 2 e mensagem; sem argumentos sai com 0", () => {
  const unknown = spawnSync(process.execPath, [SCRIPT, "--todos"], { encoding: "utf8" });
  assert.equal(unknown.status, 2);
  assert.match(unknown.stderr, /opção desconhecida: --todos/);
  const empty = spawnSync(process.execPath, [SCRIPT], { encoding: "utf8" });
  assert.equal(empty.status, 0);
});

// Binários que não são imagem (spec 0074).
const binaries = { maxKb: 1024, extensions: ["mp3", "mp4", "zip", "pdf", "woff2"], exempt: ["docs/manual/**"] };

test("findOversized com a seção de binários aponta áudio, vídeo, pdf e fonte acima do limite (AC01)", () => {
  const files = ["a/trilha.mp3", "b/video.MP4", "c/pacote.zip", "d/doc.pdf", "e/fonte.woff2"];
  const sizeOf = (file) => (file === "e/fonte.woff2" ? 200 * KB : 2048 * KB);
  assert.deepEqual(
    findOversized(files, { ...binaries, sizeOf }).map((item) => item.file),
    ["a/trilha.mp3", "b/video.MP4", "c/pacote.zip", "d/doc.pdf"],
  );
});

test("findOversized com a seção de binários aceita dentro do limite e isenção (AC01)", () => {
  const sizeOf = sizes({ "a.mp3": 1024 * KB, "docs/manual/guia.pdf": 5000 * KB });
  assert.deepEqual(findOversized(["a.mp3", "docs/manual/guia.pdf"], { ...binaries, sizeOf }), []);
});

test("budgetsFrom usa os padrões sem configuração e lê as duas seções (AC01)", () => {
  const defaults = budgetsFrom({});
  assert.deepEqual(defaults.map((budget) => budget.kind), ["images", "binaries"]);
  assert.equal(defaults[1].maxKb, 1024);
  for (const ext of ["mp3", "mp4", "mov", "wav", "zip", "pdf", "ttf", "otf", "woff", "woff2"]) {
    assert.ok(defaults[1].extensions.includes(ext), ext);
  }
  const custom = budgetsFrom({ binaries: { max_kb: 64, extensions: ["bin"], exempt: ["x/**"] } });
  assert.deepEqual(custom[1], { kind: "binaries", maxKb: 64, extensions: ["bin"], exempt: ["x/**"] });
});

test("a mensagem de binários cita arquivo, tamanho, limite e os destinos possíveis (AC01)", () => {
  const message = formatFailure([{ file: "skills/x/trilha.mp3", kb: 2048 }], 1024, "binaries");
  assert.match(message, /skills\/x\/trilha\.mp3: 2048 KB \(limite 1024 KB\)/);
  assert.match(message, /link/i);
  assert.match(message, /anexo/i);
  assert.match(message, /remova|remoção/i);
  assert.doesNotMatch(message, /optimize-images/);
});

test("o script falha com binário acima do limite passado como argumento (AC01)", () => {
  const dir = mkdtempSync(join(tmpdir(), "binaries-"));
  const big = join(dir, "trilha.mp3");
  writeFileSync(big, Buffer.alloc(1100 * KB));
  const small = join(dir, "curta.mp3");
  writeFileSync(small, Buffer.alloc(10 * KB));
  const failed = spawnSync(process.execPath, [SCRIPT, big], { encoding: "utf8" });
  assert.equal(failed.status, 1);
  assert.match(failed.stderr, /trilha\.mp3: 1100 KB/);
  const passed = spawnSync(process.execPath, [SCRIPT, small], { encoding: "utf8" });
  assert.equal(passed.status, 0, passed.stderr);
});

test("o filtro do hook de pre-commit cobre exatamente as extensões de harness.yaml (spec 0074)", () => {
  const config = readFileSync(join(ROOT, ".pre-commit-config.yaml"), "utf8");
  const block = config.slice(config.indexOf("id: image-budget"));
  const filter = new RegExp(block.match(/files: '([^']+)'/)[1].replace("(?i)", ""), "i");
  const extensions = budgetsFrom(loadHarness(ROOT)).flatMap((budget) => budget.extensions);
  for (const ext of extensions) assert.ok(filter.test(`pasta/arquivo.${ext}`), `hook não confere .${ext}`);
  for (const ext of ["md", "json", "py"]) assert.ok(!filter.test(`pasta/arquivo.${ext}`), `hook confere .${ext}`);
});


test("SVG segue o limite e recebe orientação específica", () => {
  const dir = mkdtempSync(join(tmpdir(), "svg-budget-"));
  const big = join(dir, "grande.SVG");
  const small = join(dir, "pequeno.svg");
  writeFileSync(big, `<svg><image href="data:image/png;base64,${"A".repeat(501 * KB)}"/></svg>`);
  writeFileSync(small, "<svg/>");
  const failed = spawnSync(process.execPath, [SCRIPT, big], { encoding: "utf8" });
  assert.equal(failed.status, 1);
  assert.match(failed.stderr, /SVG/);
  assert.doesNotMatch(failed.stderr, /optimize-images/);
  assert.equal(spawnSync(process.execPath, [SCRIPT, small]).status, 0);
  assert.ok(budgetsFrom({})[0].extensions.includes("svg"));
  assert.ok(budgetsFrom(loadHarness(ROOT))[0].extensions.includes("svg"));
});
