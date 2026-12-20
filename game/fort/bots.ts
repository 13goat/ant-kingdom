/**
 * Bots that answer one question: does the "call the ants" button matter?
 *   npm run fort-bots [-- firstSeed lastSeed]
 * All of them walk and pick cards in the same way; they differ only in when they call.
 */
import { fileURLToPath } from "node:url";
import { Fort, HZ, QUEEN, RULES, type QueenParams } from "./sim.ts";

export const CALLERS: Record<string, (f: Fort) => boolean> = {
  never: () => false,
  always: () => true,
  // Calls when the field is nearly empty and the robot is healthy.
  ready: (f) => f.ants.length < 4 && !f.waves.length && f.robot.hp > f.maxHp * 0.6,
};

/** Walk away from close ants and flying acid, towards things to pick up, and stay off the edge. */
export function steer(f: Fort): void {
  const r = f.robot;
  let [x, y] = [0, 0];
  const add = (tx: number, ty: number, k: number): void => {
    const d = Math.hypot(tx - r.x, ty - r.y) || 1;
    x += ((tx - r.x) / d) * k;
    y += ((ty - r.y) / d) * k;
  };
  for (const a of f.ants) {
    const d = Math.hypot(a.x - r.x, a.y - r.y);
    if (a.kind !== "spitter" && d < 4.5) add(a.x, a.y, (-RULES.ants[a.kind].cost * 1.2) / Math.max(0.7, d - 1));
  }
  for (const s of f.acid) if (Math.hypot(s.tx - r.x, s.ty - r.y) < 1.5) add(s.tx + 0.01, s.ty, -2);
  let best = null;
  let score = 0;
  for (const i of f.items) {
    const s = (i.kit ? (r.hp < f.maxHp * 0.7 ? 8 : 0) : i.value) / (1 + Math.hypot(i.x - r.x, i.y - r.y));
    if (s > score) { score = s; best = i; }
  }
  if (best) add(best.x, best.y, 2);
  else add(0, 0, 0.3);
  const edge = Math.hypot(r.x, r.y) - (RULES.field - 6);
  if (edge > 0) add(0, 0, edge);
  f.walk(x * 3, y * 3);
}

export function play(seed: number, caller: string, queen: QueenParams = QUEEN, still = false): Fort {
  const f = new Fort(seed, queen);
  const call = CALLERS[caller]!;
  while (!f.over && f.time < 1800) {
    // Cards: the first one offered, which is a random one.
    if (f.offer.length) f.choose(0);
    if (f.tick % 6 === 0 && !still) steer(f); // a person reacts about this fast
    if (f.tick % HZ === 0 && call(f)) f.call();
    f.events.length = 0;
    f.step();
  }
  return f;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const from = Number(process.argv[2] ?? 1001);
  const to = Number(process.argv[3] ?? from + 39);
  const row = (name: string, caller: string, queen = QUEEN, still = false): void => {
    const runs: Fort[] = [];
    for (let s = from; s <= to; s++) runs.push(play(s, caller, queen, still));
    const q = (get: (f: Fort) => number, p: number): number => runs.map(get).sort((a, b) => a - b)[Math.floor(p * (runs.length - 1))]!;
    const t = (p: number): string => q((f) => f.time, p).toFixed(0).padStart(5);
    const mean = runs.reduce((a, f) => a + f.time, 0) / runs.length;
    console.log(`${name.padEnd(24)} seconds: median ${t(0.5)}  p10 ${t(0.1)}  p90 ${t(0.9)}  mean ${mean.toFixed(0).padStart(5)} | median cards ${q((f) => f.cards, 0.5)}, kills ${q((f) => f.kills, 0.5)}, calls ${q((f) => f.called, 0.5)}`);
  };
  console.log(`seeds ${from}-${to}`);
  row("ready", "ready");
  row("never calls", "never");
  row("always calls", "always");
  row("ready, stands still", "ready", QUEEN, true);
  row("ready, queen not learning", "ready", { ...QUEEN, learn: 0 });
}
