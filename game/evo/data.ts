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

/** In the order of art/items.webp, seven to a row. */
export const ITEMS = [
  "crimsonSeed", "azureSeed", "oliveSeed", "violetSeed", "oceanSeed", "amberSeed", "featherClaw",
  "bronzeJaw", "furryPlate", "finRing", "blazeHeart", "powerClaw", "aeroHeart", "jetTalon",
  "mortarHeart", "ironJaw", "titanHeart", "domeArmor", "marineHeart", "bladeTail", "pistonHeart",
  "twinRocket", "hydraulicArm", "turbineHeart", "goldenTalon", "jetWing", "siegeHeart", "twinMortar",
  "fortressJaw", "bunkerHeart", "twinBulldozer", "heavyArmor", "abyssHeart", "razorPincer", "tailRotor",
] as const;
export type Item = (typeof ITEMS)[number];
export type Bag = Partial<Record<Item, number>>;
/** "powerClaw" is shown as "Power Claw". */
export const itemName = (i: Item): string => i.replace(/([A-Z])/g, " $1").replace(/^./, (c) => c.toUpperCase());

/** Drops.csv of the concept. */
export const DROPS: Record<Tribe, { seed: Item; part2: Item; part3: Item; weapon: Item; part4: Item; heart3: Item; heart4: Item }> = {
  ember: { seed: "crimsonSeed", part2: "featherClaw", part3: "powerClaw", weapon: "twinRocket", part4: "hydraulicArm", heart3: "blazeHeart", heart4: "pistonHeart" },
  gale: { seed: "azureSeed", part2: "featherClaw", part3: "jetTalon", weapon: "goldenTalon", part4: "jetWing", heart3: "aeroHeart", heart4: "turbineHeart" },
  venom: { seed: "oliveSeed", part2: "bronzeJaw", part3: "ironJaw", weapon: "twinMortar", part4: "fortressJaw", heart3: "mortarHeart", heart4: "siegeHeart" },
  boulder: { seed: "violetSeed", part2: "furryPlate", part3: "domeArmor", weapon: "twinBulldozer", part4: "heavyArmor", heart3: "titanHeart", heart4: "bunkerHeart" },
  tide: { seed: "oceanSeed", part2: "finRing", part3: "bladeTail", weapon: "razorPincer", part4: "tailRotor", heart3: "marineHeart", heart4: "abyssHeart" },
};

/**
 * The lowest map level that drops each kind of part. A map at level L gives what a tier L+1 form needs,
 * so one easy map cannot carry a form far: the road to tier 5 goes through levels 2, 3 and 4.
 */
const SLOT_LEVEL = { seed: 1, part2: 1, part3: 1, heart3: 2, weapon: 3, part4: 3, heart4: 4 } as const;
export function dropLevel(item: Item): number {
  if (item === "amberSeed") return 1;
  let low = 9;
  for (const t of TRIBES) for (const [slot, i] of Object.entries(DROPS[t])) if (i === item) low = Math.min(low, SLOT_LEVEL[slot as keyof typeof SLOT_LEVEL]);
  return low;
}

// -------------------------------------------------------------------- forms

export const FORM_IDS = [
  "sprout", "clawkit", "pebblepop", "tuskbud", "finbit",
  "blazefang", "jetgriff", "mortoad", "mammothrax", "torpent",
  "ramclaw", "skyrake", "jawfort", "ironhump", "razortide",
  "siegemane", "stratorex", "caldera", "bastion", "abysscoil",
] as const;
export type FormId = (typeof FORM_IDS)[number];
export interface Recipe { from: FormId; needs: Bag; cross?: boolean }
export interface Form { id: FormId; name: string; tier: Tier; line: Line; tribe: Tribe | null; recipes: Recipe[] }

const TIER_NAMES = ["", "Origin", "Mutation", "Combat", "Advanced", "Ultimate"] as const;
export const tierName = (t: Tier): string => TIER_NAMES[t];

const form = (id: FormId, tier: Tier, line: Line, tribe: Tribe | null, recipes: Recipe[]): Form =>
  ({ id, name: id.toUpperCase(), tier, line, tribe, recipes });
const FAMILY: Record<Tribe, readonly [FormId, FormId, FormId, FormId]> = {
  ember: ["clawkit", "blazefang", "ramclaw", "siegemane"],
  gale: ["clawkit", "jetgriff", "skyrake", "stratorex"],
  venom: ["pebblepop", "mortoad", "jawfort", "caldera"],
  boulder: ["tuskbud", "mammothrax", "ironhump", "bastion"],
  tide: ["finbit", "torpent", "razortide", "abysscoil"],
};
/** The secret paths of the concept: a tier 3 form jumps to another line with parts from that line's ants. */
const CROSS: readonly (readonly [FormId, Item, FormId])[] = [
  ["blazefang", "jetWing", "skyrake"], ["jetgriff", "hydraulicArm", "ramclaw"], ["mortoad", "heavyArmor", "ironhump"],
  ["mammothrax", "twinMortar", "jawfort"], ["torpent", "jetWing", "skyrake"], ["mortoad", "bladeTail", "razortide"],
];

export const FORMS = {} as Record<FormId, Form>;
FORMS.sprout = form("sprout", 1, "origin", null, []);
// Clawkit, half cat and half bird, is shared by fire and wind. Both tribes drop its amber seed.
FORMS.clawkit = form("clawkit", 2, "speed", null, [{ from: "sprout", needs: { amberSeed: 3, featherClaw: 1 } }]);
for (const t of TRIBES) {
  const d = DROPS[t];
  const [t2, t3, t4, t5] = FAMILY[t];
  const { line } = TRIBE[t];
  if (t2 !== "clawkit") FORMS[t2] = form(t2, 2, line, t, [{ from: "sprout", needs: { [d.seed]: 3, [d.part2]: 1 } }]);
  FORMS[t3] = form(t3, 3, line, t, [{ from: t2, needs: { [d.seed]: 4, [d.part3]: 1, [d.heart3]: 1 } }]);
  FORMS[t4] = form(t4, 4, line, t, [{ from: t3, needs: { [d.part3]: 2, [d.weapon]: 1, [d.part4]: 1 } }]);
  FORMS[t5] = form(t5, 5, line, t, [{ from: t4, needs: { [d.weapon]: 2, [d.part4]: 2, [d.heart4]: 1 } }]);
}
for (const [from, item, to] of CROSS) FORMS[to].recipes.push({ from, needs: { [item]: 2 }, cross: true });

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

/** A map can be fought at five levels; winning opens the next. Ants get tougher and rare hearts more common. */
export const MAX_LEVEL = 5;
export const levelPower = (level: number): number => [0, 1, 1.5, 2.2, 3.2, 4.6][level]!;
