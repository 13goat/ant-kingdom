import assert from "node:assert/strict";
import { test } from "node:test";
import { QUEEN_RULES } from "../lab/headless.ts";
import { RULES } from "../sim/config.ts";
import { Game } from "../sim/game.ts";
import { heroDamage, heroMaxHp, nextMission, peopleDamage, PERKS, rollItem, xpForNext } from "../sim/progress.ts";
import { Rng } from "../sim/rng.ts";
import type { Player } from "../sim/types.ts";
import { View } from "../sim/view.ts";

const fresh = (seed = 1): [Game, Player] => {
  const g = new Game(seed, QUEEN_RULES, 1);
  return [g, g.player(1)];
};

/** Put an ant next to the hero, nearly dead, so that the hero's next blow kills it. */
function feed(g: Game, kind: "antWorker" | "antSoldier"): void {
  const hero = g.hero(g.player(1))!;
  const ant = g.units.find((u) => u.kind === kind)!;
  Object.assign(ant, { x: hero.x + 0.5, y: hero.y, hp: 0.1 });
  hero.cooldown = 0;
  hero.hp = hero.maxHp;
}

test("killing ants gives XP; enough XP gives a level, health and a perk to choose", () => {
  const [g, p] = fresh();
  feed(g, "antSoldier");
  g.step();
  assert.equal(p.stats.kills, 1);
  assert.equal(p.xp, RULES.xp.antSoldier);
  p.xp = xpForNext(1) - 1;
  const before = heroMaxHp(p);
  feed(g, "antWorker");
  g.step();
  assert.equal(p.level, 2);
  assert.ok(heroMaxHp(p) > before);
  assert.equal(p.offer.length, 3);
  assert.equal(new Set(p.offer).size, 3);

  const choice = p.offer[1]!;
  g.command(1, { t: "perk", i: 1 });
  assert.equal(p.perks[choice], 1);
  assert.deepEqual(p.offer, []);
  g.command(1, { t: "perk", i: 1 });
  assert.equal(PERKS.reduce((n, k) => n + p.perks[k], 0), 1, "one level, one perk");
});

test("two levels at once give two choices", () => {
  const [g, p] = fresh();
  p.xp = xpForNext(1) + xpForNext(2) - 1;
  feed(g, "antWorker");
  g.step();
  assert.equal(p.level, 3);
  g.command(1, { t: "perk", i: 0 });
  assert.equal(p.offer.length, 3);
  g.command(1, { t: "perk", i: 0 });
  assert.equal(p.offer.length, 0);
});

test("a dropped item is worn if better, and turned into wood if not", () => {
  const [g, p] = fresh();
  const hero = g.hero(p)!;
  const drop = (tier: 1 | 2): void => {
    g.loot.push({ id: 9000 + g.tick, slot: "weapon", tier, look: 0, x: hero.x, y: hero.y, until: g.tick + 100 });
    g.step();
  };
  const bare = heroDamage(p);
  drop(2);
  assert.equal(p.gear.weapon?.tier, 2);
  assert.equal(heroDamage(p), bare + RULES.gear.weapon[1]);
  assert.equal(g.loot.length, 0, "it is gone from the ground");
  const wood = p.wood;
  drop(1);
  assert.equal(p.gear.weapon?.tier, 2);
  assert.equal(p.wood, wood + RULES.loot.salvage);
});

test("upgrades cost stores, need a hall level, and the hall needs outposts", () => {
  const [g, p] = fresh();
  p.food = p.wood = 5000;
  const soldier = g.units.find((u) => u.kind === "soldier")!;
  const [hp, damage] = [soldier.maxHp, peopleDamage(p, "soldier")];
  g.command(1, { t: "upgrade", k: "weapons" });
  g.command(1, { t: "upgrade", k: "armor" });
  assert.ok(peopleDamage(p, "soldier") > damage);
  assert.ok(soldier.maxHp > hp && soldier.hp === soldier.maxHp);
  assert.equal(p.food, 5000 - 60 - 90);
  g.command(1, { t: "upgrade", k: "weapons" });
  assert.equal(p.base.weapons, 1, "the second step waits for the hall");
  g.command(1, { t: "upgrade", k: "hall" });
  assert.equal(p.base.hall, 1, "the hall waits for an outpost");
  p.food = 0;
  g.command(1, { t: "upgrade", k: "tools" });
  assert.equal(p.base.tools, 0, "nothing is free");
});

test("a finished mission pays, and the next one is a different, harder thing", () => {
  const [g, p] = fresh();
  assert.equal(p.mission.kind, "wood");
  p.stats.wood = p.mission.goal;
  p.training = 1000; // nobody is trained, so no food is spent
  const { food, wood } = p;
  const reward = p.mission;
  g.step();
  assert.equal(p.mission.kind, "outpost");
  assert.equal(p.stats.missions, 1);
  assert.equal(p.food - food, reward.food);
  assert.equal(p.wood - wood, reward.wood);
  g.command(1, { t: "skip" });
  assert.equal(p.mission.kind, "kill");
  assert.equal(p.stats.missions, 1, "skipping pays nothing");

  // Far into a match: every mission is possible, kills keep growing, and kinds alternate.
  const list = Array.from({ length: 30 }, (_, i) => nextMission(p, 9 + i, 6));
  const kills = list.filter((m) => m.kind === "kill").map((m) => m.goal);
  assert.ok(kills.length > 5 && kills.every((v, i) => i === 0 || v > kills[i - 1]!));
  for (let i = 1; i < list.length; i++) assert.notEqual(list[i]!.kind, list[i - 1]!.kind);
  Object.assign(p.base, { hall: 3, tools: 3, weapons: 3, armor: 3 });
  for (let i = 9; i < 60; i++) assert.ok(!["upgrade", "outpost"].includes(nextMission(p, i, 6).kind));
});

test("orders about people are followed: how many soldiers, and what workers gather", () => {
  const [g, p] = fresh(4);
  p.wood = p.food = 1000;
  g.command(1, { t: "soldiers", n: 7 });
  g.command(1, { t: "focus", f: "wood" });
  for (let i = 0; i < 600; i++) g.step();
  assert.equal(g.soldiers(1), 7);
  assert.equal(p.stats.gathered, p.stats.wood, "only wood came in");
  g.command(1, { t: "soldiers", n: 80 });
  for (let i = 0; i < 1500; i++) g.step();
  assert.ok(g.units.filter((u) => u.kind === "worker").length >= 2, "somebody always works");
  g.command(1, { t: "soldiers", n: 0 });
  for (let i = 0; i < 1500; i++) g.step();
  assert.equal(g.soldiers(1), 0);
});

test("the hall holds the hero's level back, but no XP is lost", () => {
  const [g, p] = fresh();
  p.xp = 5000;
  feed(g, "antWorker");
  g.step();
  assert.equal(p.level, RULES.hero.levelsPerHall);
  Object.assign(p, { food: 5000, wood: 5000 });
  g.buildings.push({ ...g.buildings[0]!, id: 9999, kind: "outpost" });
  g.command(1, { t: "upgrade", k: "hall" });
  assert.equal(p.base.hall, 2);
  assert.equal(p.level, RULES.hero.levelsPerHall * 2);
});

test("changing soldiers back into workers returns the wood", () => {
  const [g, p] = fresh(4);
  p.wood = 1000;
  p.food = 0;
  g.command(1, { t: "focus", f: "food" });
  g.command(1, { t: "soldiers", n: 5 });
  for (let i = 0; i < 400; i++) g.step();
  assert.equal(p.wood, 1000 - 3 * RULES.equipWood);
  g.command(1, { t: "soldiers", n: 2 });
  for (let i = 0; i < 400; i++) g.step();
  assert.equal(p.wood, 1000);
});

test("early lessons count what was already done", () => {
  const [, p] = fresh();
  Object.assign(p.stats, { houses: 1, upgrades: 1 });
  assert.equal(nextMission(p, 3, 1).from, 0);
  assert.equal(nextMission(p, 5, 1).from, 0);
});

test("a house makes room, a farm feeds, and farms are limited by the hall", () => {
  const [g, p] = fresh(2);
  p.wood = 5000;
  const hero = g.hero(p)!;
  const hall = g.buildings[0]!;
  const build = (k: "house" | "farm"): boolean => {
    for (let y = -9; y <= 9; y++) {
      for (let x = -9; x <= 9; x++) {
        if (g.badSite(1, k, hall.x + x, hall.y + y)) continue;
        [hero.x, hero.y] = [hall.x + x, hall.y + y];
        g.command(1, { t: "build", k });
        return true;
      }
    }
    return false;
  };
  const cap = g.popCap(1);
  assert.ok(build("house") && build("farm") && build("farm"));
  assert.equal(build("farm"), false);
  for (let i = 0; i < 3000 && g.buildings.some((b) => b.work > 0); i++) g.step();
  assert.equal(g.popCap(1), cap + RULES.buildings.house.pop);
  assert.equal(g.count(1, "farm"), 2);
  g.units = g.units.filter((u) => u.kind !== "worker" && u.kind !== "soldier");
  Object.assign(p, { food: 0, training: 1e9 });
  for (let i = 0; i < RULES.farm.every * 4; i++) g.step();
  assert.equal(p.food, 8);
});

test("the nest grows with time", () => {
  const [g] = fresh();
  g.tick = RULES.nest.levelEvery - 1;
  g.step();
  assert.equal(g.nestLevel, 2);
});

test("better items turn up as the nest grows", () => {
  const mean = (level: number): number => {
    const rng = new Rng(1);
    return Array.from({ length: 2000 }, () => rollItem(rng, level).tier).reduce((a, b) => a + b, 0) / 2000;
  };
  assert.ok(mean(5) > mean(1) + 0.2);
});

test("loot under the fog is not sent", () => {
  const [g] = fresh();
  g.loot.push({ id: 1, slot: "head", tier: 1, look: 0, x: g.map.nest.x, y: g.map.nest.y, until: 1e9 });
  assert.deepEqual(new View(g, 1).snapshot().loot, []);
});
