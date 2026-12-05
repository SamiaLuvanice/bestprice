// Testes do verificador de peso de imagens (spec 0071): node --test .agents/scripts/
import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import { join, parse } from "node:path";
import { test } from "node:test";
import { fileURLToPath } from "node:url";
import { findOversized, formatFailure, toRepoPath } from "./image-budget.mjs";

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
