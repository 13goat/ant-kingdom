/**
 * The field: three waves of worker ants on one screen, then the queen. All the rules, no drawing, no clock:
 * the same seed and input replay exactly. The player walks, calls the next ants early, and has one skill.
 */
import { Rng } from "../sim/rng.ts";
import { DANGER, MUTANT_CLASS, MUTANTS, mutantBattle, type MutantKind } from "./mutant.ts";
import { edge, FORMS, FRAGMENTS, guarded, levelPower, noTune, stats, table, TRIBE, tuned, type Bag, type Tune, type FormId, type Item, type Stats, type Table, type Tribe } from "./data.ts";
import { utility, utilityLoot } from "./utility.ts";

export const HZ = 30;
const DT = 1 / HZ;

export type Kind = "runner" | "brute" | "spitter";
export const KINDS: readonly Kind[] = ["runner", "brute", "spitter"];
export type Tactic = "rush" | "flank" | "surround";
export const TACTICS: readonly Tactic[] = ["rush", "flank", "surround"];

/** Sizes and distances are pixels of the 1672 x 941 picture; positions are where the feet are. */
export const RULES = {
  edge: { left: 130, right: 1542, top: 165, bottom: 857 },
  hero: { size: 42, pickup: 120, safeAfterDuel: 2.5, healAfterDuel: 0.25 },
  ants: {
    runner: { cost: 1, hp: 14, speed: 205, damage: 3, reach: 16, every: 0.8, size: 26 },
    brute: { cost: 5, hp: 85, speed: 95, damage: 12, reach: 20, every: 1.4, size: 46 },
    spitter: { cost: 2.5, hp: 24, speed: 120, damage: 7, reach: 300, every: 2.5, size: 30 },
  },
  acid: { speed: 300, radius: 48 },
  waves: [[6, 7, 8], [10, 11, 13], [13, 15, 18]] as const, // strength of each squad
  squadGap: 13, // seconds until the next squad of a wave comes by itself
  calm: 12, // seconds of rest before a wave comes by itself
  callGap: 2.5,
  bonus: 1.5, // what called ants are worth
  card: { first: 7, step: 4 },
  kit: { chance: 0.2, heal: 0.25 }, // from brutes
  // The crafting plan, per worker: a seed 5%, a signature fragment 15%, a weapon fragment 5% (tier 4 and 5 tables).
  drop: { seed: 0.05, signature: 0.15, weapon: 0.05 },
  carrier: { chance: 0.03, hits: 3, speed: 300, tired: 0.6, sight: 270, stay: 15 }, // it slows down as it flees
} as const;

/** How a queen learns. The lab may tune this, never RULES. */
export interface QueenParams { learn: number; memory: number; floor: number }
export const QUEEN: QueenParams = { learn: 1.8, memory: 0.6, floor: 0.1 };
/** What a queen thinks of each kind and each tactic: 1 is average. */
export interface Opinion { kinds: Record<Kind, number>; tactics: Record<Tactic, number> }
export const newOpinion = (): Opinion => ({ kinds: { runner: 1, brute: 1, spitter: 1 }, tactics: { rush: 1, flank: 1, surround: 1 } });

export const CARDS = ["power", "rapid", "reach", "rocket", "flame", "arc", "drone", "armor", "repair", "legs"] as const;
export type Card = (typeof CARDS)[number];
export const CARD_MAX = 5;
export type Offer = Card | "fix";

export interface Ant {
  id: number; kind: Kind; squad: number; called: boolean; carrier: boolean;
  x: number; y: number; px: number; py: number; face: number;
  hp: number; max: number; wait: number; slow: number;
  found: number; safe: number; // carriers only: when it noticed the player; when it can be hit again
}
export interface Acid { x: number; y: number; px: number; py: number; tx: number; ty: number; damage: number; squad: number }
export interface Loot { x: number; y: number; gem: number; kit: boolean; item: Item | null; frag?: boolean; rich: boolean; pulled: boolean }
export interface Shell { x: number; y: number; at: number; r: number; damage: number }
export interface Pool { x: number; y: number; r: number; until: number; dps: number }
/** The Danger Event: a mutant ant that chases the robot for a while (mutant.ts). */
export interface Mutant { kind: MutantKind; x: number; y: number; px: number; py: number; face: number; until: number; turn: number; dx: number; dy: number; rush: number }
export interface Squad { n: number; wave: number; called: boolean; left: Kind[]; doors: number[]; next: number; main: Kind; tactic: Tactic; learned: boolean }
interface Tally { budget: number; cost: Record<Kind, number>; hurt: Record<Kind, number>; alive: number; tactic: Tactic }

export type Event =
  | { t: "swing"; x: number; y: number; a: number; r: number; wide: number }
  | { t: "lob"; x: number; y: number; x2: number; y2: number; s: number }
  | { t: "boom"; x: number; y: number; r: number }
  | { t: "zap"; path: number[] }
  | { t: "hit"; x: number; y: number; n: number }
  | { t: "kill"; x: number; y: number; kind: Kind }
  | { t: "hurt"; n: number } | { t: "splash"; x: number; y: number }
  | { t: "pick"; what: "gem" | "kit" } | { t: "item"; item: Item; n: number; frag: boolean } | { t: "use"; item: Item }
  | { t: "squad"; squad: Squad } | { t: "skill"; x: number; y: number; delay: number } | { t: "wave"; wave: number } | { t: "clear"; wave: number }
  | { t: "carrier" | "found" | "escaped" | "caught" | "offer" | "card" | "duel" | "end" | "mutant" | "gone" };

const perKind = (): Record<Kind, number> => ({ runner: 0, brute: 0, spitter: 0 });
const CELL = 38;
const COLS = 45;
const ROWS = 26;

export class Field {
  readonly rng: Rng;
  readonly stats: Stats;
  tick = 0;
  result: "win" | "loss" | null = null;
  /** A soldier ambush or the queen is waiting: the field stands still until afterDuel(). */
  duel: "soldier" | "queen" | "mutant" | null = null;
  /** The mutant chasing now, and the one this run will send (planned at the start, from its own dice). */
  mutant: Mutant | null = null;
  readonly planned: { wave: number; delay: number; kind: MutantKind } | null;
  /** The mutant of the battle now being fought. */
  foe: MutantKind | null = null;
  private waveStart = 0;
  hero = { x: 836, y: 490, px: 836, py: 490, dx: 0, dy: 0, face: 1, hp: 0, safe: 0, shield: 0, swing: -9, hurt: -9 };
  level = Object.fromEntries(CARDS.map((c) => [c, 0])) as Record<Card, number>;
  ants: Ant[] = [];
  acid: Acid[] = [];
  loot: Loot[] = [];
  shells: Shell[] = [];
  pools: Pool[] = [];
  squads: Squad[] = []; // still coming in
  doors: { x: number; y: number }[];
  offer: Offer[] = []; // while this is not empty, the game waits for a choice
  wave = 0; // 1 to 3 while fighting
  squadsSent = 0; // of this wave
  resting = true;
  nextOwn: number = RULES.calm;
  nextCall = 0;
  nextSkill = 0;
  gems = 0;
  cards = 0;
  kills = 0;
  found: Bag = {}; // whole items found in this run
  fragsFound: Bag = {};
  /** Utility effects that are running: until when. */
  boostUntil = -1;
  radarUntil = -1;
  /** What this map gives at this level (data.ts table()). */
  readonly prizes: Table;
  events: Event[] = [];
  private dash = { until: 0, x: 0, y: 0, hit: new Set<number>() };
  private tallies = new Map<number, Tally>();
  private squadCount = 0;
  private ids = 1;
  private usual = 0.1; // average harm a squad does for its strength
  private cool = { hit: 0.5, rocket: 0, flame: 0, arc: 0, drone: 0 };
  private flow = new Int16Array(COLS * ROWS);

  constructor(
    readonly seed: number,
    readonly tribe: Tribe,
    readonly danger: number, // level of the map, 1 to 5
    readonly form: FormId,
    /** Changed while playing: it is what she takes into the next run. */
    readonly opinion: Opinion = newOpinion(),
    readonly queen: QueenParams = QUEEN,
    /** The player's tune-up of this form. */
    readonly tune: Tune = noTune(),
  ) {
    this.rng = new Rng(seed);
    this.prizes = table(tribe, danger);
    this.stats = tuned(stats(form), tune);
    this.hero.hp = this.stats.hp;
    const { left, right, top, bottom } = RULES.edge;
    this.doors = [[836, top + 8], [right - 8, 500], [836, bottom - 8], [left + 8, 500]].map(([x, y]) => {
      for (let d = 0; ; d += 20) for (const s of [1, -1]) if (this.open(x! + d * s, y!)) return { x: x! + d * s, y: y! };
    });
    // Start in the open, as near the middle as possible.
    for (let d = 0; !this.open(this.hero.x, this.hero.y); d += 10) this.hero.y = 490 + (d % 20 ? d : -d);
    this.hero.px = this.hero.x;
    this.hero.py = this.hero.y;
    // Its own dice, so that a run without a mutant plays exactly as before.
    this.rng2 = new Rng(seed * 17 + 0x6d61);
    const dice = new Rng(seed * 31 + 0x6d75);
    const tier = FORMS[form].tier;
    if (tier >= DANGER.minTier && dice.next() < DANGER.chance) {
      const kinds = MUTANTS.filter((k) => k !== "mad" || tier >= DANGER.madTier);
      this.planned = { wave: 2 + dice.int(2), delay: DANGER.delay[0] + dice.next() * (DANGER.delay[1] - DANGER.delay[0]), kind: kinds[dice.int(kinds.length)]! };
    } else this.planned = null;
  }

  get time(): number { return this.tick / HZ; }
  get maxHp(): number { return Math.round(this.stats.hp * (1 + 0.22 * this.level.armor)); }
  get damage(): number { return this.stats.damage * (1 + 0.3 * this.level.power) * edge(FORMS[this.form].tribe, this.tribe); }
  get reach(): number { return this.stats.reach * (1 + 0.1 * this.level.reach); }
  get pickup(): number { return RULES.hero.pickup + 35 * this.level.reach; }
  get flameRadius(): number { return this.level.flame ? 95 + 12 * this.level.flame : 0; }
  get cardPrice(): number { return RULES.card.first + RULES.card.step * this.cards; }
  get busy(): boolean { return !!this.result || !!this.duel || this.offer.length > 0; }
  /** Ants that the player must still beat in this wave. Carriers do not count: they may be let go. */
  get left(): number { return this.ants.filter((a) => !a.carrier).length + this.squads.reduce((a, s) => a + s.left.length, 0); }
  get canCall(): boolean { return !this.busy && this.time >= this.nextCall && (this.resting || this.squadsSent < 3); }
  get canSkill(): boolean { return !this.busy && this.time >= this.nextSkill; }
  get carrier(): Ant | undefined { return this.ants.find((a) => a.carrier); }

  /** May feet stand here? */
  open(x: number, y: number): boolean {
    const e = RULES.edge;
    return x > e.left && x < e.right && y > e.top && y < e.bottom &&
      !TRIBE[this.tribe].blocks.some(([bx, by, w, h]) => Math.abs(x - bx) < w && Math.abs(y - by) < h);
  }
  drone(i: number): { x: number; y: number } {
    const a = this.time * 2.6 + (i * Math.PI * 2) / this.level.drone;
    return { x: this.hero.x + Math.cos(a) * 135, y: this.hero.y + Math.sin(a) * 100 };
  }

  // ------------------------------------------------------------ what a player can do

  walk(x: number, y: number): void {
    const d = Math.hypot(x, y);
    const k = Number.isFinite(d) && d > 0 ? 1 / Math.max(1, d) : 0;
    this.hero.dx = k && x * k;
    this.hero.dy = k && y * k;
  }

  call(): boolean {
    if (!this.canCall) return false;
    this.nextCall = this.time + RULES.callGap;
    this.send(true);
    return true;
  }

  choose(i: number): boolean {
    const card = this.offer[i];
    if (!card) return false;
    const before = this.maxHp;
    this.offer = [];
    if (card === "fix") this.hero.hp = this.maxHp;
    else this.level[card]++;
    this.hero.hp += this.maxHp - before;
    this.events.push({ t: "card" });
    return true;
  }

  skill(): boolean {
    if (!this.canSkill) return false;
    const { hero: h, ants } = this;
    const tier = FORMS[this.form].tier;
    this.nextSkill = this.time + this.stats.skill;
    const near = ants.filter((a) => a.hp > 0).sort((a, b) => this.far(a) - this.far(b));
    // Where the picture of the skill goes: on the hero, on the first ant hit, or where the shell lands.
    const line = FORMS[this.form].line;
    const aim = line === "artillery" ? near[Math.floor(Math.min(near.length, 8) / 2)] : line === "assault" ? near[0] : undefined;
    const target = aim ?? (line === "artillery" || line === "assault" ? { x: h.x + h.face * 200, y: h.y } : h);
    this.events.push({ t: "skill", x: target.x, y: target.y, delay: line === "artillery" ? 0.45 : 0 });
    const blast = (x: number, y: number, r: number, n: number, delay = 0): void => {
      this.shells.push({ x, y, at: this.time + delay, r, damage: this.damage * n });
    };
    switch (FORMS[this.form].line) {
      case "origin":
        this.events.push({ t: "boom", x: h.x, y: h.y, r: 240 });
        for (const a of near) {
          if (this.far(a) >= 240) continue;
          this.strike(a, this.damage * 1.5); // first the hit, then the push out of range
          this.push(a, 170);
        }
        break;
      case "assault":
        for (let i = 0; i < 4 + tier; i++) {
          const a = near[i % Math.max(1, Math.min(near.length, 4 + tier))];
          if (!a) break;
          this.events.push({ t: "lob", x: h.x, y: h.y, x2: a.x, y2: a.y, s: 0.3 + i * 0.07 });
          blast(a.x, a.y, 80, 2, 0.3 + i * 0.07);
        }
        break;
      case "speed": {
        const still = !h.dx && !h.dy;
        this.dash = { until: this.time + 0.32, x: still ? h.face : h.dx, y: still ? 0 : h.dy, hit: new Set() };
        h.safe = Math.max(h.safe, this.time + 0.6);
        break;
      }
      case "artillery": {
        const a = near[Math.floor(Math.min(near.length, 8) / 2)] ?? { x: h.x + h.face * 200, y: h.y };
        this.events.push({ t: "lob", x: h.x, y: h.y, x2: a.x, y2: a.y, s: 0.45 });
        blast(a.x, a.y, 170 + tier * 10, 3, 0.45);
        this.pools.push({ x: a.x, y: a.y, r: 130 + tier * 8, until: this.time + 4, dps: this.damage });
        break;
      }
      case "defense":
        h.shield = this.time + 3 + tier * 0.3;
        break;
      case "tactical":
        for (const a of near) if (!a.carrier && this.far(a) < 400) this.push(a, -(this.far(a) - 95));
        blast(h.x, h.y, 190, 2, 0.15);
    }
    return true;
  }

  /** Back from a battle, with the health that is left. */
  afterDuel(won: boolean, hp: number): void {
    const was = this.duel;
    if (!was) return;
    this.duel = null;
    this.foe = null;
    const lost = was === "mutant" ? Math.max(1, Math.round(this.maxHp * DANGER.lostHp)) : 0; // a mutant costs health, not the run
    this.hero.hp = Math.min(this.maxHp, won ? hp + this.maxHp * RULES.hero.healAfterDuel : lost);
    this.hero.safe = this.time + RULES.hero.safeAfterDuel;
    if (!won && was !== "mutant") this.finish("loss");
    else if (was === "queen") this.finish("win");
  }

  gain(item: Item, n = 1, frag = false): void {
    if ((FRAGMENTS[item] ?? 1) <= 1) frag = false; // a part made of one fragment is simply the part
    const bag = frag ? this.fragsFound : this.found;
    bag[item] = (bag[item] ?? 0) + n;
    this.events.push({ t: "item", item, n, frag });
  }
  gainAll(loot: { bag: Bag; frags: Bag }): void {
    for (const [i, n] of Object.entries(loot.bag)) this.gain(i as Item, n);
    for (const [i, n] of Object.entries(loot.frags)) this.gain(i as Item, n, true);
  }

  // ------------------------------------------------------------ utility items (the pouch is the page's; these are the effects)

  /** Rocket Boost: faster for a while. Refused while it runs. */
  boost(): boolean {
    if (this.busy || this.time < this.boostUntil) return false;
    this.boostUntil = this.time + (utility("rocketBoost")?.params.durationSec ?? 6);
    this.events.push({ t: "use", item: "rocketBoost" });
    return true;
  }
  /** Radar: points at the carrier. Refused if there is none, or while it runs. */
  radar(): boolean {
    if (this.busy || !this.carrier || this.time < this.radarUntil) return false;
    this.radarUntil = this.time + (utility("radar")?.params.durationSec ?? 15);
    this.events.push({ t: "use", item: "radar" });
    return true;
  }
  get radarOn(): boolean { return this.time < this.radarUntil && !!this.carrier; }
  /** Repair Kit: back 35% of full health, rounded up. Refused at full health. */
  repair(): boolean {
    const h = this.hero;
    if (this.busy || h.hp <= 0 || h.hp >= this.maxHp) return false;
    h.hp = Math.min(this.maxHp, h.hp + Math.ceil((this.maxHp * (utility("repairKit")?.params.healMaxHpPct ?? 35)) / 100));
    this.events.push({ t: "use", item: "repairKit" });
    return true;
  }

  // ------------------------------------------------------------ the queen

  private weigh<K extends string>(keys: readonly K[], opinion: Record<K, number>): Record<K, number> {
    const { learn, floor } = this.queen;
    const w = keys.map((k) => Math.exp(learn * (opinion[k] - 1)));
    const sum = w.reduce((a, b) => a + b, 0);
    return Object.fromEntries(keys.map((k, i) => [k, floor + (1 - floor * keys.length) * (w[i]! / sum)])) as Record<K, number>;
  }
  kindShares(): Record<Kind, number> { return this.weigh(KINDS, this.opinion.kinds); }
  tacticShares(): Record<Tactic, number> { return this.weigh(TACTICS, this.opinion.tactics); }

  private draw<K extends string>(keys: readonly K[], weight: (k: K) => number): K {
    let r = this.rng.next() * keys.reduce((a, k) => a + weight(k), 0);
    for (const k of keys) if ((r -= weight(k)) <= 0) return k;
    return keys[keys.length - 1]!;
  }

  private send(called: boolean): void {
    if (this.resting) {
      this.resting = false;
      this.wave++;
      this.squadsSent = 0;
      this.waveStart = this.time;
      this.events.push({ t: "wave", wave: this.wave });
    }
    const n = this.squadCount++;
    const budget = RULES.waves[this.wave - 1]![this.squadsSent]!;
    const share = this.kindShares();
    const tactic = n < 2 ? "rush" : this.draw(TACTICS, (t) => this.tacticShares()[t]);
    const tally: Tally = { budget, cost: perKind(), hurt: perKind(), alive: 0, tactic };
    const left: Kind[] = [];
    for (let spent = 0; spent < budget; ) {
      // Shares are of strength, not of heads, so they are divided by the price. The first squads only teach.
      let kind = this.draw(KINDS, (k) => share[k] / RULES.ants[k].cost);
      if (n === 0 || (n < 3 && kind === "brute")) kind = "runner";
      left.push(kind);
      spent += RULES.ants[kind].cost;
      tally.cost[kind] += RULES.ants[kind].cost;
    }
    tally.alive = left.length;
    const order = [0, 1, 2, 3].sort((a, b) => this.far(this.doors[a]!) - this.far(this.doors[b]!));
    const doors = tactic === "rush" ? [order[0]!] : tactic === "flank" ? [order[0]!, (order[0]! + 2) % 4] : [0, 1, 2, 3];
    const main = KINDS.reduce((a, b) => (tally.cost[b] > tally.cost[a] ? b : a));
    const squad: Squad = {
      n, wave: this.wave, called, left, doors, next: this.time + 0.6, main, tactic,
      learned: this.queen.learn > 0 && (this.opinion.kinds[main] > 1.2 || this.opinion.tactics[tactic] > 1.2),
    };
    this.tallies.set(n, tally);
    this.squads.push(squad);
    this.squadsSent++;
    this.nextOwn = this.time + RULES.squadGap;
    // One carrier is certain in the second wave; others are luck.
    if (!this.carrier && ((this.wave === 2 && this.squadsSent === 2) || left.some(() => this.rng.next() < RULES.carrier.chance))) {
      const d = this.doors[order[3]!]!;
      this.ants.push(this.hatch("runner", n, called, d.x, d.y, true));
      this.events.push({ t: "carrier" });
    }
    this.events.push({ t: "squad", squad });
  }

  private hatch(kind: Kind, squad: number, called: boolean, x: number, y: number, carrier = false): Ant {
    const hp = RULES.ants[kind].hp * TRIBE[this.tribe].ants.hp * levelPower(this.danger) * (1 + 0.18 * (this.wave - 1));
    return { id: this.ids++, kind, squad, called, carrier, x, y, px: x, py: y, face: 1, hp, max: hp, wait: 0.4, slow: 0, found: 0, safe: 0 };
  }

  /** A squad is gone: what hurt the player most for its price, and did the tactic pay? */
  private learn(t: Tally): void {
    const hurt = KINDS.reduce((a, k) => a + t.hurt[k], 0);
    const cost = KINDS.reduce((a, k) => a + t.cost[k], 0);
    const { memory } = this.queen;
    const harm = hurt / this.maxHp / (t.budget / 10);
    const o = this.opinion;
    o.tactics[t.tactic] = memory * o.tactics[t.tactic] + (1 - memory) * Math.min(2.5, harm / this.usual);
    this.usual = Math.max(0.02, 0.7 * this.usual + 0.3 * harm);
    if (!hurt) return;
    for (const k of KINDS) {
      if (t.cost[k]) o.kinds[k] = memory * o.kinds[k] + (1 - memory) * Math.min(2.5, t.hurt[k] / hurt / (t.cost[k] / cost));
    }
  }

  // ------------------------------------------------------------ one step

  step(): void {
    if (this.busy) return;
    this.tick++;
    if (this.time >= this.nextOwn && (this.resting || this.squadsSent < 3)) this.send(false);
    this.comeIn();
    this.moveHero();
    if (this.tick % 6 === 1) this.findWays();
    this.moveAnts();
    this.moveMutant();
    if (this.duel) return;
    this.moveAcid();
    if (this.result) return;
    this.fight();
    this.bury();
    this.collect();
    this.waveOver();
  }

  private finish(result: "win" | "loss"): void {
    this.result = result;
    this.events.push({ t: "end" });
  }
  private far(p: { x: number; y: number }): number { return Math.hypot(p.x - this.hero.x, p.y - this.hero.y); }

  private comeIn(): void {
    for (const s of this.squads) {
      while (s.left.length && this.time >= s.next) {
        const d = this.doors[s.doors[s.left.length % s.doors.length]!]!;
        const a = this.hatch(s.left.pop()!, s.n, s.called, d.x, d.y);
        this.slide(a, this.rng.next() * 60 - 30, this.rng.next() * 60 - 30);
        this.ants.push(a);
        s.next += 3 / (s.left.length + 3);
      }
    }
    this.squads = this.squads.filter((s) => s.left.length);
  }

  /** Move along walls instead of stopping at them. */
  private slide(p: { x: number; y: number }, dx: number, dy: number): void {
    if (this.open(p.x + dx, p.y)) p.x += dx;
    if (this.open(p.x, p.y + dy)) p.y += dy;
  }
  private push(a: Ant, away: number): void {
    const d = this.far(a) || 1;
    const [x, y] = [((a.x - this.hero.x) / d) * (away / 8), ((a.y - this.hero.y) / d) * (away / 8)];
    for (let i = 0; i < 8; i++) this.slide(a, x, y); // small steps: not through walls
  }

  private moveHero(): void {
    const h = this.hero;
    h.px = h.x;
    h.py = h.y;
    const dashing = this.time < this.dash.until;
    const boost = this.time < this.boostUntil ? 1 + (utility("rocketBoost")?.params.moveSpeedPct ?? 40) / 100 : 1;
    const v = (dashing ? 1300 : this.stats.speed * (1 + 0.08 * this.level.legs) * boost) * DT;
    const [dx, dy] = dashing ? [this.dash.x, this.dash.y] : [h.dx, h.dy];
    if (Math.abs(dx) > 0.05) h.face = Math.sign(dx);
    // Small steps, so that a dash cannot jump over a wall.
    for (let i = 0; i < 4; i++) this.slide(h, (dx * v) / 4, (dy * v) / 4);
    h.hp = Math.min(this.maxHp, h.hp + 0.008 * this.level.repair * this.maxHp * DT);
    if (!dashing) return;
    for (const a of this.ants) {
      if (this.far(a) < 85 && !this.dash.hit.has(a.id)) {
        this.dash.hit.add(a.id);
        this.strike(a, this.damage * 2.5);
      }
    }
  }

  /** Steps from every cell to the player, around the blocks. */
  private findWays(): void {
    const f = this.flow.fill(-1);
    const queue = [Math.floor(this.hero.y / CELL) * COLS + Math.floor(this.hero.x / CELL)];
    f[queue[0]!] = 0;
    for (let i = 0; i < queue.length; i++) {
      const c = queue[i]!;
      for (const d of [1, -1, COLS, -COLS]) {
        const n = c + d;
        if (f[n] !== -1 || !this.open((n % COLS) * CELL + CELL / 2, Math.floor(n / COLS) * CELL + CELL / 2)) continue;
        f[n] = f[c]! + 1;
        queue.push(n);
      }
    }
  }

  private clearLine(a: { x: number; y: number }): boolean {
    const h = this.hero;
    return !TRIBE[this.tribe].blocks.some(([bx, by, w, hh]) => {
      let [from, to] = [0, 1];
      for (const [p, d, low, high] of [[a.x, h.x - a.x, bx - w, bx + w], [a.y, h.y - a.y, by - hh, by + hh]] as const) {
        if (Math.abs(d) < 1e-6) {
          if (p <= low || p >= high) return false;
          continue;
        }
        const [t1, t2] = [(low - p) / d, (high - p) / d];
        from = Math.max(from, Math.min(t1, t2));
        to = Math.min(to, Math.max(t1, t2));
      }
      return from < to;
    });
  }

  private heading(a: { x: number; y: number }): [number, number] {
    const h = this.hero;
    let [tx, ty] = [h.x, h.y];
    if (!this.clearLine(a)) {
      const c = Math.floor(a.y / CELL) * COLS + Math.floor(a.x / CELL);
      let best = this.flow[c]! < 0 ? 1e9 : this.flow[c]!;
      for (const d of [1, -1, COLS, -COLS, COLS + 1, COLS - 1, -COLS + 1, -COLS - 1]) {
        const steps = this.flow[c + d] ?? -1;
        if (steps < 0 || steps >= best) continue;
        best = steps;
        tx = ((c + d) % COLS) * CELL + CELL / 2;
        ty = Math.floor((c + d) / COLS) * CELL + CELL / 2;
      }
    }
    const d = Math.hypot(tx - a.x, ty - a.y) || 1;
    return [(tx - a.x) / d, (ty - a.y) / d];
  }

  private moveAnts(): void {
    const h = this.hero;
    const tribe = TRIBE[this.tribe].ants;
    const power = levelPower(this.danger) ** 0.85 * (1 + 0.1 * (this.wave - 1));
    const cells = new Map<number, Ant[]>();
    const key = (a: Ant): number => Math.floor(a.x / 80) * 100 + Math.floor(a.y / 80);
    for (const a of this.ants) {
      const cell = cells.get(key(a));
      if (cell) cell.push(a);
      else cells.set(key(a), [a]);
    }
    for (const a of this.ants) {
      a.px = a.x;
      a.py = a.y;
      if (a.carrier) {
        this.flee(a);
        continue;
      }
      const rule = RULES.ants[a.kind];
      a.wait -= DT;
      const gap = this.far(a) - RULES.hero.size - rule.size;
      const sees = a.kind !== "spitter" || this.clearLine(a);
      if (gap > rule.reach * 0.9 || !sees) {
        const [x, y] = this.heading(a);
        const v = rule.speed * tribe.speed * (this.time < a.slow ? 0.5 : 1) * DT;
        this.slide(a, x * v, y * v);
        if (Math.abs(x) > 0.2) a.face = Math.sign(x);
      } else a.face = Math.sign(h.x - a.x) || 1;
      if (gap <= rule.reach && sees && a.wait <= 0) {
        a.wait = rule.every;
        if (a.kind === "spitter") {
          this.acid.push({ x: a.x, y: a.y, px: a.x, py: a.y, tx: h.x, ty: h.y, damage: rule.damage * tribe.spit * power, squad: a.squad });
        } else {
          this.hurt(rule.damage * tribe.bite * power, a.kind, a.squad);
          if (this.time < h.shield) this.strike(a, this.damage * 1.5);
        }
      }
      for (const b of cells.get(key(a)) ?? []) {
        if (a === b) continue;
        const [dx, dy] = [a.x - b.x, a.y - b.y];
        const near = Math.hypot(dx, dy);
        const want = (rule.size + RULES.ants[b.kind].size) * 0.95;
        if (near < want && near > 1e-6) this.slide(a, (dx / near) * (want - near) * 0.12, (dy / near) * (want - near) * 0.12);
      }
    }
  }

  /** The Danger Event: comes in its wave from the far door, chases, and leaves when its time is up. */
  private moveMutant(): void {
    const plan = this.planned;
    if (plan && !this.mutant && this.wave === plan.wave && !this.resting && this.time >= this.waveStart + plan.delay && !this.met) {
      this.met = true;
      const far = [...this.doors].sort((a, b) => this.far(b) - this.far(a))[0]!;
      this.mutant = { kind: plan.kind, x: far.x, y: far.y, px: far.x, py: far.y, face: 1, until: this.time + MUTANT_CLASS[plan.kind].seconds * DANGER.time, turn: 0, dx: 0, dy: 0, rush: 1 };
      this.events.push({ t: "mutant" });
    }
    const m = this.mutant;
    if (!m) return;
    m.px = m.x;
    m.py = m.y;
    if (this.time >= m.until) {
      this.mutant = null;
      this.events.push({ t: "gone" });
      return;
    }
    let [x, y] = this.heading(m);
    if (m.kind === "mad") {
      // Erratic: short rushes off to one side, then a breath.
      if (this.time >= m.turn) {
        const a = (this.rng2.next() - 0.5) * 1.6;
        m.rush = m.rush > 1 ? 0.4 : 1.3;
        m.turn = this.time + (m.rush > 1 ? 0.7 : 0.35);
        [m.dx, m.dy] = [Math.cos(a), Math.sin(a)];
      }
      [x, y] = [x * m.dx - y * m.dy, x * m.dy + y * m.dx];
    }
    const v = DANGER.speed * MUTANT_CLASS[m.kind].spd * (m.kind === "mad" ? m.rush : 1) * DT;
    for (let i = 0; i < 2; i++) this.slide(m, (x * v) / 2, (y * v) / 2);
    if (Math.abs(x) > 0.2) m.face = Math.sign(x);
    if (this.far(m) < DANGER.catch + RULES.hero.size && this.time >= this.hero.safe && !this.result) {
      this.mutant = null;
      this.foe = m.kind;
      this.duel = "mutant";
      this.events.push({ t: "duel" });
    }
  }
  private met = false;
  private readonly rng2: Rng;

  private flee(a: Ant): void {
    const far = this.far(a);
    const rule = RULES.carrier;
    if (!a.found) {
      if (far > rule.sight) return;
      a.found = this.time;
      this.events.push({ t: "found" });
    }
    if (this.time - a.found > rule.stay) {
      a.hp = 0;
      a.safe = -1; // it got away
      this.events.push({ t: "escaped" });
      return;
    }
    if (far > 430) return;
    // Look around and take the way that leads furthest from the player.
    let best = -1;
    let [bx, by] = [0, 0];
    for (let i = 0; i < 12; i++) {
      const [x, y] = [Math.cos((i * Math.PI) / 6), Math.sin((i * Math.PI) / 6)];
      let reach = 0;
      while (reach < 160 && this.open(a.x + x * (reach + 20), a.y + y * (reach + 20))) reach += 20;
      const score = Math.hypot(a.x + x * reach - this.hero.x, a.y + y * reach - this.hero.y) + (x * a.face > 0 ? 12 : 0);
      if (reach && score > best) [best, bx, by] = [score, x, y];
    }
    const tired = 1 - (1 - rule.tired) * Math.min(1, (this.time - a.found) / 8);
    const v = rule.speed * tired * (this.time < a.slow ? 0.6 : 1) * DT;
    this.slide(a, bx * v, by * v);
    if (Math.abs(bx) > 0.2) a.face = Math.sign(bx);
  }

  private moveAcid(): void {
    this.acid = this.acid.filter((s) => {
      s.px = s.x;
      s.py = s.y;
      const d = Math.hypot(s.tx - s.x, s.ty - s.y);
      const v = RULES.acid.speed * DT;
      if (d > v) {
        s.x += ((s.tx - s.x) / d) * v;
        s.y += ((s.ty - s.y) / d) * v;
        return true;
      }
      this.events.push({ t: "splash", x: s.tx, y: s.ty });
      if (Math.hypot(this.hero.x - s.tx, this.hero.y - s.ty) < RULES.acid.radius + RULES.hero.size * 0.4) this.hurt(s.damage, "spitter", s.squad);
      return false;
    });
  }

  private hurt(amount: number, by: Kind, squad: number): void {
    const h = this.hero;
    if (this.result || this.time < h.safe) return;
    const real = amount * (this.time < h.shield ? 0.15 : 1) * 0.92 ** this.level.armor * guarded(this.tune) * edge(this.tribe, FORMS[this.form].tribe);
    h.hp -= real;
    h.hurt = this.time;
    const t = this.tallies.get(squad);
    if (t) t.hurt[by] += real;
    this.events.push({ t: "hurt", n: real });
    if (h.hp <= 0) {
      h.hp = 0;
      this.finish("loss");
    }
  }

  private strike(a: Ant, amount: number): void {
    if (a.hp <= 0) return;
    if (a.carrier) {
      // A carrier takes a number of hits, however strong they are.
      if (this.time < a.safe) return;
      a.safe = this.time + 0.4;
      a.hp -= a.max / RULES.carrier.hits + 1e-6;
      if (!a.found) a.found = this.time;
    } else a.hp -= amount;
    this.events.push({ t: "hit", x: a.x, y: a.y, n: Math.round(amount) });
  }

  private fight(): void {
    const { hero: h, level: l, cool: c } = this;
    for (const k of Object.keys(c) as (keyof typeof c)[]) c[k] -= DT;
    const nearest = (x: number, y: number, reach: number, not?: Set<Ant>): Ant | null => {
      let best: Ant | null = null;
      for (const a of this.ants) {
        const d = Math.hypot(a.x - x, a.y - y);
        if (a.hp > 0 && d < reach && !not?.has(a)) {
          best = a;
          reach = d;
        }
      }
      return best;
    };
    const target = c.hit <= 0 ? nearest(h.x, h.y, this.reach) : null;
    if (target) {
      c.hit = this.stats.every / (1 + 0.18 * l.rapid);
      h.swing = this.time;
      h.face = Math.sign(target.x - h.x) || h.face;
      const { line } = FORMS[this.form];
      if (line === "artillery") {
        this.events.push({ t: "lob", x: h.x, y: h.y, x2: target.x, y2: target.y, s: 0.28 });
        this.shells.push({ x: target.x, y: target.y, at: this.time + 0.28, r: 105, damage: this.damage });
      } else {
        const a = Math.atan2(target.y - h.y, target.x - h.x);
        const wide = line === "defense" ? Math.PI : line === "tactical" ? 0.5 : 1.15;
        this.events.push({ t: "swing", x: h.x, y: h.y, a, r: this.reach, wide });
        for (const b of this.ants) {
          const off = Math.atan2(b.y - h.y, b.x - h.x) - a;
          if (this.far(b) < this.reach && Math.abs(Math.atan2(Math.sin(off), Math.cos(off))) <= wide) {
            this.strike(b, this.damage);
            if (line === "tactical") b.slow = this.time + 1.2;
          }
        }
      }
    }
    if (l.rocket && c.rocket <= 0) {
      const a = nearest(h.x, h.y, 480);
      if (a) {
        c.rocket = 2.4;
        this.events.push({ t: "lob", x: h.x, y: h.y, x2: a.x, y2: a.y, s: 0.35 });
        this.shells.push({ x: a.x, y: a.y, at: this.time + 0.35, r: 80 + 7 * l.rocket, damage: this.stats.damage * (0.9 + 0.8 * l.rocket) });
      }
    }
    if (l.flame && c.flame <= 0) {
      c.flame = 0.3;
      for (const a of this.ants) if (this.far(a) < this.flameRadius) this.strike(a, this.stats.damage * 0.15 * l.flame);
    }
    if (l.arc && c.arc <= 0) {
      const hit = new Set<Ant>();
      const path = [h.x, h.y];
      for (let a = nearest(h.x, h.y, 330); a && hit.size < 2 + l.arc; a = nearest(a.x, a.y, 170, hit)) {
        hit.add(a);
        path.push(a.x, a.y);
        this.strike(a, this.stats.damage * (0.5 + 0.4 * l.arc));
      }
      if (hit.size) {
        c.arc = 1.6;
        this.events.push({ t: "zap", path });
      }
    }
    if (l.drone && c.drone <= 0) {
      c.drone = 0.25;
      for (let i = 0; i < l.drone; i++) {
        const d = this.drone(i);
        for (const a of this.ants) if (Math.hypot(a.x - d.x, a.y - d.y) < 34 + RULES.ants[a.kind].size) this.strike(a, this.stats.damage * (0.5 + 0.08 * l.drone));
      }
    }
    this.shells = this.shells.filter((s) => {
      if (this.time < s.at) return true;
      this.events.push({ t: "boom", x: s.x, y: s.y, r: s.r });
      for (const a of this.ants) if (Math.hypot(a.x - s.x, a.y - s.y) < s.r) this.strike(a, s.damage);
      return false;
    });
    this.pools = this.pools.filter((p) => this.time < p.until);
    if (this.tick % 9 === 0) {
      for (const p of this.pools) for (const a of this.ants) if (Math.hypot(a.x - p.x, a.y - p.y) < p.r) this.strike(a, p.dps * 0.3);
    }
  }

  private bury(): void {
    const tb = this.prizes;
    this.ants = this.ants.filter((a) => {
      if (a.hp > 0) return true;
      if (a.carrier) {
        if (a.safe < 0) return false;
        this.gain(tb.signature); // the whole part it carries, as in the plan
        this.gainAll({ bag: utilityLoot("Bonus", () => this.rng.next()), frags: {} });
        this.events.push({ t: "caught" }, { t: "duel" });
        this.duel = "soldier"; // its guard was near
        return false;
      }
      this.kills++;
      this.events.push({ t: "kill", x: a.x, y: a.y, kind: a.kind });
      const bonus = a.called ? RULES.bonus : 1;
      const drop = (more: Partial<Loot>): void => {
        this.loot.push({ x: a.x, y: a.y, gem: 0, kit: false, item: null, rich: a.called, pulled: false, ...more });
      };
      drop({ gem: RULES.ants[a.kind].cost * bonus });
      const luck = bonus * (a.kind === "brute" ? 2.5 : 1);
      if (this.rng.next() < RULES.drop.seed * luck) drop({ x: a.x + 24, item: tb.seed });
      const bit = (i: Item): boolean => (FRAGMENTS[i] ?? 1) > 1;
      if (this.rng.next() < RULES.drop.signature * luck) drop({ y: a.y + 18, item: tb.signature, frag: bit(tb.signature) });
      if (tb.weapon && this.rng.next() < RULES.drop.weapon * luck) drop({ x: a.x - 24, item: tb.weapon, frag: bit(tb.weapon) });
      if (a.kind === "brute" && this.rng.next() < RULES.kit.chance) drop({ y: a.y - 18, kit: true });
      this.gainAll({ bag: utilityLoot("Worker", () => this.rng.next()), frags: {} }); // coins and scrap go straight to the bag
      const t = this.tallies.get(a.squad);
      if (t) t.alive--;
      return false;
    });
    for (const [n, t] of this.tallies) {
      if (t.alive <= 0 && !this.acid.some((s) => s.squad === n)) {
        this.learn(t);
        this.tallies.delete(n);
      }
    }
  }

  private collect(): void {
    const h = this.hero;
    this.loot = this.loot.filter((i) => {
      const d = this.far(i);
      if (d < this.pickup) i.pulled = true;
      if (!i.pulled) return true;
      const v = Math.min(d, (500 + this.stats.speed) * DT);
      i.x += ((h.x - i.x) / (d || 1)) * v;
      i.y += ((h.y - i.y) / (d || 1)) * v;
      if (d > 32) return true;
      if (i.item) this.gain(i.item, 1, !!i.frag);
      else {
        if (i.kit) h.hp = Math.min(this.maxHp, h.hp + this.maxHp * RULES.kit.heal);
        this.gems += i.gem;
        this.events.push({ t: "pick", what: i.kit ? "kit" : "gem" });
      }
      return false;
    });
    if (this.gems >= this.cardPrice && !this.duel) {
      this.gems -= this.cardPrice;
      this.cards++;
      const open = CARDS.filter((c) => this.level[c] < CARD_MAX);
      while (open.length && this.offer.length < 3) this.offer.push(open.splice(this.rng.int(open.length), 1)[0]!);
      if (!this.offer.length) this.offer.push("fix");
      this.events.push({ t: "offer" });
    }
  }

  private waveOver(): void {
    if (this.resting || this.squadsSent < 3 || this.left || this.busy) return;
    const last = this.wave === RULES.waves.length;
    // The queen waits until everything on the ground is picked up.
    if (last && (this.loot.length || this.acid.length)) {
      for (const i of this.loot) i.pulled = true;
      return;
    }
    this.events.push({ t: "clear", wave: this.wave });
    if (last) {
      this.hero.hp = Math.min(this.maxHp, this.hero.hp + this.maxHp * 0.4); // a breath before the queen
      this.ants = []; // a carrier still here runs home
      this.mutant = null; // and a mutant leaves the queen to it
      this.duel = "queen";
      this.events.push({ t: "duel" });
      return;
    }
    if (this.wave === 1) this.loot.push({ x: this.hero.x, y: this.hero.y - 130, gem: 0, kit: false, item: this.prizes.signature, frag: (FRAGMENTS[this.prizes.signature] ?? 1) > 1, rich: true, pulled: false });
    for (const i of this.loot) i.pulled = true;
    this.hero.hp = Math.min(this.maxHp, this.hero.hp + this.maxHp * 0.15);
    this.resting = true;
    this.nextOwn = this.time + RULES.calm;
  }
}

/** The strength both sides bring into a battle. */
export function duelSetup(f: Field): { you: { hp: number; max: number; power: number }; ant: { hp: number; power: number; rage?: number }; sharp: number } {
  const queen = f.duel === "queen";
  const level = levelPower(f.danger);
  const guard = edge(f.tribe, FORMS[f.form].tribe) * 0.92 ** f.level.armor * guarded(f.tune);
  const power = 2 * f.stats.damage * edge(FORMS[f.form].tribe, f.tribe) * (1 + 0.08 * f.cards);
  const you = { hp: Math.ceil(f.hero.hp), max: f.maxHp, power };
  if (f.duel === "mutant" && f.foe) {
    const m = mutantBattle(f.foe, f.danger);
    return { you: { ...you, power: power / m.guard }, ant: { hp: m.hp, power: m.power * guard, rage: m.rage }, sharp: 4 };
  }
  return {
    you,
    ant: { hp: Math.round((queen ? 170 : 100) * level), power: (queen ? 19 : 15) * level ** 0.85 * guard },
    sharp: queen ? 4 : 2.5,
  };
}
