/**
 * Copies the numbers of the owner's two design plans into evo/config/, so the game and the plans agree.
 * The plans are pages in docs/GameConcept; each keeps its config in a `const cfg = {...}` script.
 *   npm run evo-plans
 */
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";

const DIR = "../../docs/GameConcept/3Metal-EVO-Battle-Sprites/Metal-EVO-V9-Items/";
export const PLANS = { crafting: "Metal-EVO-Crafting-Plan.html", utility: "Metal-EVO-Utility-Item-Plan.html" } as const;

/** The config object written in a plan page. */
export function readPlan(name: keyof typeof PLANS): unknown {
  const page = readFileSync(new URL(DIR + PLANS[name], import.meta.url), "utf8");
  const at = page.indexOf("const cfg=");
  if (at < 0) throw new Error(`${PLANS[name]} has no "const cfg="`);
  // The object ends where its braces balance; strings may hold braces, so they are skipped.
  let depth = 0;
  let quoted = false;
  for (let i = at + 10; i < page.length; i++) {
    const c = page[i];
    if (quoted) {
      if (c === "\\") i++;
      else if (c === '"') quoted = false;
    } else if (c === '"') quoted = true;
    else if (c === "{") depth++;
    else if (c === "}" && --depth === 0) return JSON.parse(page.slice(at + 10, i + 1));
  }
  throw new Error(`${PLANS[name]}: the config never closes`);
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const out = fileURLToPath(new URL("config/", import.meta.url));
  mkdirSync(out, { recursive: true });
  for (const name of Object.keys(PLANS) as (keyof typeof PLANS)[]) {
    writeFileSync(`${out}${name}.json`, `${JSON.stringify(readPlan(name), null, 1)}\n`);
    console.log(`evo/config/${name}.json from ${PLANS[name]}`);
  }
}
