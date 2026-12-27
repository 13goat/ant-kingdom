/**
 * Players without a screen: to balance the game, and to check that what the ants learn matters.
 *   npm run evo-bots [-- firstSeed runs]
 */
import { fileURLToPath } from "node:url";
import { Rng } from "../sim/rng.ts";
import { Battle, emptyMemory, MOVES, PAY, type Memory, type Move } from "./battle.ts";
import { FAMILY, FORM_IDS, FORMS, TRIBES, type FormId, type Item, type Tribe, type Tune } from "./data.ts";
import { duelSetup, Field, HZ, QUEEN, type Opinion, type QueenParams } from "./field.ts";
import { add, assemble, evolve, missing, newSave, queenLoot, soldierLoot, type Save } from "./meta.ts";
import { CALLERS, steer, wantsSkill } from "./auto.ts";
import { mutantLoot } from "./mutant.ts";

export { CALLERS, steer };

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

export interface RunOptions { tune?: Tune; caller?: string; fighter?: string; still?: boolean; queen?: QueenParams; opinion?: Opinion; memory?: Memory }
export function run(seed: number, tribe: Tribe, danger: number, form: FormId, o: RunOptions = {}): Field & { duels?: string[] } {
  const f: Field & { duels?: string[] } = new Field(seed, tribe, danger, form, o.opinion, o.queen ?? QUEEN, o.tune);
  const rng = new Rng(seed + 7_000_000);
  const memory = o.memory ?? emptyMemory();
  f.duels = [];
  while (!f.result && f.time < 900) {
    if (f.duel) {
      const what = f.duel;
      const b = duel(duelSetup(f), memory, rng, o.fighter ?? "careful");
      f.duels.push(`${what}:${b.result}:${b.turn}`);
      if (b.result === "win") f.gainAll(what === "soldier" ? soldierLoot(tribe, danger, rng) : what === "mutant" ? mutantLoot(tribe, danger) : queenLoot(tribe, danger, rng));
      if (what === "mutant") f.duels[f.duels.length - 1] += `:${f.foe}`;
      f.afterDuel(b.result === "win", b.you.hp);
      continue;
    }
    if (f.offer.length) f.choose(0);
    if (f.tick % 5 === 0 && !o.still) steer(f);
    if (f.tick % HZ === 0 && CALLERS[o.caller ?? "ready"]!(f)) f.call();
    if (wantsSkill(f)) f.skill();
    f.events.length = 0;
    f.step();
  }
  return f;
}

// -------------------------------------------------------------------- road

// How long is the road to a tier 5 form? Minutes of play: field time, plus about 3 seconds a battle turn.
export const road = (seed: number, tribe: Tribe, most = 400): string => {
  const save: Save = newSave();
  const goals = FAMILY[tribe];
  const when: string[] = [];
  let seconds = 0;
  while (save.runs < most && when.length < 4) {
    save.runs++;
    const level = Math.min(save.open[tribe], FORMS[save.active].tier);
    const f = run(seed * 1000 + save.runs, tribe, level, save.active, { opinion: save.opinions[tribe], memory: save.memory });
    seconds += f.time + (f.duels ?? []).reduce((a, d) => a + 3 * Number(d.split(":")[2]), 0);
    for (const [i, n] of Object.entries(f.found)) add(save.bag, i as Item, n);
    for (const [i, n] of Object.entries(f.fragsFound)) add(save.frags, i as Item, n);
    for (const i of Object.keys(save.frags) as Item[]) while (assemble(save, i));
    if (f.result === "win") save.beat[tribe] = Math.max(save.beat[tribe], level);
    if (f.result === "win" && level === save.open[tribe]) save.open[tribe] = Math.min(5, level + 1);
    for (const g of goals) if (!save.forms.includes(g) && !missing(save, FORMS[g].recipes[0]!) && evolve(save, g, 0)) when.push(`${Math.round(seconds / 60)}m/${save.runs}r`);
  }
  return when.join(",") || "-";
};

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
    console.log(`${name.padEnd(26)} won ${String(won).padStart(3)}/${runs}  lost in wave ${died.join("/")}  seconds ${mid((f) => f.time).toFixed(0)}  cards ${mid((f) => f.cards)}  kills ${mid((f) => f.kills)}  hp left ${(100 * mid((f) => f.hero.hp / f.maxHp)).toFixed(0)}%  soldier ${rate("soldier")}  queen ${rate("queen")}  mutant ${rate("mutant")} met ${fields.filter((f) => f.planned).length}`);
  };
  const all = (danger: number, form: FormId, o: RunOptions = {}): Field[] => seeds.map((s) => run(s, TRIBES[s % 5]!, danger, form, o));
  console.log(`seeds ${from}-${from + runs - 1}, all five maps`);
  for (const c of ["ready", "never", "always"]) row(`sprout L1, ${c}`, all(1, "sprout", { caller: c }));
  row("sprout L1, stands still", all(1, "sprout", { still: true }));
  row("sprout L1, no learning", all(1, "sprout", { queen: { ...QUEEN, learn: 0 } }));
  for (const t of TRIBES) row(`sprout L1 on ${t}`, seeds.map((s) => run(s, t, 1, "sprout")));
  for (const f of FORM_IDS.slice(1)) row(`${f} L${FORMS[f].tier}`, all(FORMS[f].tier, f));

  for (const t of ["tide", "ember"] as const) {
    console.log(`minutes/runs until tier 2,3,4,5 (${t}):`, Array.from({ length: 5 }, (_, i) => road(from + i, t, 1000)).join("  "));
  }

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
