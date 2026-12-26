import assert from "node:assert/strict";
import { existsSync, readFileSync } from "node:fs";
import { test } from "node:test";
import { Battle, emptyMemory, MOVES, PAY, type Memory } from "../evo/battle.ts";
import { duel, run } from "../evo/bots.ts";
import { DROPS, dropLevel, edge, FORM_IDS, FORMS, ITEMS, stats, TRIBES, type Item } from "../evo/data.ts";
import { CARDS, duelSetup, Field, HZ, newOpinion, QUEEN, RULES } from "../evo/field.ts";
import { evolve, mayAuto, missing, newSave, queenLoot, readSave, soldierLoot } from "../evo/meta.ts";
import { Rng } from "../sim/rng.ts";

const seconds = (f: Field, s: number): void => {
  for (let i = 0; i < s * HZ; i++) {
    f.hero.hp = f.maxHp;
    if (f.offer.length) f.choose(0);
    f.step();
  }
};

// -------------------------------------------------------------------- the concept, as data

test("20 forms in 5 tiers; each can be reached from Sprout with parts that some ant drops", () => {
  assert.deepEqual([1, 2, 3, 4, 5].map((t) => FORM_IDS.filter((f) => FORMS[f].tier === t).length), [1, 4, 5, 5, 5]);
  const dropped = new Set<Item>([...TRIBES.flatMap((t) => Object.values(DROPS[t])), "amberSeed"]);
  assert.equal(dropped.size, ITEMS.length);
  for (const f of FORM_IDS.slice(1)) {
    assert.ok(FORMS[f].recipes.length > 0, f);
    for (const r of FORMS[f].recipes) {
      assert.equal(FORMS[r.from].tier, FORMS[f].tier - 1, f);
      for (const i of Object.keys(r.needs)) assert.ok(dropped.has(i as Item), `${f} needs ${i}`);
    }
    assert.ok(stats(f).hp > 0 && stats(f).damage > 0);
  }
  assert.equal(FORM_IDS.flatMap((f) => FORMS[f].recipes).filter((r) => r.cross).length, 6);
});

test("each tribe drops the parts that the V9 recipes of its line ask for", () => {
  const v9 = JSON.parse(readFileSync(new URL("../../docs/GameConcept/3Metal-EVO-Battle-Sprites/Metal-EVO-V9-Items/recipes.json", import.meta.url), "utf8")) as
    { recipes: Record<string, { tier: number; seed: string; parts: string[] }> };
  const key = (s: string): string => s.replace(/^./, (c) => c.toLowerCase());
  for (const [name, r] of Object.entries(v9.recipes)) {
    const f = FORMS[name.toLowerCase() as "sprout"];
    if (!f.tribe || r.tier > 4) continue; // tier 5 parts and the shared clawkit are not in the game yet
    const d = DROPS[f.tribe];
    assert.equal(key(r.seed), d.seed, name);
    const want = { 2: [d.part2], 3: [d.heart3, d.part3], 4: [d.heart4, d.weapon, d.part4] }[r.tier as 2 | 3 | 4];
    assert.deepEqual(r.parts.map(key).sort(), [...want].sort(), name);
  }
});

test("each element beats one and loses to one", () => {
  for (const t of TRIBES) {
    const all = TRIBES.map((o) => edge(t, o)).sort();
    assert.deepEqual(all, [0.8, 1, 1, 1, 1.3]);
    assert.equal(edge(null, t), 1);
  }
});

test("every picture the game asks for exists", () => {
  for (const n of ["items", "map-arena", ...TRIBES.flatMap((t) => [`map-${t}`, `ui-${t}`, ...["worker", "soldier", "queen", "bonus"].map((k) => `ant-${t}-${k}`)]), ...FORM_IDS.map((f) => `bot-${f}`)]) {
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
  assert.equal(f.found.jetTalon, 1);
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

test("evolving uses up the parts, keeps the old form, and cannot be done twice", () => {
  const s = newSave();
  assert.equal(missing(s, FORMS.finbit.recipes[0]!), "parts");
  assert.equal(missing(s, FORMS.torpent.recipes[0]!), "form");
  s.bag = { oceanSeed: 4, finRing: 1 };
  assert.ok(evolve(s, "finbit", 0));
  assert.deepEqual([s.bag.oceanSeed, s.bag.finRing, s.active, s.forms], [1, 0, "finbit", ["sprout", "finbit"]]);
  assert.equal(evolve(s, "finbit", 0), false);
  assert.equal(evolve(s, "torpent", 0), false);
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

test("a map at level L drops only what a tier L+1 form needs: one easy map does not reach tier 3", () => {
  const rng = new Rng(3);
  for (const t of TRIBES) {
    const d = DROPS[t];
    for (let i = 0; i < 50; i++) {
      assert.deepEqual(queenLoot(t, 1, rng), [d.seed, d.seed]);
      assert.equal(soldierLoot(t, 2, rng), d.seed);
      assert.ok(queenLoot(t, 3, rng).every((x) => x === d.heart3));
      assert.ok([d.weapon, d.part4].includes(soldierLoot(t, 3, rng)));
    }
    assert.ok(Array.from({ length: 50 }, () => queenLoot(t, 4, rng)).some((l) => l.includes(d.heart4)));
  }
  for (const f of FORM_IDS) {
    for (const r of FORMS[f].recipes) {
      if (r.cross) continue;
      for (const i of Object.keys(r.needs) as Item[]) assert.ok(dropLevel(i) <= FORMS[f].tier - 1, `${f} needs ${i}`);
    }
  }
  for (const f of ["blazefang", "jetgriff", "mortoad", "mammothrax", "torpent"] as const) {
    assert.ok(Object.keys(FORMS[f].recipes[0]!.needs).some((i) => dropLevel(i as Item) === 2), `${f} needs a level 2 part`);
  }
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
