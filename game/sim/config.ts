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
    regrowEvery: 20, // land that is used up recovers, so that nobody is ever stuck without wood
  },

  start: { food: 120, wood: 120, workers: 6, soldiers: 2 },
  antStart: { food: 150, workers: 26, soldiers: 26 },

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
    queen: { hp: 7000, damage: 14, cooldown: 10, speed: 0, sight: 8 },
  },
  reach: 1.1,
  queenReach: 2.2,
  queenTargets: 3, // she bites several at once, so a handful of people is not enough

  strike: { radius: 2.8, damage: 22, cooldown: 60 },
  respawnTicks: 300,
  healPerTick: 0.4,
  healRadius: 5,
  guardRadius: 13, // soldiers meet enemies this close to any of their buildings
  nestRadius: 12, // in defence, even worker ants fight this close to the nest
  /** The queen recovers while no enemy is in sight, so picking at her does not work. */
  queenHeal: 1,

  /** Pairs of [food, wood], one for each step. `effect` is the share gained per step. */
  upgrades: {
    // The hall: faster training and room for more people. It asks for outposts, so a kingdom has to grow.
    hall: { costs: [[160, 160], [380, 380]], effect: 0.2, outposts: [1, 3], pop: 6, hp: 300 },
    tools: { costs: [[70, 70], [170, 170], [320, 320]], effect: 0.15 },
    weapons: { costs: [[60, 90], [140, 200], [280, 360]], effect: 0.2 },
    armor: { costs: [[90, 60], [200, 140], [360, 280]], effect: 0.2 },
  },
  hero: { xpBase: 30, xpStep: 25, levelsPerHall: 4, hpPerLevel: 10, damagePerLevel: 0.6, perkMax: 3 },
  /** Gain per copy of a perk: shares, except vigor (health), wide (cells) and carrier (units). */
  perks: { blade: 0.2, vigor: 40, swift: 0.08, wide: 0.5, quick: 0.15, leader: 0.1, carrier: 1 },
  /** Gain by tier: damage, health, speed. */
  gear: { weapon: [2, 4, 7], head: [25, 50, 90], cloak: [0.05, 0.1, 0.16] },
  xp: { antWorker: 3, antSoldier: 8, queen: 0 },
  loot: { chance: { antWorker: 0.02, antSoldier: 0.1 }, reach: 1.3, lasts: 1200, salvage: 20 },
  builders: 4,

  /** The nest grows up: every step, ant soldiers get tougher by `effect`. */
  nest: { levelEvery: 5400, maxLevel: 5, effect: 0.12 },

  buildings: {
    hall: { hp: 800, wood: 0, work: 0, radius: 12, pop: 15 },
    outpost: { hp: 300, wood: 110, work: 300, radius: 9, pop: 11 },
    tower: { hp: 240, wood: 70, work: 200, radius: 0, pop: 0 },
    house: { hp: 200, wood: 60, work: 160, radius: 0, pop: 7 },
    farm: { hp: 160, wood: 80, work: 200, radius: 0, pop: 0 },
  },
  outpostSpacing: 8,
  outpostReach: 6, // how far beyond the border an outpost may be founded
  nestKeepOut: 9,
  buildingGap: 2.6,
  farm: { every: 25, perHallLevel: 2 }, // one food every so many ticks; farms allowed per hall level
  tower: { range: 6, damage: 8, cooldown: 9 },

  alarm: { deposit: 1, evaporation: 0.004, threshold: 0.15, reportCooldown: 300 },
  trail: { length: 60, evaporation: 0.01, threshold: 0.05 },
} as const;
