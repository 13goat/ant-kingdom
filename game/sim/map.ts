/** The world: rock, food and wood, and how to walk across it. */
import { RULES } from "./config.ts";
import type { Rng } from "./rng.ts";

export const N = RULES.size;
export const cellOf = (x: number, y: number): number => Math.floor(y) * N + Math.floor(x);
export const cellX = (c: number): number => (c % N) + 0.5;
export const cellY = (c: number): number => Math.floor(c / N) + 0.5;
export const dist = (ax: number, ay: number, bx: number, by: number): number =>
  Math.sqrt((ax - bx) * (ax - bx) + (ay - by) * (ay - by));

/** Eight unit directions; written out so that no platform-dependent sin/cos is involved. */
const D = Math.SQRT1_2;
export const HEADINGS: readonly (readonly [number, number])[] = [
  [1, 0], [D, D], [0, 1], [-D, D], [-1, 0], [-D, -D], [0, -1], [D, -D],
];

export interface ResourceNode {
  id: number;
  kind: "food" | "wood";
  x: number;
  y: number;
  amount: number;
  max: number;
}

export interface Point {
  x: number;
  y: number;
}

export class GameMap {
  readonly rock = new Uint8Array(N * N);
  readonly nodes: ResourceNode[] = [];
  readonly nest: Point = { x: N / 2 + 0.5, y: N / 2 + 0.5 };
  readonly starts: Point[] = [];
  private readonly fields = new Map<number, Int32Array>();

  constructor(rng: Rng, players: number) {
    this.placeStarts(rng, players);
    this.placeRock(rng);
    this.placeNodes(rng);
  }

  /** Random start points: inside the edge, far from the nest, far from each other. */
  private placeStarts(rng: Rng, players: number): void {
    let apart = 40;
    while (this.starts.length < players) {
      const x = 9 + rng.int(N - 18) + 0.5;
      const y = 9 + rng.int(N - 18) + 0.5;
      const far = dist(x, y, this.nest.x, this.nest.y) >= RULES.map.startDistance;
      if (far && this.starts.every((s) => dist(x, y, s.x, s.y) >= apart)) this.starts.push({ x, y });
      else apart -= 0.01; // a crowded map lowers the bar instead of looping forever
    }
  }

  private placeRock(rng: Rng): void {
    for (let i = 0; i < N; i++) {
      for (const c of [i, (N - 1) * N + i, i * N, i * N + N - 1]) this.rock[c] = 1;
    }
    for (let b = 0; b < RULES.map.rockBlobs; b++) {
      let x = 2 + rng.int(N - 4);
      let y = 2 + rng.int(N - 4);
      const steps = 8 + rng.int(18);
      for (let s = 0; s < steps; s++) {
        const keep = [this.nest, ...this.starts].some((p) => dist(x, y, p.x, p.y) < 8);
        if (!keep) this.rock[y * N + x] = 1;
        const h = HEADINGS[rng.int(4) * 2]!;
        x = Math.min(N - 2, Math.max(1, x + h[0]));
        y = Math.min(N - 2, Math.max(1, y + h[1]));
      }
    }
    // Anything cut off from the nest becomes rock, so every open cell can be walked to.
    const reach = this.field(cellOf(this.nest.x, this.nest.y));
    for (let c = 0; c < N * N; c++) if (reach[c]! < 0) this.rock[c] = 1;
    this.fields.clear();
    for (const s of this.starts) {
      if (this.rock[cellOf(s.x, s.y)]) throw new Error("start point walled in");
    }
  }

  private placeNodes(rng: Rng): void {
    const add = (kind: "food" | "wood", x: number, y: number, max: number): boolean => {
      if (this.rock[cellOf(x, y)]) return false;
      if (this.nodes.some((n) => dist(n.x, n.y, x, y) < RULES.map.nodeSpacing)) return false;
      this.nodes.push({ id: this.nodes.length, kind, x, y, amount: max, max });
      return true;
    };
    for (const s of this.starts) {
      for (const kind of ["food", "wood"] as const) {
        for (let placed = 0, tries = 0; placed < 2 && tries < 2000; tries++) {
          const x = s.x + rng.int(19) - 9;
          const y = s.y + rng.int(19) - 9;
          const d = dist(x, y, s.x, s.y);
          if (d < 4 || d > 9 || x < 2 || y < 2 || x > N - 2 || y > N - 2) continue;
          if (add(kind, x, y, 260)) placed++;
        }
      }
    }
    const total = this.nodes.length + RULES.map.nodes;
    for (let tries = 0; this.nodes.length < total && tries < 20000; tries++) {
      const x = 3 + rng.int(N - 6) + 0.5;
      const y = 3 + rng.int(N - 6) + 0.5;
      const d = dist(x, y, this.nest.x, this.nest.y);
      if (d < 6) continue;
      // Land close to the ants is rich: that is the reason to go there.
      const rich = Math.max(0, 1 - d / 45);
      add(rng.next() < 0.58 ? "food" : "wood", x, y, Math.round(200 + 700 * rich));
    }
  }

  open(x: number, y: number): boolean {
    return x >= 0 && y >= 0 && x < N && y < N && this.rock[cellOf(x, y)] === 0;
  }

  /** Walking distance (in cells) from every cell to `target`; -1 where it cannot be reached. Cached. */
  field(target: number): Int32Array {
    const hit = this.fields.get(target);
    if (hit) {
      this.fields.delete(target); // move to the young end of the map
      this.fields.set(target, hit);
      return hit;
    }
    const out = new Int32Array(N * N).fill(-1);
    const queue = new Int32Array(N * N);
    let head = 0;
    let tail = 0;
    out[target] = 0;
    queue[tail++] = target;
    while (head < tail) {
      const c = queue[head++]!;
      const x = c % N;
      for (const n of [x > 0 ? c - 1 : -1, x < N - 1 ? c + 1 : -1, c - N, c + N]) {
        if (n < 0 || n >= N * N || this.rock[n] || out[n] !== -1) continue;
        out[n] = out[c]! + 1;
        queue[tail++] = n;
      }
    }
    this.fields.set(target, out);
    if (this.fields.size > 300) this.fields.delete(this.fields.keys().next().value!);
    return out;
  }

  /** True if a straight walk from a to b crosses no rock. */
  clear(ax: number, ay: number, bx: number, by: number): boolean {
    const d = dist(ax, ay, bx, by);
    const steps = Math.ceil(d / 0.2);
    for (let i = 1; i <= steps; i++) {
      if (!this.open(ax + ((bx - ax) * i) / steps, ay + ((by - ay) * i) / steps)) return false;
    }
    return true;
  }

  /** The next point to walk towards on the way from (x, y) to (tx, ty). */
  towards(x: number, y: number, tx: number, ty: number): Point {
    if (dist(x, y, tx, ty) < 12 && this.clear(x, y, tx, ty)) return { x: tx, y: ty };
    const field = this.field(cellOf(tx, ty));
    const here = cellOf(x, y);
    let best = here;
    let bestScore = Infinity;
    const cx = here % N;
    const cy = Math.floor(here / N);
    for (let dy = -1; dy <= 1; dy++) {
      for (let dx = -1; dx <= 1; dx++) {
        if (!dx && !dy) continue;
        const nx = cx + dx;
        const ny = cy + dy;
        if (!this.open(nx, ny)) continue;
        // No squeezing diagonally between two rocks.
        if (dx && dy && (!this.open(cx + dx, cy) || !this.open(cx, cy + dy))) continue;
        const d = field[ny * N + nx]!;
        if (d < 0) continue;
        const score = d + dist(nx + 0.5, ny + 0.5, tx, ty) * 0.001;
        if (score < bestScore) {
          bestScore = score;
          best = ny * N + nx;
        }
      }
    }
    return { x: cellX(best), y: cellY(best) };
  }
}
