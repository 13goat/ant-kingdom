/** What stays between runs: parts, forms, how far each map is, and what the ants remember about the player. */
import { emptyMemory, type Memory } from "./battle.ts";
import { FORM_IDS, FORMS, FRAGMENTS, ITEMS, MAX_LEVEL, table, TRIBES, type Bag, type FormId, type Item, type Recipe, type Tribe } from "./data.ts";
import { pouchProblem, TUTORIAL, utility, utilityLoot } from "./utility.ts";
import { newOpinion, type Opinion } from "./field.ts";
import type { Rng } from "../sim/rng.ts";

export interface Save {
  version: 2;
  bag: Bag; // whole parts, seeds, utility items, scrap and coins
  frags: Bag; // fragments of parts, by the part they make
  pouch: Bag; // utility items packed for the field and battles; kept packed between runs
  forms: FormId[];
  active: FormId;
  open: Record<Tribe, number>; // highest level that may be chosen
  beat: Record<Tribe, number>; // highest level the player has won by their own hand: autoplay may farm up to it
  auto: boolean; // the player left autoplay on
  opinions: Record<Tribe, Opinion>; // each queen remembers for herself
  memory: Memory; // the soldiers share what they learned in battles
  runs: number;
}

const perTribe = <T>(make: () => T): Record<Tribe, T> => Object.fromEntries(TRIBES.map((t) => [t, make()])) as Record<Tribe, T>;

export const newSave = (): Save => ({
  version: 2, bag: {}, frags: {}, pouch: { ...TUTORIAL }, forms: ["sprout"], active: "sprout", open: perTribe(() => 1), beat: perTribe(() => 0), auto: false, opinions: perTribe(newOpinion), memory: emptyMemory(), runs: 0,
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
  if (!raw || (raw.version as number) !== 1 && raw.version !== 2) return s;
  const whole = (v: unknown, low: number, high: number, other: number): number =>
    typeof v === "number" && Number.isInteger(v) && v >= low && v <= high ? v : other;
  // Version 1 had whole parts only; they stay whole. Its players get the tutorial items too.
  const copyBag = (to: Bag, from: Bag | undefined): void => {
    for (const k of Object.keys(to) as Item[]) delete to[k];
    for (const i of ITEMS) {
      const n = whole(from?.[i], 1, 1e6, 0);
      if (n) to[i] = n;
    }
  };
  copyBag(s.bag, raw.bag);
  if (raw.version === 2) {
    copyBag(s.frags, raw.frags);
    if (raw.pouch && typeof raw.pouch === "object") copyBag(s.pouch, raw.pouch);
    if (pouchProblem(s.pouch)) s.pouch = {};
  }
  if (Array.isArray(raw.forms)) s.forms = FORM_IDS.filter((f) => f === "sprout" || raw.forms!.includes(f));
  if (raw.active && s.forms.includes(raw.active)) s.active = raw.active;
  s.runs = whole(raw.runs, 0, 1e9, 0);
  s.auto = raw.auto === true;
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
    s.beat[t] = whole(raw.beat?.[t], 0, MAX_LEVEL, s.open[t] - 1); // older saves: every opened level was beaten
    copyNumbers(s.opinions[t] as unknown as Record<string, unknown>, raw.opinions?.[t]);
  }
  copyNumbers(s.memory as unknown as Record<string, unknown>, raw.memory);
  return s;
}

export function add(bag: Bag, item: Item, n = 1): void {
  bag[item] = (bag[item] ?? 0) + n;
}

const has = (bag: Bag, i: Item): number => bag[i] ?? 0;

/** Why a recipe cannot be used yet, or null if it can. */
export function missing(s: Save, r: Recipe): "form" | "seeds" | "parts" | null {
  if (!s.forms.includes(r.from)) return "form";
  if (has(s.bag, r.seed) < r.seeds) return "seeds";
  return r.parts.every((p) => has(s.bag, p.item) >= 1) ? null : "parts";
}

/** Use up the seeds and one of each part, and gain the form. The earlier form is kept: the player may go back to it. */
export function evolve(s: Save, to: FormId, recipe: number): boolean {
  const r = FORMS[to].recipes[recipe];
  if (!r || s.forms.includes(to) || missing(s, r)) return false;
  s.bag[r.seed]! -= r.seeds;
  for (const p of r.parts) s.bag[p.item]! -= 1;
  s.forms.push(to);
  s.active = to;
  return true;
}

/** Put fragments together into one whole part. */
export function assemble(s: Save, item: Item): boolean {
  const n = FRAGMENTS[item];
  if (!n || has(s.frags, item) < n) return false;
  s.frags[item]! -= n;
  add(s.bag, item);
  return true;
}

/** Make one utility item in the workshop. */
export function craft(s: Save, item: Item): boolean {
  const u = utility(item);
  if (!u || Object.entries(u.cost).some(([i, n]) => has(s.bag, i as Item) < n!)) return false;
  for (const [i, n] of Object.entries(u.cost)) s.bag[i as Item]! -= n!;
  add(s.bag, item);
  return true;
}

/** Move one item between the bag and the pouch; refused if the pouch would break its rules. */
export function pack(s: Save, item: Item, n: 1 | -1): boolean {
  if (n > 0 ? has(s.bag, item) < 1 : has(s.pouch, item) < 1) return false;
  const next = { ...s.pouch, [item]: has(s.pouch, item) + n };
  if (!next[item]) delete next[item];
  if (n > 0 && pouchProblem(next)) return false;
  s.pouch = next;
  add(s.bag, item, -n);
  return true;
}

/** What a battle or a field drop gives: whole items, and fragments of parts. */
export interface Loot { bag: Bag; frags: Bag }
const roll = (rng: Rng) => (): number => rng.next();
const some = (rng: Rng): number => 1 + rng.int(3); // 1 to 3, all as likely

/** The crafting plan: a soldier guards weapon fragments, from tier 4 tables on. */
export function soldierLoot(t: Tribe, level: number, rng: Rng): Loot {
  const tb = table(t, level);
  const loot: Loot = { bag: utilityLoot("Soldier", roll(rng)), frags: {} };
  if (tb.weapon) {
    add(loot.frags, tb.weapon, some(rng));
    if (rng.next() < 0.05) add(loot.bag, tb.weapon);
  }
  return loot;
}
/** The crafting plan: the queen leaves a seed, heart fragments from tier 3, and Legendary Core fragments at tier 5. */
export function queenLoot(t: Tribe, level: number, rng: Rng): Loot {
  const tb = table(t, level);
  const loot: Loot = { bag: utilityLoot("Queen", roll(rng)), frags: {} };
  add(loot.bag, tb.seed);
  if (tb.heart) {
    add(loot.frags, tb.heart, some(rng));
    if (rng.next() < 0.05) add(loot.bag, tb.heart);
  }
  if (tb.core && rng.next() < 0.3) add(loot.frags, tb.core);
  return loot;
}

/** Autoplay is earned map by map, level by level: only where the player has already won themself. */
export const mayAuto = (s: Save, t: Tribe, level: number): boolean => level <= s.beat[t];
