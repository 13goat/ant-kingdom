/** Drawing. Everything is made of simple shapes here: there are no image files. */
import { RULES, TICKS_PER_SECOND } from "../sim/config.ts";
import type { GameEvent } from "../sim/types.ts";
import { buildingSight, reveal, unitSight, type BuildingRow, type Snapshot, type UnitRow, type Welcome } from "../sim/view.ts";

const N = RULES.size;
const WORKER = 0, SOLDIER = 1, HERO = 2, ANT_SOLDIER = 4, QUEEN = 5;
const TILE = 16; // pixels per cell of the painted ground

interface Drawn {
  x: number;
  y: number;
  fromX: number;
  fromY: number;
  angle: number;
  moving: boolean;
  row: UnitRow;
}
interface Effect {
  kind: "strike" | "hit";
  x: number;
  y: number;
  at: number;
}

function layer(size: number): [HTMLCanvasElement, CanvasRenderingContext2D] {
  const c = document.createElement("canvas");
  c.width = c.height = size;
  return [c, c.getContext("2d")!];
}

export class Renderer {
  paused = false;
  hero: { x: number; y: number } | null = null;
  private readonly ctx: CanvasRenderingContext2D;
  private readonly mini: CanvasRenderingContext2D;
  private readonly units = new Map<number, Drawn>();
  private effects: Effect[] = [];
  private snap: Snapshot | null = null;
  private snapAt = 0;
  private you = 1;
  private cam = { x: N / 2, y: N / 2 };
  private camSet = false;
  private scale = 24;
  private rock = new Uint8Array(N * N);
  private explored = new Uint8Array(N * N);
  private visible = new Uint8Array(N * N);
  private ground = layer(N * TILE);
  private fog = layer(N);
  private groundMini = layer(N);

  constructor(private readonly canvas: HTMLCanvasElement, private readonly map: HTMLCanvasElement) {
    this.ctx = canvas.getContext("2d")!;
    this.mini = map.getContext("2d")!;
    map.width = map.height = 320;
    const resize = (): void => {
      const dpr = Math.min(2, devicePixelRatio || 1);
      canvas.width = innerWidth * dpr;
      canvas.height = innerHeight * dpr;
      this.scale = Math.max(17, Math.min(30, Math.max(innerWidth, innerHeight) / 46)) * dpr;
    };
    addEventListener("resize", resize);
    resize();
    const loop = (): void => {
      this.draw(performance.now());
      requestAnimationFrame(loop);
    };
    requestAnimationFrame(loop);
  }

  begin(w: Welcome): void {
    this.you = w.you;
    this.units.clear();
    this.effects = [];
    this.snap = null;
    this.camSet = false;
    for (let c = 0; c < N * N; c++) {
      this.rock[c] = Number(w.rock[c]);
      this.explored[c] = Number(w.explored[c]);
    }
    this.paintGround();
  }

  push(s: Snapshot): void {
    this.snap = s;
    this.snapAt = performance.now();
    const seen = new Set<number>();
    for (const row of s.units) {
      const [id, , , x, y] = row;
      seen.add(id);
      const d = this.units.get(id);
      if (!d) {
        this.units.set(id, { x, y, fromX: x, fromY: y, angle: id, moving: false, row });
        continue;
      }
      const [dx, dy] = [x - d.x, y - d.y];
      d.moving = Math.hypot(dx, dy) > 0.04;
      if (d.moving) d.angle = turn(d.angle, Math.atan2(dy, dx), 0.6);
      Object.assign(d, { fromX: d.x, fromY: d.y, x, y, row });
    }
    for (const id of this.units.keys()) if (!seen.has(id)) this.units.delete(id);
    const hero = s.units.find((u) => u[1] === this.you && u[2] === HERO);
    this.hero = hero ? { x: hero[3], y: hero[4] } : null;
    this.look(s);
  }

  effect(e: GameEvent): void {
    if (e.t === "strike" || e.t === "hit") this.effects.push({ kind: e.t, x: e.x, y: e.y, at: performance.now() });
  }

  toWorld(px: number, py: number): { x: number; y: number } {
    const k = this.canvas.width / innerWidth / this.scale;
    return { x: this.cam.x + (px - innerWidth / 2) * k, y: this.cam.y + (py - innerHeight / 2) * k };
  }

  /** The same fog the server used, worked out again from what we own. */
  private look(s: Snapshot): void {
    this.visible.fill(0);
    for (const u of s.units) if (u[1] === this.you) reveal(this.visible, u[3], u[4], unitSight(u[2]));
    for (const b of s.buildings) {
      if (b[1] === this.you) reveal(this.visible, b[3], b[4], buildingSight(b[2], b[6] === 100));
    }
    const [, g] = this.fog;
    const image = g.createImageData(N, N);
    for (let c = 0; c < N * N; c++) {
      if (this.visible[c]) this.explored[c] = 1;
      image.data.set([14, 18, 12, this.visible[c] ? 0 : this.explored[c] ? 120 : 255], c * 4);
    }
    g.putImageData(image, 0, 0);
  }

  private paintGround(): void {
    const [, g] = this.ground;
    const [, m] = this.groundMini;
    g.fillStyle = m.fillStyle = "#5f7a43";
    g.fillRect(0, 0, N * TILE, N * TILE);
    m.fillRect(0, 0, N, N);
    const dot = (color: string, x: number, y: number, rx: number, ry: number, a = 0): void => {
      g.fillStyle = color;
      g.beginPath();
      g.ellipse(x * TILE, y * TILE, rx * TILE, ry * TILE, a, 0, 7);
      g.fill();
    };
    // Math.random is fine here: it decorates the picture, never the match.
    const r = Math.random;
    for (let i = 0; i < 1500; i++) dot(["#678349", "#58723d", "#6f8a4d", "#7a8148"][i % 4]!, r() * N, r() * N, 0.5 + r() * 1.7, 0.4 + r(), r() * 3);
    g.lineWidth = 1.3;
    for (let i = 0; i < 9000; i++) {
      const [x, y] = [r() * N * TILE, r() * N * TILE];
      g.strokeStyle = i % 3 ? "#7f9c58" : "#4c6636";
      g.beginPath();
      g.moveTo(x, y);
      g.lineTo(x + r() * 5 - 2.5, y - 3 - r() * 5);
      g.stroke();
    }
    for (const [color, oy, size] of [["#2b331f88", 0.18, 0.72], ["#6d6a60", 0, 0.66], ["#8c887b", -0.13, 0.46]] as const) {
      for (let c = 0; c < N * N; c++) {
        if (!this.rock[c]) continue;
        const wobble = ((c * 37) % 11) / 60;
        dot(color, (c % N) + 0.5, Math.floor(c / N) + 0.5 + oy, size + wobble, size - wobble / 2, c);
      }
    }
    m.fillStyle = "#8c887b";
    for (let c = 0; c < N * N; c++) if (this.rock[c]) m.fillRect(c % N, Math.floor(c / N), 1, 1);
  }

  // -------------------------------------------------------------------- frame

  private draw(now: number): void {
    const { ctx, canvas, snap } = this;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.fillStyle = "#0e120c";
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    if (!snap) return;
    const t = Math.min(1, ((now - this.snapAt) * TICKS_PER_SECOND) / 1000);

    const hall = snap.buildings.find((b) => b[1] === this.you && b[2] === 0);
    const heroUnit = [...this.units.values()].find((u) => u.row[1] === this.you && u.row[2] === HERO);
    const focus = heroUnit
      ? { x: heroUnit.fromX + (heroUnit.x - heroUnit.fromX) * t, y: heroUnit.fromY + (heroUnit.y - heroUnit.fromY) * t }
      : hall ? { x: hall[3], y: hall[4] } : this.cam;
    const ease = this.camSet ? 0.15 : 1;
    this.camSet = true;
    this.cam.x += (focus.x - this.cam.x) * ease;
    this.cam.y += (focus.y - this.cam.y) * ease;

    ctx.translate(canvas.width / 2, canvas.height / 2);
    ctx.scale(this.scale, this.scale);
    ctx.translate(-this.cam.x, -this.cam.y);
    ctx.drawImage(this.ground[0], 0, 0, N, N);

    this.border(snap.buildings);
    for (const n of snap.nodes) this.resource(n[0], n[1], n[2], n[3], n[4]);
    for (let i = 0; i < snap.alarm.length; i += 2) {
      const c = snap.alarm[i]!;
      ctx.fillStyle = `rgba(232, 70, 40, ${0.05 + snap.alarm[i + 1]! * 0.045})`;
      ctx.beginPath();
      ctx.arc((c % N) + 0.5, Math.floor(c / N) + 0.5, 0.62, 0, 7);
      ctx.fill();
    }
    if (snap.nest) this.mound(snap.nest.x, snap.nest.y);
    for (const b of snap.buildings) this.building(b);
    for (const u of [...this.units.values()].sort((a, b) => a.y - b.y)) this.unit(u, t, now);
    this.drawEffects(now);

    ctx.imageSmoothingEnabled = true;
    ctx.drawImage(this.fog[0], 0, 0, N, N);
    if (this.paused) {
      ctx.setTransform(1, 0, 0, 1, 0, 0);
      ctx.fillStyle = "#0007";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.fillStyle = "#f2ecd8";
      ctx.font = `600 ${this.scale * 1.4}px "Leelawadee UI", system-ui, sans-serif`;
      ctx.textAlign = "center";
      ctx.fillText("พักอยู่", canvas.width / 2, canvas.height / 2 - this.scale * 2);
    }
    this.minimap(snap);
  }

  /** The outline of our land: the union of the circles, so inner lines are left out. */
  private border(buildings: BuildingRow[]): void {
    const { ctx } = this;
    const circles = buildings
      .filter((b) => b[1] === this.you && b[6] === 100 && b[2] !== 2)
      .map((b) => ({ x: b[3], y: b[4], r: RULES.buildings[b[2] === 0 ? "hall" : "outpost"].radius }));
    ctx.strokeStyle = "#f6dd9acc";
    ctx.lineWidth = 0.13;
    for (const c of circles) {
      const steps = 72;
      for (let i = 0; i < steps; i += 2) {
        const a = (i / steps) * Math.PI * 2;
        const [x, y] = [c.x + Math.cos(a) * c.r, c.y + Math.sin(a) * c.r];
        if (circles.some((o) => o !== c && Math.hypot(o.x - x, o.y - y) < o.r)) continue;
        ctx.beginPath();
        ctx.arc(c.x, c.y, c.r, a, a + (Math.PI * 2) / steps);
        ctx.stroke();
      }
    }
  }

  private blob(color: string, x: number, y: number, rx: number, ry = rx, a = 0): void {
    this.ctx.fillStyle = color;
    this.ctx.beginPath();
    this.ctx.ellipse(x, y, rx, ry, a, 0, 7);
    this.ctx.fill();
  }

  private resource(id: number, kind: number, x: number, y: number, amount: number): void {
    const { ctx } = this;
    if (kind === 0) {
      // Berries: fewer are left as the bush is picked.
      this.blob("#33512b", x, y + 0.08, 0.85, 0.72);
      this.blob("#4b7139", x - 0.1, y - 0.08, 0.66, 0.55);
      const berries = Math.min(12, Math.ceil(amount / 35));
      for (let i = 0; i < berries; i++) {
        const a = i * 2.4 + id;
        const r = 0.13 + 0.046 * i;
        this.blob("#d94f6a", x + Math.cos(a) * r, y + Math.sin(a) * r * 0.85, 0.11);
      }
      return;
    }
    const twigs = Math.min(7, Math.ceil(amount / 60));
    ctx.lineCap = "round";
    for (let i = 0; i < twigs; i++) {
      const a = (id * 1.7 + i * 0.9) % Math.PI;
      const [dx, dy] = [Math.cos(a) * 0.75, Math.sin(a) * 0.55];
      const oy = (i - twigs / 2) * 0.12;
      for (const [w, color] of [[0.24, "#4a3220"], [0.14, "#a97a4b"]] as const) {
        ctx.strokeStyle = color;
        ctx.lineWidth = w;
        ctx.beginPath();
        ctx.moveTo(x - dx, y - dy + oy);
        ctx.lineTo(x + dx, y + dy + oy);
        ctx.stroke();
      }
    }
    if (!twigs) this.blob("#4a322055", x, y, 0.5, 0.3);
  }

  private mound(x: number, y: number): void {
    for (const [c, r] of [["#4b3a24", 4], ["#6b5232", 3.5], ["#836740", 2.7], ["#5b4429", 1.9], ["#20160c", 1.5]] as const) {
      this.blob(c, x, y, r, r * 0.92);
    }
  }

  private building(b: BuildingRow): void {
    const { ctx } = this;
    const [, , kind, x, y, hp, built] = b;
    ctx.globalAlpha = built < 100 ? 0.55 : 1;
    if (kind === 2) {
      this.blob("#0003", x, y + 0.25, 0.8, 0.5);
      ctx.fillStyle = "#6e5233";
      ctx.fillRect(x - 0.4, y - 1.3, 0.8, 1.6);
      ctx.fillStyle = "#c39a5e";
      ctx.fillRect(x - 0.65, y - 1.75, 1.3, 0.6);
      this.blob("#2c74b3", x, y - 1.95, 0.32);
    } else {
      const s = kind === 0 ? 1.7 : 1.1;
      this.blob("#0003", x, y + s * 0.35, s * 1.15, s * 0.7);
      ctx.fillStyle = "#e8d6ab";
      ctx.beginPath();
      ctx.moveTo(x - s, y + s * 0.6);
      ctx.lineTo(x, y - s);
      ctx.lineTo(x + s, y + s * 0.6);
      ctx.fill();
      ctx.fillStyle = "#c7ab74";
      ctx.beginPath();
      ctx.moveTo(x, y - s);
      ctx.lineTo(x + s, y + s * 0.6);
      ctx.lineTo(x + s * 0.25, y + s * 0.6);
      ctx.fill();
      ctx.fillStyle = "#3a2a18";
      ctx.beginPath();
      ctx.moveTo(x - s * 0.28, y + s * 0.6);
      ctx.lineTo(x - s * 0.05, y - s * 0.15);
      ctx.lineTo(x + s * 0.18, y + s * 0.6);
      ctx.fill();
      ctx.fillStyle = "#2c74b3";
      ctx.fillRect(x, y - s - 0.75, 0.75, 0.42);
      ctx.fillStyle = "#3a2a18";
      ctx.fillRect(x - 0.05, y - s - 0.75, 0.09, 0.85);
    }
    ctx.globalAlpha = 1;
    if (built < 100) this.bar(x, y - 1.6, 2, built, "#f0b840");
    else if (hp < 100) this.bar(x, y - (kind === 0 ? 2.8 : 2.2), 2.2, hp, "#7ecf6a");
  }

  private bar(x: number, y: number, w: number, value: number, color: string): void {
    this.ctx.fillStyle = "#000a";
    this.ctx.fillRect(x - w / 2 - 0.05, y - 0.05, w + 0.1, 0.28);
    this.ctx.fillStyle = color;
    this.ctx.fillRect(x - w / 2, y, (w * value) / 100, 0.18);
  }

  private unit(u: Drawn, t: number, now: number): void {
    const { ctx } = this;
    const [id, , kind, , , hp, carry] = u.row;
    const x = u.fromX + (u.x - u.fromX) * t;
    const y = u.fromY + (u.y - u.fromY) * t;
    const step = u.moving && !this.paused ? Math.sin(now / 55 + id) : 0;
    if (kind <= HERO) this.person(x, y, kind, u.angle, step);
    else this.ant(x, y, kind, u.angle, step);
    if (carry) this.blob(carry === 1 ? "#d94f6a" : "#a97a4b", x + Math.cos(u.angle) * 0.35, y + Math.sin(u.angle) * 0.35 - 0.15, 0.17);
    if (hp < 100) {
      const big = kind === QUEEN || kind === HERO;
      this.bar(x, y - (kind === QUEEN ? 2.1 : kind === HERO ? 1.35 : 0.9), big ? 1.8 : 0.8, hp, kind <= HERO ? "#7ecf6a" : "#e5603f");
    }
    ctx.globalAlpha = 1;
  }

  private person(x: number, y: number, kind: number, angle: number, step: number): void {
    const { ctx } = this;
    const s = kind === HERO ? 1.45 : 1;
    const side = Math.cos(angle) >= 0 ? 1 : -1;
    if (kind === HERO) {
      ctx.strokeStyle = "#ffe9a8";
      ctx.lineWidth = 0.09;
      ctx.beginPath();
      ctx.ellipse(x, y + 0.42, 0.72, 0.4, 0, 0, 7);
      ctx.stroke();
    }
    this.blob("#0004", x, y + 0.36 * s, 0.32 * s, 0.15 * s);
    this.blob("#3d3126", x - 0.1 * s, y + (0.26 + step * 0.07) * s, 0.09 * s, 0.14 * s);
    this.blob("#3d3126", x + 0.1 * s, y + (0.26 - step * 0.07) * s, 0.09 * s, 0.14 * s);
    this.blob(kind === WORKER ? "#e7d9b4" : kind === SOLDIER ? "#2c74b3" : "#f0b840", x, y, 0.24 * s, 0.29 * s);
    this.blob("#e9b88d", x, y - 0.34 * s, 0.17 * s);
    this.blob(kind === WORKER ? "#8a5a33" : kind === SOLDIER ? "#c9d3da" : "#b3392c", x, y - 0.42 * s, 0.19 * s, 0.12 * s);
    if (kind === WORKER) return;
    ctx.strokeStyle = "#e8eef2";
    ctx.lineWidth = 0.07 * s;
    ctx.lineCap = "round";
    ctx.beginPath();
    ctx.moveTo(x + side * 0.22 * s, y + 0.12 * s);
    ctx.lineTo(x + side * 0.5 * s, y - 0.5 * s);
    ctx.stroke();
  }

  private ant(x: number, y: number, kind: number, angle: number, step: number): void {
    const { ctx } = this;
    const s = kind === QUEEN ? 2.5 : kind === ANT_SOLDIER ? 1.2 : 0.85;
    const [body, shine] = kind === QUEEN ? ["#5c1a10", "#a33a20"] : kind === ANT_SOLDIER ? ["#7d2415", "#b8492c"] : ["#2d1c14", "#5a3d2c"];
    ctx.save();
    ctx.translate(x, y);
    ctx.rotate(angle);
    ctx.scale(s, s);
    ctx.strokeStyle = body!;
    ctx.lineWidth = 0.05;
    ctx.beginPath();
    for (let i = -1; i <= 1; i++) {
      for (const side of [-1, 1]) {
        const swing = step * 0.09 * side * (i || -1);
        ctx.moveTo(i * 0.08, side * 0.08);
        ctx.lineTo(i * 0.2 + swing, side * 0.27);
        ctx.lineTo(i * 0.3 + swing, side * 0.4);
      }
    }
    for (const side of [-1, 1]) {
      ctx.moveTo(0.36, side * 0.06);
      ctx.lineTo(0.6, side * 0.2);
    }
    ctx.stroke();
    this.blob(body!, -0.32, 0, kind === QUEEN ? 0.34 : 0.24, 0.18);
    this.blob(shine!, -0.36, -0.05, 0.12, 0.06);
    this.blob(body!, 0, 0, 0.14, 0.1);
    this.blob(body!, 0.27, 0, 0.15, kind === ANT_SOLDIER ? 0.16 : 0.12);
    if (kind !== 3) {
      ctx.strokeStyle = "#e7b27a";
      ctx.beginPath();
      ctx.arc(0.46, 0.07, 0.1, -1.6, 0.6);
      ctx.moveTo(0.46, -0.17);
      ctx.arc(0.46, -0.07, 0.1, -1.6, 1.6);
      ctx.stroke();
    }
    ctx.restore();
  }

  private drawEffects(now: number): void {
    const { ctx } = this;
    this.effects = this.effects.filter((e) => now - e.at < (e.kind === "strike" ? 350 : 180)).slice(-150);
    for (const e of this.effects) {
      const k = (now - e.at) / (e.kind === "strike" ? 350 : 180);
      ctx.strokeStyle = e.kind === "strike" ? `rgba(255, 236, 170, ${1 - k})` : `rgba(255, 255, 255, ${0.9 - k * 0.9})`;
      ctx.lineWidth = e.kind === "strike" ? 0.35 * (1 - k) + 0.05 : 0.08;
      ctx.beginPath();
      ctx.arc(e.x, e.y, e.kind === "strike" ? RULES.strike.radius * Math.sqrt(k) : 0.15 + 0.3 * k, 0, 7);
      ctx.stroke();
    }
  }

  private minimap(s: Snapshot): void {
    const m = this.mini;
    const k = this.map.width / N;
    m.setTransform(k, 0, 0, k, 0, 0);
    m.imageSmoothingEnabled = false;
    m.drawImage(this.groundMini[0], 0, 0);
    m.drawImage(this.fog[0], 0, 0);
    const spot = (color: string, x: number, y: number, r: number): void => {
      m.fillStyle = color;
      m.beginPath();
      m.arc(x, y, r, 0, 7);
      m.fill();
    };
    for (const n of s.nodes) if (n[4] > 0) spot(n[1] === 0 ? "#f07a92" : "#d9a871", n[2], n[3], 0.9);
    if (s.nest) spot("#20160c", s.nest.x, s.nest.y, 3);
    for (const u of s.units) if (u[1] !== this.you) spot("#ff5a36", u[3], u[4], u[2] === QUEEN ? 2 : 0.8);
    for (const b of s.buildings) spot("#4aa3ec", b[3], b[4], b[2] === 0 ? 2.6 : b[2] === 1 ? 1.9 : 1.1);
    for (const u of s.units) if (u[1] === this.you && u[2] === SOLDIER) spot("#bfe0ff", u[3], u[4], 0.7);
    if (this.hero) spot("#ffe35c", this.hero.x, this.hero.y, 1.7);
  }
}

/** Turn from angle a towards b by the share k, the short way round. */
function turn(a: number, b: number, k: number): number {
  const d = Math.atan2(Math.sin(b - a), Math.cos(b - a));
  return a + d * k;
}
