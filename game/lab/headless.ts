/**
 * Matches without a screen. This is the door the Python lab will use (ADR 0031).
 *
 *   npm run bots                            every bot on 12 maps, as tables
 *   ... | npx tsx lab/headless.ts --jsonl   one job per line on stdin, one result per line on stdout
 *       job: {"seed": 1, "bot": "steady", "queen": {...}}    ("queen" may be left out)
 */
import { readFileSync } from "node:fs";
import { createInterface } from "node:readline";
import type { QueenParams } from "../sim/config.ts";
import { Game } from "../sim/game.ts";
import { ANTS } from "../sim/types.ts";
import { BOTS } from "./bots.ts";

export const QUEEN_RULES = JSON.parse(
  readFileSync(new URL("../config/queen-rules.json", import.meta.url), "utf8"),
) as QueenParams;

export function match(seed: number, botName: string, queen: QueenParams = QUEEN_RULES) {
  const make = BOTS[botName];
  if (!make) throw new Error(`unknown bot "${botName}": use ${Object.keys(BOTS).join(", ")}`);
  const g = new Game(seed, queen, 1);
  const bot = make();
  let peakAnts = 0;
  let peakPop = 0;
  while (!g.result) {
    g.clearEvents();
    g.step();
    bot(g, 1);
    if (g.tick % 100 === 0) {
      peakAnts = Math.max(peakAnts, g.ownUnits(ANTS).length - 1);
      peakPop = Math.max(peakPop, g.population(1));
    }
  }
  return {
    seed, bot: botName, result: g.result, ticks: g.tick, queenHp: Math.max(0, Math.round(g.queen.hp)),
    raids: g.raids, peakAnts, peakPop,
    level: g.player(1).level, hall: g.player(1).base.hall, ...g.player(1).stats, hash: g.hash(),
  };
}

if (process.argv.includes("--jsonl")) {
  for await (const line of createInterface({ input: process.stdin })) {
    if (!line.trim()) continue;
    const job = JSON.parse(line) as { seed: number; bot: string; queen?: QueenParams };
    console.log(JSON.stringify(match(job.seed, job.bot, job.queen)));
  }
} else if (process.argv[1]?.endsWith("headless.ts")) {
  const only = process.argv[2];
  for (const bot of only ? [only] : Object.keys(BOTS)) {
    const t0 = performance.now();
    const rows = Array.from({ length: 12 }, (_, i) => match(1001 + i, bot));
    const secs = (performance.now() - t0) / 1000;
    console.table(
      rows.map(({ hash: _h, bot: _b, ticks, ...r }) => ({ minutes: +(ticks / 600).toFixed(1), ...r })),
    );
    const wins = rows.filter((r) => r.result === "win").length;
    const ticks = rows.reduce((n, r) => n + r.ticks, 0);
    console.log(`${bot}: ${wins}/12 won, ${Math.round(ticks / secs)} ticks/s\n`);
  }
}
