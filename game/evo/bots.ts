/**
 * Players without a screen: to balance the game, and to check that what the ants learn matters.
 *   npm run evo-bots [-- firstSeed runs]
 */
import { fileURLToPath } from "node:url";
import { Rng } from "../sim/rng.ts";
import { Battle, emptyMemory, MOVES, PAY, type Memory, type Move } from "./battle.ts";
import { FORM_IDS, FORMS, TRIBES, type FormId, type Tribe } from "./data.ts";
import { duelSetup, Field, HZ, QUEEN, RULES, type Opinion, type QueenParams } from "./field.ts";
import { add, evolve, missing, newSave, queenLoot, soldierLoot, type Save } from "./meta.ts";

// -------------------------------------------------------------------- battle

export type Fighter = (b: Battle, rng: Rng, last: Move | null) => Move;
const answer = (sign: Move): Move => MOVES.reduce((a, m) => (PAY[m][sign] - PAY[sign][m] > PAY[a][sign] - PAY[sign][a] ? m : a));
const allowed = (b: Battle, m: Move, rng: Rng): Move => (b.can(m) ? m : (["attack", "guard"] as const)[rng.int(2)]!);
export const FIGHTERS: Record<string, Fighter> = {
  /** Always believes the body language: a clear habit. */
  trusting: (b, rng) => allowed(b, answer(b.sign), rng),
  /** Believes it mostly, and is hard to read. */
  careful: (b, rng) => (rng.next() < 0.6 ? allowed(b, answer(b.sign), rng) : allowed(b, MOVES[rng.int(3)]!, rng)),
  random: (b, rng) => allowed(b, MOVES[rng.int(3)]!, rng),
  attacker: () => "attack",
};
export function duel(setup: ConstructorParameters<typeof Battle>[0], memory: Memory, rng: Rng, fighter: string): Battle {
  const b = new Battle(setup, memory, rng);
  let last: Move | null = null;
  for (let i = 0; i < 300 && !b.result; i++) {
    last = FIGHTERS[fighter]!(b, rng, last);
    b.play(last);
  }
  return b;
}

// -------------------------------------------------------------------- field

export const CALLERS: Record<string, (f: Field) => boolean> = {
  never: () => false,
  always: () => true,
  ready: (f) => f.left < 5 && f.hero.hp > f.maxHp * 0.6,
};

/** Keep ants at arm's length, leave acid, pick things up. */
export function steer(f: Field): void {
  const h = f.hero;
  const reach = Math.min(f.reach, 300);
  let best = -1e9;
  let way: [number, number] = [0, 0];
  for (let i = 0; i <= 16; i++) {
    const [dx, dy] = i === 16 ? [0, 0] : [Math.cos((i * Math.PI) / 8), Math.sin((i * Math.PI) / 8)];
    const [x, y] = [h.x + dx * 75, h.y + dy * 75];
    if (!f.open(x, y) || !f.open(h.x + dx * 35, h.y + dy * 35)) continue;
    let score = i === 16 ? -0.2 : 0;
    let nearest = 1e9;
    for (const a of f.ants) {
      const d = Math.hypot(a.x - x, a.y - y);
      if (a.carrier) {
        if (a.found || d < 600) score -= d / 250;
        continue;
      }
      nearest = Math.min(nearest, d);
      const danger = a.kind === "spitter" ? 0 : RULES.ants[a.kind].size + RULES.hero.size + 45;
      if (d < danger) score -= ((danger - d) / 20) * (a.kind === "brute" ? 2 : 1);
    }
    if (nearest < 1e9) score -= Math.max(0, nearest - reach * 0.85) / 60;
    for (const s of f.acid) if (Math.hypot(s.tx - x, s.ty - y) < 85) score -= 3;
    for (const l of f.loot) {
      const d = Math.hypot(l.x - x, l.y - y);
      if (d < 400) score += (l.item ? 2 : 0.6) / (1 + d / 60);
    }
    score -= (Math.hypot(x - 836, y - 500) / 836) * 0.8;
    if (score > best) [best, way] = [score, [dx, dy]];
  }
  f.walk(...way);
}

export interface RunOptions { caller?: string; fighter?: string; still?: boolean; queen?: QueenParams; opinion?: Opinion; memory?: Memory }
export function run(seed: number, tribe: Tribe, danger: number, form: FormId, o: RunOptions = {}): Field & { duels?: string[] } {
  const f: Field & { duels?: string[] } = new Field(seed, tribe, danger, form, o.opinion, o.queen ?? QUEEN);
  const rng = new Rng(seed + 7_000_000);
  const memory = o.memory ?? emptyMemory();
  f.duels = [];
  while (!f.result && f.time < 900) {
    if (f.duel) {
      const what = f.duel;
      const b = duel(duelSetup(f), memory, rng, o.fighter ?? "careful");
      f.duels.push(`${what}:${b.result}:${b.turn}`);
      if (b.result === "win") for (const i of what === "soldier" ? [soldierLoot(tribe, rng)] : queenLoot(tribe, danger, rng)) f.gain(i);
      f.afterDuel(b.result === "win", b.you.hp);
      continue;
    }
    if (f.offer.length) f.choose(0);
    if (f.tick % 5 === 0 && !o.still) steer(f);
    if (f.tick % HZ === 0 && CALLERS[o.caller ?? "ready"]!(f)) f.call();
    if (f.canSkill && f.ants.filter((a) => Math.hypot(a.x - f.hero.x, a.y - f.hero.y) < 230).length >= 3) f.skill();
    f.events.length = 0;
    f.step();
  }
  return f;
}

// -------------------------------------------------------------------- report

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const from = Number(process.argv[2] ?? 1001);
  const runs = Number(process.argv[3] ?? 40);
  const seeds = Array.from({ length: runs }, (_, i) => from + i);
  const row = (name: string, fields: Field[]): void => {
    const mid = (get: (f: Field) => number): number => fields.map(get).sort((a, b) => a - b)[fields.length >> 1]!;
    const won = fields.filter((f) => f.result === "win").length;
    const died = [1, 2, 3].map((w) => fields.filter((f) => f.result === "loss" && f.wave === w).length);
    const ds = fields.flatMap((f) => (f as { duels?: string[] }).duels ?? []);
    const rate = (w: string): string => `${ds.filter((d) => d.startsWith(`${w}:win`)).length}/${ds.filter((d) => d.startsWith(w)).length}`;
    console.log(`${name.padEnd(26)} won ${String(won).padStart(3)}/${runs}  lost in wave ${died.join("/")}  seconds ${mid((f) => f.time).toFixed(0)}  cards ${mid((f) => f.cards)}  kills ${mid((f) => f.kills)}  hp left ${(100 * mid((f) => f.hero.hp / f.maxHp)).toFixed(0)}%  soldier ${rate("soldier")}  queen ${rate("queen")}`);
  };
  const all = (danger: number, form: FormId, o: RunOptions = {}): Field[] => seeds.map((s) => run(s, TRIBES[s % 5]!, danger, form, o));
  console.log(`seeds ${from}-${from + runs - 1}, all five maps`);
  for (const c of ["ready", "never", "always"]) row(`sprout L1, ${c}`, all(1, "sprout", { caller: c }));
  row("sprout L1, stands still", all(1, "sprout", { still: true }));
  row("sprout L1, no learning", all(1, "sprout", { queen: { ...QUEEN, learn: 0 } }));
  for (const t of TRIBES) row(`sprout L1 on ${t}`, seeds.map((s) => run(s, t, 1, "sprout")));
  for (const f of FORM_IDS.slice(1)) row(`${f} L${FORMS[f].tier}`, all(FORMS[f].tier, f));

  // How long is the road to a tier 5 form?
  const road = (seed: number): string => {
    const save: Save = newSave();
    const rng = new Rng(seed);
    const goals: FormId[] = ["finbit", "torpent", "razortide", "abysscoil"];
    const when: number[] = [];
    while (save.runs < 60 && when.length < 4) {
      save.runs++;
      const level = Math.min(save.open.tide, FORMS[save.active].tier);
      const f = run(seed * 1000 + save.runs, "tide", level, save.active, { opinion: save.opinions.tide, memory: save.memory });
      for (const [i, n] of Object.entries(f.found)) add(save.bag, i as keyof typeof f.found, n);
      if (f.result === "win" && level === save.open.tide) save.open.tide = Math.min(5, level + 1);
      for (const g of goals) if (!save.forms.includes(g) && !missing(save, FORMS[g].recipes[0]!) && evolve(save, g, 0)) when.push(save.runs);
      rng.next();
    }
    return when.join(",");
  };
  console.log("runs until tier 2,3,4,5 (tide):", Array.from({ length: 10 }, (_, i) => road(from + i)).join("  "));

  // Does the memory of the ants matter in battle?
  for (const fighter of Object.keys(FIGHTERS)) {
    for (const sharp of [0, 4]) {
      const memory = emptyMemory();
      const rng = new Rng(from);
      let won = 0;
      for (let i = 0; i < 400; i++) won += Number(duel({ you: { hp: 110, max: 110, power: 20 }, ant: { hp: 110, power: 20 }, sharp }, memory, rng, fighter).result === "win");
      console.log(`battle, ${fighter.padEnd(9)} against ${sharp ? "a learning ant" : "a random ant  "}: won ${(won / 4).toFixed(0)}%`);
    }
  }
}
