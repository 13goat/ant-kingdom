import type { Policy } from "./config.ts";

/** Owner 0 is the ant kingdom; players are 1, 2, ... */
export const ANTS = 0;

export type UnitKind = "worker" | "soldier" | "hero" | "antWorker" | "antSoldier" | "queen";
export const UNIT_KINDS: readonly UnitKind[] = [
  "worker", "soldier", "hero", "antWorker", "antSoldier", "queen",
];
export type BuildingKind = "hall" | "outpost" | "tower";
export const BUILDING_KINDS: readonly BuildingKind[] = ["hall", "outpost", "tower"];

/** A sighting an ant carries home. The queen only knows what reaches her. */
export interface Sighting {
  x: number;
  y: number;
  weight: number;
}

export interface Unit {
  id: number;
  owner: number;
  kind: UnitKind;
  x: number;
  y: number;
  hp: number;
  maxHp: number;
  cooldown: number;
  heading: number;
  carry: number;
  carryKind: "food" | "wood";
  /** Resource node being worked, or -1. */
  node: number;
  timer: number;
  /** Steps since picking up food: the food trail fades with it. */
  trailSteps: number;
  ignoreTrail: number;
  report: Sighting | null;
  reportCooldown: number;
  fear: number;
  raid: boolean;
}

export interface Building {
  id: number;
  owner: number;
  kind: BuildingKind;
  x: number;
  y: number;
  hp: number;
  maxHp: number;
  /** Work still to do; 0 means finished. */
  work: number;
  cooldown: number;
}

export interface Player {
  id: number;
  food: number;
  wood: number;
  policy: Policy;
  heroId: number;
  moveX: number;
  moveY: number;
  strikeCooldown: number;
  respawn: number;
  training: number;
  alive: boolean;
  stats: { gathered: number; kills: number; lost: number; built: number };
}

export type QueenMood = "forage" | "arm" | "raid" | "defend";

export type GameEvent =
  | { t: "raid"; x: number; y: number }
  | { t: "heroDown" | "heroBack"; player: number }
  | { t: "denied"; player: number; why: string }
  | { t: "built" | "destroyed"; player: number; kind: BuildingKind; x: number; y: number }
  | { t: "strike"; player: number; x: number; y: number }
  | { t: "hit"; x: number; y: number }
  | { t: "end"; result: Result };

/** "win": the queen is dead. "lose": no player hall is left. "time": the round ran out. */
export type Result = "win" | "lose" | "time";
