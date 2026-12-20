/**
 * The walking fortress: all the rules. No drawing, no network, no clock; the same seed and input replay exactly.
 * The player does two things: walk, and call the ants. Everything else happens by itself.
 */
import { Rng } from "../sim/rng.ts";

export const HZ = 30;
const DT = 1 / HZ;

export type Kind = "swarm" | "heavy" | "spitter";
export const KINDS: readonly Kind[] = ["swarm", "heavy", "spitter"];

/** Physics and prices. The Python lab must not tune these. */
export const RULES = {
  field: 26, // radius of the field
  mounds: 5,
  maxAnts: 260,
  ants: {
    // reach: how far from the robot's hull it can hurt; every: seconds between attacks
    swarm: { cost: 1, hp: 14, speed: 4.1, damage: 3, reach: 0.35, every: 0.8, size: 0.32 },
    heavy: { cost: 6, hp: 130, speed: 1.7, damage: 20, reach: 0.45, every: 1.5, size: 0.75 },
    spitter: { cost: 3, hp: 30, speed: 2.5, damage: 9, reach: 7, every: 2.6, size: 0.45 },
  },
  acid: { speed: 6.5, radius: 0.9 },
  robot: { hp: 120, speed: 3.1, size: 0.95, range: 8, pickup: 2 },
  wave: {
    first: 15, // seconds until the ants come by themselves the first time
    every: [34, 46] as const, // afterwards, seconds between their own attacks
    budget: 9, // strength of a wave at the start...
    grow: 0.42, // ...and its growth per minute, compounding
    tougher: 0.17, // growth of ant health and damage per minute, compounding
    spread: 3.5, // seconds over which a wave climbs out
    cooldown: 6, // seconds between two calls
    bonus: 1.5, // what a called ant drops, against one that came by itself
  },
  card: { first: 7, step: 4.5 }, // scrap for the first card, and how much more each next one needs
  kitChance: 0.16, // a heavy ant drops a repair kit
  kitHeal: 0.25,
} as const;

/** How the queen learns. This is what the Python lab may tune. */
export interface QueenParams {
  learn: number; // how strongly she prefers what worked; 0 = she never learns
  memory: number; // share of the old opinion kept after each wave
  floor: number; // every kind keeps at least this share, so she keeps trying
}
export const QUEEN: QueenParams = { learn: 2.2, memory: 0.5, floor: 0.1 };

export const CARDS = ["power", "rapid", "cannon", "flame", "tesla", "drone", "armor", "repair", "legs", "radar"] as const;
export type Card = (typeof CARDS)[number];
export const MAX_LEVEL = 5;
export type Offer = Card | "fix"; // "fix": full repair, when there is nothing left to improve

export interface Ant {
  id: number; kind: Kind; wave: number; x: number; y: number; px: number; py: number;
  hp: number; maxHp: number; wait: number; called: boolean;
}
export interface Acid { x: number; y: number; px: number; py: number; tx: number; ty: number; damage: number; wave: number }
export interface Item { x: number; y: number; value: number; rich: boolean; kit: boolean; until: number; pulled: boolean }
export interface Wave { n: number; called: boolean; left: Kind[]; mounds: number[]; next: number; main: Kind; learned: boolean }
interface Tally { cost: Record<Kind, number>; hurt: Record<Kind, number>; alive: number; }

export type Event =
  | { t: "shot" | "boom"; x: number; y: number; x2: number; y2: number; r?: number }
  | { t: "zap"; path: number[] }
  | { t: "kill"; kind: Kind; x: number; y: number }
  | { t: "splash" | "hurt" | "bite"; x: number; y: number }
  | { t: "pick"; kit: boolean }
  | { t: "wave"; wave: Wave }
  | { t: "offer" | "card" | "end" };

const perKind = (v: number): Record<Kind, number> => ({ swarm: v, heavy: v, spitter: v });

export class Fort {
  readonly rng: Rng;
  tick = 0;
  over = false;
  robot = { x: 0, y: 0, px: 0, py: 0, hp: RULES.robot.hp as number, dx: 0, dy: 0 };
  level = Object.fromEntries(CARDS.map((c) => [c, 0])) as Record<Card, number>;
  ants: Ant[] = [];
  acid: Acid[] = [];
  items: Item[] = [];
  mounds: { x: number; y: number }[] = [];
  waves: Wave[] = []; // still climbing out
  offer: Offer[] = []; // while this is not empty the game waits for a choice
  scrap = 0;
  cards = 0;
  kills = 0;
  called = 0;
  waveCount = 0;
  nextOwn: number = RULES.wave.first;
  nextCall = 0;
  /** What the queen thinks of each kind: 1 is average. */
  opinion = perKind(1);
  events: Event[] = [];
  private tallies = new Map<number, Tally>();
  private ids = 1;
  private cool = { gun: 0, cannon: 0, flame: 0, tesla: 0, drone: 0 };

  constructor(readonly seed: number, readonly queen: QueenParams = QUEEN) {
    this.rng = new Rng(seed);
    const turn = this.rng.next() * 7;
    for (let i = 0; i < RULES.mounds; i++) {
      const a = turn + (i * Math.PI * 2) / RULES.mounds;
      this.mounds.push({ x: Math.cos(a) * RULES.field, y: Math.sin(a) * RULES.field });
    }
  }

  get time(): number { return this.tick / HZ; }
  get maxHp(): number { return RULES.robot.hp + 35 * this.level.armor; }
  get range(): number { return RULES.robot.range + 0.6 * this.level.radar; }
  get pickup(): number { return RULES.robot.pickup + 0.9 * this.level.radar; }
  get flameRadius(): number { return this.level.flame ? 2.3 + 0.25 * this.level.flame : 0; }
  get cardPrice(): number { return RULES.card.first + RULES.card.step * this.cards; }
  get canCall(): boolean { return !this.over && !this.offer.length && this.time >= this.nextCall; }

  /** Where drone i is now. They circle the robot. */
  drone(i: number): { x: number; y: number } {
    const a = this.time * 2.4 + (i * Math.PI * 2) / this.level.drone;
    return { x: this.robot.x + Math.cos(a) * 2.9, y: this.robot.y + Math.sin(a) * 2.9 };
  }

  // ------------------------------------------------------------ what a player can do

  walk(x: number, y: number): void {
    const d = Math.hypot(x, y);
    const k = Number.isFinite(d) && d > 0 ? 1 / Math.max(1, d) : 0;
    this.robot.dx = k && x * k;
    this.robot.dy = k && y * k;
  }

  call(): boolean {
    if (!this.canCall) return false;
    this.called++;
    this.nextCall = this.time + RULES.wave.cooldown;
    this.send(true);
    return true;
  }

  choose(i: number): boolean {
    const card = this.offer[i];
    if (!card) return false;
    this.offer = [];
    if (card === "fix") this.robot.hp = this.maxHp;
    else {
      this.level[card]++;
      if (card === "armor") this.robot.hp += 35;
    }
    this.events.push({ t: "card" });
    return true;
  }

  // ------------------------------------------------------------ the queen

  /** The share of her strength each kind gets in the next wave. */
  shares(): Record<Kind, number> {
    const { learn, floor } = this.queen;
    const w = KINDS.map((k) => Math.exp(learn * (this.opinion[k] - 1)));
    const sum = w.reduce((a, b) => a + b, 0);
    const out = perKind(0);
    KINDS.forEach((k, i) => (out[k] = floor + (1 - floor * KINDS.length) * (w[i]! / sum)));
    return out;
  }

  private send(called: boolean): void {
    const { wave } = RULES;
    const minutes = this.time / 60;
    const budget = wave.budget * (1 + wave.grow) ** minutes;
    const share = this.shares();
    const tally: Tally = { cost: perKind(0), hurt: perKind(0), alive: 0 };
    const left: Kind[] = [];
    for (let spent = 0; spent < budget; ) {
      let r = this.rng.next();
      let kind: Kind = "swarm";
      for (const k of KINDS) {
        // Divided by cost, so that shares are of strength and not of heads.
        r -= share[k] / RULES.ants[k].cost / KINDS.reduce((a, b) => a + share[b] / RULES.ants[b].cost, 0);
        if (r <= 0) { kind = k; break; }
      }
      // The first minute teaches: no heavy ants, and the opening wave is small ones only.
      if ((minutes < 1 && kind === "heavy") || this.waveCount === 0) kind = "swarm";
      left.push(kind);
      spent += RULES.ants[kind].cost;
      tally.cost[kind] += RULES.ants[kind].cost;
    }
    tally.alive = left.length;
    const n = this.waveCount++;
    const first = this.rng.int(RULES.mounds);
    const mounds = [first];
    if (minutes >= 2) mounds.push((first + 1 + this.rng.int(RULES.mounds - 1)) % RULES.mounds);
    const main = KINDS.reduce((a, b) => (tally.cost[b] > tally.cost[a] ? b : a));
    const usual = KINDS.reduce((a, b) => (this.opinion[b] > this.opinion[a] ? b : a));
    const w: Wave = { n, called, left, mounds, next: this.time, main, learned: this.queen.learn > 0 && this.opinion[main] > 1.15 && main === usual };
    this.tallies.set(n, tally);
    this.waves.push(w);
    const [lo, hi] = wave.every;
    this.nextOwn = this.time + lo + this.rng.next() * (hi - lo);
    this.events.push({ t: "wave", wave: w });
  }

  /** A wave is over: which kind hurt the robot most for its price? */
  private learn(t: Tally): void {
    const total = KINDS.reduce((a, k) => a + t.hurt[k], 0);
    const cost = KINDS.reduce((a, k) => a + t.cost[k], 0);
    if (!total) return; // nobody got close: nothing to learn
    for (const k of KINDS) {
      if (!t.cost[k]) continue;
      const score = Math.min(2.5, t.hurt[k] / total / (t.cost[k] / cost));
      this.opinion[k] = this.queen.memory * this.opinion[k] + (1 - this.queen.memory) * score;
    }
  }

  // ------------------------------------------------------------ one step

  step(): void {
    if (this.over || this.offer.length) return;
    this.tick++;
    if (this.time >= this.nextOwn) this.send(false);
    this.climbOut();
    this.moveRobot();
    this.moveAnts();
    this.moveAcid();
    if (this.over) return;
    this.shoot();
    this.bury();
    this.collect();
  }

  private climbOut(): void {
    const tough = (1 + RULES.wave.tougher) ** (this.time / 60);
    for (const w of this.waves) {
      const gap = RULES.wave.spread / (w.left.length + 1);
      while (w.left.length && this.time >= w.next && this.ants.length < RULES.maxAnts) {
        const kind = w.left.pop()!;
        const m = this.mounds[w.mounds[w.left.length % w.mounds.length]!]!;
        const x = m.x + this.rng.next() * 2 - 1;
        const y = m.y + this.rng.next() * 2 - 1;
        const hp = RULES.ants[kind].hp * tough;
        this.ants.push({ id: this.ids++, kind, wave: w.n, x, y, px: x, py: y, hp, maxHp: hp, wait: 0.4, called: w.called });
        w.next = Math.max(w.next, this.time - DT) + gap;
      }
    }
    this.waves = this.waves.filter((w) => w.left.length);
  }

  private moveRobot(): void {
    const r = this.robot;
    r.px = r.x;
    r.py = r.y;
    const v = RULES.robot.speed * (1 + 0.1 * this.level.legs) * DT;
    r.x += r.dx * v;
    r.y += r.dy * v;
    const k = (RULES.field - 1.5) / Math.hypot(r.x, r.y);
    if (k < 1) { r.x *= k; r.y *= k; }
    r.hp = Math.min(this.maxHp, r.hp + 0.9 * this.level.repair * DT);
  }

  private moveAnts(): void {
    const r = this.robot;
    const tough = (1 + RULES.wave.tougher) ** (this.time / 60);
    // Ants in the same cell push each other apart, so a crowd surrounds the robot instead of stacking up.
    const cells = new Map<number, Ant[]>();
    for (const a of this.ants) {
      const key = Math.floor(a.x) * 1000 + Math.floor(a.y);
      const cell = cells.get(key);
      if (cell) cell.push(a);
      else cells.set(key, [a]);
    }
    for (const a of this.ants) {
      const rule = RULES.ants[a.kind];
      a.px = a.x;
      a.py = a.y;
      a.wait -= DT;
      const d = Math.hypot(r.x - a.x, r.y - a.y) || 1e-6;
      const gap = d - RULES.robot.size - rule.size;
      if (gap > rule.reach * 0.9) {
        a.x += ((r.x - a.x) / d) * rule.speed * DT;
        a.y += ((r.y - a.y) / d) * rule.speed * DT;
      }
      if (gap <= rule.reach && a.wait <= 0) {
        a.wait = rule.every;
        if (a.kind === "spitter") {
          this.acid.push({ x: a.x, y: a.y, px: a.x, py: a.y, tx: r.x, ty: r.y, damage: rule.damage * tough, wave: a.wave });
        } else {
          this.events.push({ t: "bite", x: a.x, y: a.y });
          this.hurt(rule.damage * tough, a.kind, a.wave);
        }
      }
      for (const b of cells.get(Math.floor(a.x) * 1000 + Math.floor(a.y)) ?? []) {
        if (a === b) continue;
        const [dx, dy] = [a.x - b.x, a.y - b.y];
        const near = Math.hypot(dx, dy);
        const want = rule.size + RULES.ants[b.kind].size;
        if (near < want && near > 1e-6) {
          const push = ((want - near) / near) * 0.12;
          a.x += dx * push;
          a.y += dy * push;
        }
      }
      const hull = RULES.robot.size + rule.size * 0.8;
      const now = Math.hypot(a.x - r.x, a.y - r.y) || 1e-6;
      if (now < hull) {
        a.x = r.x + ((a.x - r.x) / now) * hull;
        a.y = r.y + ((a.y - r.y) / now) * hull;
      }
    }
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
      if (Math.hypot(this.robot.x - s.tx, this.robot.y - s.ty) < RULES.acid.radius + RULES.robot.size * 0.5) {
        this.hurt(s.damage, "spitter", s.wave);
      }
      return false;
    });
  }

  private hurt(amount: number, by: Kind, wave: number): void {
    if (this.over) return;
    const real = amount * 0.9 ** this.level.armor;
    this.robot.hp -= real;
    const t = this.tallies.get(wave);
    if (t) t.hurt[by] += real;
    this.events.push({ t: "hurt", x: this.robot.x, y: this.robot.y });
    if (this.robot.hp <= 0) {
      this.robot.hp = 0;
      this.over = true;
      this.events.push({ t: "end" });
    }
  }

  private shoot(): void {
    const { x, y } = this.robot;
    const l = this.level;
    const c = this.cool;
    for (const k of Object.keys(c) as (keyof typeof c)[]) c[k] -= DT;
    const dist = (a: Ant, ox = x, oy = y): number => Math.hypot(a.x - ox, a.y - oy);
    const nearest = (ok: (a: Ant) => boolean, ox = x, oy = y, reach = this.range): Ant | null => {
      let best: Ant | null = null;
      let d = reach;
      for (const a of this.ants) {
        if (a.hp <= 0 || !ok(a)) continue;
        const e = dist(a, ox, oy);
        if (e < d) { d = e; best = a; }
      }
      return best;
    };
    if (c.gun <= 0) {
      const a = nearest(() => true);
      if (a) {
        c.gun = 0.42 / (1 + 0.25 * l.rapid);
        a.hp -= 10 * (1 + 0.35 * l.power);
        this.events.push({ t: "shot", x, y, x2: a.x, y2: a.y });
      }
    }
    if (l.cannon && c.cannon <= 0) {
      const a = nearest((b) => b.kind !== "swarm") ?? nearest(() => true);
      if (a) {
        c.cannon = 2.2;
        const r = 1.7 + 0.15 * l.cannon;
        for (const b of this.ants) if (dist(b, a.x, a.y) < r) b.hp -= 14 + 16 * l.cannon;
        this.events.push({ t: "boom", x, y, x2: a.x, y2: a.y, r });
      }
    }
    if (l.flame && c.flame <= 0) {
      c.flame = 0.25;
      for (const a of this.ants) if (dist(a) < this.flameRadius) a.hp -= 2.6 * l.flame;
    }
    if (l.tesla && c.tesla <= 0) {
      const hit = new Set<Ant>();
      const path = [x, y];
      let a = nearest(() => true);
      while (a && hit.size < 2 + l.tesla) {
        hit.add(a);
        a.hp -= 8 + 6 * l.tesla;
        path.push(a.x, a.y);
        a = nearest((b) => !hit.has(b), a.x, a.y, 3.5);
      }
      if (hit.size) {
        c.tesla = 1.4;
        this.events.push({ t: "zap", path });
      }
    }
    if (l.drone && c.drone <= 0) {
      c.drone = 0.2;
      for (let i = 0; i < l.drone; i++) {
        const d = this.drone(i);
        for (const a of this.ants) if (dist(a, d.x, d.y) < 0.6 + RULES.ants[a.kind].size) a.hp -= 8 + 2 * l.drone;
      }
    }
  }

  private bury(): void {
    this.ants = this.ants.filter((a) => {
      if (a.hp > 0) return true;
      this.kills++;
      this.events.push({ t: "kill", kind: a.kind, x: a.x, y: a.y });
      const kit = a.kind === "heavy" && this.rng.next() < RULES.kitChance;
      const value = RULES.ants[a.kind].cost * (a.called ? RULES.wave.bonus : 1);
      this.items.push({ x: a.x, y: a.y, value, rich: a.called, kit: false, until: this.time + 45, pulled: false });
      if (kit) this.items.push({ x: a.x + 0.6, y: a.y, value: 0, rich: false, kit: true, until: this.time + 45, pulled: false });
      const t = this.tallies.get(a.wave);
      if (t) t.alive--;
      return false;
    });
    for (const [n, t] of this.tallies) {
      if (t.alive <= 0 && !this.acid.some((s) => s.wave === n)) {
        this.learn(t);
        this.tallies.delete(n);
      }
    }
  }

  private collect(): void {
    const r = this.robot;
    this.items = this.items.filter((i) => {
      const d = Math.hypot(r.x - i.x, r.y - i.y);
      if (d < this.pickup) i.pulled = true;
      if (i.pulled) {
        const v = Math.min(d, 12 * DT);
        i.x += ((r.x - i.x) / (d || 1)) * v;
        i.y += ((r.y - i.y) / (d || 1)) * v;
        if (d < 0.7) {
          if (i.kit) r.hp = Math.min(this.maxHp, r.hp + this.maxHp * RULES.kitHeal);
          this.scrap += i.value;
          this.events.push({ t: "pick", kit: i.kit });
          return false;
        }
      }
      return this.time < i.until;
    });
    if (this.scrap >= this.cardPrice) {
      this.scrap -= this.cardPrice;
      this.cards++;
      const open = CARDS.filter((c) => this.level[c] < MAX_LEVEL);
      while (open.length && this.offer.length < 3) this.offer.push(open.splice(this.rng.int(open.length), 1)[0]!);
      if (!this.offer.length) this.offer.push("fix");
      this.events.push({ t: "offer" });
    }
  }
}
