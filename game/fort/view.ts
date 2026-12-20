/** Drawing. Reads the game and never changes it. Math.random here only decorates. */
import { RULES, type Ant, type Event, type Fort, type Kind } from "./sim.ts";

export const SCENE_SECONDS = 70;
const FADE = 5;
const F = RULES.field;
const PX = 18; // painted pixels per metre of ground
const COLOR: Record<Kind, string> = { swarm: "#3a1d14", heavy: "#7a2318", spitter: "#4d6b12" };

interface Look {
  ground: string;
  spots: string[];
  tuft: string;
  rock: string;
  rim: string;
  tint: string;
  air: "pollen" | "rain" | "fireflies" | "dust" | "spores";
}
const LOOKS: Look[] = [
  { ground: "#7fb04f", spots: ["#8abd58", "#74a447", "#93c463"], tuft: "#5c8f38", rock: "#a9a999", rim: "#3f6b2c", tint: "#fff3b000", air: "pollen" },
  { ground: "#4f8465", spots: ["#467a5c", "#5a9070", "#3f7f86"], tuft: "#2f6148", rock: "#71838a", rim: "#25493a", tint: "#27486a38", air: "rain" },
  { ground: "#3f6080", spots: ["#385774", "#476a8c", "#35596a"], tuft: "#2a465f", rock: "#62768d", rim: "#141f30", tint: "#070b2a30", air: "fireflies" },
  { ground: "#d3a35c", spots: ["#dcb06b", "#c7944d", "#e0b878"], tuft: "#a5713a", rock: "#b98d63", rim: "#8c5a30", tint: "#ff8a2018", air: "dust" },
  { ground: "#8a5f4b", spots: ["#956955", "#7d5341", "#9a6270"], tuft: "#c07c96", rock: "#a98370", rim: "#2c1a16", tint: "#3a0f3a20", air: "spores" },
];

interface Bit { x: number; y: number; vx: number; vy: number; life: number; full: number; size: number; color: string }
type Flash = { at: number; for: number } & (
  | { k: "line"; x: number; y: number; x2: number; y2: number }
  | { k: "ring"; x: number; y: number; r: number; color: string }
  | { k: "zap"; path: number[] }
);

export class View {
  private readonly g: CanvasRenderingContext2D;
  private readonly grounds: HTMLCanvasElement[];
  private bits: Bit[] = [];
  private flashes: Flash[] = [];
  private air = Array.from({ length: 90 }, () => ({ x: Math.random(), y: Math.random(), z: 0.5 + Math.random() }));
  private shake = 0;
  private aim = 0;
  private body = 0;
  private grown = 0; // a short "pop" when a card is fitted
  private w = 0;
  private h = 0;
  private scale = 30;
  private last = 0;

  constructor(private readonly canvas: HTMLCanvasElement) {
    this.g = canvas.getContext("2d")!;
    this.grounds = LOOKS.map(paint);
    const resize = (): void => {
      const dpr = Math.min(2, devicePixelRatio || 1);
      [this.w, this.h] = [Math.max(1, innerWidth), Math.max(1, innerHeight)];
      canvas.width = this.w * dpr;
      canvas.height = this.h * dpr;
      this.scale = Math.max(19, Math.min(44, Math.sqrt(this.w * this.h) / 24));
    };
    addEventListener("resize", resize);
    resize();
  }

  reset(): void {
    this.bits = [];
    this.flashes = [];
    this.shake = 0;
  }

  event(e: Event): void {
    const at = this.last;
    if (e.t === "shot") {
      this.aim = Math.atan2(e.y2 - e.y, e.x2 - e.x);
      this.flashes.push({ k: "line", at, for: 70, x: e.x, y: e.y, x2: e.x2, y2: e.y2 });
    } else if (e.t === "boom") {
      this.flashes.push({ k: "ring", at, for: 330, x: e.x2, y: e.y2, r: e.r ?? 2, color: "#ffb23e" });
      this.spray(e.x2, e.y2, 14, 7, ["#ffd35c", "#ff8a2b", "#6b5a4a"]);
      this.shake = Math.max(this.shake, 4);
    } else if (e.t === "zap") this.flashes.push({ k: "zap", at, for: 150, path: e.path });
    else if (e.t === "kill") {
      this.spray(e.x, e.y, e.kind === "swarm" ? 5 : 14, e.kind === "heavy" ? 6 : 4, [COLOR[e.kind], "#ffcf4d", COLOR[e.kind]]);
    } else if (e.t === "splash") {
      this.flashes.push({ k: "ring", at, for: 300, x: e.x, y: e.y, r: RULES.acid.radius, color: "#c6f135" });
      this.spray(e.x, e.y, 6, 3, ["#c6f135", "#8fbf1f"]);
    } else if (e.t === "bite") this.spray(e.x, e.y, 2, 4, ["#fff2c0"]);
    else if (e.t === "hurt") this.shake = Math.max(this.shake, 3);
    else if (e.t === "card") this.grown = 1;
    else if (e.t === "end") this.shake = 22;
  }

  /** The robot falls apart. */
  explode(x: number, y: number): void {
    this.spray(x, y, 90, 13, ["#ffd35c", "#ff8a2b", "#dfe6ea", "#4b5b66"]);
    this.flashes.push({ k: "ring", at: this.last, for: 700, x, y, r: 7, color: "#ffb23e" });
  }

  private spray(x: number, y: number, n: number, speed: number, colors: string[]): void {
    for (let i = 0; i < n && this.bits.length < 500; i++) {
      const a = Math.random() * 7;
      const v = speed * (0.3 + Math.random() * 0.7);
      const full = 0.25 + Math.random() * 0.4;
      this.bits.push({
        x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v, life: full, full,
        size: 0.06 + Math.random() * 0.11, color: colors[i % colors.length]!,
      });
    }
  }

  /** part: how far we are between the last step and the next one, 0 to 1. */
  draw(f: Fort, now: number, part: number): void {
    const { g, w, h, scale } = this;
    const dt = Math.min(0.05, (now - this.last) / 1000);
    this.last = now;
    const dpr = this.canvas.width / w;
    const mix = (a: number, b: number): number => a + (b - a) * part;
    const r = f.robot;
    const [rx, ry] = [mix(r.px, r.x), mix(r.py, r.y)];
    const age = f.time / SCENE_SECONDS;
    const scene = Math.floor(age) % LOOKS.length;
    const before = (scene + LOOKS.length - 1) % LOOKS.length;
    const fade = age < 1 ? 1 : Math.min(1, ((age % 1) * SCENE_SECONDS) / FADE);
    const look = LOOKS[scene]!;

    g.setTransform(dpr, 0, 0, dpr, 0, 0);
    g.fillStyle = look.rim;
    g.fillRect(0, 0, w, h);
    this.shake *= Math.exp(-dt * 9);
    const jolt = (): number => (Math.random() - 0.5) * this.shake;
    g.save();
    g.translate(w / 2 + jolt(), h / 2 + jolt());
    g.scale(scale, scale);
    g.translate(-rx, -ry);

    const size = (F + 4) * 2;
    if (fade < 1) g.drawImage(this.grounds[before]!, -size / 2, -size / 2, size, size);
    g.globalAlpha = fade;
    g.drawImage(this.grounds[scene]!, -size / 2, -size / 2, size, size);
    g.globalAlpha = 1;

    const swell = 1 + Math.min(1.4, f.time / 400); // the nest grows
    f.mounds.forEach((m, i) => {
      const busy = f.waves.some((v) => v.mounds.includes(i));
      mound(g, m.x, m.y, swell, busy ? Math.sin(now / 50) * 0.06 : 0);
    });

    if (f.flameRadius && !f.over) {
      const R = f.flameRadius * (1 + Math.sin(now / 90) * 0.04);
      const fire = g.createRadialGradient(rx, ry, R * 0.35, rx, ry, R);
      fire.addColorStop(0, "#ff7a1a08");
      fire.addColorStop(0.75, "#ff8a2055");
      fire.addColorStop(1, "#ffd35c00");
      disc(g, rx, ry, R, fire);
    }

    for (const i of f.items) {
      if (i.until - f.time < 8 && now % 400 < 150) continue; // about to vanish
      const y = i.y + Math.sin(now / 220 + i.x * 3) * 0.06;
      if (i.kit) {
        box(g, i.x, y, 0.62, 0.62, "#f6f6ef");
        box(g, i.x, y, 0.4, 0.13, "#e2453c");
        box(g, i.x, y, 0.13, 0.4, "#e2453c");
      } else gem(g, i.x, y, 0.15 + Math.min(0.24, i.value * 0.028), i.rich ? "#ffd94a" : "#62e0ff");
    }

    for (const a of f.ants) ant(g, a, mix(a.px, a.x), mix(a.py, a.y), Math.atan2(ry - a.y, rx - a.x), now);
    for (const s of f.acid) {
      g.lineWidth = 0.06;
      g.strokeStyle = "#e6ff5a";
      g.beginPath();
      g.arc(s.tx, s.ty, RULES.acid.radius, 0, 7);
      g.stroke(); // where it will land: step out of it
      disc(g, mix(s.px, s.x), mix(s.py, s.y), 0.24, "#c6f135");
    }

    if (!f.over) {
      if (r.dx || r.dy) this.body = turn(this.body, Math.atan2(r.dy, r.dx), 1 - Math.exp(-dt * 8));
      this.grown *= Math.exp(-dt * 5);
      robot(g, f, rx, ry, this.body, this.aim, now, 1 + this.grown * 0.35 + Math.min(0.3, f.cards * 0.008));
    }

    this.drawFlashes(now, f.level.power);
    this.bits = this.bits.filter((b) => (b.life -= dt) > 0);
    for (const b of this.bits) {
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      b.vx *= 1 - 3 * dt;
      b.vy *= 1 - 3 * dt;
      g.globalAlpha = b.life / b.full;
      box(g, b.x, b.y, b.size * 2, b.size * 2, b.color);
    }
    g.globalAlpha = 1;
    g.restore();

    this.weather(look, fade, now, dt, rx, ry);
    this.arrows(f, rx, ry, now);
    const hurt = 1 - r.hp / f.maxHp;
    if (hurt > 0.6 && !f.over) {
      const red = g.createRadialGradient(w / 2, h / 2, Math.min(w, h) * 0.35, w / 2, h / 2, Math.max(w, h) * 0.65);
      red.addColorStop(0, "#d0201000");
      red.addColorStop(1, `rgba(208,32,16,${(hurt - 0.6) * (1 + 0.3 * Math.sin(now / 160))})`);
      g.fillStyle = red;
      g.fillRect(0, 0, w, h);
    }
  }

  private drawFlashes(now: number, power: number): void {
    const { g } = this;
    this.flashes = this.flashes.filter((e) => now - e.at < e.for);
    for (const e of this.flashes) {
      const k = (now - e.at) / e.for;
      g.globalAlpha = 1 - k;
      g.beginPath();
      if (e.k === "ring") {
        g.lineWidth = 0.3 * (1 - k) + 0.04;
        g.strokeStyle = e.color;
        g.arc(e.x, e.y, e.r * (0.35 + 0.65 * k), 0, 7);
      } else if (e.k === "line") {
        const a = Math.atan2(e.y2 - e.y, e.x2 - e.x);
        g.moveTo(e.x + Math.cos(a) * 1.3, e.y + Math.sin(a) * 1.3);
        g.lineTo(e.x2, e.y2);
        g.strokeStyle = "#fff3a6";
        g.lineWidth = 0.08 + 0.03 * power;
      } else {
        for (let i = 0; i < e.path.length; i += 2) {
          const [x, y] = [e.path[i]!, e.path[i + 1]!];
          if (i) g.lineTo((x + e.path[i - 2]!) / 2 + Math.random() - 0.5, (y + e.path[i - 1]!) / 2 + Math.random() - 0.5);
          g.lineTo(x, y);
        }
        g.strokeStyle = "#a5f0ff";
        g.lineWidth = 0.12;
      }
      g.stroke();
    }
    g.globalAlpha = 1;
  }

  private weather(look: Look, fade: number, now: number, dt: number, rx: number, ry: number): void {
    const { g, w, h } = this;
    g.globalAlpha = fade;
    g.fillStyle = look.tint;
    g.fillRect(0, 0, w, h);
    if (look.air === "fireflies") {
      // Night is dark at the edges and bright around the robot, so ants stay readable.
      const dark = g.createRadialGradient(w / 2, h / 2, this.scale * 4, w / 2, h / 2, Math.max(w, h) * 0.6);
      dark.addColorStop(0, "#ffe9a024");
      dark.addColorStop(0.4, "#050a1e18");
      dark.addColorStop(1, "#050a1e90");
      g.fillStyle = dark;
      g.fillRect(0, 0, w, h);
    }
    const rain = look.air === "rain";
    for (const p of this.air) {
      p.y += dt * (rain ? 1.5 * p.z : look.air === "spores" ? -0.03 : 0.02);
      p.x += dt * (rain ? -0.25 : look.air === "dust" ? 0.35 * p.z : 0.02 * Math.sin(now / 900 + p.z * 20));
      const x = ((((p.x - (rx * p.z) / 60) % 1) + 1) % 1) * w;
      const y = ((((p.y - (ry * p.z) / 60) % 1) + 1) % 1) * h;
      if (rain) {
        g.strokeStyle = "#cfe8ff70";
        g.lineWidth = 1.2;
        g.beginPath();
        g.moveTo(x, y);
        g.lineTo(x - 4, y + 18 * p.z);
        g.stroke();
      } else if (p.z > (look.air === "dust" ? 0.5 : 0.95)) {
        g.globalAlpha = fade * (look.air === "fireflies" ? 0.5 + 0.5 * Math.sin(now / 300 + p.z * 50) : 0.5);
        disc(g, x, y, p.z * 2, { pollen: "#fffbd0", fireflies: "#e6ff7a", dust: "#ffe4ad", spores: "#ff9ad0", rain: "" }[look.air]);
        g.globalAlpha = fade;
      }
    }
    g.globalAlpha = 1;
  }

  /** Arrows at the screen edge towards the mounds that are sending ants. */
  private arrows(f: Fort, rx: number, ry: number, now: number): void {
    const { g, w, h, scale } = this;
    for (const i of new Set(f.waves.flatMap((v) => v.mounds))) {
      const m = f.mounds[i]!;
      const [dx, dy] = [(m.x - rx) * scale, (m.y - ry) * scale];
      const k = Math.min((w / 2 - 34) / Math.abs(dx), (h / 2 - 34) / Math.abs(dy));
      if (k >= 1) continue;
      const s = 13 + 3 * Math.sin(now / 90);
      g.save();
      g.translate(w / 2 + dx * k, h / 2 + dy * k);
      g.rotate(Math.atan2(dy, dx));
      g.fillStyle = "#ff5a3c";
      g.strokeStyle = "#fff";
      g.lineWidth = 2.5;
      g.beginPath();
      g.moveTo(s, 0);
      g.lineTo(-s * 0.8, -s);
      g.lineTo(-s * 0.3, 0);
      g.lineTo(-s * 0.8, s);
      g.closePath();
      g.fill();
      g.stroke();
      g.restore();
    }
  }
}

// -------------------------------------------------------------------- shapes

type G = CanvasRenderingContext2D;
function disc(g: G, x: number, y: number, r: number, fill: string | CanvasGradient): void {
  g.fillStyle = fill;
  g.beginPath();
  g.arc(x, y, r, 0, 7);
  g.fill();
}
function oval(g: G, x: number, y: number, rx: number, ry: number, fill: string, a = 0): void {
  g.fillStyle = fill;
  g.beginPath();
  g.ellipse(x, y, rx, ry, a, 0, 7);
  g.fill();
}
function box(g: G, x: number, y: number, w: number, h: number, fill: string): void {
  g.fillStyle = fill;
  g.fillRect(x - w / 2, y - h / 2, w, h);
}
function plate(g: G, x: number, y: number, w: number, h: number, r: number, fill: string): void {
  g.fillStyle = fill;
  g.beginPath();
  g.roundRect(x - w / 2, y - h / 2, w, h, r);
  g.fill();
}
function gem(g: G, x: number, y: number, s: number, fill: string): void {
  oval(g, x, y + s * 1.3, s, s * 0.35, "#0003");
  g.beginPath();
  g.moveTo(x, y - s * 1.3);
  g.lineTo(x + s, y);
  g.lineTo(x, y + s * 1.3);
  g.lineTo(x - s, y);
  g.closePath();
  g.fillStyle = fill;
  g.fill();
  g.lineWidth = 0.05;
  g.strokeStyle = "#fffc";
  g.stroke();
}
function turn(from: number, to: number, k: number): number {
  return from + Math.atan2(Math.sin(to - from), Math.cos(to - from)) * k;
}

function mound(g: G, x: number, y: number, s: number, wobble: number): void {
  oval(g, x, y + 0.5, 2.3 * s, 1.8 * s, "#0003");
  oval(g, x, y, (2 + wobble) * s, (1.7 - wobble) * s, "#8a5a37");
  oval(g, x, y - 0.25 * s, 1.5 * s, 1.2 * s, "#a8714a");
  oval(g, x, y - 0.3 * s, 0.75 * s, 0.6 * s, "#24120c");
}

function ant(g: G, a: Ant, x: number, y: number, angle: number, now: number): void {
  const s = RULES.ants[a.kind].size * 1.25;
  const c = COLOR[a.kind];
  g.save();
  g.translate(x, y);
  oval(g, 0.05, s * 0.45, s * 1.3, s * 0.6, "#0003");
  g.rotate(angle);
  g.strokeStyle = c;
  g.lineWidth = s * 0.15;
  g.beginPath();
  for (let i = -1; i <= 1; i++) {
    const swing = Math.sin(now / (a.kind === "heavy" ? 110 : 45) + i * 2 + a.id) * s * 0.28;
    g.moveTo(i * s * 0.3 + swing, -s * 1.05);
    g.lineTo(i * s * 0.2, 0);
    g.lineTo(i * s * 0.3 - swing, s * 1.05);
  }
  g.moveTo(s * 0.9, -s * 0.15);
  g.lineTo(s * 1.45, -s * 0.5);
  g.moveTo(s * 0.9, s * 0.15);
  g.lineTo(s * 1.45, s * 0.5);
  g.stroke();
  oval(g, -s * 0.85, 0, s * 0.72, s * 0.52, c);
  if (a.kind === "spitter") oval(g, -s * 0.9, 0, s * 0.5, s * 0.36, "#c6f135");
  if (a.kind === "heavy") {
    oval(g, -s * 0.85, 0, s * 0.5, s * 0.3, "#b23a25");
    g.lineWidth = s * 0.16;
    g.strokeStyle = "#f0d9b0";
    for (const side of [-1, 1]) {
      g.beginPath();
      g.moveTo(s * 0.95, side * s * 0.3);
      g.quadraticCurveTo(s * 1.6, side * s * 0.65, s * 1.6, side * s * 0.08);
      g.stroke(); // jaws
    }
  }
  oval(g, 0, 0, s * 0.42, s * 0.32, c);
  oval(g, s * 0.7, 0, s * 0.42, s * 0.4, c);
  disc(g, s * 0.85, -s * 0.2, s * 0.1, "#fff");
  disc(g, s * 0.85, s * 0.2, s * 0.1, "#fff");
  g.restore();
  if (a.kind !== "swarm" && a.hp < a.maxHp) {
    box(g, x, y - s * 1.6, 1.2, 0.14, "#0007");
    const w = (1.2 * Math.max(0, a.hp)) / a.maxHp;
    box(g, x - 0.6 + w / 2, y - s * 1.6, w, 0.14, "#ff6a4d");
  }
}

/** Every card shows on the robot. */
function robot(g: G, f: Fort, x: number, y: number, body: number, aim: number, now: number, s: number): void {
  const l = f.level;
  const walking = f.robot.dx || f.robot.dy ? Math.sin(now / 85) * 0.22 : 0;
  g.save();
  g.translate(x, y);
  g.scale(s, s);
  oval(g, 0.1, 0.35, 1.5, 1.2, "#0004");

  g.save();
  g.rotate(body);
  const feet = [[0.75, -0.95], [0.75, 0.95], [-0.75, -0.95], [-0.75, 0.95]] as const;
  feet.forEach(([lx, ly], i) => {
    const step = walking * (i === 0 || i === 3 ? 1 : -1);
    g.strokeStyle = "#3c4850";
    g.lineWidth = 0.26 + 0.03 * l.legs;
    g.beginPath();
    g.moveTo(lx * 0.5, ly * 0.5);
    g.lineTo(lx + step, ly);
    g.stroke();
    plate(g, lx + step, ly * 1.05, 0.62 + 0.04 * l.legs, 0.36, 0.12, l.legs ? "#ffb02e" : "#5b6b76");
  });
  plate(g, 0, 0, 1.75, 1.6, 0.35, "#33404a");
  plate(g, 0, 0, 1.55, 1.4, 0.3, ["#8fa3b0", "#9db4c2", "#adc6d6", "#c0d9e8", "#d6eaf5", "#ffe08a"][l.armor]!);
  for (let i = 0; i < l.armor; i++) plate(g, -0.6 + i * 0.3, 0, 0.12, 1.62, 0.05, "#4d6474");
  if (l.repair) {
    g.globalAlpha = 0.6 + 0.4 * Math.sin(now / 250);
    box(g, -0.58, 0, 0.42, 0.15, "#54e08a");
    box(g, -0.58, 0, 0.15, 0.42, "#54e08a");
    g.globalAlpha = 1;
  }
  const vents = l.flame ? 2 + l.flame : 0;
  for (let i = 0; i < vents; i++) {
    const a = (i * Math.PI * 2) / vents + now / 900;
    disc(g, Math.cos(a) * 0.98, Math.sin(a) * 0.98, 0.14 + 0.05 * Math.sin(now / 60 + i), i % 2 ? "#ffd35c" : "#ff7a1a");
  }
  g.restore();

  // Turret
  g.save();
  g.rotate(aim);
  if (l.cannon) {
    plate(g, 0.75, 0, 1.15, 0.3 + 0.06 * l.cannon, 0.06, "#2c353c");
    plate(g, 1.3, 0, 0.22, 0.42 + 0.06 * l.cannon, 0.05, "#ff8a2b");
  }
  for (const b of l.cannon ? [-0.42, 0.42] : l.rapid ? [-0.17, 0.17] : [0]) {
    plate(g, 0.78, b, 1.1 + 0.06 * l.power, 0.15 + 0.03 * l.power, 0.04, l.power > 2 ? "#e2453c" : "#4a5862");
    if (l.rapid) plate(g, 0.6, b, 0.16, 0.24 + 0.03 * l.rapid, 0.04, "#ffcf4d");
  }
  disc(g, 0, 0, 0.56, "#33404a");
  disc(g, 0, 0, 0.47, "#e9614b");
  plate(g, 0.2, 0, 0.2, 0.5, 0.09, "#bff3ff"); // its eye
  g.restore();

  if (l.tesla) {
    g.strokeStyle = "#7fe9ff";
    g.lineWidth = 0.07;
    for (let i = 0; i < 1 + Math.ceil(l.tesla / 2); i++) {
      g.beginPath();
      g.arc(0, 0, 0.12 + i * 0.13, now / 200 + i, now / 200 + i + 4.2);
      g.stroke();
    }
  }
  if (l.radar) {
    g.save();
    g.translate(-0.62, -0.55);
    g.rotate(now / 500);
    g.fillStyle = "#f4f7f8";
    g.beginPath();
    g.arc(0, 0, 0.24 + 0.04 * l.radar, 0, Math.PI);
    g.fill();
    disc(g, 0, -0.08, 0.08, "#e2453c");
    g.restore();
  }
  g.restore();

  for (let i = 0; i < l.drone; i++) {
    const d = f.drone(i);
    const [dx, dy] = [d.x - f.robot.x + x, d.y - f.robot.y + y];
    oval(g, dx, dy + 0.45, 0.3, 0.14, "#0003");
    disc(g, dx, dy, 0.42, "#33404a");
    disc(g, dx, dy, 0.24, "#62e0ff");
    g.strokeStyle = "#fff9";
    g.lineWidth = 0.07;
    g.beginPath();
    g.arc(dx, dy, 0.42, now / 40, now / 40 + 1.4);
    g.stroke();
  }
}

/** What grows or lies about in each scene. Only a picture: nothing here blocks the way. */
function prop(g: G, air: Look["air"], s: number, i: number): void {
  if (air === "pollen") {
    // flowers
    const c = ["#ffffff", "#ffd34d", "#ff8fb0", "#b79bff"][i % 4]!;
    for (let k = 0; k < 5; k++) disc(g, Math.cos(k * 1.257) * 0.17 * s, Math.sin(k * 1.257) * 0.17 * s, 0.12 * s, c);
    disc(g, 0, 0, 0.1 * s, "#f09a1a");
  } else if (air === "rain") {
    // puddles, and reeds between them
    if (i % 3) {
      oval(g, 0, 0, 1.3 * s, 0.7 * s, "#86bccb");
      oval(g, 0.06, 0.05, 1.15 * s, 0.58 * s, "#5f9db2");
      oval(g, -0.4 * s, -0.15 * s, 0.35 * s, 0.1 * s, "#ffffff70");
    } else {
      for (const k of [-0.2, 0, 0.2]) {
        box(g, k, -0.4 * s, 0.06, 0.9 * s, "#2c5a3c");
        oval(g, k, -0.85 * s, 0.07, 0.2 * s, "#7a4b2a");
      }
    }
  } else if (air === "fireflies") {
    // glowing mushrooms
    const glow = g.createRadialGradient(0, 0, 0, 0, 0, 1.3 * s);
    glow.addColorStop(0, "#6ff5e060");
    glow.addColorStop(1, "#6ff5e000");
    disc(g, 0, 0, 1.3 * s, glow);
    plate(g, 0, 0.16 * s, 0.14 * s, 0.36 * s, 0.05, "#d8f5ee");
    oval(g, 0, 0, 0.32 * s, 0.2 * s, "#5fe3cf");
    disc(g, -0.1 * s, -0.04 * s, 0.05 * s, "#effffc");
    disc(g, 0.12 * s, 0.02 * s, 0.04 * s, "#effffc");
  } else if (air === "dust") {
    if (i % 3 === 0) {
      // cactus
      oval(g, 0.15, 0.5 * s, 0.6 * s, 0.2 * s, "#0003");
      plate(g, 0, 0, 0.34 * s, 1.1 * s, 0.17 * s, "#4f8a4c");
      plate(g, -0.34 * s, -0.05 * s, 0.2 * s, 0.5 * s, 0.1 * s, "#4f8a4c");
      plate(g, 0.34 * s, 0.08 * s, 0.2 * s, 0.5 * s, 0.1 * s, "#4f8a4c");
      box(g, 0, 0.12 * s, 0.7 * s, 0.13 * s, "#4f8a4c");
    } else {
      // cracked earth
      g.strokeStyle = "#94622f";
      g.lineWidth = 0.07;
      g.beginPath();
      for (let k = 0; k < 4; k++) {
        const a = k * 1.6 + i;
        g.moveTo(0, 0);
        g.lineTo(Math.cos(a) * 0.5 * s, Math.sin(a) * 0.5 * s);
        g.lineTo(Math.cos(a + 0.35) * 1.15 * s, Math.sin(a + 0.35) * 1.15 * s);
      }
      g.stroke();
    }
  } else if (i % 3) {
    // ant eggs
    for (const [x, y] of [[-0.22, 0.05], [0.2, 0.1], [0, -0.16]] as const) {
      oval(g, x * s, (y + 0.1) * s, 0.2 * s, 0.13 * s, "#0003");
      oval(g, x * s, y * s, 0.19 * s, 0.14 * s, "#f3e3cc", 0.5);
      oval(g, (x - 0.05) * s, (y - 0.04) * s, 0.06 * s, 0.04 * s, "#fff");
    }
  } else {
    // roots
    g.rotate(i);
    g.strokeStyle = "#4f3226";
    g.lineWidth = 0.26 * s;
    g.beginPath();
    g.moveTo(-1.7 * s, 0);
    g.bezierCurveTo(-0.6 * s, -0.8 * s, 0.5 * s, 0.8 * s, 1.7 * s, -0.1);
    g.stroke();
  }
}

/** One scene's ground, painted once. */
function paint(look: Look): HTMLCanvasElement {
  const c = document.createElement("canvas");
  const half = F + 4;
  c.width = c.height = half * 2 * PX;
  const g = c.getContext("2d")!;
  g.scale(PX, PX);
  g.translate(half, half);
  g.fillStyle = look.rim;
  g.fillRect(-half, -half, half * 2, half * 2);
  disc(g, 0, 0, F + 1.2, "#0003");
  disc(g, 0, 0, F + 0.6, look.ground);
  const spot = (reach: number): [number, number] => {
    const a = Math.random() * 7;
    const d = Math.sqrt(Math.random()) * reach;
    return [Math.cos(a) * d, Math.sin(a) * d];
  };
  g.globalAlpha = 0.55;
  for (let i = 0; i < 260; i++) {
    const [x, y] = spot(F - 2);
    oval(g, x, y, 0.7 + Math.random() * 1.9, 0.5 + Math.random(), look.spots[i % 3]!, Math.random() * 3);
  }
  g.globalAlpha = 1;
  g.lineCap = "round";
  g.lineWidth = 0.09;
  g.strokeStyle = look.tuft;
  for (let i = 0; i < 520; i++) {
    const [x, y] = spot(F);
    g.beginPath();
    for (const k of [-0.16, 0, 0.16]) {
      g.moveTo(x, y);
      g.lineTo(x + k, y - 0.28 - Math.random() * 0.15);
    }
    g.stroke();
  }
  for (let i = 0; i < 46; i++) {
    const [x, y] = spot(F);
    const s = 0.15 + Math.random() * 0.3;
    oval(g, x + 0.05, y + s * 0.4, s * 1.2, s * 0.8, "#0003");
    oval(g, x, y, s * 1.1, s * 0.8, look.rock);
    oval(g, x - s * 0.2, y - s * 0.2, s * 0.6, s * 0.4, "#ffffff30");
  }
  for (let i = 0; i < 95; i++) {
    const [x, y] = spot(F - 1);
    g.save();
    g.translate(x, y);
    prop(g, look.air, 0.8 + Math.random() * 0.6, i);
    g.restore();
  }
  // Boulders around the edge, so the border is easy to see.
  for (let i = 0; i < 110; i++) {
    const a = (i / 110) * Math.PI * 2;
    const d = F + 1 + Math.random();
    const s = 0.8 + Math.random() * 0.7;
    oval(g, Math.cos(a) * d, Math.sin(a) * d + 0.3, s * 1.1, s * 0.9, "#0004");
    oval(g, Math.cos(a) * d, Math.sin(a) * d, s, s * 0.8, look.rock);
    oval(g, Math.cos(a) * d - s * 0.2, Math.sin(a) * d - s * 0.25, s * 0.55, s * 0.35, "#ffffff28");
  }
  return c;
}
