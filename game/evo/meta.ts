/** What stays between runs: parts, forms, how far each map is, and what the ants remember about the player. */
import { emptyMemory, type Memory } from "./battle.ts";
import { FORM_IDS, FORMS, FRAGMENTS, ITEMS, MAX_LEVEL, noTune, table, topGrade, TRIBES, TUNE, TUNE_CAP, TUNE_STATS, tuneParts, type Bag, type FormId, type Item, type Recipe, type Tribe, type Tune, type TuneStat } from "./data.ts";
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
  tune: Partial<Record<FormId, Tune>>; // tune-up levels of each form
  grade: Partial<Record<FormId, number>>; // highest grade reached: 0 Normal to 3 God
  look: Partial<Record<FormId, number>>; // the grade it wears, if not its highest
}

const perTribe = <T>(make: () => T): Record<Tribe, T> => Object.fromEntries(TRIBES.map((t) => [t, make()])) as Record<Tribe, T>;

export const newSave = (): Save => ({
  version: 2, bag: {}, frags: {}, pouch: { ...TUTORIAL }, forms: ["sprout"], active: "sprout", open: perTribe(() => 1), beat: perTribe(() => 0), auto: false, opinions: perTribe(newOpinion), memory: emptyMemory(), runs: 0, tune: {}, grade: {}, look: {},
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
  for (const f of s.forms) {
    const g = whole((raw.grade as Record<string, unknown> | undefined)?.[f], 1, topGrade(f), 0);
    if (g) s.grade[f] = g;
    const l = whole((raw.look as Record<string, unknown> | undefined)?.[f], 0, g - 1, -1);
    if (l >= 0) s.look[f] = l;
    const t = (raw.tune as Record<string, Partial<Tune>> | undefined)?.[f];
    if (!t || typeof t !== "object") continue;
    const levels = noTune();
    for (const k of TUNE_STATS) levels[k] = whole(t[k], 0, TUNE_CAP[g]!, 0);
    if (TUNE_STATS.some((k) => levels[k])) s.tune[f] = levels;
  }
  return s;
}

export function add(bag: Bag, item: Item, n = 1): void {
  bag[item] = (bag[item] ?? 0) + n;
}

/** What a run found becomes the player's only when the run ends, won or lost. Leaving a run early leaves it behind. */
export function bank(s: Save, found: Bag, frags: Bag): void {
  for (const [i, n] of Object.entries(found) as [Item, number][]) add(s.bag, i, n);
  for (const [i, n] of Object.entries(frags) as [Item, number][]) add(s.frags, i, n);
}

/** A save as text the player can copy: to keep it, to move it to another device, or to send with a bug report. */
const CODE = "MEVO.";
export const saveCode = (s: Save): string => CODE + btoa(JSON.stringify(s));
/** The save a code holds, or null if it is not a code of this game. It goes through readSave: nothing in it is trusted. */
export function readCode(code: string): Save | null {
  const text = code.replace(/\s+/g, ""); // chat apps break long lines
  if (!text.startsWith(CODE)) return null;
  try {
    const json = atob(text.slice(CODE.length));
    const raw = JSON.parse(json) as { version?: unknown } | null;
    if (!raw || typeof raw !== "object" || (raw.version !== 1 && raw.version !== 2)) return null;
    return readSave(json);
  } catch {
    return null;
  }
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
  pay(s, r);
  s.forms.push(to);
  s.active = to;
  return true;
}

function pay(s: Save, r: Recipe): void {
  s.bag[r.seed]! -= r.seeds;
  for (const p of r.parts) s.bag[p.item]! -= 1;
}

export const gradeOf = (s: Save, f: FormId): number => s.grade[f] ?? 0;
/** The grade a form wears: its highest unless the player chose an older look. */
export const lookOf = (s: Save, f: FormId): number => Math.min(s.look[f] ?? gradeOf(s, f), gradeOf(s, f));
export function gradeProblem(s: Save, f: FormId): "form" | "max" | "seeds" | "parts" | null {
  const r = FORMS[f].recipes[0];
  if (!s.forms.includes(f) || !r) return "form";
  if (gradeOf(s, f) >= topGrade(f)) return "max";
  const why = missing(s, r);
  return why === "form" ? "form" : why;
}
/** Fuse a form again with its own (first) recipe: one grade up, wearing the new look. */
export function gradeUp(s: Save, f: FormId): boolean {
  if (gradeProblem(s, f)) return false;
  pay(s, FORMS[f].recipes[0]!);
  s.grade[f] = gradeOf(s, f) + 1;
  delete s.look[f];
  return true;
}
export function wear(s: Save, f: FormId, grade: number): boolean {
  if (!s.forms.includes(f) || grade < 0 || grade > gradeOf(s, f)) return false;
  if (grade === gradeOf(s, f)) delete s.look[f];
  else s.look[f] = grade;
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

export const tuneOf = (s: Save, f: FormId): Tune => ({ ...noTune(), ...s.tune[f] });
export const tuneCap = (s: Save, f: FormId): number => TUNE_CAP[gradeOf(s, f)]!;
/** Parts that could tune a form: whole ones, and those its fragments would make. */
export const spareParts = (s: Save, f: FormId): number =>
  tuneParts(f).reduce((a, i) => a + has(s.bag, i) + Math.floor(has(s.frags, i) / (FRAGMENTS[i] ?? 1)), 0);
/** What the next level of a stat costs. */
export const tuneCost = (s: Save, f: FormId, stat: TuneStat): { parts: number; coins: number } => {
  const n = tuneOf(s, f)[stat] + 1;
  return { parts: n, coins: TUNE.coins * n };
};
export function tuneProblem(s: Save, f: FormId, stat: TuneStat): "form" | "max" | "parts" | "coins" | null {
  if (!s.forms.includes(f) || !tuneParts(f).length) return "form";
  if (tuneOf(s, f)[stat] >= tuneCap(s, f)) return "max";
  const c = tuneCost(s, f, stat);
  if (spareParts(s, f) < c.parts) return "parts";
  if (has(s.bag, "gearCoin") < c.coins) return "coins";
  return null;
}
/** One level up. Takes whole parts first, the most plentiful kind each time, then puts fragments together. */
export function tune(s: Save, f: FormId, stat: TuneStat): boolean {
  if (tuneProblem(s, f, stat)) return false;
  const c = tuneCost(s, f, stat);
  const kinds = tuneParts(f);
  for (let n = 0; n < c.parts; n++) {
    let pick = kinds.filter((i) => has(s.bag, i)).sort((a, b) => has(s.bag, b) - has(s.bag, a))[0];
    if (!pick) {
      pick = kinds.filter((i) => has(s.frags, i) >= (FRAGMENTS[i] ?? 1)).sort((a, b) => has(s.frags, b) - has(s.frags, a))[0]!;
      assemble(s, pick);
    }
    s.bag[pick]! -= 1;
    if (!s.bag[pick]) delete s.bag[pick];
  }
  s.bag.gearCoin! -= c.coins;
  s.tune[f] = { ...tuneOf(s, f), [stat]: tuneOf(s, f)[stat] + 1 };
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
/**
 * What a beaten queen gives, the only source of Heart and Legendary Core. The plan said 1-3 heart fragments,
 * 5% a whole heart and 30% a core; the owner chose slower (option D, 2026-12-27): bots took 45-114 minutes to
 * tier 5 with the plan's numbers and 2-10.5 hours with these.
 */
export const QUEEN_DROP = { heart: [1, 1] as [number, number], wholeHeart: 0, core: 0.05 };
export function queenLoot(t: Tribe, level: number, rng: Rng): Loot {
  const tb = table(t, level);
  const loot: Loot = { bag: utilityLoot("Queen", roll(rng)), frags: {} };
  add(loot.bag, tb.seed);
  if (tb.heart) {
    const [lo, hi] = QUEEN_DROP.heart;
    add(loot.frags, tb.heart, lo + rng.int(hi - lo + 1));
    if (rng.next() < QUEEN_DROP.wholeHeart) add(loot.bag, tb.heart);
  }
  if (tb.core && rng.next() < QUEEN_DROP.core) add(loot.frags, tb.core);
  return loot;
}

/** Autoplay is earned map by map, level by level: only where the player has already won themself. */
export const mayAuto = (s: Save, t: Tribe, level: number): boolean => level <= s.beat[t];
