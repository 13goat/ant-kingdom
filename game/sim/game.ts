/**
 * One match. `new Game(seed, queen, players)` then `command()` and `step()`.
 * No drawing, no network, no clock: the same seed and the same commands give the same match.
 */
import type { Command } from "./command.ts";
import { RULES, type QueenParams } from "./config.ts";
import { cellOf, dist, GameMap, HEADINGS, N, type Point, type ResourceNode } from "./map.ts";
import {
  cannotUpgrade, carryLoad, drawPerks, gatherTicks, heroDamage, heroSpeed, holdsLand, levelCap, missionProgress, nextMission,
  peopleDamage, peopleMaxHp, rollItem, strikeCooldown, strikeDamage, strikeRadius, trainTicks, upgradeCost, xpForNext,
} from "./progress.ts";
import { Rng } from "./rng.ts";
import {
  ANTS, type Buildable, type Building, type BuildingKind, type GameEvent, type Item, type Loot, type Mission,
  type Player, type QueenMood, type Result, type Sighting, type Unit, type UnitKind, type UpgradeKind,
} from "./types.ts";

const BUCKET = 4;
const BW = Math.ceil(N / BUCKET);

export class Game {
  tick = 0;
  result: Result | null = null;
  readonly rng: Rng;
  readonly map: GameMap;
  readonly players: Player[] = [];
  units: Unit[] = [];
  buildings: Building[] = [];
  /** Things that happened since `clearEvents()`, for the screen. The rules never read them. */
  events: GameEvent[] = [];
  /** Alarm scent: laid by ants running from an enemy, climbed by ant soldiers. */
  readonly alarm = new Float32Array(N * N);
  /** Food scent: strongest at the food, fading towards the nest (as ADR 0008). */
  readonly trail = new Float32Array(N * N);

  loot: Loot[] = [];
  nestLevel = 1;
  antFood: number = RULES.antStart.food;
  threat = 0;
  mood: QueenMood = "forage";
  raidTarget: Point | null = null;
  raids = 0;
  readonly queen: Unit;
  readonly seed: number;
  readonly queenParams: QueenParams;

  private lastRaid = -1e9;
  private lastReport: Point | null = null;
  private nearReportTick = -1e9;
  private hatching = 0;
  private nextId = 1;
  private buckets: Unit[][] = [];
  private readonly byId = new Map<number, Unit>();
  private readonly antHome: Int32Array;

  constructor(seed: number, queenParams: QueenParams, players = 1) {
    this.seed = seed;
    this.queenParams = queenParams;
    this.rng = new Rng(seed);
    this.map = new GameMap(this.rng, players);
    const nest = this.map.nest;
    this.antHome = this.map.field(cellOf(nest.x, nest.y));
    this.queen = this.spawn(ANTS, "queen", nest.x, nest.y);
    for (let i = 0; i < RULES.antStart.workers; i++) this.spawn(ANTS, "antWorker", nest.x, nest.y);
    for (let i = 0; i < RULES.antStart.soldiers; i++) this.spawn(ANTS, "antSoldier", nest.x, nest.y);
    this.map.starts.forEach((s, i) => {
      const id = i + 1;
      this.addBuilding(id, "hall", s.x, s.y, 0);
      const p: Player = {
        id, food: RULES.start.food, wood: RULES.start.wood, heroId: 0,
        soldiersWanted: RULES.start.soldiers, stance: "guard", focus: "auto",
        base: { hall: 1, tools: 0, weapons: 0, armor: 0 }, xp: 0, level: 1,
        perks: { blade: 0, vigor: 0, swift: 0, wide: 0, quick: 0, leader: 0, carrier: 0 },
        offer: [], waitingLevels: 0, gear: { weapon: null, head: null, cloak: null },
        mission: null as unknown as Mission,
        moveX: 0, moveY: 0, strikeCooldown: 0, respawn: 0, training: 0, alive: true,
        stats: { gathered: 0, wood: 0, kills: 0, lost: 0, built: 0, houses: 0, upgrades: 0, missions: 0 },
      };
      p.mission = nextMission(p, 0, 0);
      this.players.push(p);
      p.heroId = this.spawn(id, "hero", s.x, s.y + 2).id;
      for (let k = 0; k < RULES.start.workers; k++) this.spawn(id, "worker", s.x, s.y);
      for (let k = 0; k < RULES.start.soldiers; k++) this.spawn(id, "soldier", s.x, s.y);
    });
    this.index();
  }

  // ---------------------------------------------------------------- queries

  player(id: number): Player {
    const p = this.players[id - 1];
    if (!p) throw new Error(`no player ${id}`);
    return p;
  }

  hero(p: Player): Unit | undefined {
    return this.byId.get(p.heroId);
  }

  ownUnits(owner: number): Unit[] {
    return this.units.filter((u) => u.owner === owner);
  }

  /** Workers and soldiers. Heroes and the queen are not counted. */
  population(owner: number): number {
    return this.units.filter((u) => u.owner === owner && u.kind !== "hero" && u.kind !== "queen").length;
  }

  popCap(owner: number): number {
    let cap = (this.player(owner).base.hall - 1) * RULES.upgrades.hall.pop;
    for (const b of this.buildings) {
      if (b.owner === owner && b.work === 0) cap += RULES.buildings[b.kind].pop;
    }
    return Math.min(cap, RULES.popMax);
  }

  /** Finished buildings of a kind. */
  count(owner: number, kind: BuildingKind): number {
    return this.buildings.filter((b) => b.owner === owner && b.kind === kind && b.work === 0).length;
  }

  soldiers(owner: number): number {
    return this.units.filter((u) => u.owner === owner && u.kind === "soldier").length;
  }

  inTerritory(owner: number, x: number, y: number, margin = 0): boolean {
    return this.buildings.some((b) => {
      const r = RULES.buildings[b.kind].radius;
      return b.owner === owner && b.work === 0 && r > 0 && dist(b.x, b.y, x, y) <= r + margin;
    });
  }

  /** Why this land cannot be built on (whatever the price), or null if it can. */
  badSite(owner: number, kind: Buildable, x: number, y: number): string | null {
    if (!this.map.open(x, y)) return "blocked";
    if (dist(x, y, this.map.nest.x, this.map.nest.y) < RULES.nestKeepOut) return "nest";
    for (const b of this.buildings) {
      const d = dist(b.x, b.y, x, y);
      if (d < RULES.buildingGap) return "crowded";
      if (kind === "outpost" && holdsLand(b.kind) && d < RULES.outpostSpacing) return "close";
    }
    if (kind === "farm") {
      const farms = this.buildings.filter((b) => b.owner === owner && b.kind === "farm").length;
      if (farms >= RULES.farm.perHallLevel * this.player(owner).base.hall) return "farms";
    }
    const reach = kind === "outpost" ? RULES.outpostReach : 0;
    return this.inTerritory(owner, x, y, reach) ? null : "far";
  }

  // --------------------------------------------------------------- commands

  command(playerId: number, c: Command): void {
    const p = this.player(playerId);
    if (!p.alive || this.result) return;
    const hero = this.hero(p);
    switch (c.t) {
      case "move": {
        const len = Math.sqrt(c.x * c.x + c.y * c.y);
        p.moveX = len > 0.01 ? c.x / len : 0;
        p.moveY = len > 0.01 ? c.y / len : 0;
        return;
      }
      case "soldiers":
        p.soldiersWanted = c.n;
        return;
      case "stance":
        p.stance = c.s;
        return;
      case "focus":
        p.focus = c.f;
        return;
      case "upgrade":
        return this.upgrade(p, c.k);
      case "perk": {
        const perk = p.offer[c.i];
        if (!perk) return;
        p.perks[perk]++;
        p.waitingLevels--;
        p.offer = p.waitingLevels > 0 ? drawPerks(p, this.rng) : [];
        this.refreshHealth(p);
        return;
      }
      case "skip": // no reward, only a different thing to do
        p.mission = nextMission(p, p.mission.number + 1, this.count(p.id, "outpost"));
        return;
      case "strike":
        if (!hero || p.strikeCooldown > 0) return;
        p.strikeCooldown = strikeCooldown(p);
        this.events.push({ t: "strike", player: p.id, x: hero.x, y: hero.y });
        for (const u of this.around(hero.x, hero.y, strikeRadius(p))) {
          if (u.owner !== p.id) this.hurt(u, strikeDamage(p), p.id);
        }
        return;
      case "build": {
        if (!hero) return;
        const cost = RULES.buildings[c.k].wood;
        const why = p.wood < cost ? "wood" : this.badSite(p.id, c.k, hero.x, hero.y);
        if (why) {
          this.events.push({ t: "denied", player: p.id, why });
          return;
        }
        p.wood -= cost;
        this.addBuilding(p.id, c.k, hero.x, hero.y, RULES.buildings[c.k].work);
        return;
      }
    }
  }

  // ------------------------------------------------------------------- tick

  /** Forget old events. Call before a tick's commands, so that what they cause is still shown. */
  clearEvents(): void {
    this.events = [];
  }

  step(): void {
    if (this.result) return;
    this.tick++;
    this.index();
    this.fade();
    // The acting order is reversed every other tick, so it favours neither side.
    const order = this.tick % 2 ? this.units : [...this.units].reverse();
    for (const u of order) if (u.hp > 0) this.act(u);
    this.separate();
    this.towers();
    this.bury();
    if (this.tick % RULES.map.regrowEvery === 0) {
      for (const n of this.map.nodes) if (n.amount < n.max) n.amount++;
    }
    for (const p of this.players) if (p.alive) this.runPlayer(p);
    this.runNest();
    this.checkEnd();
  }

  private act(u: Unit): void {
    if (u.cooldown > 0) u.cooldown--;
    if (u.fear > 0) u.fear--;
    if (u.reportCooldown > 0) u.reportCooldown--;
    if (u.ignoreTrail > 0) u.ignoreTrail--;
    switch (u.kind) {
      case "hero":
        return this.actHero(u);
      case "worker":
        return this.actWorker(u);
      case "soldier":
        return this.actSoldier(u);
      case "antWorker":
        return this.actAntWorker(u);
      case "antSoldier":
        return this.actAntSoldier(u);
      case "queen": {
        if (u.cooldown === 0) {
          const foes = this.around(u.x, u.y, RULES.queenReach).filter((o) => o.owner !== ANTS);
          foes.sort((a, b) => dist(a.x, a.y, u.x, u.y) - dist(b.x, b.y, u.x, u.y) || a.id - b.id);
          for (const foe of foes.slice(0, RULES.queenTargets)) {
            this.hurt(foe, this.damageOf(u), ANTS);
            u.cooldown = RULES.units.queen.cooldown;
          }
        }
        if (this.nearestEnemy(u, RULES.units.queen.sight)) {
          this.nearReportTick = this.tick; // she sees it herself, and calls everyone
          this.mood = "defend";
        } else u.hp = Math.min(u.maxHp, u.hp + RULES.queenHeal);
        return;
      }
    }
  }

  // ----------------------------------------------------------------- people

  private actHero(u: Unit): void {
    const p = this.player(u.owner);
    const v = heroSpeed(p);
    if (p.moveX || p.moveY) this.slide(u, p.moveX * v, p.moveY * v);
    const reach = RULES.reach + 0.7;
    const foe = this.nearestEnemy(u, reach);
    if (foe) this.attack(u, foe, reach);
    for (const l of this.loot) {
      if (l.until <= this.tick || dist(l.x, l.y, u.x, u.y) > RULES.loot.reach) continue;
      l.until = 0;
      this.give(p, { slot: l.slot, tier: l.tier, look: l.look });
    }
    this.healAtHome(u);
  }

  private actWorker(u: Unit): void {
    const p = this.player(u.owner);
    const home = this.nearestDropoff(u);
    if (!home) return;
    const homeD = dist(u.x, u.y, home.x, home.y);
    if (this.nearestEnemy(u, 4, true)) {
      u.fear = 30;
      u.node = -1;
    }
    this.healAtHome(u);
    if (u.fear > 0) {
      if (homeD > 1.5) return this.walk(u, home.x, home.y);
      const foe = this.nearestEnemy(u, 2.5); // cornered at home: fight back
      if (foe) this.fight(u, foe);
      return;
    }
    if (u.carry > 0) {
      if (homeD > 1.6) return this.walk(u, home.x, home.y);
      p[u.carryKind] += u.carry;
      p.stats.gathered += u.carry;
      if (u.carryKind === "wood") p.stats.wood += u.carry;
      u.carry = 0;
      return;
    }
    const site = this.buildSite(u);
    if (site) {
      u.node = -1;
      if (dist(u.x, u.y, site.x, site.y) > 1.6) return this.walk(u, site.x, site.y);
      return this.construct(site, p);
    }
    if (u.node < 0) u.node = this.chooseNode(u);
    const node = this.map.nodes[u.node];
    if (!node) {
      if (homeD > 3) this.walk(u, home.x, home.y);
      return;
    }
    if (node.amount <= 0) {
      u.node = -1;
      return;
    }
    if (dist(u.x, u.y, node.x, node.y) > 1.2) return this.walk(u, node.x, node.y);
    this.gather(u, node, carryLoad(p), gatherTicks(p));
  }

  private gather(u: Unit, node: ResourceNode, load: number, ticks: number): void {
    if (++u.timer < ticks) return;
    u.timer = 0;
    u.carry = Math.min(load, node.amount);
    u.carryKind = node.kind;
    node.amount -= u.carry;
    u.node = -1;
    u.trailSteps = 0;
  }

  private construct(b: Building, p: Player): void {
    if (b.work === 0) return; // someone else finished it this tick
    b.work--;
    b.hp = Math.min(b.maxHp, b.hp + (b.maxHp * 0.8) / RULES.buildings[b.kind].work);
    if (b.work > 0) return;
    p.stats.built++;
    if (b.kind === "house") p.stats.houses++;
    this.events.push({ t: "built", player: p.id, kind: b.kind, x: b.x, y: b.y });
  }

  /** The unfinished building this worker should help with, if it needs another pair of hands. */
  private buildSite(u: Unit): Building | null {
    const site = this.buildings.find((b) => b.owner === u.owner && b.work > 0);
    if (!site) return null;
    const d = dist(u.x, u.y, site.x, site.y);
    let closer = 0;
    for (const w of this.units) {
      if (w === u || w.owner !== u.owner || w.kind !== "worker" || w.carry > 0) continue;
      const dw = dist(w.x, w.y, site.x, site.y);
      if (dw < d || (dw === d && w.id < u.id)) closer++;
    }
    return closer < RULES.builders ? site : null;
  }

  /** The nearest node inside the border, of the kind the stores are shorter of. */
  private chooseNode(u: Unit): number {
    const p = this.player(u.owner);
    const wanted = p.focus !== "auto" ? p.focus : p.wood < p.food ? "wood" : "food";
    let best = -1;
    let bestScore = Infinity;
    for (const n of this.map.nodes) {
      if (n.amount <= 0 || !this.inTerritory(p.id, n.x, n.y)) continue;
      let crowd = 0;
      for (const w of this.units) if (w.owner === p.id && w.node === n.id) crowd++;
      if (crowd >= RULES.nodeCrowd) continue;
      const score = dist(u.x, u.y, n.x, n.y) + (n.kind === wanted ? 0 : 100);
      if (score < bestScore) [best, bestScore] = [n.id, score];
    }
    return best;
  }

  private actSoldier(u: Unit): void {
    const p = this.player(u.owner);
    const hero = this.hero(p);
    const marching = p.stance === "follow" && hero !== undefined;
    const bases = this.buildings.filter((b) => b.owner === p.id && (holdsLand(b.kind) || b.kind === "tower"));
    const post = marching ? hero : bases[u.id % Math.max(1, bases.length)];
    if (!post) return;
    const foe = this.nearestEnemy(u, RULES.units.soldier.sight);
    if (foe) {
      const ours = marching
        ? dist(foe.x, foe.y, post.x, post.y) <= 8
        : bases.some((b) => dist(foe.x, foe.y, b.x, b.y) <= RULES.guardRadius);
      if (ours) return this.fight(u, foe);
    }
    // Stand around the post, each at their own spot.
    const h = HEADINGS[u.id % 8]!;
    const ring = 1.6 + (u.id % 3) * 0.8;
    let tx = post.x + h[0] * ring;
    let ty = post.y + h[1] * ring;
    if (!this.map.open(tx, ty)) [tx, ty] = [post.x, post.y];
    if (dist(u.x, u.y, tx, ty) > 0.5) this.walk(u, tx, ty);
    this.healAtHome(u);
  }

  private healAtHome(u: Unit): void {
    if (u.hp >= u.maxHp) return;
    const home = this.nearestDropoff(u);
    if (home && dist(u.x, u.y, home.x, home.y) <= RULES.healRadius) {
      u.hp = Math.min(u.maxHp, u.hp + RULES.healPerTick);
    }
  }

  private nearestDropoff(u: Unit): Building | null {
    let best: Building | null = null;
    let bestD = Infinity;
    for (const b of this.buildings) {
      if (b.owner !== u.owner || b.work > 0 || !holdsLand(b.kind)) continue;
      const d = dist(u.x, u.y, b.x, b.y);
      if (d < bestD) [best, bestD] = [b, d];
    }
    return best;
  }

  private runPlayer(p: Player): void {
    if (p.strikeCooldown > 0) p.strikeCooldown--;
    const hall = this.buildings.find((b) => b.owner === p.id && b.kind === "hall");
    if (!hall) {
      p.alive = false;
      return;
    }
    if (!this.hero(p) && --p.respawn <= 0) {
      p.heroId = this.spawn(p.id, "hero", hall.x, hall.y + 2).id;
      this.events.push({ t: "heroBack", player: p.id });
    }
    if (p.training > 0) {
      if (--p.training === 0) this.spawn(p.id, "worker", hall.x, hall.y);
    } else if (p.food >= RULES.trainFood && this.population(p.id) < this.popCap(p.id)) {
      p.food -= RULES.trainFood;
      p.training = trainTicks(p);
    }
    if (this.tick % RULES.roleEvery === 0) this.balanceRoles(p);
    if (this.tick % RULES.farm.every === 0) {
      const farms = this.count(p.id, "farm");
      p.food += farms;
      p.stats.gathered += farms;
    }
    const outposts = this.count(p.id, "outpost");
    const m = p.mission;
    if (missionProgress(p, this.soldiers(p.id), outposts) < m.goal) return;
    p.food += m.food;
    p.wood += m.wood;
    p.stats.missions++;
    this.events.push({ t: "mission", player: p.id, mission: m });
    if (m.item) this.give(p, rollItem(this.rng, this.nestLevel, m.number > 8 ? 2 : 1));
    this.earn(p, m.xp);
    p.mission = nextMission(p, m.number + 1, outposts);
  }

  // --------------------------------------------------------------- progress

  private upgrade(p: Player, k: UpgradeKind): void {
    if (cannotUpgrade(p, k, this.count(p.id, "outpost"))) return;
    const cost = upgradeCost(p, k)!;
    p.food -= cost.food;
    p.wood -= cost.wood;
    p.base[k]++;
    p.stats.upgrades++;
    if (k === "hall") {
      const hall = this.buildings.find((b) => b.owner === p.id && b.kind === "hall");
      if (hall) {
        hall.maxHp += RULES.upgrades.hall.hp;
        hall.hp += RULES.upgrades.hall.hp;
      }
    }
    this.refreshHealth(p);
    this.earn(p, 0); // a better hall may release levels
    this.events.push({ t: "upgraded", player: p.id, kind: k, level: p.base[k] });
  }

  private earn(p: Player, xp: number): void {
    p.xp += xp; // kept even while the hall holds the hero back
    while (p.level < levelCap(p) && p.xp >= xpForNext(p.level)) {
      p.xp -= xpForNext(p.level);
      p.level++;
      p.waitingLevels++;
      if (!p.offer.length) p.offer = drawPerks(p, this.rng);
      const hero = this.hero(p);
      this.refreshHealth(p);
      if (hero) hero.hp = hero.maxHp; // a level heals: good news in the middle of a fight
      this.events.push({ t: "level", player: p.id, level: p.level, x: hero?.x ?? 0, y: hero?.y ?? 0 });
    }
  }

  /** Wear it if it is better than what is worn; otherwise it becomes wood. */
  private give(p: Player, item: Item): void {
    const kept = item.tier > (p.gear[item.slot]?.tier ?? 0);
    if (kept) p.gear[item.slot] = item;
    else p.wood += RULES.loot.salvage * item.tier;
    this.refreshHealth(p);
    this.events.push({ t: "item", player: p.id, item, kept });
  }

  /** Apply new maximum health to everyone, keeping the share each has left. */
  private refreshHealth(p: Player): void {
    for (const u of this.units) {
      if (u.owner !== p.id) continue;
      const max = peopleMaxHp(p, u.kind);
      u.hp = (u.hp / u.maxHp) * max;
      u.maxHp = max;
    }
  }

  /** What a kill is worth to the side that made it. */
  private reward(p: Player, u: Unit): void {
    p.stats.kills++;
    if (u.kind !== "antWorker" && u.kind !== "antSoldier") return;
    this.events.push({ t: "xp", player: p.id, n: RULES.xp[u.kind], x: u.x, y: u.y });
    this.earn(p, RULES.xp[u.kind]);
    if (this.rng.next() < RULES.loot.chance[u.kind]) {
      const item = rollItem(this.rng, this.nestLevel);
      this.loot.push({ ...item, id: this.nextId++, x: u.x, y: u.y, until: this.tick + RULES.loot.lasts });
    }
  }

  /** One person at a time changes job at home, until there are as many soldiers as asked for. */
  private balanceRoles(p: Player): void {
    const own = this.units.filter((u) => u.owner === p.id && u.kind !== "hero");
    const soldiers = own.filter((u) => u.kind === "soldier").length;
    const want = Math.min(p.soldiersWanted, Math.max(0, own.length - 2)); // somebody has to work
    const atHome = (u: Unit): boolean => {
      const home = this.nearestDropoff(u);
      return home !== null && dist(u.x, u.y, home.x, home.y) < 4;
    };
    if (soldiers < want && p.wood >= RULES.equipWood) {
      const w = own.find((u) => u.kind === "worker" && u.carry === 0 && atHome(u));
      if (!w) return;
      p.wood -= RULES.equipWood;
      this.retrain(w, "soldier");
    } else if (soldiers > want) {
      const s = own.find((u) => u.kind === "soldier" && atHome(u));
      if (!s) return;
      p.wood += RULES.equipWood; // the gear goes back, so changing your mind costs nothing
      this.retrain(s, "worker");
    }
  }

  private retrain(u: Unit, kind: UnitKind): void {
    const share = u.hp / u.maxHp;
    u.kind = kind;
    u.maxHp = peopleMaxHp(this.player(u.owner), kind);
    u.hp = u.maxHp * share;
    u.node = -1;
    u.timer = 0;
  }

  // ------------------------------------------------------------------- ants

  private actAntWorker(u: Unit): void {
    const nest = this.map.nest;
    const nestD = dist(u.x, u.y, nest.x, nest.y);
    const sight = RULES.units.antWorker.sight;
    const foe = this.nearestEnemy(u, sight);
    if (foe && this.mood === "defend" && nestD < RULES.nestRadius) return this.fight(u, foe);
    if (foe) u.fear = 25;
    if (u.reportCooldown === 0 && !u.report) {
      const seen = foe ?? this.nearestEnemyBuilding(u, sight);
      if (seen) u.report = { x: seen.x, y: seen.y, weight: foe ? 1 : 1.5 };
    }
    if (u.report) {
      // Run home with the news, leaving scent: strong where the danger is, weak near the nest.
      const d = dist(u.x, u.y, u.report.x, u.report.y);
      this.lay(this.alarm, u, RULES.alarm.deposit * Math.max(0.1, 1 - d / 40));
      if (nestD > 2) return this.walk(u, nest.x, nest.y);
      this.hear(u.report);
      u.report = null;
      u.reportCooldown = RULES.alarm.reportCooldown;
    }
    if (u.fear > 0 && nestD > 2) return this.walk(u, nest.x, nest.y);
    if (u.carry > 0) {
      if (nestD <= 2) {
        this.antFood += u.carry;
        u.carry = 0;
        u.heading = (u.heading + 4) % 8;
        return;
      }
      u.trailSteps++;
      this.lay(this.trail, u, Math.max(0, 1 - u.trailSteps / RULES.trail.length));
      return this.walk(u, nest.x, nest.y);
    }
    let food: ResourceNode | null = null;
    let foodD: number = sight;
    for (const n of this.map.nodes) {
      if (n.kind !== "food" || n.amount <= 0) continue;
      const d = dist(u.x, u.y, n.x, n.y);
      if (d < foodD && this.antMayGo(n.x, n.y)) [food, foodD] = [n, d];
    }
    if (food) {
      if (foodD > 1.2) return this.walk(u, food.x, food.y);
      return this.gather(u, food, RULES.antCarry, RULES.gatherTicks);
    }
    if (u.ignoreTrail === 0 && this.climb(u, this.trail, RULES.trail.threshold, true)) return;
    this.wander(u);
  }

  private actAntSoldier(u: Unit): void {
    const nest = this.map.nest;
    const sight = RULES.units.antSoldier.sight;
    const foe = this.nearestEnemy(u, sight);
    if (foe) return this.fight(u, foe);
    if (u.raid && this.raidTarget) {
      const b = this.nearestEnemyBuilding(u, sight);
      if (b) return this.siege(u, b);
      const t = this.raidTarget;
      if (dist(u.x, u.y, t.x, t.y) > 2) return this.walk(u, t.x, t.y);
    }
    u.raid = false; // no raid, or nothing left to destroy there
    const site = this.nearestEnemyBuilding(u, sight);
    if (site && site.work > 0) return this.siege(u, site); // a building site is easy prey
    if (this.mood !== "defend" && this.climb(u, this.alarm, RULES.alarm.threshold, false)) return;
    if (dist(u.x, u.y, nest.x, nest.y) > 9) return this.walk(u, nest.x, nest.y);
    this.wander(u);
  }

  /** Ants leave the land around a start point alone: the safe zone. Raids ignore this. */
  private antMayGo(x: number, y: number): boolean {
    return this.map.starts.every((s) => dist(x, y, s.x, s.y) > RULES.map.safeRadius);
  }

  private wander(u: Unit): void {
    if (!this.antMayGo(u.x, u.y)) return this.walk(u, this.map.nest.x, this.map.nest.y);
    if (this.rng.next() < 0.06) u.heading = (u.heading + (this.rng.next() < 0.5 ? 1 : 7)) % 8;
    const h = HEADINGS[u.heading]!;
    const v = RULES.units[u.kind].speed * 0.8;
    const nx = u.x + h[0] * v;
    const ny = u.y + h[1] * v;
    if (this.map.open(nx, ny) && this.antMayGo(nx, ny)) [u.x, u.y] = [nx, ny];
    else u.heading = this.rng.int(8);
  }

  private lay(scent: Float32Array, u: Unit, amount: number): void {
    const c = cellOf(u.x, u.y);
    if (scent[c]! < amount) scent[c] = amount;
  }

  /** Step to the strongest scent next door. False if there is none, or this is already the peak. */
  private climb(u: Unit, scent: Float32Array, threshold: number, outwards: boolean): boolean {
    const here = cellOf(u.x, u.y);
    const cx = here % N;
    const cy = Math.floor(here / N);
    let best = -1;
    let bestV = Math.max(threshold, scent[here]!);
    for (const h of HEADINGS) {
      const nx = cx + Math.sign(h[0]);
      const ny = cy + Math.sign(h[1]);
      if (!this.map.open(nx, ny)) continue;
      const c = ny * N + nx;
      // Food scent is only followed away from the nest, so it cannot walk an ant in circles.
      if (outwards && this.antHome[c]! < this.antHome[here]!) continue;
      if (scent[c]! > bestV) [best, bestV] = [c, scent[c]!];
    }
    if (best < 0) {
      if (outwards && scent[here]! > threshold) u.ignoreTrail = 60; // a stale trail
      return false;
    }
    this.walk(u, (best % N) + 0.5, Math.floor(best / N) + 0.5);
    return true;
  }

  /** A worker made it home with news. */
  private hear(s: Sighting): void {
    this.threat += s.weight;
    this.lastReport = { x: s.x, y: s.y };
    if (dist(s.x, s.y, this.map.nest.x, this.map.nest.y) < this.queenParams.defendRadius) {
      this.nearReportTick = this.tick;
    }
  }

  private runNest(): void {
    const q = this.queenParams;
    const ants = this.units.filter((u) => u.owner === ANTS && u.kind !== "queen");
    const soldiers = ants.filter((u) => u.kind === "antSoldier");
    const ratio = Math.min(q.maxSoldierRatio, q.baseSoldierRatio + q.soldierPerThreat * this.threat);
    const level = Math.min(RULES.nest.maxLevel, 1 + Math.floor(this.tick / RULES.nest.levelEvery));
    if (level > this.nestLevel) {
      this.nestLevel = level;
      this.events.push({ t: "nest", level });
    }
    if (this.hatching > 0) this.hatching--;
    else if (ants.length < RULES.antMax) {
      const kind = soldiers.length < ants.length * ratio ? "antSoldier" : "antWorker";
      if (this.antFood >= RULES.hatchFood[kind]) {
        this.antFood -= RULES.hatchFood[kind];
        this.spawn(ANTS, kind, this.map.nest.x, this.map.nest.y);
        this.hatching = RULES.hatchTicks;
      }
    }
    if (this.tick % RULES.queenEvery === 0) this.decide(soldiers, ratio);
  }

  /** The queen's decision: forage, arm, raid or defend. She knows only what workers reported. */
  private decide(soldiers: Unit[], ratio: number): void {
    const q = this.queenParams;
    this.threat *= q.threatDecay;
    if (!soldiers.some((s) => s.raid)) this.raidTarget = null;
    if (this.tick - this.nearReportTick < 150) {
      this.mood = "defend";
      this.raidTarget = null;
    } else if (this.raidTarget) {
      this.mood = "raid";
    } else if (
      this.lastReport && this.threat >= q.raidThreat && soldiers.length >= q.raidMinSoldiers &&
      this.tick - this.lastRaid >= q.raidCooldown
    ) {
      this.mood = "raid";
      this.raids++;
      this.lastRaid = this.tick;
      this.raidTarget = this.lastReport;
      for (const s of soldiers.slice(0, Math.ceil(soldiers.length * q.raidFraction))) s.raid = true;
      this.events.push({ t: "raid", x: this.raidTarget.x, y: this.raidTarget.y });
    } else {
      this.mood = ratio > q.baseSoldierRatio + 0.1 ? "arm" : "forage";
    }
  }

  // ----------------------------------------------------------------- combat

  private index(): void {
    this.buckets = Array.from({ length: BW * BW }, () => []);
    this.byId.clear();
    for (const u of this.units) {
      this.byId.set(u.id, u);
      this.buckets[Math.floor(u.y / BUCKET) * BW + Math.floor(u.x / BUCKET)]!.push(u);
    }
  }

  /** Living units within r. Looks half a cell wider, because units move after they were indexed. */
  around(x: number, y: number, r: number): Unit[] {
    const out: Unit[] = [];
    const lo = (v: number): number => Math.max(0, Math.floor((v - r - 0.5) / BUCKET));
    const hi = (v: number): number => Math.min(BW - 1, Math.floor((v + r + 0.5) / BUCKET));
    for (let by = lo(y); by <= hi(y); by++) {
      for (let bx = lo(x); bx <= hi(x); bx++) {
        for (const u of this.buckets[by * BW + bx]!) {
          if (u.hp > 0 && dist(u.x, u.y, x, y) <= r) out.push(u);
        }
      }
    }
    return out;
  }

  private nearestEnemy(u: Unit, r: number, fightersOnly = false): Unit | null {
    let best: Unit | null = null;
    let bestD = Infinity;
    for (const o of this.around(u.x, u.y, r)) {
      if (o.owner === u.owner) continue;
      if (fightersOnly && (o.kind === "worker" || o.kind === "antWorker")) continue;
      const d = dist(u.x, u.y, o.x, o.y);
      if (d < bestD) [best, bestD] = [o, d];
    }
    return best;
  }

  private nearestEnemyBuilding(u: Unit, r: number): Building | null {
    let best: Building | null = null;
    let bestD = r;
    for (const b of this.buildings) {
      if (b.owner === u.owner || b.hp <= 0) continue;
      const d = dist(u.x, u.y, b.x, b.y);
      if (d < bestD) [best, bestD] = [b, d];
    }
    return best;
  }

  private fight(u: Unit, foe: Unit): void {
    const reach = foe.kind === "queen" ? RULES.queenReach : RULES.reach;
    if (dist(u.x, u.y, foe.x, foe.y) > reach) this.walk(u, foe.x, foe.y);
    else this.attack(u, foe, reach);
  }

  private attack(u: Unit, foe: Unit, reach: number): void {
    if (u.cooldown > 0 || dist(u.x, u.y, foe.x, foe.y) > reach) return;
    u.cooldown = RULES.units[u.kind].cooldown;
    this.hurt(foe, this.damageOf(u), u.owner);
  }

  private damageOf(u: Unit): number {
    if (u.kind === "hero") return heroDamage(this.player(u.owner));
    if (u.owner !== ANTS) return peopleDamage(this.player(u.owner), u.kind);
    return RULES.units[u.kind].damage * (u.kind === "antSoldier" ? this.nestStrength() : 1);
  }

  private nestStrength(): number {
    return 1 + RULES.nest.effect * (this.nestLevel - 1);
  }

  private hurt(u: Unit, damage: number, by: number): void {
    if (u.hp <= 0) return;
    u.hp -= damage;
    this.events.push({ t: "hit", x: u.x, y: u.y });
    if (u.hp > 0) return;
    if (by !== ANTS) this.reward(this.player(by), u);
    if (u.owner !== ANTS) this.player(u.owner).stats.lost++;
  }

  private siege(u: Unit, b: Building): void {
    if (dist(u.x, u.y, b.x, b.y) > 1.7) return this.walk(u, b.x, b.y);
    if (u.cooldown > 0) return;
    u.cooldown = RULES.units[u.kind].cooldown;
    b.hp -= this.damageOf(u);
    this.events.push({ t: "hit", x: b.x, y: b.y });
  }

  private towers(): void {
    for (const b of this.buildings) {
      if (b.kind !== "tower" || b.work > 0) continue;
      if (b.cooldown > 0) {
        b.cooldown--;
        continue;
      }
      let foe: Unit | null = null;
      let foeD = Infinity;
      for (const u of this.around(b.x, b.y, RULES.tower.range)) {
        const d = dist(u.x, u.y, b.x, b.y);
        if (u.owner !== b.owner && d < foeD) [foe, foeD] = [u, d];
      }
      if (!foe) continue;
      this.hurt(foe, RULES.tower.damage, b.owner);
      b.cooldown = RULES.tower.cooldown;
    }
  }

  private bury(): void {
    if (this.loot.some((l) => l.until <= this.tick)) this.loot = this.loot.filter((l) => l.until > this.tick);
    for (const u of this.units) {
      if (u.hp > 0 || u.kind !== "hero") continue;
      this.player(u.owner).respawn = RULES.respawnTicks;
      this.events.push({ t: "heroDown", player: u.owner });
    }
    if (this.units.some((u) => u.hp <= 0)) this.units = this.units.filter((u) => u.hp > 0);
    this.index();
    for (const b of this.buildings) {
      if (b.hp <= 0) this.events.push({ t: "destroyed", player: b.owner, kind: b.kind, x: b.x, y: b.y });
    }
    if (this.buildings.some((b) => b.hp <= 0)) this.buildings = this.buildings.filter((b) => b.hp > 0);
  }

  private checkEnd(): void {
    if (this.queen.hp <= 0) this.result = "win";
    else if (this.players.every((p) => !p.alive)) this.result = "lose";
    else if (this.tick >= RULES.maxTicks) this.result = "time";
    if (this.result) this.events.push({ t: "end", result: this.result });
  }

  // --------------------------------------------------------------- movement

  private walk(u: Unit, tx: number, ty: number): void {
    const p = this.map.towards(u.x, u.y, tx, ty);
    const d = dist(u.x, u.y, p.x, p.y);
    if (d < 1e-6) return;
    const v = Math.min(d, RULES.units[u.kind].speed);
    this.slide(u, ((p.x - u.x) / d) * v, ((p.y - u.y) / d) * v);
  }

  /** Move, and slide along rock instead of stopping dead. */
  private slide(u: Unit, dx: number, dy: number): void {
    if (this.map.open(u.x + dx, u.y + dy)) {
      u.x += dx;
      u.y += dy;
    } else if (this.map.open(u.x + dx, u.y)) u.x += dx;
    else if (this.map.open(u.x, u.y + dy)) u.y += dy;
  }

  /** Nudge overlapping fighters apart, so that a crowd surrounds its target instead of stacking up. */
  private separate(): void {
    for (const u of this.units) {
      if (u.hp <= 0 || (u.kind !== "soldier" && u.kind !== "antSoldier")) continue;
      for (const o of this.around(u.x, u.y, 0.55)) {
        if (o.id >= u.id) continue;
        const d = dist(u.x, u.y, o.x, o.y);
        const h = HEADINGS[u.id % 8]!;
        const px = d > 1e-3 ? (u.x - o.x) / d : h[0];
        const py = d > 1e-3 ? (u.y - o.y) / d : h[1];
        this.slide(u, px * 0.06, py * 0.06);
      }
    }
  }

  private fade(): void {
    const a = 1 - RULES.alarm.evaporation;
    const t = 1 - RULES.trail.evaporation;
    for (let c = 0; c < N * N; c++) {
      if (this.alarm[c]) this.alarm[c] = this.alarm[c]! < 0.01 ? 0 : this.alarm[c]! * a;
      if (this.trail[c]) this.trail[c] = this.trail[c]! < 0.01 ? 0 : this.trail[c]! * t;
    }
  }

  // --------------------------------------------------------------- creation

  private spawn(owner: number, kind: UnitKind, x: number, y: number): Unit {
    const id = this.nextId++;
    const hp = owner !== ANTS
      ? peopleMaxHp(this.player(owner), kind)
      : RULES.units[kind].hp * (kind === "antSoldier" ? this.nestStrength() : 1);
    const h = HEADINGS[id % 8]!;
    const r = kind === "queen" || kind === "hero" ? 0 : 1.2;
    const u: Unit = {
      id, owner, kind, x: x + h[0] * r, y: y + h[1] * r, hp, maxHp: hp, cooldown: 0, heading: id % 8,
      carry: 0, carryKind: "food", node: -1, timer: 0, trailSteps: 0, ignoreTrail: 0, report: null,
      reportCooldown: 0, fear: 0, raid: false,
    };
    this.units.push(u);
    this.byId.set(id, u);
    return u;
  }

  private addBuilding(owner: number, kind: BuildingKind, x: number, y: number, work: number): void {
    const maxHp = RULES.buildings[kind].hp;
    const hp = work > 0 ? maxHp * 0.2 : maxHp;
    this.buildings.push({ id: this.nextId++, owner, kind, x, y, hp, maxHp, work, cooldown: 0 });
  }

  /** A fingerprint of the whole state: equal hashes mean equal matches. */
  hash(): string {
    const text = JSON.stringify([
      this.tick, this.rng.state, this.units, this.buildings, this.players, this.antFood, this.threat,
      this.loot, this.nestLevel, this.mood, this.raidTarget, this.lastRaid, this.hatching, this.map.nodes.map((n) => n.amount),
      this.alarm.reduce((s, v) => s + v, 0), this.trail.reduce((s, v) => s + v, 0),
    ]);
    let h = 0x811c9dc5;
    for (let i = 0; i < text.length; i++) h = Math.imul(h ^ text.charCodeAt(i), 0x01000193);
    return (h >>> 0).toString(16).padStart(8, "0");
  }
}
