/** What stays between runs: parts, forms, how far each map is, and what the ants remember about the player. */
import { emptyMemory, type Memory } from "./battle.ts";
import { DROPS, FORM_IDS, FORMS, ITEMS, MAX_LEVEL, TRIBES, type Bag, type FormId, type Item, type Recipe, type Tribe } from "./data.ts";
import { newOpinion, type Opinion } from "./field.ts";
import type { Rng } from "../sim/rng.ts";

export interface Save {
  version: 1;
  bag: Bag;
  forms: FormId[];
  active: FormId;
  open: Record<Tribe, number>; // highest level that may be chosen
  opinions: Record<Tribe, Opinion>; // each queen remembers for herself
  memory: Memory; // the soldiers share what they learned in battles
  runs: number;
}

const perTribe = <T>(make: () => T): Record<Tribe, T> => Object.fromEntries(TRIBES.map((t) => [t, make()])) as Record<Tribe, T>;

export const newSave = (): Save => ({
  version: 1, bag: {}, forms: ["sprout"], active: "sprout", open: perTribe(() => 1), opinions: perTribe(newOpinion), memory: emptyMemory(), runs: 0,
});

/** A save read back from the browser. Anything that does not look right is dropped, not trusted. */
export function readSave(text: string | null): Save {
  const s = newSave();
  let raw: Partial<Save> | null;
  try {
    raw = JSON.parse(text ?? "null") as Partial<Save> | null;
  } catch {
    return s;
  }
  if (!raw || raw.version !== 1) return s;
  const whole = (v: unknown, low: number, high: number, other: number): number =>
    typeof v === "number" && Number.isInteger(v) && v >= low && v <= high ? v : other;
  for (const i of ITEMS) {
    const n = whole(raw.bag?.[i], 1, 1e6, 0);
    if (n) s.bag[i] = n;
  }
  if (Array.isArray(raw.forms)) s.forms = FORM_IDS.filter((f) => f === "sprout" || raw.forms!.includes(f));
  if (raw.active && s.forms.includes(raw.active)) s.active = raw.active;
  s.runs = whole(raw.runs, 0, 1e9, 0);
  const copyNumbers = (to: Record<string, unknown>, from: unknown): void => {
    if (typeof from !== "object" || from === null) return;
    for (const [k, v] of Object.entries(to)) {
      const w = (from as Record<string, unknown>)[k];
      if (typeof v === "object") copyNumbers(v as Record<string, unknown>, w);
      else if (typeof w === "number" && Number.isFinite(w) && w >= 0) to[k] = w;
    }
  };
  for (const t of TRIBES) {
    s.open[t] = whole(raw.open?.[t], 1, MAX_LEVEL, 1);
    copyNumbers(s.opinions[t] as unknown as Record<string, unknown>, raw.opinions?.[t]);
  }
  copyNumbers(s.memory as unknown as Record<string, unknown>, raw.memory);
  return s;
}

export function add(bag: Bag, item: Item, n = 1): void {
  bag[item] = (bag[item] ?? 0) + n;
}

/** Why a recipe cannot be used yet, or null if it can. */
export function missing(s: Save, r: Recipe): "form" | "parts" | null {
  if (!s.forms.includes(r.from)) return "form";
  return Object.entries(r.needs).every(([i, n]) => (s.bag[i as Item] ?? 0) >= n) ? null : "parts";
}

/** Use up the parts and gain the form. The earlier form is kept: the player may go back to it. */
export function evolve(s: Save, to: FormId, recipe: number): boolean {
  const r = FORMS[to].recipes[recipe];
  if (!r || s.forms.includes(to) || missing(s, r)) return false;
  for (const [i, n] of Object.entries(r.needs)) s.bag[i as Item]! -= n;
  s.forms.push(to);
  s.active = to;
  return true;
}

/** The soldier guards its tribe's weapon and armour. */
export function soldierLoot(t: Tribe, rng: Rng): Item {
  return rng.next() < 0.55 ? DROPS[t].weapon : DROPS[t].part4;
}
/** The queen always leaves a heart, and sometimes the rare one. */
export function queenLoot(t: Tribe, level: number, rng: Rng): Item[] {
  const loot: Item[] = [DROPS[t].heart3];
  if (rng.next() < 0.15 + 0.12 * level) loot.push(DROPS[t].heart4);
  return loot;
}
