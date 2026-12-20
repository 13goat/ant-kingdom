/**
 * What one player is allowed to know, and the messages that carry it.
 * The server sends only this, so a changed browser cannot see through the fog.
 */
import { RULES } from "./config.ts";
import type { Game } from "./game.ts";
import { N, type Point } from "./map.ts";
import { cannotUpgrade, levelCap, missionProgress, strikeRadius, trainTicks, UPGRADES, xpForNext } from "./progress.ts";
import {
  BUILDABLE, BUILDING_KINDS, UNIT_KINDS, type Buildable, type Focus, type GameEvent, type Item, type Mission,
  type PerkId, type Player, type Result, type Slot, type Stance, type UpgradeKind,
} from "./types.ts";

/** [id, owner, kind, x, y, health 0-100, carrying: 0 nothing, 1 food, 2 wood] */
export type UnitRow = [number, number, number, number, number, number, number];
/** [id, owner, kind, x, y, health 0-100, built 0-100, hall level or 0] */
export type BuildingRow = [number, number, number, number, number, number, number, number];
/** [id, slot: 0 weapon 1 head 2 cloak, tier, x, y] */
export type LootRow = [number, number, number, number, number];
/** [id, kind: 0 food, 1 wood, x, y, amount] */
export type NodeRow = [number, number, number, number, number];

/** Sent once, when a player joins or comes back. */
export interface Welcome {
  t: "welcome";
  you: number;
  token: string;
  seed: number;
  size: number;
  rock: string; // one character per cell, "1" is rock
  explored: string; // the same, "1" has been seen
}

export interface Snapshot {
  t: "snap";
  tick: number;
  food: number;
  wood: number;
  pop: number;
  cap: number;
  soldiers: number;
  training: number; // 0-1
  soldiersWanted: number;
  stance: Stance;
  focus: Focus;
  /** What the workers are doing right now. */
  jobs: { food: number; wood: number; build: number; hide: number; idle: number };
  base: Record<UpgradeKind, number>;
  /** Why each upgrade cannot be bought now, or null if it can. */
  upgrades: Record<UpgradeKind, ReturnType<typeof cannotUpgrade>>;
  hero: { level: number; capped: boolean; xp: number; next: number; hp: number; maxHp: number; strikeRadius: number };
  perks: Record<PerkId, number>;
  offer: PerkId[];
  gear: Record<Slot, Item | null>;
  mission: Mission & { done: number };
  nestLevel: number;
  loot: LootRow[];
  strike: number; // ticks until ready
  /** Why each building cannot stand where the hero is now, or null if it can. */
  site: Record<Buildable, string | null>;
  respawn: number; // ticks until the hero is back, 0 if alive
  /** Nest anger: 0 calm, 1 alert, 2 angry. Shown so that the player can read the queen. */
  anger: number;
  units: UnitRow[];
  buildings: BuildingRow[];
  nodes: NodeRow[];
  nest: Point | null;
  /** Alarm scent in sight: [cell, strength 1-9, cell, strength, ...] */
  alarm: number[];
  events: GameEvent[];
  result: Result | null;
  stats: Player["stats"];
}

const round = (v: number): number => Math.round(v * 100) / 100;

/** Mark the cells within r of (x, y). Shared with the browser, which draws the same fog. */
export function reveal(mask: Uint8Array, x: number, y: number, r: number): void {
  const y1 = Math.min(N - 1, Math.floor(y + r));
  const x1 = Math.min(N - 1, Math.floor(x + r));
  for (let cy = Math.max(0, Math.floor(y - r)); cy <= y1; cy++) {
    for (let cx = Math.max(0, Math.floor(x - r)); cx <= x1; cx++) {
      const dx = cx + 0.5 - x;
      const dy = cy + 0.5 - y;
      if (dx * dx + dy * dy <= r * r) mask[cy * N + cx] = 1;
    }
  }
}

export function buildingSight(kind: number, finished: boolean): number {
  const k = BUILDING_KINDS[kind]!;
  return finished ? Math.max(8, RULES.buildings[k].radius + 2) : 3;
}

export function unitSight(kind: number): number {
  return RULES.units[UNIT_KINDS[kind]!].sight;
}

export class View {
  readonly explored = new Uint8Array(N * N);
  private readonly visible = new Uint8Array(N * N);

  constructor(private readonly game: Game, readonly playerId: number) {
    this.look();
  }

  private look(): void {
    this.visible.fill(0);
    for (const u of this.game.units) {
      if (u.owner === this.playerId) reveal(this.visible, u.x, u.y, unitSight(UNIT_KINDS.indexOf(u.kind)));
    }
    for (const b of this.game.buildings) {
      if (b.owner !== this.playerId) continue;
      reveal(this.visible, b.x, b.y, buildingSight(BUILDING_KINDS.indexOf(b.kind), b.work === 0));
    }
    for (let c = 0; c < N * N; c++) if (this.visible[c]) this.explored[c] = 1;
  }

  private at(mask: Uint8Array, p: Point): boolean {
    return mask[Math.floor(p.y) * N + Math.floor(p.x)] === 1;
  }

  welcome(token: string): Welcome {
    return {
      t: "welcome", you: this.playerId, token, seed: this.game.seed, size: N,
      rock: this.game.map.rock.join(""), explored: this.explored.join(""),
    };
  }

  snapshot(): Snapshot {
    this.look();
    const g = this.game;
    const p = g.player(this.playerId);
    const mine = (owner: number): boolean => owner === this.playerId;
    const alarm: number[] = [];
    for (let c = 0; c < N * N; c++) {
      if (this.visible[c] && g.alarm[c]! > 0.1) alarm.push(c, Math.min(9, Math.ceil(g.alarm[c]! * 9)));
    }
    const hero = g.hero(p);
    const soldiers = g.soldiers(p.id);
    const outposts = g.count(p.id, "outpost");
    const limit = g.queenParams.raidThreat;
    return {
      t: "snap", tick: g.tick, food: p.food, wood: p.wood, pop: g.population(p.id), cap: g.popCap(p.id),
      soldiers, training: p.training ? Math.max(0, 1 - p.training / trainTicks(p)) : 0,
      soldiersWanted: p.soldiersWanted, stance: p.stance, focus: p.focus, jobs: this.jobs(),
      base: p.base,
      upgrades: Object.fromEntries(UPGRADES.map((k) => [k, cannotUpgrade(p, k, outposts)])) as Snapshot["upgrades"],
      hero: {
        level: p.level, capped: p.level >= levelCap(p), xp: p.xp, next: xpForNext(p.level),
        hp: Math.ceil(hero?.hp ?? 0), maxHp: Math.round(hero?.maxHp ?? 0), strikeRadius: strikeRadius(p),
      },
      perks: p.perks, offer: p.offer, gear: p.gear,
      mission: { ...p.mission, done: Math.floor(missionProgress(p, soldiers, outposts)) },
      nestLevel: g.nestLevel,
      loot: g.loot.filter((l) => this.at(this.visible, l)).map((l) => [
        l.id, l.slot === "weapon" ? 0 : l.slot === "head" ? 1 : 2, l.tier, round(l.x), round(l.y),
      ]),
      strike: p.strikeCooldown, respawn: hero ? 0 : p.respawn,
      site: Object.fromEntries(
        BUILDABLE.map((k) => [k, hero ? g.badSite(p.id, k, hero.x, hero.y) : "blocked"]),
      ) as Snapshot["site"],
      anger: g.threat >= limit ? 2 : g.threat >= limit * 0.4 ? 1 : 0,
      units: g.units.filter((u) => mine(u.owner) || this.at(this.visible, u)).map((u) => [
        u.id, u.owner, UNIT_KINDS.indexOf(u.kind), round(u.x), round(u.y),
        Math.max(1, Math.round((100 * u.hp) / u.maxHp)), u.carry ? (u.carryKind === "food" ? 1 : 2) : 0,
      ]),
      buildings: g.buildings.filter((b) => mine(b.owner) || this.at(this.visible, b)).map((b) => {
        const total = RULES.buildings[b.kind].work;
        return [
          b.id, b.owner, BUILDING_KINDS.indexOf(b.kind), round(b.x), round(b.y),
          Math.max(1, Math.round((100 * b.hp) / b.maxHp)), total ? Math.round(100 * (1 - b.work / total)) : 100,
          b.kind === "hall" ? g.player(b.owner).base.hall : 0,
        ];
      }),
      nodes: g.map.nodes.filter((n) => this.at(this.explored, n)).map((n) => [
        n.id, n.kind === "food" ? 0 : 1, round(n.x), round(n.y), n.amount,
      ]),
      nest: this.at(this.explored, g.map.nest) ? g.map.nest : null,
      alarm,
      events: g.events.filter((e) => this.mayKnow(e)),
      result: g.result, stats: p.stats,
    };
  }

  private jobs(): Snapshot["jobs"] {
    const out = { food: 0, wood: 0, build: 0, hide: 0, idle: 0 };
    const building = this.game.buildings.some((b) => b.owner === this.playerId && b.work > 0);
    let free = 0;
    for (const u of this.game.units) {
      if (u.owner !== this.playerId || u.kind !== "worker") continue;
      const node = this.game.map.nodes[u.node];
      if (u.fear > 0) out.hide++;
      else if (u.carry > 0) out[u.carryKind]++;
      else if (node) out[node.kind]++;
      else free++;
    }
    out.build = building ? Math.min(free, RULES.builders) : 0;
    out.idle = free - out.build;
    return out;
  }

  /** A raid is announced without saying where, unless the place is in sight. */
  private mayKnow(e: GameEvent): boolean {
    if ("player" in e) return e.player === this.playerId || ("x" in e && this.at(this.visible, e));
    if (e.t === "raid") {
      return this.game.buildings.some(
        (b) => b.owner === this.playerId && (b.x - e.x) ** 2 + (b.y - e.y) ** 2 < 400,
      );
    }
    return e.t === "end" || e.t === "nest" || this.at(this.visible, e);
  }
}
