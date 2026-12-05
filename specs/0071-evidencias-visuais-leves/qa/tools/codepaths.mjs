import { execFileSync } from "node:child_process";
import { readFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";
const root = process.argv[2];
const files = execFileSync("git", ["ls-files", "-z", "*.md"], { cwd: root, encoding: "utf8", maxBuffer: 1 << 28 }).split("\0").filter(Boolean);
let total = 0; const broken = [];
for (const f of files) {
  const text = readFileSync(join(root, f), "utf8");
  for (const m of text.matchAll(/`([^`\s]+\.(?:png|jpe?g|webp|gif))`/gi)) {
    const t = m[1]; if (/[*<>{}$]/.test(t) || /^https?:/.test(t)) continue;
    total++;
    if (!existsSync(join(root, t)) && !existsSync(join(root, dirname(f), t))) broken.push(`${f}\t${t}`);
  }
}
console.log(`backtick_image_paths=${total} unresolved=${broken.length}`);
for (const b of broken.sort()) console.log(b);
