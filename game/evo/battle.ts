/**
 * The duel against a soldier or a queen. Both sides choose at the same time:
 * Attack interrupts Skill, Skill breaks Guard, Guard counters Attack.
 *
 * The ant learns the player's habits. It counts what the player did in each situation, predicts the next move
 * from those counts, and answers it. This is a small online model, not a script: see predict() and decide().
 */
import type { Rng } from "../sim/rng.ts";

export type Move = "attack" | "guard" | "skill";
export const MOVES: readonly Move[] = ["attack", "guard", "skill"];
export const COOLDOWN = 2; // turns a side must wait after a skill
export const HONEST = 0.7; // how often the ant's body language shows its real move

/** PAY[mine][theirs]: how much of my strength lands on them. */
export const PAY: Record<Move, Record<Move, number>> = {
  attack: { attack: 1, guard: 0.15, skill: 1.3 },
  guard: { attack: 0.8, guard: 0, skill: 0.2 },
  skill: { attack: 0.3, guard: 1.7, skill: 1.3 },
};

/** Counts of the player's moves: seen[sign][ready][last][move]. They are kept in the save. */
export type Memory = Record<Move, Record<"ready" | "waiting", Record<Move | "none", Record<Move, number>>>>;
export function emptyMemory(): Memory {
  const moves = (): Record<Move, number> => ({ attack: 0, guard: 0, skill: 0 });
  const lasts = (): Record<Move | "none", Record<Move, number>> => ({ none: moves(), attack: moves(), guard: moves(), skill: moves() });
  const readiness = (): Memory[Move] => ({ ready: lasts(), waiting: lasts() });
  return { attack: readiness(), guard: readiness(), skill: readiness() };
}

export interface Side { hp: number; max: number; power: number; wait: number }
/** Utility items a battle knows (P0 of the utility plan). */
export type BattleItem = "repairKit" | "energyShield";
/** When the player uses an item, they neither strike nor guard: how much of the ant's strength lands. */
export const OPEN: Record<Move, number> = { attack: 1, guard: 0, skill: 1.3 };
export interface Round {
  you: Move | "item"; ant: Move; sign: Move;
  item?: BattleItem;
  hurtAnt: number; hurtYou: number;
  blocked: number; // taken by the energy shield
  guess: Move | null; // what the ant expected, once it has seen enough to say so
}
export interface BattleSetup {
  you: { hp: number; max: number; power: number };
  ant: { hp: number; power: number; rage?: number }; // rage: the ant's power at the end of its health, as a multiple (mutant Berserk)
  sharp: number; // how strictly the ant follows its best answer; 0 = it plays at random
}

export class Battle {
  readonly you: Side;
  readonly ant: Side;
  turn = 1;
  result: "win" | "loss" | null = null;
  /** The ant's body language this turn. Usually honest, sometimes a bluff. */
  sign: Move = "attack";
  private plan: Move = "attack";
  /** Energy shield: what it can still take, and for how many more ant actions. */
  shield = { hp: 0, actions: 0 };
  private last: Move | "none" = "none";

  private readonly sharp: number;
  private readonly rage: number;

  constructor(setup: BattleSetup, readonly memory: Memory, private readonly rng: Rng) {
    this.you = { ...setup.you, wait: 0 };
    this.ant = { hp: setup.ant.hp, max: setup.ant.hp, power: setup.ant.power, wait: 0 };
    this.sharp = setup.sharp;
    this.rage = setup.ant.rage ?? 1;
    this.prepare();
  }

  /** The ant's strength now: a raging one grows stronger as it gets hurt. */
  get antPower(): number {
    return this.ant.power * (1 + (this.rage - 1) * (1 - this.ant.hp / this.ant.max));
  }

  can(m: Move): boolean {
    return !this.result && (m !== "skill" || this.you.wait === 0);
  }

  /** One turn. Returns null if the move is not allowed now. */
  play(you: Move): Round | null {
    if (!MOVES.includes(you) || !this.can(you)) return null;
    const { sign, plan: ant } = this;
    const guess = this.guess(sign);
    const round: Round = {
      you, ant, sign, guess,
      hurtAnt: Math.round(PAY[you][ant] * this.you.power),
      hurtYou: Math.round(PAY[ant][you] * this.antPower),
      blocked: 0,
    };
    this.remember(sign, you);
    this.last = you;
    return this.resolve(round);
  }

  /**
   * Use an item instead of a move: it costs the turn and the ant still acts. The ant does not learn from it.
   * Repair Kit: back 35% of full health, refused when full. Energy Shield: takes 30% of full health over the next two ant actions, refused while one is up.
   */
  use(item: BattleItem, params: { healMaxHpPct?: number; shieldMaxHpPct?: number; enemyActions?: number } = {}): Round | null {
    if (this.result) return null;
    if (item === "repairKit") {
      if (this.you.hp >= this.you.max) return null;
      this.you.hp = Math.min(this.you.max, this.you.hp + Math.ceil((this.you.max * (params.healMaxHpPct ?? 35)) / 100));
    } else {
      if (this.shield.actions > 0) return null;
      this.shield = { hp: Math.round((this.you.max * (params.shieldMaxHpPct ?? 30)) / 100), actions: params.enemyActions ?? 2 };
    }
    const { sign, plan: ant } = this;
    return this.resolve({ you: "item", item, ant, sign, guess: null, hurtAnt: 0, hurtYou: Math.round(OPEN[ant] * this.antPower), blocked: 0 });
  }

  private resolve(round: Round): Round {
    const { ant } = round;
    if (this.shield.actions > 0) {
      round.blocked = Math.min(this.shield.hp, round.hurtYou);
      round.hurtYou -= round.blocked;
      this.shield.hp -= round.blocked;
      if (--this.shield.actions === 0 || this.shield.hp <= 0) this.shield = { hp: 0, actions: 0 };
    }
    this.ant.hp = Math.max(0, this.ant.hp - round.hurtAnt);
    this.you.hp = Math.max(0, this.you.hp - round.hurtYou);
    this.you.wait = round.you === "skill" ? COOLDOWN : Math.max(0, this.you.wait - 1);
    this.ant.wait = ant === "skill" ? COOLDOWN : Math.max(0, this.ant.wait - 1);
    // If both fall in the same turn, the player has beaten the ant.
    if (this.ant.hp <= 0) {
      this.result = "win";
      this.you.hp = Math.max(1, this.you.hp);
    } else if (this.you.hp <= 0) this.result = "loss";
    else {
      this.turn++;
      this.prepare();
    }
    return round;
  }

  // ------------------------------------------------------------ the ant's mind

  private get ready(): "ready" | "waiting" {
    return this.you.wait === 0 ? "ready" : "waiting";
  }

  private remember(sign: Move, you: Move): void {
    const seen = this.memory[sign][this.ready][this.last];
    // Older habits fade, so a player who changes is noticed.
    for (const m of MOVES) seen[m] *= 0.93;
    seen[you]++;
  }

  /** How likely each move of the player is, if the ant shows this sign. */
  predict(sign: Move): Record<Move, number> {
    const open = MOVES.filter((m) => this.can(m));
    const p = { attack: 0, guard: 0, skill: 0 };
    // Start from "anything is possible", then trust the broad counts, then the exact situation.
    for (const m of open) p[m] = 1 / open.length;
    const levels: ((m: Move) => number)[] = [
      (m) => (["none", ...MOVES] as const).reduce((a, l) => a + this.memory[sign][this.ready][l][m], 0),
      (m) => this.memory[sign][this.ready][this.last][m],
    ];
    for (const count of levels) {
      const total = open.reduce((a, m) => a + count(m), 0);
      for (const m of open) p[m] = (count(m) + 3 * p[m]) / (total + 3);
    }
    return p;
  }

  private guess(sign: Move): Move | null {
    const p = this.predict(sign);
    const top = MOVES.reduce((a, b) => (p[b] > p[a] ? b : a));
    return p[top] > 0.5 ? top : null;
  }

  /** Choose a move, then show a sign. The ant weighs how the player answers each sign. */
  private prepare(): void {
    const open = MOVES.filter((m) => m !== "skill" || this.ant.wait === 0);
    const worth = open.map((mine) => {
      let sum = 0;
      for (const sign of MOVES) {
        const shown = sign === mine ? HONEST : (1 - HONEST) / 2;
        const p = this.predict(sign);
        for (const m of MOVES) sum += shown * p[m] * (PAY[mine][m] - PAY[m][mine]);
      }
      return Math.exp(this.sharp * sum);
    });
    let r = this.rng.next() * worth.reduce((a, b) => a + b, 0);
    this.plan = open[open.length - 1]!;
    for (const [i, m] of open.entries()) {
      r -= worth[i]!;
      if (r <= 0) {
        this.plan = m;
        break;
      }
    }
    // It never bluffs with a skill it cannot use: that would give the bluff away.
    const others = open.filter((m) => m !== this.plan);
    this.sign = this.rng.next() < HONEST ? this.plan : others[this.rng.int(others.length)]!;
  }
}
