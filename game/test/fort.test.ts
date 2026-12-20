import assert from "node:assert/strict";
import { test } from "node:test";
import { play } from "../fort/bots.ts";
import { CARDS, Fort, HZ, KINDS, MAX_LEVEL, QUEEN, RULES } from "../fort/sim.ts";

const run = (f: Fort, seconds: number): void => {
  for (let i = 0; i < seconds * HZ; i++) f.step();
};
const gift = (f: Fort, value: number): void => {
  f.items.push({ x: 0, y: 0, value, rich: false, kit: false, until: 99, pulled: false });
  f.step();
};

test("the same seed and play give the same game", () => {
  const key = (f: Fort): string => JSON.stringify([f.tick, f.kills, f.robot, f.level, f.opinion, f.rng.state]);
  assert.equal(key(play(7, "ready")), key(play(7, "ready")));
  assert.notEqual(key(play(7, "ready")), key(play(8, "ready")));
});

test("ants come by themselves, and the game ends only when the robot falls", () => {
  const f = new Fort(1);
  run(f, RULES.wave.first - 1);
  assert.equal(f.waveCount, 0);
  run(f, 2);
  assert.equal(f.waveCount, 1);
  const end = play(1, "never");
  assert.ok(end.over && end.robot.hp === 0);
  const { tick } = end;
  end.step();
  assert.equal(end.tick, tick);
  assert.equal(end.call(), false);
});

test("calling works once per cooldown and pays more", () => {
  const f = new Fort(2);
  assert.ok(f.call());
  assert.equal(f.call(), false);
  run(f, 1);
  assert.ok(f.ants.length > 0);
  assert.ok(f.ants.every((a) => a.called));
  run(f, RULES.wave.cooldown);
  assert.ok(f.call());
});

test("the game waits for a card, and takes only one that was offered", () => {
  const f = new Fort(3);
  gift(f, f.cardPrice);
  assert.equal(new Set(f.offer).size, 3);
  const { tick } = f;
  f.step();
  assert.equal(f.tick, tick);
  for (const bad of [-1, 3, 0.5, NaN]) assert.equal(f.choose(bad), false);
  const card = f.offer[1]!;
  assert.ok(f.choose(1));
  assert.ok(card !== "fix" && f.level[card] === 1);
  f.step();
  assert.equal(f.tick, tick + 1);
});

test("with every card at its limit, a full repair is offered", () => {
  const f = new Fort(4);
  for (const c of CARDS) f.level[c] = MAX_LEVEL;
  f.robot.hp = 5;
  gift(f, 99);
  assert.deepEqual(f.offer, ["fix"]);
  f.choose(0);
  assert.equal(f.robot.hp, f.maxHp);
});

test("walking has one speed in every direction and stops at the edge", () => {
  const f = new Fort(5);
  f.walk(1, 1);
  f.step();
  assert.ok(Math.abs(Math.hypot(f.robot.x, f.robot.y) - RULES.robot.speed / HZ) < 1e-9);
  for (let i = 0; i < 400; i++) {
    f.robot.hp = 100;
    f.step();
  }
  const edge = Math.hypot(f.robot.x, f.robot.y);
  assert.ok(edge <= RULES.field - 1.5 + 1e-9 && edge > RULES.field - 2);
  f.walk(NaN, Infinity);
  f.step();
  assert.ok(Number.isFinite(f.robot.x) && Number.isFinite(f.robot.y));
});

test("the queen sends more of what hurt, keeps trying the rest, and her shares add up", () => {
  const f = new Fort(6);
  for (const k of KINDS) assert.ok(Math.abs(f.shares()[k] - 1 / 3) < 1e-9);
  f.opinion = { swarm: 0, heavy: 0, spitter: 2.5 };
  const s = f.shares();
  assert.ok(s.spitter > 0.7 && s.swarm >= QUEEN.floor && s.heavy >= QUEEN.floor);
  assert.ok(Math.abs(s.swarm + s.heavy + s.spitter - 1) < 1e-9);
  const dull = new Fort(6, { ...QUEEN, learn: 0 });
  dull.opinion = f.opinion;
  assert.ok(Math.abs(dull.shares().spitter - 1 / 3) < 1e-9);
});

test("the waves she sends follow those shares, by strength", () => {
  const f = new Fort(9);
  f.tick = 9 * 60 * HZ;
  f.waveCount = 1;
  f.opinion = { swarm: 0, heavy: 0, spitter: 2.5 };
  f.call();
  const left = f.waves[0]!.left;
  const strength = (k: (typeof KINDS)[number]): number => left.filter((x) => x === k).length * RULES.ants[k].cost;
  const total = KINDS.reduce((a, k) => a + strength(k), 0);
  assert.ok(Math.abs(strength("spitter") / total - f.shares().spitter) < 0.12);
  assert.equal(f.waves[0]!.main, "spitter");
});

test("a real game teaches her something", () => {
  const f = play(1, "ready");
  assert.ok(KINDS.some((k) => Math.abs(f.opinion[k] - 1) > 0.1));
});

test("the button matters: calling at the right time beats never calling and always calling", () => {
  const mean = (caller: string): number => {
    let sum = 0;
    for (let s = 1; s <= 16; s++) sum += play(s, caller).time;
    return sum / 16;
  };
  const ready = mean("ready");
  assert.ok(ready > 1.2 * mean("never"));
  assert.ok(ready > 1.5 * mean("always"));
});
