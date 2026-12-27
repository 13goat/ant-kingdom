/**
 * Mutant ants, the owner's Danger Event (2026-12-27). Pictures and class numbers come from the owner's
 * Metal-EVO-V9-Mutant-Ant-Animation pack (config/mutant.json, written by art.py).
 *
 * When the player plays a tier 2 form or higher, a run has a 30% chance of one mutant, in wave 2 or 3.
 * It comes from the far door and chases the robot. If it reaches it, a 1-on-1 battle starts, darker than
 * the queen's. If the robot stays away until the mutant's time runs out, it leaves by itself.
 * Losing the battle costs health, not the run (owner); winning gives a whole rare part and Gear Coin.
 */
import mutant from "./config/mutant.json";
import { levelPower, table, type Bag, type Item, type Tribe } from "./data.ts";

export const MUTANTS = ["dark", "death", "mad", "berserk"] as const;
export type MutantKind = (typeof MUTANTS)[number];
export interface MutantClass { label: string; role: string; color: string; renderScale: number; hp: number; atk: number | [number, number]; def: number; spd: number; seconds: number }
export const MUTANT_CLASS = mutant.kinds as Record<MutantKind, MutantClass>;
export const MUTANT_PIVOT = mutant.pivot as [number, number];
export const MUTANT_FRAME_MS = mutant.frameMs as number[];
export const attackName = (t: Tribe, k: MutantKind): string => (mutant.attacks as Record<string, string>)[`${t}-${k}`] ?? "";

/** The rules around the pack's class numbers; first guesses, checked with bots. */
export const DANGER = {
  chance: 0.3, // per run, for forms of tier 2 and up (owner)
  minTier: 2,
  madTier: 3, // the fast one only from tier 3, so a tier 2 robot can always outrun something
  delay: [6, 16] as [number, number], // seconds into its wave
  speed: 130, // pixels a second at spd 1 (the robot walks 235-325)
  catch: 70, // how near it must come
  time: 0.5, // of the pack's seconds (25-45): a whole minute of running in one arena was more chore than thrill
  /** The pack's numbers are relative; a soldier's battle (100 HP, power 15) times half the class number. */
  hp: 50, power: 8.5,
  defStep: 0.25, // each point of DEF above 1 takes 25% off the player's blows
  lostHp: 0.15, // the robot comes back from a lost battle with 15% of its health (owner: costs health, not the run)
  coins: 20,
};

/** The battle against a mutant at a map level: hit points, power, how hard it is to hurt, and its rage. */
export function mutantBattle(k: MutantKind, level: number): { hp: number; power: number; guard: number; rage: number } {
  const c = MUTANT_CLASS[k];
  const p = levelPower(level);
  const [atk, top] = Array.isArray(c.atk) ? c.atk : [c.atk, c.atk];
  return {
    hp: Math.round(DANGER.hp * c.hp * p),
    power: DANGER.power * atk * p ** 0.85,
    guard: 1 + DANGER.defStep * (c.def - 1),
    rage: top / atk, // Berserk: x2 at full health up to x5 near the end
  };
}

/**
 * A beaten mutant leaves a whole rare part of this map and level, and coins: a heart if the level has one
 * (only queens drop hearts), else the weapon, else the signature. Never the Legendary Core: that is the
 * tier 5 bottleneck the owner chose (option D), and a whole one is five queen wins' worth of luck.
 */
export function mutantLoot(t: Tribe, level: number): { bag: Bag; frags: Bag } {
  const tb = table(t, level);
  const part: Item = tb.heart ?? tb.weapon ?? tb.signature;
  return { bag: { [part]: 1, gearCoin: DANGER.coins }, frags: {} };
}
