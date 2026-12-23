/**
 * Metal EVO as plain files for GitHub Pages: docs/play/ holds the page, one script and the pictures.
 * No server is needed there, because the game keeps its save in the browser.
 *   npm run evo-site
 */
import { build } from "esbuild";
import { copyFileSync, mkdirSync, readdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const here = (p: string): string => fileURLToPath(new URL(p, import.meta.url));
const out = here("../../docs/play/");

rmSync(out, { recursive: true, force: true });
mkdirSync(`${out}evo`, { recursive: true });
await build({ entryPoints: [here("main.ts")], bundle: true, format: "esm", minify: true, outfile: `${out}evo.js` });
const page = readFileSync(here("index.html"), "utf8");
if (/(url\(|src=")\//.test(page)) throw new Error("index.html asks for a file from the root of the site: Pages serves it under /ant-kingdom/");
writeFileSync(`${out}index.html`, page);
let n = 0;
for (const f of readdirSync(here("art"))) {
  if (!f.endsWith(".webp")) continue;
  copyFileSync(here(`art/${f}`), `${out}evo/${f}`);
  n++;
}
console.log(`docs/play: index.html, evo.js and ${n} pictures`);
