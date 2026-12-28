import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { Battle, emptyMemory, MOVES, OPEN, PAY, type Memory } from "../evo/battle.ts";
import { duel, run } from "../evo/bots.ts";
import { dropLevel, edge, FAMILY, FORM_IDS, FORMS, FRAGMENTS, ITEMS, sheet, stats, table, topGrade, TRIBES, whereFrom } from "../evo/data.ts";
import { CARD, LINE, ULTIMATE } from "../evo/text.ts";
import { EFFECTS, frameMs, profile, RARITY } from "../evo/fx.ts";
import { readPlan } from "../evo/plans.ts";
import { POUCH, pouchProblem, TUTORIAL, utilityLoot, UTILITIES } from "../evo/utility.ts";
import { CARDS, duelSetup, Field, HZ, newOpinion, QUEEN, RULES } from "../evo/field.ts";
import { assemble, bank, craft, evolve, gradeOf, gradeProblem, gradeUp, lookOf, mayAuto, missing, newSave, pack, queenLoot, readCode, readSave, saveCode, soldierLoot, spareParts, tune, tuneCap, tuneOf, tuneProblem, wear } from "../evo/meta.ts";
import { Rng } from "../sim/rng.ts";
import { DANGER, MUTANT_CLASS, MUTANTS, mutantBattle, mutantLoot } from "../evo/mutant.ts";
import { TUNE_STATS } from "../evo/data.ts";

const seconds = (f: Field, s: number): void => {
  for (let i = 0; i < s * HZ; i++) {
    f.hero.hp = f.maxHp;
    if (f.offer.length) f.choose(0);
    f.step();
  }
};

// -------------------------------------------------------------------- the concept, as data

test("20 forms in 5 tiers; every part of every recipe drops on some map, at a level below the form's tier", () => {
  assert.deepEqual([1, 2, 3, 4, 5].map((t) => FORM_IDS.filter((f) => FORMS[f].tier === t).length), [1, 4, 5, 5, 5]);
  for (const f of FORM_IDS.slice(1)) {
    assert.ok(FORMS[f].recipes.length > 0, f);
    for (const r of FORMS[f].recipes) {
      assert.equal(FORMS[r.from].tier, FORMS[f].tier - (r.cross ? 1 : 1), f);
      for (const i of [r.seed, ...r.parts.map((p) => p.item)]) {
        assert.ok(whereFrom(i).length > 0, `${f} needs ${i}, which nothing drops`);
        assert.ok(dropLevel(i) <= Math.max(1, FORMS[f].tier - 1), `${f} needs ${i} from level ${dropLevel(i)}`);
      }
    }
    assert.ok(stats(f).hp > 0 && stats(f).damage > 0);
  }
  assert.equal(FORM_IDS.flatMap((f) => FORMS[f].recipes).filter((r) => r.cross).length, 6);
  assert.equal(ITEMS.length, 55 + 16);
});

test("recipes, fragments and seeds are those of the owner's crafting plan", () => {
  const plan = readPlan("crafting") as { recipes: Record<string, { tier: number; seed: string; seedCount: number; from: string; cross: string[]; parts: { id: string; fragments: number }[] }> };
  const low = (x: string): string => x[0]!.toLowerCase() + x.slice(1);
  for (const [name, r] of Object.entries(plan.recipes)) {
    const f = FORMS[name.toLowerCase() as "sprout"];
    const [normal, ...cross] = f.recipes;
    assert.equal(normal!.from, r.from.toLowerCase(), name);
    assert.deepEqual([normal!.seed, normal!.seeds], [low(r.seed), r.seedCount], name);
    assert.deepEqual(normal!.parts.map((p) => [p.item, p.fragments]), r.parts.map((p) => [low(p.id), p.fragments]), name);
    assert.deepEqual(cross.map((c) => [c.from, c.seeds]), r.cross.map((c) => [c.toLowerCase(), r.seedCount + r.tier]), name);
  }
  // A map's table at level L is its line's recipe one tier up.
  assert.deepEqual(table("ember", 1), { tier: 2, form: "clawkit", seed: "amberSeed", signature: "featherClaw", heart: null, weapon: null, core: null });
  assert.deepEqual(table("tide", 3), { tier: 4, form: "razortide", seed: "oceanSeed", signature: "tailRotor", heart: "abyssHeart", weapon: "razorPincer", core: null });
  assert.equal(table("venom", 5).core, "volcanoCore");
  assert.deepEqual(table("gale", 4), table("gale", 5));
  assert.equal(FAMILY.gale[0], "clawkit");
});

test("each element beats one and loses to one", () => {
  for (const t of TRIBES) {
    const all = TRIBES.map((o) => edge(t, o)).sort();
    assert.deepEqual(all, [0.8, 1, 1, 1, 1.3]);
    assert.equal(edge(null, t), 1);
  }
});

test("every picture the game asks for exists", () => {
  for (const n of ["items", "map-arena", ...TRIBES.flatMap((t) => [`map-${t}`, `ui-${t}`, ...["worker", "soldier", "queen", "bonus"].map((k) => `ant-${t}-${k}`)]), ...FORM_IDS.map((f) => `bot-${f}`),
    ...FORM_IDS.flatMap((f) => Array.from({ length: topGrade(f) }, (_, g) => sheet(f, g + 1))), "fx-aura",
    ...Object.values(CARD).map((c) => `icon-card-${c.pic}`), ...Object.values(LINE).map((l) => `icon-skill-${l.pic}`),
    ...Object.keys(ULTIMATE).map((f) => `icon-ult-${f}`), ...TRIBES.flatMap((t) => MUTANTS.map((k) => `mutant-${t}-${k}`))]) {
    assert.ok(existsSync(new URL(`../evo/art/${n}.webp`, import.meta.url)), n);
  }
  const page = readFileSync(new URL("../evo/index.html", import.meta.url), "utf8");
  for (const [, n] of page.matchAll(/evo\/([\w-]+)\.webp/g)) assert.ok(existsSync(new URL(`../evo/art/${n}.webp`, import.meta.url)), n);
});

// -------------------------------------------------------------------- the field

test("the same seed and play give the same run", () => {
  const key = (f: Field): string => JSON.stringify([f.tick, f.result, f.kills, f.hero, f.found, f.opinion, f.rng.state]);
  assert.equal(key(run(7, "tide", 1, "sprout")), key(run(7, "tide", 1, "sprout")));
});

test("on every map nobody stands in a block, and ants find the way around", () => {
  for (const t of TRIBES) {
    const f = new Field(3, t, 1, "sprout");
    assert.ok(f.open(f.hero.x, f.hero.y));
    for (const d of f.doors) assert.ok(f.open(d.x, d.y), t);
    f.call();
    let near = 1e9;
    for (let i = 0; i < 25 * HZ; i++) {
      f.walk(Math.sin(i / 50), Math.cos(i / 35));
      seconds(f, 1 / HZ);
      for (const a of f.ants) {
        assert.ok(f.open(a.x, a.y), `${t}: an ant stands in a block`);
        near = Math.min(near, Math.hypot(a.x - f.hero.x, a.y - f.hero.y));
      }
      assert.ok(f.open(f.hero.x, f.hero.y));
    }
    assert.ok(near < 90, `${t}: ants came as near as ${near}`);
  }
});

test("three waves of three squads, then the queen; losing to her loses the run", () => {
  for (const won of [true, false]) {
    const f = new Field(5, "ember", 1, "sprout");
    let squads = 0;
    for (let i = 0; i < 600 * HZ && f.duel !== "queen"; i++) {
      if (f.duel) f.afterDuel(true, f.hero.hp);
      if (f.canCall && !f.left) f.call();
      for (const a of f.ants) if (!a.carrier) a.hp = 0;
      seconds(f, 1 / HZ);
      squads += f.events.filter((e) => e.t === "squad").length;
      f.events = [];
    }
    assert.equal(f.duel, "queen");
    assert.equal(squads, 9);
    const { tick } = f;
    f.step();
    assert.equal(f.tick, tick, "the field waits during a battle");
    f.afterDuel(won, 20);
    assert.equal(f.result, won ? "win" : "loss");
  }
});

test("a carrier takes three hits, always drops its part, and its guard attacks", () => {
  const f = new Field(1, "gale", 1, "sprout");
  f.wave = 1;
  f.resting = false;
  f.nextOwn = 1e9;
  const a = { id: 999, kind: "runner" as const, squad: 0, called: false, carrier: true, x: 900, y: 490, px: 0, py: 0, face: 1, hp: 10, max: 10, wait: 9, slow: 0, found: 0, safe: 0 };
  f.ants.push(a);
  let hits = 0;
  for (let i = 0; i < 20 * HZ && !f.duel; i++) {
    f.hero.x = a.x - 60; // hold it close
    f.hero.y = a.y;
    f.step();
    hits += f.events.filter((e) => e.t === "hit").length;
    f.events = [];
  }
  assert.equal(hits, 3);
  assert.equal(f.duel, "soldier");
  assert.equal(f.found.featherClaw, 1, "the whole signature part of the level 1 table");
  assert.equal(f.found.gearCoin, 5);
  assert.ok(duelSetup(f).you.hp <= f.maxHp);
});

test("a carrier that is not caught gets away in time", () => {
  const f = new Field(1, "gale", 1, "sprout");
  f.wave = 1;
  f.resting = false;
  f.nextOwn = 1e9;
  f.ants.push({ id: 999, kind: "runner", squad: 0, called: false, carrier: true, x: 1060, y: 490, px: 0, py: 0, face: 1, hp: 10, max: 10, wait: 9, slow: 0, found: 0, safe: 0 });
  seconds(f, 1);
  assert.ok(f.carrier);
  seconds(f, RULES.carrier.stay);
  assert.equal(f.carrier, undefined);
  assert.equal(f.duel, null);
});

test("called ants are worth more, and calling has a pause", () => {
  const f = new Field(2, "tide", 1, "sprout");
  assert.ok(f.call());
  assert.equal(f.call(), false);
  seconds(f, 2);
  assert.ok(f.ants.length > 0 && f.ants.every((a) => a.called));
});

test("every line has a skill that does something, with a pause after it", () => {
  for (const form of ["sprout", "blazefang", "jetgriff", "mortoad", "mammothrax", "torpent"] as const) {
    const f = new Field(4, "tide", 1, form);
    f.call();
    while (!f.ants.length) seconds(f, 0.1);
    f.hero.dx = f.hero.dy = 0;
    const a = f.ants[0]!;
    Object.assign(a, { x: f.hero.x + 60, y: f.hero.y, hp: 1e6, max: 1e6 });
    f.ants = [a];
    const at = f.time;
    const before = a.hp;
    assert.ok(f.skill(), form);
    assert.equal(f.skill(), false);
    const off = Math.hypot(a.x - f.hero.x, a.y - f.hero.y);
    assert.ok(off < 60 + 170 + 1, `${form} pushed an ant to ${off}`);
    seconds(f, 1);
    if (form === "mammothrax") assert.ok(f.hero.shield > at);
    else assert.ok(before - a.hp > f.damage, form);
  }
});

test("the queen prefers what hurt, and keeps trying the rest", () => {
  const o = newOpinion();
  o.kinds.spitter = 2.5;
  o.tactics.flank = 2.5;
  const f = new Field(1, "venom", 1, "sprout", o);
  assert.ok(f.kindShares().spitter > 0.6 && f.tacticShares().flank > 0.6);
  for (const s of [f.kindShares(), f.tacticShares()]) {
    const v = Object.values(s);
    assert.ok(Math.abs(v.reduce((a, b) => a + b, 0) - 1) < 1e-9 && Math.min(...v) >= QUEEN.floor);
  }
  const after = run(11, "venom", 1, "sprout");
  assert.ok([...Object.values(after.opinion.kinds), ...Object.values(after.opinion.tactics)].some((v) => Math.abs(v - 1) > 0.1));
});

test("cards: the game waits, takes only what was offered, and repairs when all are full", () => {
  const f = new Field(1, "ember", 1, "sprout");
  for (const c of CARDS) f.level[c] = 5;
  f.hero.hp = 3;
  f.gems = 999;
  f.step();
  assert.deepEqual(f.offer, ["fix"]);
  const { tick } = f;
  f.step();
  assert.equal(f.tick, tick);
  for (const bad of [-1, 1, 0.5, NaN]) assert.equal(f.choose(bad), false);
  f.choose(0);
  assert.equal(f.hero.hp, f.maxHp);
});

// -------------------------------------------------------------------- the battle

const even = (sharp: number): ConstructorParameters<typeof Battle>[0] => ({ you: { hp: 110, max: 110, power: 20 }, ant: { hp: 110, power: 20 }, sharp });
const wins = (fighter: string, sharp: number, memory: Memory = emptyMemory()): number => {
  const rng = new Rng(99);
  let won = 0;
  for (let i = 0; i < 300; i++) won += Number(duel(even(sharp), memory, rng, fighter).result === "win");
  return won / 300;
};

test("attack beats skill, skill beats guard, guard beats attack", () => {
  const gain = (a: "attack" | "guard" | "skill", b: typeof a): number => PAY[a][b] - PAY[b][a];
  assert.ok(gain("attack", "skill") > 0.5 && gain("skill", "guard") > 0.5 && gain("guard", "attack") > 0.5);
  for (const m of MOVES) assert.equal(gain(m, m), 0);
});

test("a skill needs two turns of rest, and bad moves are refused", () => {
  const b = new Battle({ you: { hp: 1e6, max: 1e6, power: 1 }, ant: { hp: 1e6, power: 1 }, sharp: 0 }, emptyMemory(), new Rng(1));
  assert.ok(b.play("skill"));
  assert.equal(b.play("skill"), null);
  b.play("attack");
  assert.equal(b.play("skill"), null);
  b.play("attack");
  assert.ok(b.play("skill"));
  assert.equal(b.play("run" as "guard"), null);
});

test("the ant learns habits: one who always attacks is beaten, and the signs are worth reading", () => {
  assert.ok(wins("attacker", 0) > 0.35);
  assert.ok(wins("attacker", 4) < 0.1);
  assert.ok(wins("trusting", 4) < wins("trusting", 0) - 0.05);
  assert.ok(wins("careful", 4) > wins("random", 4) + 0.1);
});

// -------------------------------------------------------------------- what is kept

test("evolving uses up the seeds and one of each part, keeps the old form, and cannot be done twice", () => {
  const s = newSave();
  assert.equal(missing(s, FORMS.finbit.recipes[0]!), "seeds");
  assert.equal(missing(s, FORMS.torpent.recipes[0]!), "form");
  s.bag = { oceanSeed: 2 };
  assert.equal(missing(s, FORMS.finbit.recipes[0]!), "parts");
  s.bag.finRing = 1;
  assert.ok(evolve(s, "finbit", 0));
  assert.deepEqual([s.bag.oceanSeed, s.bag.finRing, s.active, s.forms], [1, 0, "finbit", ["sprout", "finbit"]]);
  assert.equal(evolve(s, "finbit", 0), false);
  assert.equal(evolve(s, "torpent", 0), false);
});

test("fragments go together only when there are enough, and the rest stay", () => {
  const s = newSave();
  assert.equal(FRAGMENTS.hydraulicArm, 8);
  s.frags.hydraulicArm = 7;
  assert.equal(assemble(s, "hydraulicArm"), false);
  s.frags.hydraulicArm = 9;
  assert.ok(assemble(s, "hydraulicArm"));
  assert.deepEqual([s.frags.hydraulicArm, s.bag.hydraulicArm], [1, 1]);
  assert.equal(assemble(s, "gearCoin"), false, "only parts have fragments");
});

test("a cross path asks for the target's seeds, six of them, and the target's parts", () => {
  const s = newSave();
  s.forms.push("clawkit", "blazefang");
  const cross = FORMS.skyrake.recipes.findIndex((r) => r.from === "blazefang");
  s.bag = { azureSeed: 5, turbineHeart: 1, goldenTalon: 1, jetWing: 1 };
  assert.equal(evolve(s, "skyrake", cross), false);
  assert.equal(s.bag.azureSeed, 5, "nothing is taken when it fails");
  s.bag.azureSeed = 6;
  assert.ok(evolve(s, "skyrake", cross));
  assert.equal(FORMS.bastion.recipes.some((r) => r.from === "blazefang"), false, "no skipping tiers");
});

test("a save survives a round trip, and a broken one does no harm", () => {
  const s = newSave();
  s.bag.oceanSeed = 3;
  s.forms.push("finbit");
  s.active = "finbit";
  s.open.tide = 3;
  s.memory.attack.ready.none.guard = 2.5;
  s.opinions.tide.kinds.brute = 1.7;
  assert.deepEqual(readSave(JSON.stringify(s)), s);
  for (const bad of [null, "", "{", "[]", "5", '{"version":2}']) assert.deepEqual(readSave(bad), newSave());
  const odd = readSave(JSON.stringify({ version: 1, bag: { oceanSeed: -4, gold: 9 }, forms: ["dragon"], active: "bastion", open: { tide: 99 }, memory: { attack: 3 }, opinions: { tide: { kinds: { brute: "x" } } } }));
  assert.deepEqual(odd, newSave());
});

test("battles give what the plan says (queen drops slowed by the owner): queens a seed and a heart fragment, soldiers weapon fragments from tier 4, cores only at tier 5", () => {
  const rng = new Rng(3);
  for (const t of TRIBES) {
    for (let i = 0; i < 40; i++) {
      const q1 = queenLoot(t, 1, rng);
      assert.equal(q1.bag[table(t, 1).seed], 1);
      assert.deepEqual(q1.frags, {}, "a tier 2 table has no heart");
      assert.equal(q1.bag.gearCoin, 15);
      assert.equal(q1.bag.scrap, 5);
      const q2 = queenLoot(t, 2, rng).frags[table(t, 2).heart!]!;
      assert.equal(q2, 1, "one heart fragment a queen (option D)");
      assert.deepEqual(soldierLoot(t, 2, rng).frags, {}, "no weapons before tier 4");
      const w = soldierLoot(t, 3, rng).frags[table(t, 3).weapon!]!;
      assert.ok(w >= 1 && w <= 3);
      assert.equal(queenLoot(t, 3, rng).frags[table(t, 4).core ?? "scrap"], undefined);
    }
    const cores = Array.from({ length: 1000 }, () => queenLoot(t, 5, rng).frags[table(t, 5).core!] ?? 0).reduce((a, b) => a + b, 0);
    assert.ok(cores > 30 && cores < 75, `about 5% of queens leave a core fragment: ${cores}/1000`);
  }
  // Utility drops: P0 gives only coins and scrap.
  assert.deepEqual(utilityLoot("Soldier", () => 0), { gearCoin: 8, scrap: 3 });
  assert.deepEqual(utilityLoot("Worker", () => 0.99), { gearCoin: 1 });
  assert.deepEqual(utilityLoot("Worker", () => 0), { gearCoin: 1, scrap: 1 });
});

test("workshop and pouch: four P0 recipes, three kinds, six items, the tutorial items packed", () => {
  assert.deepEqual(UTILITIES.map((u) => u.id), ["repairKit", "rocketBoost", "radar", "energyShield"]);
  const s = newSave();
  assert.deepEqual(s.pouch, TUTORIAL);
  assert.deepEqual(TUTORIAL, { repairKit: 2, radar: 1 });
  assert.equal(craft(s, "repairKit"), false);
  s.bag = { scrap: 5, gearCoin: 10 };
  assert.ok(craft(s, "repairKit"));
  assert.deepEqual([s.bag.scrap, s.bag.gearCoin, s.bag.repairKit], [2, 4, 1]);
  assert.equal(craft(s, "magnet"), false, "P1 items are not made yet");
  assert.ok(pack(s, "repairKit", 1));
  assert.equal(pack(s, "repairKit", 1), false, "none left in the bag");
  assert.equal(POUCH.slots, 3);
  assert.equal(pouchProblem({ repairKit: 3, radar: 2, rocketBoost: 1 }), null);
  assert.ok(pouchProblem({ repairKit: 3, radar: 3, rocketBoost: 1 }), "seven items");
  assert.ok(pouchProblem({ repairKit: 1, radar: 1, rocketBoost: 1, energyShield: 1 }), "four kinds");
  assert.ok(pouchProblem({ repairKit: 4 }), "more than three of one");
});

test("field items: boost runs six seconds, radar needs a carrier, a repair kit is refused at full health", () => {
  const f = new Field(5, "tide", 1, "sprout");
  assert.equal(f.radar(), false, "no carrier: refused");
  assert.equal(f.repair(), false, "full health: refused");
  f.hero.hp = 10;
  assert.ok(f.repair());
  assert.equal(f.hero.hp, 10 + Math.ceil(f.maxHp * 0.35));
  assert.ok(f.boost());
  assert.equal(f.boost(), false, "not again while it runs");
  const x = f.hero.x;
  f.walk(1, 0);
  f.step();
  const fast = f.hero.x - x;
  f.tick += 7 * HZ;
  const x2 = f.hero.x;
  f.step();
  assert.ok(Math.abs(fast / (f.hero.x - x2) - 1.4) < 0.05 || f.hero.x === x2, `40% faster: ${fast} against ${f.hero.x - x2}`);
});

test("battle items: a repair kit costs the turn, the shield takes 30% of full health over two ant actions", () => {
  const b = new Battle({ you: { hp: 100, max: 100, power: 10 }, ant: { hp: 500, power: 20 }, sharp: 0 }, emptyMemory(), new Rng(2));
  assert.equal(b.use("repairKit"), null, "full health: refused");
  assert.ok(b.use("energyShield"));
  assert.equal(b.use("energyShield"), null, "not while one is up");
  let blocked = b.shield.hp === 30 ? 0 : 30 - b.shield.hp;
  for (let i = 0; i < 3 && !b.result; i++) blocked += b.play("guard")!.blocked;
  assert.ok(blocked <= 30, `the shield never takes more than 30: ${blocked}`);
  assert.equal(b.shield.actions, 0);
  b.you.hp = 50;
  const turn = b.turn;
  const r = b.use("repairKit")!;
  assert.equal(b.turn, turn + 1);
  assert.equal(r.hurtYou, Math.round(OPEN[r.ant] * 20));
  assert.equal(b.you.hp, Math.min(100, 50 + 35) - r.hurtYou);
});

test("autoplay opens only where the player has won by hand, and old saves keep what they earned", () => {
  const s = newSave();
  assert.equal(mayAuto(s, "ember", 1), false);
  s.beat.ember = 2;
  assert.ok(mayAuto(s, "ember", 1) && mayAuto(s, "ember", 2));
  assert.equal(mayAuto(s, "ember", 3), false);
  assert.equal(mayAuto(s, "gale", 1), false);
  const old = JSON.parse(JSON.stringify(newSave()));
  delete old.beat;
  delete old.auto;
  old.open.venom = 3;
  const back = readSave(JSON.stringify(old));
  assert.equal(back.beat.venom, 2);
  assert.equal(back.beat.ember, 0);
  assert.equal(back.auto, false);
});

test("tune-up spends a form's own spare parts and coins, and makes that form stronger", () => {
  const s = newSave();
  assert.equal(tuneProblem(s, "sprout", "hp"), "form", "SPROUT has no parts of its own");
  assert.equal(tuneProblem(s, "blazefang", "hp"), "form", "only a form one has");
  s.forms.push("clawkit", "blazefang");
  assert.equal(tuneProblem(s, "blazefang", "hp"), "parts");
  // BLAZEFANG is made of Blaze Heart and Power Claw; 2 whole hearts and 5 claw fragments (one claw).
  Object.assign(s.bag, { blazeHeart: 2, gearCoin: 100 });
  s.frags.powerClaw = FRAGMENTS.powerClaw!;
  assert.equal(spareParts(s, "blazefang"), 3);
  assert.ok(tune(s, "blazefang", "hp"));
  assert.ok(tune(s, "blazefang", "hp"), "level 2 costs 2 parts: the last heart, then the claw put together");
  assert.deepEqual(tuneOf(s, "blazefang"), { hp: 2, atk: 0, def: 0 });
  assert.equal(spareParts(s, "blazefang"), 0);
  assert.equal(s.bag.gearCoin, 70);
  assert.equal(tune(s, "blazefang", "atk"), false, "no parts left");
  // Saved and read back; levels outside 0-10 are dropped.
  const back = readSave(JSON.stringify({ ...s, tune: { ...s.tune, ramclaw: { hp: 3 }, clawkit: { hp: 99, def: 2 } } }));
  assert.deepEqual(back.tune, { blazefang: { hp: 2, atk: 0, def: 0 }, clawkit: { hp: 0, atk: 0, def: 2 } });
  // In play: +3% HP and ATK a level, 2% less hurt a level for DEF.
  const plain = new Field(1, "ember", 3, "blazefang");
  const strong = new Field(1, "ember", 3, "blazefang", newOpinion(), QUEEN, { hp: 10, atk: 10, def: 10 });
  assert.equal(strong.maxHp, Math.round(plain.stats.hp * 1.3));
  assert.ok(Math.abs(strong.damage / plain.damage - 1.3) < 1e-9);
  plain.duel = strong.duel = "queen";
  assert.ok(Math.abs(duelSetup(strong).ant.power / duelSetup(plain).ant.power - 0.8) < 1e-9);
});

test("grades: fusing a form again with its own recipe gives a new look and a higher tune-up cap", () => {
  assert.deepEqual(FORM_IDS.map((f) => topGrade(f)), FORM_IDS.map((f) => [0, 0, 1, 2, 3, 3][FORMS[f].tier]), "as far as the art goes");
  const s = newSave();
  assert.equal(gradeProblem(s, "sprout"), "form", "SPROUT has no recipe to fuse again");
  s.forms.push("clawkit");
  assert.equal(tuneCap(s, "clawkit"), 10);
  assert.equal(gradeProblem(s, "clawkit"), "seeds");
  // CLAWKIT: 1 Amber Seed and a Feather Claw.
  Object.assign(s.bag, { amberSeed: 2, featherClaw: 2 });
  assert.ok(gradeUp(s, "clawkit"));
  assert.equal(gradeOf(s, "clawkit"), 1);
  assert.equal(lookOf(s, "clawkit"), 1, "wears the new look");
  assert.equal(tuneCap(s, "clawkit"), 15);
  assert.deepEqual([s.bag.amberSeed, s.bag.featherClaw], [1, 1]);
  assert.equal(gradeProblem(s, "clawkit"), "max", "tier 2 stops at High");
  assert.equal(gradeUp(s, "clawkit"), false);
  assert.ok(wear(s, "clawkit", 0));
  assert.equal(lookOf(s, "clawkit"), 0);
  assert.equal(wear(s, "clawkit", 2), false);
  // Saved and read back; a grade past what the form has, or a look past its grade, is dropped.
  s.forms.push("blazefang");
  const back = readSave(JSON.stringify({ ...s, grade: { clawkit: 1, blazefang: 3 }, look: { clawkit: 0, blazefang: 1 }, tune: { clawkit: { hp: 15 }, blazefang: { hp: 15 } } }));
  assert.deepEqual([back.grade, back.look], [{ clawkit: 1 }, { clawkit: 0 }]);
  assert.deepEqual([tuneOf(back, "clawkit").hp, tuneOf(back, "blazefang").hp], [15, 0], "the cap follows the grade");
});

test("every form plays one of the owner's combat effects: its line's skill, or its ultimate at tier 5", () => {
  for (const f of FORM_IDS) {
    const p = profile(f);
    const e = EFFECTS[p.effect];
    assert.ok(e, `${f}: ${p.effect}`);
    assert.ok(existsSync(new URL(`../evo/art/fx-${p.effect}.webp`, import.meta.url)), p.effect);
    assert.equal(p.effect.startsWith("ult-"), FORMS[f].tier === 5, f);
    if (FORMS[f].tier === 5) assert.equal(p.effect, `ult-${f}`);
    else assert.equal(p.effect, `skill-${LINE[FORMS[f].line].pic}`, f);
    assert.ok(frameMs(e, p) * e.frames >= 560, `${f} lasts long enough to see`);
  }
  assert.equal(RARITY.length, 4, "one size step per grade");
});

// ------------------------------------------------------------ the Danger Event (owner, 2026-12-27)

/** Play a field until something happens: the robot stands where it is, the test keeps it alive and clears the ants. */
const until = (f: Field, done: () => boolean, seconds = 400): void => {
  while (!done() && !f.result && f.time < seconds) {
    f.hero.hp = f.maxHp;
    for (const a of f.ants) if (!a.carrier) a.hp = 0; // the waves pass quickly
    if (f.duel && f.duel !== "mutant") f.afterDuel(true, f.hero.hp);
    if (f.offer.length) f.choose(0);
    if (f.resting && f.canCall) f.call();
    f.step();
  }
};
const seedWith = (form: Parameters<typeof run>[3], ok: (f: Field) => boolean): number => {
  for (let s = 1; s < 5000; s++) if (ok(new Field(s, "ember", 2, form))) return s;
  throw new Error("no seed");
};

test("mutants: only for tier 2 and up, about 30% of runs, in wave 2 or 3, the fast one from tier 3", () => {
  let n = 0;
  for (let s = 1; s <= 2000; s++) {
    assert.equal(new Field(s, "ember", 1, "sprout").planned, null);
    const p = new Field(s, "ember", 2, "clawkit").planned;
    if (!p) continue;
    n++;
    assert.ok(p.wave === 2 || p.wave === 3);
    assert.notEqual(p.kind, "mad");
  }
  assert.ok(n > 2000 * (DANGER.chance - 0.04) && n < 2000 * (DANGER.chance + 0.04), String(n));
  assert.ok(Array.from({ length: 400 }, (_, s) => new Field(s, "ember", 3, "blazefang").planned?.kind).includes("mad"));
});

test("a mutant chases the robot: it catches one that stands still, and the battle is a mutant's", () => {
  const f = new Field(seedWith("ramclaw", (x) => x.planned?.kind === "death"), "ember", 2, "ramclaw");
  until(f, () => !!f.mutant);
  assert.ok(f.mutant, "it came");
  const start = Math.hypot(f.mutant!.x - f.hero.x, f.mutant!.y - f.hero.y);
  until(f, () => f.duel === "mutant");
  assert.equal(f.duel, "mutant");
  assert.equal(f.foe, "death");
  assert.ok(start > 300);
  const setup = duelSetup(f);
  assert.equal(setup.ant.hp, mutantBattle("death", 2).hp);
  assert.equal(setup.sharp, 4);
});

test("losing to a mutant costs health, not the run; one that is outrun leaves by itself", () => {
  const f = new Field(seedWith("ramclaw", (x) => !!x.planned), "ember", 2, "ramclaw");
  until(f, () => f.duel === "mutant");
  f.afterDuel(false, 0);
  assert.equal(f.result, null);
  assert.equal(f.duel, null);
  assert.equal(f.hero.hp, Math.max(1, Math.round(f.maxHp * DANGER.lostHp)));
  assert.equal(f.mutant, null);

  const g = new Field(seedWith("ramclaw", (x) => x.planned?.kind === "dark"), "ember", 2, "ramclaw");
  until(g, () => !!g.mutant);
  const seen: string[] = [];
  g.hero.safe = 1e9; // it cannot catch what it cannot touch
  const left = g.mutant!.until;
  while (g.mutant && g.time < 400) { // the ants stay, so the waves do not end under it
    g.hero.hp = g.maxHp;
    if (g.offer.length) g.choose(0);
    g.step();
    seen.push(...g.events.map((e) => e.t));
    g.events.length = 0;
  }
  assert.equal(g.duel, null);
  assert.ok(seen.includes("gone"));
  assert.ok(Math.abs(g.time - left) < 0.1);
  assert.ok(left - MUTANT_CLASS.dark.seconds * DANGER.time > 0);
});

test("a beaten mutant gives a whole rare part and coins, never a Legendary Core", () => {
  for (const t of TRIBES) for (let level = 1; level <= 5; level++) {
    const tb = table(t, level);
    const l = mutantLoot(t, level);
    assert.equal(l.bag.gearCoin, DANGER.coins);
    assert.equal(l.bag[tb.heart ?? tb.weapon ?? tb.signature], 1);
    if (tb.core) assert.equal(l.bag[tb.core], undefined);
  }
});

test("mutant classes: Dark is hard to hurt, Death hits hardest, Berserk grows stronger as it is hurt", () => {
  const [dark, death, mad, berserk] = MUTANTS.map((k) => mutantBattle(k, 3));
  assert.ok(dark!.guard > death!.guard && dark!.guard > mad!.guard);
  assert.ok(death!.power > dark!.power && death!.power > mad!.power);
  assert.equal(berserk!.rage, 2.5);
  const b = new Battle({ you: { hp: 1e6, max: 1e6, power: 10 }, ant: { hp: 100, power: 10, rage: 2.5 }, sharp: 0 }, emptyMemory(), new Rng(1));
  const full = b.antPower;
  b.ant.hp = 1;
  assert.ok(b.antPower > full * 2.4);
});

test("what a run found is banked in one step at its end, whole parts and fragments apart", () => {
  const s = newSave();
  s.bag.scrap = 2;
  bank(s, { scrap: 3, powerClaw: 1 }, { blazeHeart: 2 });
  assert.deepEqual(s.bag, { scrap: 5, powerClaw: 1 });
  assert.deepEqual(s.frags, { blazeHeart: 2 });
  const f = new Field(7, "ember", 1, "sprout", newOpinion());
  f.gain("scrap", 2);
  assert.deepEqual(s.bag, { scrap: 5, powerClaw: 1 }, "finding something in the field does not touch the save");
});

test("a save code gives the same save back, survives line breaks, and a wrong code gives nothing", () => {
  const s = newSave();
  s.bag.oceanSeed = 3;
  s.frags.blazeHeart = 2;
  s.forms.push("clawkit");
  s.active = "clawkit";
  s.tune.clawkit = { hp: 2, atk: 0, def: 1 };
  s.open.tide = 4;
  s.runs = 12;
  const code = saveCode(s);
  assert.match(code, /^MEVO\.[A-Za-z0-9+/=]+$/);
  assert.deepEqual(readCode(code), s);
  assert.deepEqual(readCode(`  ${code.slice(0, 40)}\n${code.slice(40)} `), s);
  for (const bad of ["", "hello", code.slice(5), "MEVO.", "MEVO.!!!", `MEVO.${btoa("5")}`, `MEVO.${btoa("{}")}`, `MEVO.${btoa('{"version":9}')}`, code.slice(0, -9)]) assert.equal(readCode(bad), null, bad);
  const odd = readCode(`MEVO.${btoa(JSON.stringify({ version: 2, bag: { gold: 9, scrap: "<img>" }, forms: ["dragon"], runs: -1 }))}`);
  assert.deepEqual(odd, newSave(), "a code is read like any save: what does not look right is dropped");
});

test("ids that players' saves hold are never removed or renamed (adding is fine): a save would silently lose them", () => {
  // If this fails you removed or renamed something real players have saved. Put the id back, or
  // add a migration to readSave, raise Save.version, and only then update test/save-ids.json.
  const was = JSON.parse(readFileSync(new URL("./save-ids.json", import.meta.url), "utf8")) as Record<"items" | "forms" | "tribes" | "tune" | "keys", string[]>;
  const paths = (o: unknown, at = ""): string[] => typeof o === "object" && o !== null && !Array.isArray(o) && Object.keys(o).length ? Object.entries(o).flatMap(([k, v]) => paths(v, at ? `${at}.${k}` : k)) : [at];
  const now = { items: ITEMS as readonly string[], forms: FORM_IDS as readonly string[], tribes: TRIBES as readonly string[], tune: TUNE_STATS as readonly string[], keys: paths(newSave()) };
  for (const k of Object.keys(was) as (keyof typeof was)[]) assert.deepEqual(was[k].filter((id) => !now[k].includes(id)), [], `${k} gone from the game but still in saves`);
  assert.equal(newSave().version, 2, "a new version needs a migration in readSave and in readCode");
});
