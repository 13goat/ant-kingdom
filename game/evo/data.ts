import crafting from "./config/crafting.json";

/**
 * Metal EVO: what exists. Forms, items, recipes and drops come from the owner's concept (docs/GameConcept);
 * amounts and rates are first guesses, because the concept gives none.
 */
export type Tribe = "ember" | "gale" | "venom" | "boulder" | "tide";
export const TRIBES: readonly Tribe[] = ["ember", "gale", "venom", "boulder", "tide"];
export type Line = "origin" | "assault" | "speed" | "artillery" | "defense" | "tactical";
export type Tier = 1 | 2 | 3 | 4 | 5;

/** Fire burns jungle, acid eats rock, rock stops wind, wind whips water, water quenches fire. */
const BEATS: Record<Tribe, Tribe> = { ember: "venom", venom: "boulder", boulder: "gale", gale: "tide", tide: "ember" };
export function edge(attacker: Tribe | null, target: Tribe | null): number {
  if (!attacker || !target) return 1;
  return BEATS[attacker] === target ? 1.3 : BEATS[target] === attacker ? 0.8 : 1;
}

export interface TribeInfo {
  name: string;
  place: string;
  color: string;
  line: Line;
  /** The four things in the way, as [middle x, middle y, half width, half height] for feet. */
  blocks: readonly (readonly [number, number, number, number])[];
  ants: { hp: number; speed: number; bite: number; spit: number }; // what is special about its ants
}
export const TRIBE: Record<Tribe, TribeInfo> = {
  ember: { name: "EMBER", place: "Foundry", color: "#ff9563", line: "assault", ants: { hp: 1, speed: 1, bite: 1.2, spit: 1 },
    blocks: [[460, 320, 143, 108], [1210, 320, 143, 108], [460, 645, 143, 108], [1210, 645, 143, 108]] },
  gale: { name: "GALE", place: "Sky Station", color: "#89c9ff", line: "speed", ants: { hp: 0.9, speed: 1.2, bite: 1, spit: 1 },
    blocks: [[440, 476, 152, 130], [1020, 293, 153, 132], [1020, 650, 153, 132]] },
  venom: { name: "VENOM", place: "Bio Garden", color: "#c2e97a", line: "artillery", ants: { hp: 1, speed: 1, bite: 1, spit: 1.3 },
    blocks: [[452, 315, 143, 103], [1155, 315, 143, 103], [595, 645, 143, 103], [1228, 645, 143, 103]] },
  boulder: { name: "BOULDER", place: "Crystal Mine", color: "#cf9ffa", line: "defense", ants: { hp: 1.35, speed: 0.9, bite: 1, spit: 1 },
    blocks: [[340, 458, 135, 105], [835, 255, 135, 105], [835, 692, 135, 105], [1335, 458, 135, 105]] },
  tide: { name: "TIDE", place: "Coral Dome", color: "#6bedd9", line: "tactical", ants: { hp: 1.1, speed: 1.1, bite: 1.1, spit: 1.1 },
    blocks: [[510, 304, 148, 109], [1166, 304, 148, 109], [510, 635, 148, 109], [1166, 635, 148, 109]] },
};

// -------------------------------------------------------------------- items

/** Everything that can be held, in the order of art/items.webp, seven to a row: Evo parts, then utility. */
export const ITEMS = [
  // seeds and tier 2
  "crimsonSeed", "azureSeed", "oliveSeed", "violetSeed", "oceanSeed", "amberSeed", "featherClaw",
  "bronzeJaw", "furryPlate", "finRing",
  // tier 3
  "blazeHeart", "powerClaw", "aeroHeart", "jetTalon", "mortarHeart", "ironJaw", "titanHeart", "domeArmor", "marineHeart", "bladeTail",
  // tier 4
  "pistonHeart", "twinRocket", "hydraulicArm", "turbineHeart", "goldenTalon", "jetWing", "siegeHeart", "twinMortar",
  "fortressJaw", "bunkerHeart", "twinBulldozer", "heavyArmor", "abyssHeart", "razorPincer", "tailRotor",
  // tier 5
  "lionHeart", "tripleMissile", "steelMane", "kingCrown", "stratoHeart", "wingMissiles", "tripleTurbine", "skyReactor",
  "magmaHeart", "siegeCannon", "furnaceJaw", "volcanoCore", "citadelHeart", "twinTurret", "tankTreads", "fortressCore",
  "dragonHeart", "anchorBlades", "coilArmor", "abyssTrident",
  // utility (Metal-EVO-Utility-Item-Plan)
  "repairKit", "rocketBoost", "radar", "energyShield", "scrap", "gearCoin", "magnet", "coolant",
  "shockBomb", "overdrive", "teleporter", "reviveChip", "energyCell", "dataChip", "xPcrystal", "bonusChest",
] as const;
export type Item = (typeof ITEMS)[number];
export type Bag = Partial<Record<Item, number>>;
/** "powerClaw" is shown as "Power Claw". */
export const itemName = (i: Item): string => (i === "xPcrystal" ? "XP Crystal" : i.replace(/([A-Z])/g, " $1").replace(/^./, (c) => c.toUpperCase()));
/** The plans write "PowerClaw"; the game writes "powerClaw". */
export const itemId = (planId: string): Item => {
  const id = (planId[0]!.toLowerCase() + planId.slice(1)) as Item;
  if (!ITEMS.includes(id)) throw new Error(`unknown item ${planId}`);
  return id;
};

// -------------------------------------------------------------------- forms

export const FORM_IDS = [
  "sprout", "clawkit", "pebblepop", "tuskbud", "finbit",
  "blazefang", "jetgriff", "mortoad", "mammothrax", "torpent",
  "ramclaw", "skyrake", "jawfort", "ironhump", "razortide",
  "siegemane", "stratorex", "caldera", "bastion", "abysscoil",
] as const;
export type FormId = (typeof FORM_IDS)[number];
export type Category = "Signature" | "Heart" | "Weapon" | "Legendary Core";
/** One part of a recipe: a whole part is put together from this many fragments. */
export interface Need { item: Item; category: Category; fragments: number }
export interface Recipe { from: FormId; seed: Item; seeds: number; parts: Need[]; cross?: boolean }
export interface Form { id: FormId; name: string; tier: Tier; line: Line; tribe: Tribe | null; recipes: Recipe[] }

const TIER_NAMES = ["", "Origin", "Mutation", "Combat", "Advanced", "Ultimate"] as const;
export const tierName = (t: Tier): string => TIER_NAMES[t];

/** The line of each map, tier 2 to 5. Clawkit, half cat and half bird, is shared by fire and wind. */
export const FAMILY: Record<Tribe, readonly [FormId, FormId, FormId, FormId]> = {
  ember: ["clawkit", "blazefang", "ramclaw", "siegemane"],
  gale: ["clawkit", "jetgriff", "skyrake", "stratorex"],
  venom: ["pebblepop", "mortoad", "jawfort", "caldera"],
  boulder: ["tuskbud", "mammothrax", "ironhump", "bastion"],
  tide: ["finbit", "torpent", "razortide", "abysscoil"],
};

/**
 * Recipes come from the owner's crafting plan (evo/config/crafting.json, made by `npm run evo-plans`):
 * one of each part and some seeds. A cross path (to tier 4 only) asks for the target's seeds: the normal count plus its tier.
 */
interface PlanRecipe { tier: number; seed: string; seedCount: number; from: string; cross: string[]; parts: { id: string; category: Category; fragments: number }[] }
export const FORMS = {} as Record<FormId, Form>;
FORMS.sprout = { id: "sprout", name: "SPROUT", tier: 1, line: "origin", tribe: null, recipes: [] };
for (const t of TRIBES) {
  FAMILY[t].forEach((id, i) => {
    FORMS[id] ??= { id, name: id.toUpperCase(), tier: (i + 2) as Tier, line: id === "clawkit" ? "speed" : TRIBE[t].line, tribe: id === "clawkit" ? null : t, recipes: [] };
  });
}
for (const [name, r] of Object.entries((crafting as { recipes: Record<string, PlanRecipe> }).recipes)) {
  const to = FORMS[name.toLowerCase() as FormId];
  if (!to || to.tier !== r.tier) throw new Error(`crafting plan: ${name} is not a tier ${r.tier} form`);
  const base = { seed: itemId(r.seed), parts: r.parts.map((p) => ({ item: itemId(p.id), category: p.category, fragments: p.fragments })) };
  to.recipes.push({ from: r.from.toLowerCase() as FormId, seeds: r.seedCount, ...base });
  for (const c of r.cross) to.recipes.push({ from: c.toLowerCase() as FormId, seeds: r.seedCount + r.tier, ...base, cross: true });
}
for (const f of FORM_IDS) if (f !== "sprout" && !FORMS[f].recipes.length) throw new Error(`crafting plan: no recipe for ${f}`);

/** How many fragments make one whole part. */
export const FRAGMENTS: Partial<Record<Item, number>> = {};
for (const f of FORM_IDS) for (const r of FORMS[f].recipes) for (const p of r.parts) FRAGMENTS[p.item] = p.fragments;

/**
 * What a map gives at a level: the parts of its line's recipe one tier up (level 1 farms tier 2, level 4 and 5 farm tier 5).
 * So one easy map cannot carry a form far.
 */
export interface Table { tier: Tier; form: FormId; seed: Item; signature: Item; heart: Item | null; weapon: Item | null; core: Item | null }
export function table(t: Tribe, level: number): Table {
  const tier = Math.min(5, level + 1) as Tier;
  const form = FAMILY[t][tier - 2]!;
  const r = FORMS[form].recipes.find((x) => !x.cross)!;
  const of = (c: Category): Item | null => r.parts.find((p) => p.category === c)?.item ?? null;
  return { tier, form, seed: r.seed, signature: of("Signature")!, heart: of("Heart"), weapon: of("Weapon"), core: of("Legendary Core") };
}
/** The lowest level of a map that drops the item, or 0 if no map does. */
export function dropLevel(item: Item): number {
  for (let level = 1; level <= MAX_LEVEL; level++) {
    for (const t of TRIBES) if (Object.values(table(t, level)).includes(item)) return level;
  }
  return 0;
}
/** The maps that drop the item. */
export const whereFrom = (item: Item): Tribe[] =>
  TRIBES.filter((t) => Array.from({ length: MAX_LEVEL }, (_, i) => Object.values(table(t, i + 1))).flat().includes(item));

/** How a form fights. Distances are in pixels of the 1672 x 941 field. */
export interface Stats { hp: number; damage: number; speed: number; every: number; reach: number; skill: number }
const LINE: Record<Line, Stats> = {
  //          health    per hit      pixels/s    s between hits  px         s between skills
  origin: { hp: 1, damage: 1, speed: 265, every: 0.55, reach: 165, skill: 9 },
  assault: { hp: 1.05, damage: 1.15, speed: 265, every: 0.6, reach: 185, skill: 10 },
  speed: { hp: 1, damage: 1, speed: 325, every: 0.4, reach: 165, skill: 6 },
  artillery: { hp: 1.1, damage: 1.3, speed: 250, every: 0.8, reach: 400, skill: 11 },
  defense: { hp: 1.4, damage: 1.05, speed: 235, every: 0.8, reach: 170, skill: 13 },
  tactical: { hp: 1, damage: 0.95, speed: 280, every: 0.65, reach: 245, skill: 10 },
};
export function stats(id: FormId): Stats {
  const f = FORMS[id];
  const l = LINE[f.line];
  return { ...l, hp: Math.round(l.hp * [0, 110, 145, 200, 275, 380][f.tier]!), damage: l.damage * [0, 11, 15, 21, 30, 43][f.tier]! };
}

/**
 * Tune-up (owner, 2026-12-27): parts of a form one already has are spent to make that form stronger.
 * Each stat goes up to 10 levels; level n costs n of the form's own parts and 10n Gear Coin.
 */
export const TUNE = { hp: 0.03, atk: 0.03, def: 0.02, coins: 10 } as const;
export const TUNE_STATS = ["hp", "atk", "def"] as const;
/**
 * Grades (owner, 2026-12-27): fusing a form one has again, with its own recipe, gives it a new look and raises
 * its tune-up cap. How far the grades go follows the art: tier 2 to High, tier 3 to Special, tiers 4 and 5 to God.
 */
export const GRADES = ["normal", "high", "special", "god"] as const;
export const GRADE_NAME = ["Normal", "High", "Special", "God"] as const;
export const TUNE_CAP = [10, 15, 20, 25] as const;
export const topGrade = (id: FormId): number => [0, 0, 1, 2, 3, 3][FORMS[id].tier]!;
/** The picture of a form in a grade. */
export const sheet = (id: FormId, grade = 0): string => (grade ? `bot-${id}-${GRADES[grade]}` : `bot-${id}`);
export type TuneStat = (typeof TUNE_STATS)[number];
export type Tune = Record<TuneStat, number>;
export const noTune = (): Tune => ({ hp: 0, atk: 0, def: 0 });
/** The parts that tune a form: those of its own recipes. SPROUT has none. */
export const tuneParts = (id: FormId): Item[] => [...new Set(FORMS[id].recipes.flatMap((r) => r.parts.map((p) => p.item)))];
export const tuned = (s: Stats, t: Tune): Stats => ({ ...s, hp: Math.round(s.hp * (1 + TUNE.hp * t.hp)), damage: s.damage * (1 + TUNE.atk * t.atk) });
/** What is left of a blow after DEF. */
export const guarded = (t: Tune): number => 1 - TUNE.def * t.def;

/** A map can be fought at five levels; winning opens the next. Ants get tougher and rare hearts more common. */
export const MAX_LEVEL = 5;
export const levelPower = (level: number): number => [0, 1, 1.5, 2.2, 3.2, 4.6][level]!;
