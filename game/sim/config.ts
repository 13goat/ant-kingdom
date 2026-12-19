/**
 * Every number of the game. Times are in ticks (10 per second), distances in cells.
 *
 * `RULES` is the physics: the same for everybody, and the lab may not tune it.
 * `QueenParams` is how the ant queen decides: the only thing the lab may tune (as ADR 0020).
 */
export interface QueenParams {
  /** Share of soldiers when nothing threatens the nest. */
  baseSoldierRatio: number;
  /** Extra share per point of threat. */
  soldierPerThreat: number;
  maxSoldierRatio: number;
  /** Threat needed before the queen orders a raid. */
  raidThreat: number;
  raidMinSoldiers: number;
  /** Share of the soldiers sent on a raid. */
  raidFraction: number;
  raidCooldown: number;
  /** Threat is multiplied by this at every decision. */
  threatDecay: number;
  /** Enemies reported this close to the nest call everyone home. */
  defendRadius: number;
}

export const TICKS_PER_SECOND = 10;

export const RULES = {
  size: 96,
  maxTicks: 45 * 60 * TICKS_PER_SECOND,

  map: {
    rockBlobs: 46,
    nodes: 46,
    nodeSpacing: 6,
    startDistance: 38, // players start at least this far from the nest
    safeRadius: 13, // ants do not wander this close to a start point until someone expands
    regrowEvery: 60,
  },

  start: { food: 120, wood: 120, workers: 6, soldiers: 2 },
  antStart: { food: 150, workers: 26, soldiers: 22 },

  popMax: 80,
  antMax: 130,
  trainTicks: 110,
  trainFood: 30,
  equipWood: 15,
  roleEvery: 15,
  hatchTicks: 95,
  hatchFood: { antWorker: 14, antSoldier: 24 },
  queenEvery: 50,

  gatherTicks: 35,
  carry: 3,
  antCarry: 2,
  nodeCrowd: 5,

  units: {
    worker: { hp: 30, damage: 2, cooldown: 10, speed: 0.22, sight: 6 },
    soldier: { hp: 50, damage: 6, cooldown: 8, speed: 0.24, sight: 8 },
    hero: { hp: 200, damage: 9, cooldown: 6, speed: 0.34, sight: 10 },
    antWorker: { hp: 16, damage: 2, cooldown: 10, speed: 0.23, sight: 5 },
    antSoldier: { hp: 40, damage: 5, cooldown: 9, speed: 0.26, sight: 6 },
    queen: { hp: 3500, damage: 24, cooldown: 10, speed: 0, sight: 8 },
  },
  reach: 1.1,
  queenReach: 2.2,

  strike: { radius: 2.8, damage: 22, cooldown: 60 },
  respawnTicks: 300,
  healPerTick: 0.4,
  healRadius: 5,
  guardRadius: 13, // soldiers meet enemies this close to any of their buildings
  nestRadius: 12, // in defence, even worker ants fight this close to the nest
  /** The queen recovers while no enemy is in sight, so picking at her does not work. */
  queenHeal: 1,

  buildings: {
    hall: { hp: 800, wood: 0, work: 0, radius: 12, pop: 15 },
    outpost: { hp: 300, wood: 110, work: 300, radius: 9, pop: 11 },
    tower: { hp: 240, wood: 70, work: 200, radius: 0, pop: 0 },
  },
  outpostSpacing: 8,
  outpostReach: 6, // how far beyond the border an outpost may be founded
  nestKeepOut: 9,
  tower: { range: 6, damage: 8, cooldown: 9 },

  alarm: { deposit: 1, evaporation: 0.004, threshold: 0.15, reportCooldown: 300 },
  trail: { length: 60, evaporation: 0.01, threshold: 0.05 },
} as const;

export type Policy = "gather" | "expand" | "defend" | "march";

/** What a policy means: the share of soldiers, how many build, and how wood is valued against food. */
export const POLICIES: Record<Policy, { soldiers: number; builders: number; wood: number }> = {
  gather: { soldiers: 0.12, builders: 2, wood: 0.8 },
  expand: { soldiers: 0.2, builders: 7, wood: 1.5 },
  defend: { soldiers: 0.45, builders: 2, wood: 1.2 },
  march: { soldiers: 0.65, builders: 1, wood: 1.2 },
};
