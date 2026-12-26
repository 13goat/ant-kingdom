/**
 * Utility items, from the owner's utility plan (evo/config/utility.json, made by `npm run evo-plans`).
 * Phase P0 is in the game: Scrap and Gear Coin, a workshop with four recipes, a pouch of three slots,
 * Rocket Boost and Radar in the field, Repair Kit in the field and in battle, Energy Shield in battle.
 */
import plan from "./config/utility.json";
import { itemId, type Bag, type Item } from "./data.ts";

interface PlanItem { id: string; th: string; effect: string; rule: string; group: string; mode: string[]; priority: string; cost?: Record<string, number>; cap?: number | null; params: Record<string, number | string | boolean> }
interface PlanDrop { enemy: "Worker" | "Bonus" | "Soldier" | "Queen"; base: Record<string, number>; rolls: { id: string; chance: number; qty: number; phase?: string }[] }
const P = plan as unknown as { items: PlanItem[]; drops: PlanDrop[]; pouch: { slots: number; maxTotal: number; maxPerItem: number }; tutorial: Record<string, number> };

/** Only what P0 turns on. */
export const PHASE = "P0";
const on = (priority = "P0"): boolean => priority <= PHASE;

export interface Utility { id: Item; th: string; effect: string; rule: string; mode: ("field" | "battle" | "lab")[]; cost: Bag; cap: number; params: Record<string, number> }
export const UTILITIES: Utility[] = P.items.filter((i) => i.group === "active" && on(i.priority)).map((i) => ({
  id: itemId(i.id),
  th: i.th,
  effect: i.effect,
  rule: i.rule,
  mode: i.mode as Utility["mode"],
  cost: Object.fromEntries(Object.entries(i.cost ?? {}).map(([k, n]) => [itemId(k), n])) as Bag,
  cap: i.cap ?? P.pouch.maxPerItem,
  params: Object.fromEntries(Object.entries(i.params).filter(([, v]) => typeof v === "number")) as Record<string, number>,
}));
export const utility = (id: Item): Utility | undefined => UTILITIES.find((u) => u.id === id);
export const POUCH = P.pouch;
export const TUTORIAL: Bag = Object.fromEntries(Object.entries(P.tutorial).map(([k, n]) => [itemId(k), n])) as Bag;

export type Enemy = PlanDrop["enemy"];
/** Scrap and coins for beating an enemy: the base amounts, and the rolls that are on in this phase. */
export function utilityLoot(enemy: Enemy, roll: () => number): Bag {
  const d = P.drops.find((x) => x.enemy === enemy)!;
  const bag: Bag = {};
  const add = (id: string, n: number): void => {
    const item = itemId(id);
    if (!on(P.items.find((i) => i.id === id)?.priority)) return;
    bag[item] = (bag[item] ?? 0) + n;
  };
  for (const [id, n] of Object.entries(d.base)) add(id, n);
  for (const r of d.rolls) if (on(r.phase) && roll() * 100 < r.chance) add(r.id, r.qty);
  return bag;
}

/** Why a pouch cannot be packed like this, or null if it can. */
export function pouchProblem(pouch: Bag): string | null {
  const kinds = Object.entries(pouch).filter(([, n]) => n! > 0) as [Item, number][];
  if (kinds.length > POUCH.slots) return `ได้ไม่เกิน ${POUCH.slots} ชนิด`;
  if (kinds.reduce((a, [, n]) => a + n, 0) > POUCH.maxTotal) return `รวมได้ไม่เกิน ${POUCH.maxTotal} ชิ้น`;
  for (const [id, n] of kinds) {
    const u = utility(id);
    if (!u) return "ใส่ได้เฉพาะอุปกรณ์";
    if (n > u.cap) return `ชนิดละไม่เกิน ${u.cap} ชิ้น`;
  }
  return null;
}
