import { execFileSync } from "node:child_process";
import { readFileSync, existsSync } from "node:fs";
import { dirname, join, posix } from "node:path";
const root = process.argv[2];
const files = execFileSync("git", ["ls-files", "-z", "*.md"], { cwd: root, encoding: "utf8", maxBuffer: 1 << 28 }).split("\0").filter(Boolean);
const IMG = /\.(png|jpe?g|webp|gif|svg)$/i;
const pats = [
  { kind: "md-image", re: /!\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)/g, needExt: false },
  { kind: "md-link", re: /(?<!!)\[[^\]]*\]\(\s*<?([^)\s>]+)>?(?:\s+"[^"]*")?\s*\)/g, needExt: true },
  { kind: "img-src", re: /<img\b[^>]*\bsrc\s*=\s*["']([^"']+)["']/gi, needExt: false },
  { kind: "ref-def", re: /^\s*\[[^\]]+\]:\s*<?(\S+?)>?(?:\s|$)/gm, needExt: true },
];
let total = 0; const broken = []; const external = { count: 0 };
for (const f of files) {
  const text = readFileSync(join(root, f), "utf8");
  for (const { kind, re, needExt } of pats) {
    for (const m of text.matchAll(re)) {
      let target = m[1].trim();
      if (/^(https?:|data:|mailto:|#)/i.test(target)) { if (!needExt || IMG.test(target.split(/[?#]/)[0])) external.count++; continue; }
      target = target.split(/[?#]/)[0];
      if (needExt && !IMG.test(target)) continue;
      if (!needExt && !IMG.test(target) && !/\.[a-z0-9]+$/i.test(target)) { /* image link without ext */ }
      let dec; try { dec = decodeURIComponent(target); } catch { dec = target; }
      const resolved = dec.startsWith("/") ? join(root, dec) : join(root, dirname(f), dec);
      total++;
      if (!existsSync(resolved)) broken.push(`${f}\t${kind}\t${m[1].trim()}`);
    }
  }
}
console.log(`markdown_files=${files.length} local_image_links=${total} external_image_links=${external.count} broken=${broken.length}`);
for (const b of broken.sort()) console.log(b);
