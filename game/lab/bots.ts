/**
 * Simple stand-ins for a player. They exist to catch a broken balance, not to prove a good one.
 * They send the same commands a person can send, but unlike a person they know the whole map.
 */
import { RULES, type Policy } from "../sim/config.ts";
import type { Game } from "../sim/game.ts";
import { dist, type Point } from "../sim/map.ts";

export type Bot = (g: Game, id: number) => void;

/** Walk the hero towards a point; true once there. */
function go(g: Game, id: number, x: number, y: number, stop: number): boolean {
  const hero = g.hero(g.player(id));
  if (!hero) return false;
  if (dist(hero.x, hero.y, x, y) <= stop) {
    g.command(id, { t: "move", x: 0, y: 0 });
    return true;
  }
  const p = g.map.towards(hero.x, hero.y, x, y);
  g.command(id, { t: "move", x: p.x - hero.x, y: p.y - hero.y });
  return false;
}

function setPolicy(g: Game, id: number, p: Policy): void {
  if (g.player(id).policy !== p) g.command(id, { t: "policy", p });
}

/** Strike when it would hit a few ants, or the queen. */
function strike(g: Game, id: number): void {
  const p = g.player(id);
  const hero = g.hero(p);
  if (!hero || p.strikeCooldown > 0) return;
  const foes = g.around(hero.x, hero.y, RULES.strike.radius).filter((u) => u.owner !== id);
  if (foes.length >= 3 || foes.some((u) => u.kind === "queen")) g.command(id, { t: "strike" });
}

/** Where a new outpost would open up the most resources, preferring land away from the nest. */
function bestSite(g: Game, id: number): Point | null {
  let best: Point | null = null;
  let bestScore = 0;
  for (let y = 2.5; y < RULES.size - 2; y += 2) {
    for (let x = 2.5; x < RULES.size - 2; x += 2) {
      if (g.badSite(id, "outpost", x, y)) continue;
      let gain = 0;
      for (const n of g.map.nodes) {
        if (dist(n.x, n.y, x, y) < 9 && !g.inTerritory(id, n.x, n.y)) gain += n.amount;
      }
      const score = gain * Math.min(1, dist(x, y, g.map.nest.x, g.map.nest.y) / 25);
      if (score > bestScore) [best, bestScore] = [{ x, y }, score];
    }
  }
  return best;
}

/** Expand, defend when raided, then march on the nest once `army` soldiers stand ready. */
export function conqueror(army: number): Bot {
  let site: Point | null = null;
  let attacking = false;
  let alertUntil = 0;
  /** Where the hero is heading. Steered every tick: less often, it overshoots and circles the spot. */
  let goal: { x: number; y: number; stop: number } | null = null;
  return (g, id) => {
    strike(g, id);
    const there = goal ? go(g, id, goal.x, goal.y, goal.stop) : false;
    if (g.events.some((e) => e.t === "raid")) alertUntil = g.tick + 600;
    if (g.tick % 5 !== 0 && !(there && site)) return;
    const p = g.player(id);
    const hero = g.hero(p);
    const hall = g.buildings.find((b) => b.owner === id && b.kind === "hall");
    if (!hero || !hall) return;
    const soldiers = g.units.filter((u) => u.owner === id && u.kind === "soldier");
    if (attacking && soldiers.length < army * 0.3) attacking = false;
    if (attacking) {
      const near = soldiers.filter((s) => dist(s.x, s.y, hero.x, hero.y) < 6).length;
      // Wait for the others when they fall behind.
      goal = near >= soldiers.length * 0.6
        ? { ...g.map.nest, stop: 1.8 }
        : { x: hero.x, y: hero.y, stop: 1 };
      return;
    }
    if (g.population(id) * 0.65 >= army) {
      setPolicy(g, id, "march");
      site = null;
      goal = { x: hall.x, y: hall.y, stop: 2 };
      attacking = soldiers.length >= army;
      return;
    }
    const scared = g.units.find((u) => u.owner === id && u.kind === "worker" && u.fear > 0);
    if (scared) {
      setPolicy(g, id, "defend");
      goal = { x: scared.x, y: scared.y, stop: 1 };
      return;
    }
    const unfinished = g.buildings.some((b) => b.owner === id && b.work > 0);
    const alert = g.tick < alertUntil;
    setPolicy(g, id, alert ? "defend" : unfinished ? "expand" : "gather");
    if (!alert && !unfinished && p.wood >= RULES.buildings.outpost.wood) {
      if (!site || g.badSite(id, "outpost", site.x, site.y)) site = bestSite(g, id);
      if (site && dist(hero.x, hero.y, site.x, site.y) <= 0.6) {
        g.command(id, { t: "build", k: "outpost" });
        site = null;
      }
      goal = site ? { ...site, stop: 0.6 } : null;
    } else {
      site = null;
      goal = { x: hall.x, y: hall.y, stop: 3 };
    }
  };
}

export const BOTS: Record<string, () => Bot> = {
  idle: () => () => {},
  rusher: () => conqueror(8),
  steady: () => conqueror(28),
  patient: () => conqueror(45),
};
