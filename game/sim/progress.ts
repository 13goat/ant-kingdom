/**
 * What playing earns: base upgrades, hero levels and perks, equipment, and missions.
 * Numbers live in config.ts; this file holds the rules that turn them into effects.
 */
import { RULES } from "./config.ts";
import type { Rng } from "./rng.ts";
import type {
  BuildingKind, Item, Mission, MissionKind, PerkId, Player, Slot, UnitKind, UpgradeKind,
} from "./types.ts";

export const PERKS: readonly PerkId[] = ["blade", "vigor", "swift", "wide", "quick", "leader", "carrier"];
export const SLOTS: readonly Slot[] = ["weapon", "head", "cloak"];
export const UPGRADES: readonly UpgradeKind[] = ["hall", "tools", "weapons", "armor"];

// ------------------------------------------------------------------- effects

const gear = (p: Player, slot: Slot): number => {
  const item = p.gear[slot];
  return item ? RULES.gear[slot][item.tier - 1]! : 0;
};

export function heroDamage(p: Player): number {
  const base = RULES.units.hero.damage + (p.level - 1) * RULES.hero.damagePerLevel + gear(p, "weapon");
  return base * (1 + RULES.perks.blade * p.perks.blade);
}
export function heroMaxHp(p: Player): number {
  return RULES.units.hero.hp + (p.level - 1) * RULES.hero.hpPerLevel + gear(p, "head") + RULES.perks.vigor * p.perks.vigor;
}
export const heroSpeed = (p: Player): number =>
  RULES.units.hero.speed * (1 + gear(p, "cloak") + RULES.perks.swift * p.perks.swift);
export const strikeRadius = (p: Player): number => RULES.strike.radius + RULES.perks.wide * p.perks.wide;
export const strikeDamage = (p: Player): number => RULES.strike.damage + heroDamage(p) - RULES.units.hero.damage;
export const strikeCooldown = (p: Player): number =>
  Math.round(RULES.strike.cooldown * (1 - RULES.perks.quick * p.perks.quick));
export const carryLoad = (p: Player): number => RULES.carry + p.perks.carrier * RULES.perks.carrier;
export const gatherTicks = (p: Player): number =>
  Math.round(RULES.gatherTicks * (1 - RULES.upgrades.tools.effect * p.base.tools));
export const trainTicks = (p: Player): number =>
  Math.round(RULES.trainTicks * (1 - RULES.upgrades.hall.effect * (p.base.hall - 1)));

/** Damage of a player's unit that is not the hero. */
export function peopleDamage(p: Player, kind: UnitKind): number {
  const base = RULES.units[kind].damage;
  if (kind !== "soldier") return base;
  return base * (1 + RULES.upgrades.weapons.effect * p.base.weapons) * (1 + RULES.perks.leader * p.perks.leader);
}
export function peopleMaxHp(p: Player, kind: UnitKind): number {
  if (kind === "hero") return heroMaxHp(p);
  const base = RULES.units[kind].hp;
  return kind === "soldier" ? base * (1 + RULES.upgrades.armor.effect * p.base.armor) : base;
}

// ------------------------------------------------------------------ upgrades

export function upgradeCost(p: Player, k: UpgradeKind): { food: number; wood: number } | null {
  const costs = RULES.upgrades[k].costs;
  const done = k === "hall" ? p.base.hall - 1 : p.base[k];
  const c = costs[done];
  return c ? { food: c[0], wood: c[1] } : null;
}

/** Why an upgrade cannot be bought now, or null if it can. */
export function cannotUpgrade(p: Player, k: UpgradeKind, outposts: number): "max" | "hall" | "outposts" | "cost" | null {
  const cost = upgradeCost(p, k);
  if (!cost) return "max";
  if (k !== "hall" && p.base[k] >= p.base.hall) return "hall";
  if (k === "hall" && outposts < RULES.upgrades.hall.outposts[p.base.hall - 1]!) return "outposts";
  return p.food < cost.food || p.wood < cost.wood ? "cost" : null;
}

// -------------------------------------------------------------- levels, items

/** A hero can only grow as far as the kingdom behind it. */
export const levelCap = (p: Player): number => RULES.hero.levelsPerHall * p.base.hall;

export const xpForNext = (level: number): number => RULES.hero.xpBase + RULES.hero.xpStep * (level - 1);

/** Three different perks that can still grow. Fewer only when nearly everything is full. */
export function drawPerks(p: Player, rng: Rng): PerkId[] {
  const pool = PERKS.filter((k) => p.perks[k] < RULES.hero.perkMax);
  const out: PerkId[] = [];
  while (out.length < 3 && pool.length) out.push(pool.splice(rng.int(pool.length), 1)[0]!);
  return out;
}

/** Better things turn up as the nest grows older. */
export function rollItem(rng: Rng, nestLevel: number, atLeast = 1): Item {
  const r = rng.next() + (nestLevel - 1) * 0.08;
  const tier = Math.max(atLeast, r > 0.92 ? 3 : r > 0.62 ? 2 : 1) as Item["tier"];
  return { slot: SLOTS[rng.int(SLOTS.length)]!, tier, look: rng.int(4) };
}

// ------------------------------------------------------------------ missions

type Step = [kind: MissionKind, goal: number, food: number, wood: number, xp: number, item?: boolean];

/** The opening teaches the game one idea at a time; after it, missions are made up as needed. */
const OPENING: readonly Step[] = [
  ["wood", 30, 20, 40, 10],
  ["outpost", 1, 40, 40, 15],
  ["kill", 4, 60, 0, 15, true],
  ["house", 1, 60, 30, 15],
  ["soldiers", 6, 40, 60, 20],
  ["upgrade", 1, 80, 60, 25, true],
  ["kill", 12, 80, 60, 30],
  ["outpost", 2, 80, 80, 30],
  ["hall", 2, 120, 100, 40, true],
];
/** Counted from the moment the mission is given; the others look at the state of things as it is. */
const COUNTED: readonly MissionKind[] = ["gather", "wood", "kill", "upgrade"];

export function nextMission(p: Player, number: number, outposts: number): Mission {
  let step = OPENING[number];
  if (!step) {
    const n = number - OPENING.length;
    const reward = 80 + 20 * n;
    const canUpgrade = UPGRADES.some((k) => upgradeCost(p, k) && (k === "hall" || p.base[k] < p.base.hall));
    const turn = n % 4;
    if (turn === 1 && outposts < 6) step = ["outpost", outposts + 1, reward, reward, 40];
    else if (turn === 3 && canUpgrade) step = ["upgrade", 1, reward, reward, 40 + 5 * n, true];
    else if (turn % 2 === 0) step = ["kill", 14 + 4 * n, reward, reward, 40 + 6 * n, turn === 2];
    else step = ["gather", 250 + 60 * n, reward, reward, 40 + 5 * n, true];
  }
  const [kind, goal, food, wood, xp, item] = step;
  // A lesson already learned counts: whoever upgraded early need not do it again.
  const learned = number < OPENING.length && kind === "upgrade";
  const from = COUNTED.includes(kind) && !learned ? measure(p, kind, 0, outposts) : 0;
  return { number, kind, goal, from, food, wood, xp, item: item ?? false };
}

function measure(p: Player, kind: MissionKind, soldiers: number, outposts: number): number {
  switch (kind) {
    case "gather":
      return p.stats.gathered;
    case "wood":
      return p.stats.wood;
    case "kill":
      return p.stats.kills;
    case "house":
      return p.stats.houses;
    case "upgrade":
      return p.stats.upgrades;
    case "hall":
      return p.base.hall;
    case "soldiers":
      return soldiers;
    case "outpost":
      return outposts;
  }
}

export function missionProgress(p: Player, soldiers: number, outposts: number): number {
  const m = p.mission;
  return Math.max(0, Math.min(m.goal, measure(p, m.kind, soldiers, outposts) - m.from));
}

/** Buildings that people live and store things in; they also hold land. */
export const holdsLand = (kind: BuildingKind): boolean => RULES.buildings[kind].radius > 0;
