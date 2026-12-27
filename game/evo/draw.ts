/** Draws the field and the battle on one 1672 x 941 canvas. Reads the game and never changes it. */
import { DANGER, MUTANT_CLASS, MUTANT_FRAME_MS, MUTANT_PIVOT, type MutantKind } from "./mutant.ts";
import type { Battle, Round } from "./battle.ts";
import { FORMS, ITEMS, sheet, TRIBE, TRIBES, type FormId, type Tribe } from "./data.ts";
import { EFFECTS, frameMs, godFx, profile, RARITY } from "./fx.ts";
import { RULES, type Ant, type Event, type Field } from "./field.ts";

export const W = 1672;
export const H = 941;

const images = new Map<string, HTMLImageElement>();
/** Load pictures once; draw() simply skips what has not arrived. */
export function load(...names: string[]): Promise<unknown> {
  return Promise.all(names.map((n) => {
    let im = images.get(n);
    if (!im) {
      im = new Image();
      im.src = `evo/${n}.webp`;
      images.set(n, im);
    }
    return im.decode().catch(() => { throw new Error(`cannot load ${n}`); });
  }));
}
/** Walk A, idle, walk B, idle: the V9 walking clip, 105 ms a frame. */
const walk = (now: number, offset: number, slow = 1): number => [1, 0, 2, 0][Math.floor((now + offset) / (105 * slow)) % 4]!;
const ready = (n: string): HTMLImageElement | null => {
  if (!images.has(n)) load(n).catch(() => undefined); // grade sheets come when first needed
  const im = images.get(n);
  return im?.complete && im.naturalWidth ? im : null;
};

/** One playing combat effect. `follow`: stays on the hero while it moves (dashes). */
interface Fx { name: string; at: number; ms: number; x: number; y: number; size: number; flip: boolean; follow: boolean }
/** God grade (owner, 2026-12-27): a golden burst where a skill lands, so the top grade looks different, not just bigger. */
interface Glow { at: number; x: number; y: number; size: number; follow: boolean }
const GLOW_MS = 520;

interface Bit { x: number; y: number; vx: number; vy: number; life: number; full: number; size: number; color: string }
interface Note { x: number; y: number; at: number; text: string; color: string; size: number }
type Flash = { at: number; for: number } & (
  | { k: "swing"; x: number; y: number; a: number; r: number; wide: number }
  | { k: "ring"; x: number; y: number; r: number; color: string }
  | { k: "lob"; x: number; y: number; x2: number; y2: number }
  | { k: "zap"; path: number[] }
);
/** How long the parts of one battle turn take, in seconds. */
export const TURN = { strike: 0.42, end: 1.15 };

export class Stage {
  private readonly g: CanvasRenderingContext2D;
  private bits: Bit[] = [];
  private notes: Note[] = [];
  private flashes: Flash[] = [];
  private shake = 0;
  private last = 0;
  /** The grade the player's form wears: its picture, God's aura and the size of its effects. */
  look = 0;
  private fxs: Fx[] = [];
  private glows: Glow[] = [];
  private cast = false;
  private swung = false;
  private landed = false;

  constructor(canvas: HTMLCanvasElement) {
    canvas.width = W;
    canvas.height = H;
    this.g = canvas.getContext("2d")!;
  }
  reset(): void {
    this.bits = [];
    this.notes = [];
    this.flashes = [];
    this.fxs = [];
    this.glows = [];
    this.shake = 0;
  }

  event(e: Event, f: Field): void {
    const at = this.last;
    const { color } = TRIBE[f.tribe];
    const god = godFx(f.form, this.look);
    if (e.t === "swing") {
      this.flashes.push({ k: "swing", at, for: 170, ...e });
      if (god && Math.hypot(e.x - f.hero.x, e.y - f.hero.y) < 1) this.godAttack(god.attack, e.x, e.y - 60, e.a, e.r, at + 60, 280);
    } else if (e.t === "lob") {
      this.flashes.push({ k: "lob", at, for: e.s * 1000, x: e.x, y: e.y, x2: e.x2, y2: e.y2 });
      // the robot's own shot (rocket level-ups lob too, from the same spot: only the basic attack gets the effect)
      if (god && f.hero.swing === f.time) this.godAttack(god.attack, e.x2, e.y2, 0, 0, at + e.s * 1000, 280, true);
    }
    else if (e.t === "boom") {
      this.flashes.push({ k: "ring", at, for: 320, x: e.x, y: e.y, r: e.r, color: "#ffc04a" });
      this.spray(e.x, e.y, 14, 330, ["#ffe27a", "#ff8a2b", "#5a4a40"]);
      this.shake = Math.max(this.shake, e.r > 130 ? 14 : 6);
    } else if (e.t === "zap") this.flashes.push({ k: "zap", at, for: 160, path: e.path });
    else if (e.t === "hit") this.note(e.x + (Math.random() - 0.5) * 30, e.y - 70, String(e.n), "#fff3c4", 24);
    else if (e.t === "kill") this.spray(e.x, e.y - 24, e.kind === "brute" ? 20 : 8, 240, [color, "#ffcf4d", "#3a2a22"]);
    else if (e.t === "splash") {
      this.flashes.push({ k: "ring", at, for: 300, x: e.x, y: e.y, r: RULES.acid.radius, color: "#c6f135" });
      this.spray(e.x, e.y, 6, 150, ["#c6f135", "#8fbf1f"]);
    } else if (e.t === "hurt") {
      this.shake = Math.max(this.shake, 7);
      if (e.n >= 1) this.note(f.hero.x, f.hero.y - 150, `-${Math.round(e.n)}`, "#ff7a5c", 30);
    } else if (e.t === "skill") {
      const attach = EFFECTS[profile(f.form).effect]!.attach;
      const god = godFx(f.form, this.look);
      const where = god ? EFFECTS[god.ultimate]!.attach : attach;
      this.skillFx(f.form, e.x, where === "ground-target" ? e.y : e.y - 60, at + e.delay * 1000, f.hero.face > 0, 280, where === "caster");
    }
  }
  /**
   * Play a form's skill effect so that its impact frame lands at `impact` (ms). `size`: drawn size of a 256 px
   * cell at scale 1. Profiles and grades set scale, repeats, particles and shake, as the owner's pack suggests.
   */
  skillFx(form: FormId, x: number, y: number, impact: number, right: boolean, size: number, follow: boolean): void {
    const p = profile(form);
    const god = godFx(form, this.look);
    if (god) {
      // God pack: its own ultimate, once, no extra grade scaling or gold burst. The pack's size is against the robot;
      // 0.75 of it on the same base as the other effects (the field draws effects larger than battle against the robot).
      const e = EFFECTS[god.ultimate]!;
      const ms = frameMs(e, { ...p, speed: 1 });
      this.fxs.push({ name: `fx-${god.ultimate}`, at: impact - e.impactFrame * ms, ms, x, y, size: size * (e.scale ?? 2) * 0.75, flip: e.directional && right, follow });
      const when = Math.max(0, impact - this.last);
      setTimeout(() => {
        this.shake = Math.max(this.shake, 4 + 2.4 * p.shakePx);
        this.spray(x, y, 18, 420, ["#fff6d8", "#ffd94a", TRIBE[FORMS[form].tribe ?? "ember"].color]);
      }, when);
      if (this.fxs.length > 24) this.fxs.splice(0, this.fxs.length - 24);
      return;
    }
    const e = EFFECTS[p.effect]!;
    const r = RARITY[this.look] ?? RARITY[0]!;
    const ms = frameMs(e, p);
    const big = e.frames > 6 ? 1.25 : 1; // ultimates were drawn larger: a little bigger than skills, not twice
    for (let i = 0; i < p.repeat; i++) {
      const jitter = i ? (i % 2 ? 1 : -1) * 40 * Math.ceil(i / 2) : 0;
      this.fxs.push({
        name: `fx-${p.effect}`, at: impact - e.impactFrame * ms + i * p.staggerMs, ms, x: x + jitter, y: y - (i ? 20 : 0),
        size: size * p.scale * r.fxScale * big, flip: e.directional && right, follow: follow && !i,
      });
    }
    if (this.look === 3) {
      const s = size * p.scale * r.fxScale * big;
      this.glows.push({ at: impact, x, y: e.anchor[1] > 0.7 ? y - s * 0.3 : y, size: s, follow });
      if (this.glows.length > 8) this.glows.shift();
    }
    const when = Math.max(0, impact - this.last);
    setTimeout(() => {
      this.shake = Math.max(this.shake, (4 + 2.4 * p.shakePx) * r.shakeMultiplier);
      if (r.extraParticles) this.spray(x, y, r.extraParticles * 3, 380, [e.color, "#fff6d8", "#ffd94a"]);
    }, when);
    if (this.fxs.length > 24) this.fxs.splice(0, this.fxs.length - 24);
  }
  /**
   * God pack basic attack. "caster-forward": in front of the robot along the swing, flipped when it looks right;
   * "ground-target" (or a shot, `atTarget`): where it lands. Its impact frame on `impact` (ms).
   */
  private godAttack(id: string, x: number, y: number, a: number, reach: number, impact: number, size: number, atTarget = false): void {
    const e = EFFECTS[id]!;
    const ms = 1000 / e.fps;
    const ground = atTarget || e.attach === "ground-target";
    const right = Math.cos(a) > 0;
    const [fx, fy] = ground ? (atTarget ? [x, y] : [x + Math.cos(a) * reach * 0.6, y + 60 + Math.sin(a) * reach * 0.6]) : [x + Math.cos(a) * reach * 0.45, y + Math.sin(a) * reach * 0.3];
    this.fxs.push({ name: `fx-${id}`, at: impact - e.impactFrame * ms, ms, x: fx, y: fy, size: size * (e.scale ?? 1.25) * 0.9, flip: e.directional && right, follow: false });
    if (this.fxs.length > 24) this.fxs.splice(0, this.fxs.length - 24);
  }
  /** God pack aura: a ring on the ground round the feet, looping, behind the robot. */
  private godAura(id: string, x: number, y: number, body: number, now: number): void {
    const e = EFFECTS[id]!;
    const im = ready(`fx-${id}`);
    if (!im) return;
    const k = Math.floor(now / (1000 / e.fps)) % e.frames;
    const c = im.width / e.columns;
    const s = body * (e.scale ?? 1.15);
    this.g.drawImage(im, (k % e.columns) * c, 0, c, c, x - s * e.anchor[0], y - s * e.anchor[1], s, s);
  }
  private drawFx(now: number, hero?: { x: number; y: number }): void {
    const { g } = this;
    this.fxs = this.fxs.filter((f) => {
      const k = Math.floor((now - f.at) / f.ms);
      const e = EFFECTS[f.name.slice(3)]!;
      if (k >= e.frames) return false;
      if (k < 0) return true;
      const im = ready(f.name);
      if (!im) return true;
      const [x, y] = f.follow && hero ? [hero.x, hero.y] : [f.x, f.y];
      g.save();
      g.translate(x, y);
      if (f.flip) g.scale(-1, 1);
      const c = im.width / e.columns;
      g.drawImage(im, (k % e.columns) * c, Math.floor(k / e.columns) * c, c, c, -f.size * e.anchor[0], -f.size * e.anchor[1], f.size, f.size);
      g.restore();
      return true;
    });
    this.goldBurst(now, hero);
  }
  /** God grade: a golden glow and two rings where each skill lands. */
  private goldBurst(now: number, hero?: { x: number; y: number }): void {
    const { g } = this;
    this.glows = this.glows.filter((w) => now - w.at < GLOW_MS);
    g.save();
    g.globalCompositeOperation = "lighter";
    for (const w of this.glows) {
      const t = (now - w.at) / GLOW_MS;
      if (t < 0) continue;
      const [x, y] = w.follow && hero ? [hero.x, hero.y] : [w.x, w.y];
      const fade = (1 - t) * (1 - t);
      const r = w.size * (0.35 + 0.3 * t);
      const glow = g.createRadialGradient(x, y, 0, x, y, r);
      glow.addColorStop(0, `rgba(255,246,200,${0.9 * fade})`);
      glow.addColorStop(0.4, `rgba(255,205,70,${0.55 * fade})`);
      glow.addColorStop(1, "rgba(255,170,30,0)");
      g.fillStyle = glow;
      g.beginPath(); g.arc(x, y, r, 0, Math.PI * 2); g.fill();
      for (const [delay, k, color] of [[0, 0.75, "255,217,74"], [0.18, 0.55, "255,250,225"]] as const) {
        const u = (t - delay) / (1 - delay);
        if (u <= 0) continue;
        g.strokeStyle = `rgba(${color},${(1 - u) * 0.95})`;
        g.lineWidth = Math.max(1, w.size * 0.05 * (1 - u));
        g.beginPath(); g.arc(x, y, w.size * (0.15 + k * u), 0, Math.PI * 2); g.stroke();
      }
    }
    g.restore();
  }
  note(x: number, y: number, text: string, color: string, size: number): void {
    if (this.notes.length > 60) this.notes.shift();
    this.notes.push({ x, y, at: this.last, text, color, size });
  }
  private spray(x: number, y: number, n: number, speed: number, colors: string[]): void {
    for (let i = 0; i < n && this.bits.length < 500; i++) {
      const a = Math.random() * 7;
      const v = speed * (0.3 + Math.random() * 0.7);
      const full = 0.25 + Math.random() * 0.35;
      this.bits.push({ x, y, vx: Math.cos(a) * v, vy: Math.sin(a) * v * 0.7, life: full, full, size: 4 + Math.random() * 8, color: colors[i % colors.length]! });
    }
  }

  // -------------------------------------------------------------------- field

  /** part: how far we are between the last step and the next one, 0 to 1. */
  field(f: Field, now: number, part: number): void {
    const { g } = this;
    const dt = this.begin(now);
    const h = f.hero;
    const mix = (a: number, b: number): number => a + (b - a) * part;
    const [hx, hy] = [mix(h.px, h.x), mix(h.py, h.y)];
    const map = ready(`map-${f.tribe}`);
    if (map) g.drawImage(map, 0, 0, W, H);

    // Where ants are coming in.
    for (const i of new Set(f.squads.flatMap((s) => s.doors))) {
      const d = f.doors[i]!;
      const pulse = 0.5 + 0.5 * Math.sin(now / 90);
      this.oval(d.x, d.y, 74, 34, `rgba(255,70,40,${0.25 + 0.3 * pulse})`, "#ffe0b0");
      const inward = Math.atan2(490 - d.y, 836 - d.x);
      this.arrow(d.x + Math.cos(inward) * (50 + 12 * pulse), d.y + Math.sin(inward) * (50 + 12 * pulse), inward);
    }
    for (const p of f.pools) {
      g.globalAlpha = Math.min(1, (p.until - f.time) * 1.5);
      this.oval(p.x, p.y, p.r, p.r * 0.62, "#ff6a1a70", "#ffc04a");
      g.globalAlpha = 1;
    }
    if (f.flameRadius) this.oval(hx, hy, f.flameRadius, f.flameRadius * 0.62, `rgba(255,130,40,${0.2 + 0.07 * Math.sin(now / 80)})`, "#ffb347a0");
    if (!f.result) this.oval(hx, hy, f.reach, f.reach * 0.62, "#ffffff0a", "#ffffff30");
    for (const s of f.acid) this.oval(s.tx, s.ty, RULES.acid.radius, RULES.acid.radius * 0.62, "#c6f13530", "#e6ff5a");

    for (const l of f.loot) this.loot(l, now);

    // Things further down the screen are nearer, so they are drawn later.
    const row: { y: number; draw: () => void }[] = f.ants.map((a) => ({ y: a.y, draw: () => this.ant(f, a, mix(a.px, a.x), mix(a.py, a.y), now) }));
    row.push({ y: hy, draw: () => this.hero(f, hx, hy, now) });
    const m = f.mutant;
    if (m) row.push({ y: m.y, draw: () => this.mutantField(f, mix(m.px, m.x), mix(m.py, m.y), now) });
    for (const r of row.sort((a, b) => a.y - b.y)) r.draw();
    this.drawFx(now, { x: hx, y: hy - 60 });

    for (let i = 0; i < f.level.drone; i++) {
      const d = f.drone(i);
      const [x, y] = [d.x - h.x + hx, d.y - h.y + hy - 40];
      this.oval(x, y + 46, 18, 7, "#0005");
      this.oval(x, y, 20, 15, "#2c3a42", "#eac781");
      this.oval(x, y - 2, 10, 7, "#62e0ff");
    }
    for (const s of f.acid) this.oval(mix(s.px, s.x), mix(s.py, s.y) - 24, 12, 12, "#c6f135", "#4d6b12");
    this.effects(now, dt);
    if (f.mutant) {
      // Danger: the edges darken and pulse while it hunts, more as it comes near.
      const near = Math.max(0, 1 - Math.hypot(f.mutant.x - h.x, f.mutant.y - h.y) / 900);
      this.vignette(`rgba(70,0,40,${0.25 + 0.4 * near + 0.1 * Math.sin(now / 140)})`);
    }
    const low = 1 - h.hp / f.maxHp;
    if (low > 0.6 && !f.result) this.vignette(`rgba(208,32,16,${(low - 0.6) * (1.2 + 0.4 * Math.sin(now / 160))})`);
    g.restore();
  }

  /** A mutant sheet: six 256 px cells looking left, feet at MUTANT_PIVOT of the cell. */
  private mutantSprite(sheet: string, frame: number, x: number, y: number, size: number, right: boolean): void {
    const im = ready(sheet);
    if (!im) return;
    const { g } = this;
    g.save();
    g.translate(x, y);
    if (right) g.scale(-1, 1);
    g.drawImage(im, frame * 256, 0, 256, 256, -size * MUTANT_PIVOT[0], -size * MUTANT_PIVOT[1], size, size);
    g.restore();
  }
  /** The chasing mutant: idle frames, a red glow under it, and a ring that empties as its time runs out. */
  private mutantField(f: Field, x: number, y: number, now: number): void {
    const m = f.mutant!;
    const c = MUTANT_CLASS[m.kind];
    const pulse = 0.5 + 0.5 * Math.sin(now / 110);
    this.oval(x, y, 80 + 10 * pulse, 26, `rgba(200,20,60,${0.25 + 0.25 * pulse})`, c.color);
    const size = 200 * c.renderScale;
    this.mutantSprite(`mutant-${f.tribe}-${m.kind}`, Math.floor(now / MUTANT_FRAME_MS[0]!) % 2, x, y + 6, size, m.face > 0);
    const { g } = this;
    const left = Math.max(0, (m.until - f.time) / (c.seconds * DANGER.time));
    g.save();
    g.lineWidth = 7;
    g.strokeStyle = "#1a0710c0";
    g.beginPath(); g.arc(x, y - size * 0.62, 22, 0, Math.PI * 2); g.stroke();
    g.strokeStyle = c.color;
    g.beginPath(); g.arc(x, y - size * 0.62, 22, -Math.PI / 2, -Math.PI / 2 + left * Math.PI * 2); g.stroke();
    g.fillStyle = "#ff4d6d";
    g.font = "bold 26px sans-serif";
    g.textAlign = "center";
    g.fillText("!", x, y - size * 0.62 + 9);
    g.restore();
  }

  private hero(f: Field, x: number, y: number, now: number): void {
    const { g } = this;
    const h = f.hero;
    const moving = h.dx !== 0 || h.dy !== 0;
    const size = heroSize(f.form);
    const since = f.time - h.swing;
    const frame = f.result === "loss" ? 5 : f.time - h.hurt < 0.16 ? 4 : since < 0.18 ? 3 : moving ? walk(now, 0) : 0;
    this.oval(x, y, 62, 20, "#10202870", f.time < h.safe ? "#fff" : "#85ffdb");
    if (f.time < h.safe && Math.floor(now / 70) % 2) g.globalAlpha = 0.6;
    const god = godFx(f.form, this.look);
    if (god) {
      this.godAura(god.aura, x, y + 4, size, now);
      ready(`fx-${god.attack}`); ready(`fx-${god.ultimate}`); // start loading them before the first blow
    }
    else if (this.look === 3) this.aura(x, y + 8, size, now);
    this.sprite(sheet(f.form, this.look), frame, x, y + 8, size, h.face > 0);
    g.globalAlpha = 1;
    if (f.time < h.shield) this.oval(x, y - 52, 98, 92, "#3ffaff30", "#95fffa");
    if (f.time < f.boostUntil) this.oval(x, y, 74 + Math.sin(now / 60) * 6, 24, "#ffb13b40", "#ffb13b");
    const c = f.radarOn ? f.carrier : undefined;
    if (c) {
      // Radar: an arrow round the robot towards the carrier, and a ring on it.
      const a = Math.atan2(c.y - y, c.x - x);
      g.save();
      g.translate(x + Math.cos(a) * 110, y - 40 + Math.sin(a) * 80);
      g.rotate(a);
      g.beginPath();
      g.moveTo(26, 0);
      g.lineTo(-14, -18);
      g.lineTo(-6, 0);
      g.lineTo(-14, 18);
      g.closePath();
      g.fillStyle = "#ffd94a";
      g.fill();
      g.lineWidth = 4;
      g.strokeStyle = "#2b211b";
      g.stroke();
      g.restore();
      this.oval(c.x, c.y, 60 + ((now / 8) % 40), 22 + ((now / 20) % 14), "#ffd94a18", "#ffd94a");
    }
  }

  /** The V9 sheets: six 256 px cells looking left (idle, walk A, walk B, attack, damaged, die). The feet stand at x, y. */
  /** God's aura, behind the form, breathing slowly. */
  private aura(x: number, y: number, size: number, now: number): void {
    const im = ready("fx-aura");
    if (!im) return;
    const s = size * (1.08 + 0.03 * Math.sin(now / 380));
    this.g.globalAlpha = 0.85;
    this.g.drawImage(im, x - s / 2, y - s * 0.9, s, s);
    this.g.globalAlpha = 1;
  }

  private sprite(sheet: string, frame: number, x: number, y: number, size: number, right: boolean): void {
    const im = ready(sheet);
    if (!im) return;
    const { g } = this;
    g.save();
    g.translate(x, y);
    if (right) g.scale(-1, 1);
    g.drawImage(im, frame * 256, 0, 256, 256, -size / 2, -size * 0.97, size, size);
    g.restore();
  }

  private ant(f: Field, a: Ant, x: number, y: number, now: number): void {
    const { g } = this;
    const t = TRIBES.indexOf(f.tribe);
    const w = a.carrier ? 150 : { runner: 92, brute: 168, spitter: 108 }[a.kind];
    this.oval(x, y, w * 0.4, w * 0.13, "#10202870", a.carrier ? "#ffd94a" : a.slow > f.time ? "#62e0ff" : undefined);
    // Brutes are the tribe's soldiers; runners and spitters are workers; the carrier is the bonus ant.
    const kind = a.carrier ? "bonus" : a.kind === "brute" ? "soldier" : "worker";
    const frame = a.wait > 0 && a.kind === "spitter" && a.wait > RULES.ants.spitter.every - 0.25 ? 3 : walk(now, a.id * 37, a.kind === "brute" ? 1.6 : 1);
    this.sprite(`ant-${TRIBES[t]}-${kind}`, frame, x, y + 4, w * 1.12, a.face > 0);
    if (a.kind === "spitter" && !a.carrier) {
      // A drop over the head says: this one shoots.
      const ready2 = Math.max(0, 1 - Math.max(0, a.wait) / RULES.ants.spitter.every);
      this.oval(x, y - w * 0.72, 8 + 5 * ready2, 9 + 6 * ready2, "#c6f135", "#3d5610");
    }
    if (a.carrier) {
      this.text("★", x, y - 148 + Math.sin(now / 150) * 5, 44, "#ffd94a");
      for (let i = 0; i < RULES.carrier.hits; i++) {
        this.oval(x - 26 + i * 26, y + 26, 9, 9, a.hp / a.max > i / RULES.carrier.hits + 0.01 ? "#ff6a4d" : "#20303a", "#fff");
      }
    } else if (a.hp < a.max) {
      g.fillStyle = "#0009";
      g.fillRect(x - 28, y - w * 0.62 - 12, 56, 7);
      g.fillStyle = "#ff6a4d";
      g.fillRect(x - 27, y - w * 0.62 - 11, (54 * Math.max(0, a.hp)) / a.max, 5);
    }
  }

  private loot(l: Field["loot"][number], now: number): void {
    const { g } = this;
    const y = l.y - 8 + Math.sin(now / 220 + l.x) * 4;
    if (l.item) {
      this.oval(l.x, l.y + 8, 30, 10, "#ffe27a50", "#ffe27a");
      this.item(l.item, l.x, y - 16, 58);
    } else if (l.kit) {
      g.fillStyle = "#f6f6ef";
      g.fillRect(l.x - 15, y - 15, 30, 30);
      g.fillStyle = "#e2453c";
      g.fillRect(l.x - 10, y - 3.5, 20, 7);
      g.fillRect(l.x - 3.5, y - 10, 7, 20);
    } else {
      const s = 8 + Math.min(9, l.gem * 1.4);
      this.oval(l.x, l.y + 8, s, s * 0.35, "#0004");
      g.beginPath();
      g.moveTo(l.x, y - s * 1.4);
      g.lineTo(l.x + s, y);
      g.lineTo(l.x, y + s);
      g.lineTo(l.x - s, y);
      g.closePath();
      g.fillStyle = l.rich ? "#ffd94a" : "#59e07a";
      g.fill();
      g.lineWidth = 2.5;
      g.strokeStyle = "#1c2b24";
      g.stroke();
    }
  }
  private item(item: (typeof ITEMS)[number], x: number, y: number, size: number): void {
    const im = ready("items");
    const i = ITEMS.indexOf(item);
    if (im) this.g.drawImage(im, (i % 7) * 128, Math.floor(i / 7) * 128, 128, 128, x - size / 2, y - size / 2, size, size);
  }

  // -------------------------------------------------------------------- battle

  startTurn(): void {
    this.landed = false;
    this.cast = false;
    this.swung = false;
  }
  /** round: the turn being shown, t seconds after it began; null while the player thinks. */
  battle(b: Battle, queen: boolean, tribe: Tribe, form: FormId, round: Round | null, t: number, now: number, mutant: MutantKind | null = null): void {
    const { g } = this;
    const dt = this.begin(now);
    const arena = ready("map-arena");
    if (arena) g.drawImage(arena, 0, 0, W, H);
    g.fillStyle = `${TRIBE[tribe].color}22`;
    g.fillRect(0, 0, W, H);
    if (mutant) {
      // Darker than the queen's: the lab goes dim, the edges red, and it breathes.
      g.fillStyle = "rgba(8,2,16,0.62)";
      g.fillRect(0, 0, W, H);
      this.vignette(`rgba(150,10,40,${0.45 + 0.15 * Math.sin(now / 300)})`);
    }
    const pulse = round ? Math.sin(Math.PI * Math.min(1, t / (TURN.strike * 2))) ** 3 : 0;
    const after = !!round && t >= TURN.strike;
    if (after && !this.landed) {
      this.landed = true;
      if (round.hurtAnt) {
        this.note(1230, 400, `-${round.hurtAnt}`, "#ffe27a", 64);
        this.spray(1180, 540, 24, 600, ["#ffe27a", "#ff8a2b", TRIBE[tribe].color]);
      }
      if (round.hurtYou) {
        this.note(440, 400, `-${round.hurtYou}`, "#ff8a6c", 64);
        this.spray(480, 540, 18, 500, ["#ff8a6c", "#fff3c4"]);
      }
      this.shake = Math.max(this.shake, Math.min(24, (round.hurtAnt + round.hurtYou) / 4));
    }
    const lunge = (m: string | undefined): number => (m === "attack" ? 1 : m === "skill" ? 0.35 : 0);
    const shiver = (hurt: number): number => (after && hurt && t < TURN.strike + 0.3 ? Math.sin(t * 70) * 14 : 0);

    // The player, left, looks right.
    const px = 430 + lunge(round?.you) * pulse * 420 + shiver(round?.hurtYou ?? 0);
    const youDead = b.you.hp <= 0 && (!round || after);
    const frame = youDead ? 5 : after && round.hurtYou && t < TURN.strike + 0.35 ? 4 : round && round.you !== "guard" && t > 0.15 && t < 0.65 ? 3 : 0;
    this.oval(px, 742, 200, 30, "#1c1512a0");
    const god = godFx(form, this.look);
    if (god) this.godAura(god.aura, px, 752, 520, now);
    else if (this.look === 3) this.aura(px, 764, 520, now);
    this.sprite(sheet(form, this.look), frame, px, 764 + Math.sin(now / 420) * 3, 520, true);

    // The ant, right, looks left.
    const ax = 1235 - lunge(round?.ant) * pulse * 420 + shiver(round?.hurtAnt ?? 0);
    const antDead = b.ant.hp <= 0 && (!round || after);
    const w = queen ? 760 : 640;
    const size = mutant ? 560 * MUTANT_CLASS[mutant].renderScale : queen ? 680 : 580;
    this.oval(ax, 742, w * 0.4, 30, "#1c1512a0");
    {
      g.save();
      g.translate(ax, 752);
      const crouch = !round && b.sign === "guard" ? 0.95 : !round && b.sign === "attack" ? 1.02 : 1;
      if (antDead) g.globalAlpha = Math.max(0, 1 - (t - TURN.strike - 0.4) * 1.4);
      else g.scale(1, crouch + Math.sin(now / 380) * 0.012);
      if (after && round.hurtAnt && t < TURN.strike + 0.12) g.filter = "brightness(1.8)";
      const pose = antDead ? 5 : after && round.hurtAnt && t < TURN.strike + 0.35 ? 4 : round && round.ant !== "guard" && t > 0.15 && t < 0.65 ? 3 : 0;
      if (mutant) {
        // Its own strike: wind-up, impact, follow-through, recover over the blow; otherwise breathing.
        const k = round && round.ant !== "guard" && !antDead ? (t - 0.1) / 0.6 : -1;
        const strike = k >= 0 && k < 1 ? 2 + Math.min(3, Math.floor(k * 4)) : Math.floor(now / MUTANT_FRAME_MS[0]!) % 2;
        this.mutantSprite(`mutant-${tribe}-${mutant}`, strike, 0, 0, size, false);
      } else this.sprite(`ant-${tribe}-${queen ? "queen" : "soldier"}`, pose, 0, 0, size, false);
      g.restore();
    }
    if (!round && !b.result) {
      const [sx, sy] = [queen ? 985 : 1010, 620];
      if (b.sign === "skill") for (let i = 0; i < 3; i++) this.oval(sx, sy, 34 + i * 26 + Math.sin(now / 90 + i) * 8, 34 + i * 26, `${TRIBE[tribe].color}33`);
      if (b.sign === "guard") this.oval(ax - 40, 620, w * 0.5, 190, "#9fd8ff18", "#9fd8ff90");
      if (b.sign === "attack") for (let i = 0; i < 3; i++) this.arrow(sx - 70 - i * 34 - ((now / 12) % 34), 690, Math.PI);
    }
    if (round?.you === "guard" && t < 0.9) this.oval(px, 620, 250, 200, "#3ffaff2c", "#95fffa");
    if (b.shield.actions > 0 || (round?.blocked && t < TURN.end)) this.oval(px, 600, 230 + Math.sin(now / 200) * 6, 230, "#62e0ff22", "#62e0ff");
    if (round?.ant === "guard" && t < 0.9) this.oval(ax, 620, w * 0.5, 200, "#ffb34722", "#ffd27a");
    if (round?.you === "skill" && !this.cast) {
      // The form's own effect, its impact frame on the blow; caster effects on the player, the rest on the ant.
      this.cast = true;
      const e = EFFECTS[god ? god.ultimate : profile(form).effect]!;
      const [x, y] = e.attach === "caster" ? [470, god ? 700 : 520] : e.attach === "ground-target" ? [1210, 745] : [1210, 480];
      this.skillFx(form, x, y, now + (TURN.strike - t) * 1000, true, 440, false);
    }
    if (god && round?.you === "attack" && !this.swung) {
      // God pack basic attack on the blow, in front of the lunge (or on the ant's ground for a ground effect).
      this.swung = true;
      this.godAttack(god.attack, 850, 560, 0, 420, now + (TURN.strike - t) * 1000, 440);
    }
    if (round && t < TURN.strike) {
      const q = t / TURN.strike;
      if (round.you === "skill" && !EFFECTS[profile(form).effect]) this.bolts(560, 560, 1150, 590, q, FORMS[form].tribe ? TRIBE[FORMS[form].tribe!].color : "#ffd94a");
      if (round.ant === "skill") this.bolts(1080, 560, 480, 600, q, TRIBE[tribe].color);
    }
    this.drawFx(now);
    this.effects(now, dt);
    g.restore();
  }
  private bolts(x: number, y: number, x2: number, y2: number, q: number, color: string): void {
    for (let i = 0; i < 5; i++) {
      const p = Math.max(0, q * 1.2 - i * 0.06);
      this.oval(x + (x2 - x) * p, y + (y2 - y) * p - Math.sin(Math.PI * Math.min(1, p)) * (150 - i * 50), 30 - i * 3, 22 - i * 2, i % 2 ? "#fff6d8" : color, "#2a1d16");
    }
  }

  // -------------------------------------------------------------------- shared

  private begin(now: number): number {
    const dt = Math.min(0.05, (now - this.last) / 1000);
    this.last = now;
    this.shake *= Math.exp(-dt * 9);
    this.g.save();
    this.g.translate((Math.random() - 0.5) * this.shake, (Math.random() - 0.5) * this.shake);
    return dt;
  }
  private effects(now: number, dt: number): void {
    const { g } = this;
    this.flashes = this.flashes.filter((e) => now - e.at < e.for);
    for (const e of this.flashes) {
      const k = (now - e.at) / e.for;
      g.globalAlpha = e.k === "lob" ? 1 : 1 - k;
      g.beginPath();
      if (e.k === "swing") {
        g.ellipse(e.x, e.y - 30, e.r * (0.6 + 0.4 * k), e.r * (0.6 + 0.4 * k) * 0.7, 0, e.a - e.wide, e.a + e.wide);
        g.strokeStyle = "#ffec94";
        g.lineWidth = 16 * (1 - k) + 3;
        g.stroke();
      } else if (e.k === "ring") {
        g.ellipse(e.x, e.y, e.r * (0.3 + 0.7 * k), e.r * (0.3 + 0.7 * k) * 0.68, 0, 0, 7);
        g.strokeStyle = e.color;
        g.lineWidth = 18 * (1 - k) + 2;
        g.stroke();
      } else if (e.k === "lob") {
        const [x, y] = [e.x + (e.x2 - e.x) * k, e.y - 60 * (1 - k) + (e.y2 - e.y) * k - Math.sin(Math.PI * k) * 110];
        this.oval(e.x2, e.y2, 34 * k, 18 * k, "#0005");
        this.oval(x, y, 13, 13, "#ff8a2b", "#3a2018");
      } else {
        for (let i = 0; i < e.path.length; i += 2) {
          const [x, y] = [e.path[i]!, e.path[i + 1]! - 35];
          if (i) g.lineTo((x + e.path[i - 2]!) / 2 + Math.random() * 40 - 20, (y + e.path[i - 1]! - 35) / 2 + Math.random() * 40 - 20);
          g.lineTo(x, y);
        }
        g.strokeStyle = "#a5f0ff";
        g.lineWidth = 6;
        g.stroke();
      }
    }
    this.bits = this.bits.filter((b) => (b.life -= dt) > 0);
    for (const b of this.bits) {
      b.x += b.vx * dt;
      b.y += b.vy * dt;
      b.vy += 500 * dt;
      g.globalAlpha = b.life / b.full;
      g.fillStyle = b.color;
      g.fillRect(b.x - b.size / 2, b.y - b.size / 2, b.size, b.size);
    }
    this.notes = this.notes.filter((n) => now - n.at < 750);
    for (const n of this.notes) {
      const k = (now - n.at) / 750;
      g.globalAlpha = Math.min(1, 2 - 2 * k);
      this.text(n.text, n.x, n.y - 60 * k, n.size, n.color);
    }
    g.globalAlpha = 1;
  }
  private vignette(color: string): void {
    const { g } = this;
    const v = g.createRadialGradient(W / 2, H / 2, H * 0.4, W / 2, H / 2, W * 0.6);
    v.addColorStop(0, "#d0201000");
    v.addColorStop(1, color);
    g.fillStyle = v;
    g.fillRect(0, 0, W, H);
  }
  private oval(x: number, y: number, rx: number, ry: number, fill: string, line?: string): void {
    const { g } = this;
    g.beginPath();
    g.ellipse(x, y, Math.max(0, rx), Math.max(0, ry), 0, 0, 7);
    g.fillStyle = fill;
    g.fill();
    if (line) {
      g.strokeStyle = line;
      g.lineWidth = 3;
      g.stroke();
    }
  }
  private arrow(x: number, y: number, a: number): void {
    const { g } = this;
    g.save();
    g.translate(x, y);
    g.rotate(a);
    g.beginPath();
    g.moveTo(26, 0);
    g.lineTo(-16, -20);
    g.lineTo(-6, 0);
    g.lineTo(-16, 20);
    g.closePath();
    g.fillStyle = "#ff5a3c";
    g.fill();
    g.strokeStyle = "#fff3c4";
    g.lineWidth = 4;
    g.stroke();
    g.restore();
  }
  private text(s: string, x: number, y: number, size: number, color: string): void {
    const { g } = this;
    g.font = `900 ${size}px Rockwell, "Leelawadee UI", sans-serif`;
    g.textAlign = "center";
    g.lineJoin = "round";
    g.lineWidth = size / 5;
    g.strokeStyle = "#15242b";
    g.strokeText(s, x, y);
    g.fillStyle = color;
    g.fillText(s, x, y);
  }
}
/** The robot's size in the field, by tier. */
const heroSize = (form: FormId): number => 168 + FORMS[form].tier * 8;
