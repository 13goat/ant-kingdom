/** Owner 0 is the ant kingdom; players are 1, 2, ... */
export const ANTS = 0;

export type UnitKind = "worker" | "soldier" | "hero" | "antWorker" | "antSoldier" | "queen";
export const UNIT_KINDS: readonly UnitKind[] = [
  "worker", "soldier", "hero", "antWorker", "antSoldier", "queen",
];
export type BuildingKind = "hall" | "outpost" | "tower" | "house" | "farm";
export const BUILDING_KINDS: readonly BuildingKind[] = ["hall", "outpost", "tower", "house", "farm"];
/** What a player can found; the hall is given. */
export type Buildable = Exclude<BuildingKind, "hall">;
export const BUILDABLE: readonly Buildable[] = ["outpost", "house", "farm", "tower"];

/** What soldiers do: guard the buildings, or follow the hero. */
export type Stance = "guard" | "follow";
/** What workers gather; "auto" keeps the stores level. */
export type Focus = "auto" | "food" | "wood";

export type UpgradeKind = "hall" | "tools" | "weapons" | "armor";
export type PerkId = "blade" | "vigor" | "swift" | "wide" | "quick" | "leader" | "carrier";
export type Slot = "weapon" | "head" | "cloak";
export interface Item {
  slot: Slot;
  tier: 1 | 2 | 3;
  look: number; // only for the picture
}
/** Something an ant dropped, waiting for a hero to walk over it. */
export interface Loot extends Item {
  id: number;
  x: number;
  y: number;
  until: number;
}

export type MissionKind = "gather" | "wood" | "kill" | "outpost" | "house" | "soldiers" | "upgrade" | "hall";
export interface Mission {
  number: number;
  kind: MissionKind;
  goal: number;
  from: number; // the count when the mission was given
  food: number;
  wood: number;
  xp: number;
  item: boolean;
}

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
  soldiersWanted: number;
  stance: Stance;
  focus: Focus;
  base: Record<UpgradeKind, number>;
  xp: number;
  level: number;
  perks: Record<PerkId, number>;
  /** Perks to choose from; empty when no level is waiting. */
  offer: PerkId[];
  waitingLevels: number;
  gear: Record<Slot, Item | null>;
  mission: Mission;
  heroId: number;
  moveX: number;
  moveY: number;
  strikeCooldown: number;
  respawn: number;
  training: number;
  alive: boolean;
  stats: { gathered: number; wood: number; kills: number; lost: number; built: number; houses: number; upgrades: number; missions: number };
}

export type QueenMood = "forage" | "arm" | "raid" | "defend";

export type GameEvent =
  | { t: "raid"; x: number; y: number }
  | { t: "heroDown" | "heroBack"; player: number }
  | { t: "denied"; player: number; why: string }
  | { t: "built" | "destroyed"; player: number; kind: BuildingKind; x: number; y: number }
  | { t: "strike"; player: number; x: number; y: number }
  | { t: "hit"; x: number; y: number }
  | { t: "xp"; player: number; n: number; x: number; y: number }
  | { t: "level"; player: number; level: number; x: number; y: number }
  | { t: "item"; player: number; item: Item; kept: boolean }
  | { t: "mission"; player: number; mission: Mission }
  | { t: "upgraded"; player: number; kind: UpgradeKind; level: number }
  | { t: "nest"; level: number }
  | { t: "end"; result: Result };

/** "win": the queen is dead. "lose": no player hall is left. "time": the round ran out. */
export type Result = "win" | "lose" | "time";
