import assert from "node:assert/strict";
import { test } from "node:test";
import { BOTS } from "../lab/bots.ts";
import { QUEEN_RULES } from "../lab/headless.ts";
import { parseCommand } from "../sim/command.ts";
import { RULES } from "../sim/config.ts";
import { Game } from "../sim/game.ts";
import { cellOf, dist, GameMap, N } from "../sim/map.ts";
import { Rng } from "../sim/rng.ts";
import { ANTS, type Unit, type UnitKind } from "../sim/types.ts";
import { View } from "../sim/view.ts";

const SEEDS = Array.from({ length: 30 }, (_, i) => i + 1);
const newGame = (seed = 1): Game => new Game(seed, QUEEN_RULES, 1);

function play(seed: number, bot: string, ticks: number): Game {
  const g = newGame(seed);
  const act = BOTS[bot]!();
  for (let i = 0; i < ticks && !g.result; i++) {
    g.clearEvents();
    g.step();
    act(g, 1);
  }
  return g;
}

/** Put an existing unit of a kind somewhere, and return it. */
function place(g: Game, kind: UnitKind, x: number, y: number): Unit {
  const u = g.units.find((v) => v.kind === kind)!;
  [u.x, u.y] = [x, y];
  return u;
}

/** Remove every ant but the queen and the one given. */
function onlyAnt(g: Game, keep: Unit): void {
  g.units = g.units.filter((u) => u.owner !== ANTS || u.kind === "queen" || u === keep);
  g.antFood = 0;
}

test("the same seed and commands give the same match", () => {
  const a = play(1004, "steady", 3000);
  assert.equal(a.hash(), play(1004, "steady", 3000).hash());
  assert.notEqual(a.hash(), play(1005, "steady", 3000).hash());
});

test("maps are fair: a start is open, far from the nest, reachable, with food and wood inside the border", () => {
  for (const seed of SEEDS) {
    const m = new GameMap(new Rng(seed), 1);
    const s = m.starts[0]!;
    assert.ok(m.open(s.x, s.y));
    assert.ok(dist(s.x, s.y, m.nest.x, m.nest.y) >= RULES.map.startDistance);
    assert.ok(m.field(cellOf(m.nest.x, m.nest.y))[cellOf(s.x, s.y)]! > 0);
    for (const kind of ["food", "wood"]) {
      const near = m.nodes.filter((n) => n.kind === kind && dist(n.x, n.y, s.x, s.y) <= RULES.buildings.hall.radius);
      assert.ok(near.length >= 2, `seed ${seed}: ${near.length} ${kind}`);
    }
  }
});

test("four players fit on one map (needed in G2)", () => {
  for (const seed of SEEDS) assert.equal(new GameMap(new Rng(seed), 4).starts.length, 4);
});

test("nobody ever stands in rock, and stores never go negative", () => {
  const g = newGame(1007);
  const bot = BOTS.steady!();
  for (let i = 0; i < 5000 && !g.result; i++) {
    g.step();
    bot(g, 1);
    for (const u of g.units) assert.ok(g.map.open(u.x, u.y), `unit ${u.id} in rock at tick ${g.tick}`);
    const p = g.player(1);
    assert.ok(p.food >= 0 && p.wood >= 0 && g.antFood >= 0);
    assert.ok(g.population(1) <= RULES.popMax);
  }
});

test("the safe zone holds: an unprovoked nest never raids a player who does nothing", () => {
  // Ants may still chase people who walk into their sight, so this is about the first ten minutes.
  for (const seed of [1001, 1004, 1005]) {
    const g = play(seed, "idle", 6000);
    assert.equal(g.raids, 0);
    assert.ok(g.buildings.some((b) => b.kind === "hall"));
  }
});

test("the queen learns of an enemy only when a witness gets home", () => {
  const meet = (): [Game, Unit] => {
    const g = newGame(3);
    const { nest } = g.map;
    g.units = g.units.filter((u) => u.owner === ANTS || u.kind === "hero");
    const hero = g.hero(g.player(1))!;
    // Any open spot 18 cells out will do, with the hero standing near the ant.
    const spot = [[18, 0], [-18, 0], [0, 18], [0, -18]].find(
      ([dx, dy]) => g.map.open(nest.x + dx!, nest.y + dy!) && g.map.open(nest.x + dx! * 1.2, nest.y + dy! * 1.2),
    )!;
    const ant = place(g, "antWorker", nest.x + spot[0]!, nest.y + spot[1]!);
    onlyAnt(g, ant);
    [hero.x, hero.y] = [nest.x + spot[0]! * 1.2, nest.y + spot[1]! * 1.2];
    return [g, ant];
  };

  const [told] = meet();
  for (let i = 0; i < 300 && told.threat === 0; i++) told.step();
  assert.ok(told.threat > 0);
  assert.ok(told.alarm.some((v) => v > 0), "it left alarm scent on the way");

  const [silent, witness] = meet();
  silent.step();
  assert.ok(witness.report, "it saw the hero");
  witness.hp = 0;
  for (let i = 0; i < 300; i++) silent.step();
  assert.equal(silent.threat, 0);
});

test("a threatened queen arms, but cannot raid a place nobody reported", () => {
  const g = newGame(5);
  g.threat = 40;
  const before = g.units.filter((u) => u.kind === "antSoldier").length;
  for (let i = 0; i < 1500; i++) g.step();
  assert.ok(g.units.filter((u) => u.kind === "antSoldier").length > before);
  assert.equal(g.raids, 0, "nobody told her where to go");
});

test("settling near the ants brings a raid on the settler's land", () => {
  const g = newGame(1010);
  const bot = BOTS.steady!();
  while (!g.raidTarget && g.tick < 15000 && !g.result) {
    g.step();
    bot(g, 1);
  }
  assert.ok(g.raidTarget, "the queen raided");
  assert.ok(g.units.some((u) => u.raid && u.kind === "antSoldier"));
});

test("one ant soldier cannot starve a settlement (found with seed 1005)", () => {
  const g = play(1005, "steady", 6000);
  assert.ok(g.population(1) > 20, `population ${g.population(1)}`);
});

test("rushing the nest early does not win quickly", () => {
  for (const seed of [1003, 1004, 1010]) assert.notEqual(play(seed, "rusher", 6000).result, "win");
});

test("building needs wood, land and distance", () => {
  const g = newGame(2);
  const p = g.player(1);
  const hero = g.hero(p)!;
  const hall = g.buildings[0]!;
  const why = (): string | undefined => {
    g.clearEvents();
    g.command(1, { t: "build", k: "outpost" });
    const e = g.events.find((v) => v.t === "denied");
    return e?.t === "denied" ? e.why : undefined;
  };
  p.wood = 0;
  assert.equal(why(), "wood");
  p.wood = 1000;
  assert.equal(why(), "close");
  [hero.x, hero.y] = [g.map.nest.x, g.map.nest.y + 3];
  assert.equal(why(), "nest");
  assert.equal(p.wood, 1000, "a refused building costs nothing");

  let built = false;
  for (let y = 1.5; y < N && !built; y++) {
    for (let x = 1.5; x < N && !built; x++) {
      if (dist(x, y, hall.x, hall.y) > 14 || g.badSite(1, "outpost", x, y)) continue;
      [hero.x, hero.y] = [x, y];
      built = why() === undefined;
    }
  }
  assert.ok(built);
  assert.equal(p.wood, 1000 - RULES.buildings.outpost.wood);
  const cap = g.popCap(1);
  for (let i = 0; i < 1200 && g.buildings[1]!.work > 0; i++) g.step();
  assert.equal(g.buildings[1]!.work, 0, "workers finished it");
  assert.ok(g.popCap(1) > cap);
});

test("policy changes how many soldiers there are", () => {
  const soldiers = (policy: "gather" | "march"): number => {
    const g = newGame(4);
    g.player(1).wood = 1000;
    g.command(1, { t: "policy", p: policy });
    for (let i = 0; i < 1500; i++) g.step();
    return g.units.filter((u) => u.kind === "soldier").length;
  };
  assert.ok(soldiers("march") > soldiers("gather") + 3);
});

test("the round ends when the queen or the hall falls", () => {
  const win = newGame(6);
  win.queen.hp = 0;
  win.step();
  assert.equal(win.result, "win");
  const lose = newGame(6);
  lose.buildings[0]!.hp = 0;
  lose.step();
  assert.equal(lose.result, "lose");
});

test("the hero comes back after falling", () => {
  const g = newGame(7);
  g.hero(g.player(1))!.hp = 0;
  g.step();
  assert.equal(g.hero(g.player(1)), undefined);
  g.command(1, { t: "build", k: "tower" }); // must be ignored, not crash
  for (let i = 0; i < RULES.respawnTicks + 1; i++) g.step();
  assert.ok(g.hero(g.player(1)));
});

test("a snapshot never shows what is hidden by the fog", () => {
  const g = newGame(8);
  const view = new View(g, 1);
  const first = view.snapshot();
  assert.equal(first.nest, null);
  assert.ok(first.units.every((u) => u[1] === 1), "no ant is in sight at the start");
  assert.ok(first.nodes.length < g.map.nodes.length);
  const hero = g.hero(g.player(1))!;
  [hero.x, hero.y] = [g.map.nest.x, g.map.nest.y + 4];
  const there = view.snapshot();
  assert.ok(there.nest);
  assert.ok(there.units.some((u) => u[1] === ANTS));
});

test("commands from outside are checked", () => {
  const bad = [
    null, 5, "move", [], {}, { t: "move" }, { t: "move", x: "1", y: 0 }, { t: "move", x: NaN, y: 0 },
    { t: "policy", p: "constructor" }, { t: "policy", p: 3 }, { t: "build", k: "hall" }, { t: "win" },
  ];
  for (const raw of bad) assert.equal(parseCommand(raw), null, JSON.stringify(raw));
  assert.deepEqual(parseCommand({ t: "move", x: 99, y: -0.5 }), { t: "move", x: 1, y: -0.5 });
  assert.deepEqual(parseCommand({ t: "build", k: "tower", free: true }), { t: "build", k: "tower" });
});
