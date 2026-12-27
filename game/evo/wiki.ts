/**
 * The Metal EVO wiki on GitHub Pages, written from the game's own data (forms, recipes, skill text, config/fx.json),
 * so it says what the game does:
 *   docs/wiki/index.html    the start page
 *   docs/wiki/forms.html    all 20 forms, each attacking with its own skill effect
 *   docs/wiki/effects.html  every skill and ultimate effect
 * Pictures come from docs/play/evo/, so run `npm run evo-site` first when the art changes.
 *   npm run evo-wiki
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { FAMILY, FORMS, GRADE_NAME, GRADES, ITEMS, TRIBE, TRIBES, TUNE_CAP, itemName, stats, tierName, topGrade, type FormId, type Item, type Line, type Tribe } from "./data.ts";
import { EFFECTS, RARITY, frameMs, profile } from "./fx.ts";
import { ELEMENT, LINE, ULTIMATE } from "./text.ts";

const out = fileURLToPath(new URL("../../docs/wiki/", import.meta.url));
const esc = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const ids = Object.keys(FORMS) as FormId[];
const LINES = Object.keys(LINE) as Line[];
const ART = "../play/evo/";

/** Where the field draws it: field.ts aims by line (assault at the nearest ant, artillery mid-crowd, the rest at the robot). */
function where(l: Line, attach: string): string {
  if (l === "assault") return "มดที่ใกล้ที่สุด (ถ้าไม่มีมดใกล้ ตกหน้าหุ่น)";
  if (l === "artillery") return "พื้นกลางกลุ่มมดที่ใกล้ ตกช้ากว่าการกด 0.45 วินาทีเหมือนกระสุนที่ลอยไป";
  return attach === "caster" ? "ที่ตัวหุ่น และเคลื่อนตามหุ่น" : "ที่ตัวหุ่น ตรงจุดที่กดสกิล";
}
/** What each ultimate looks like; the rules are those of the form's line. */
const ULT_LOOK: Partial<Record<FormId, string>> = {
  siegemane: "มงกุฎพลังของราชาสิงห์ ถล่มเป้าด้วยแรงระเบิดสีทอง",
  stratorex: "พายุจากฟ้า เครื่องยนต์เทอร์ไบน์ฉีกอากาศเป็นวง",
  caldera: "ภูเขาไฟปะทุ ลาวาพุ่งจากพื้นเป็นวงกว้าง",
  bastion: "ป้อมไททันกางโล่พลังงานรอบตัว",
  abysscoil: "น้ำวนจากห้วงลึก ดูดและบดทุกอย่างรอบตัว",
};
const skillName = (id: FormId): string => ULTIMATE[id] ?? LINE[FORMS[id].line].skill;
const skillIcon = (id: FormId): string => (ULTIMATE[id] ? `ult-${id}` : `skill-${LINE[FORMS[id].line].pic}`);
/** The maps whose line holds the form (Clawkit is on two; SPROUT on none). */
const mapsOf = (id: FormId): Tribe[] => TRIBES.filter((t) => FAMILY[t].includes(id));

const bot = (id: FormId, grade = 0): string =>
  `<span class="bot" title="${FORMS[id].name}" style="background-image:url(${ART}bot-${id}${grade ? `-${GRADES[grade]}` : ""}.webp)"></span>`;
const ROWS = Math.ceil(ITEMS.length / 7);
const item = (i: Item, n: string): string => {
  const k = ITEMS.indexOf(i);
  return `<span class="part"><span class="item" title="${itemName(i)}" style="background-position:${((k % 7) / 6) * 100}% ${(Math.floor(k / 7) / (ROWS - 1)) * 100}%"></span>${esc(itemName(i))}${n}</span>`;
};
const formLink = (id: FormId): string => `<a class="chip" href="forms.html#${id}">${bot(id)}${FORMS[id].name}</a>`;

function page(file: string, title: string, body: string, script = ""): void {
  const nav = [["index.html", "หน้าแรก"], ["forms.html", "ร่างทั้ง 20"], ["effects.html", "Effect โจมตี"]]
    .map(([href, name]) => `<a href="${href}"${href === file ? ' class="on"' : ""}>${name}</a>`).join("");
  writeFileSync(`${out}${file}`, `<!DOCTYPE html>
<html lang="th"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Metal EVO Wiki · ${esc(title)}</title>
<style>
body{margin:0;background:#0d1117;color:#e6edf3;font:16px/1.6 system-ui,"Segoe UI",Tahoma,sans-serif}
main{max-width:1100px;margin:0 auto;padding:16px 24px 48px}
a{color:#79c0ff}h1{margin:.2em 0}h2{margin-top:2em;border-bottom:1px solid #30363d;padding-bottom:.3em}
header{position:sticky;top:0;z-index:5;background:#0d1117ee;border-bottom:1px solid #30363d}
header div{max-width:1100px;margin:0 auto;padding:8px 24px;display:flex;gap:6px;flex-wrap:wrap;align-items:center}
header a{padding:4px 12px;border-radius:6px;text-decoration:none}header a.on{background:#1f6feb;color:#fff}
header b{margin-right:12px}
.lead{color:#9da7b3}
.note{background:#1c2430;border-left:4px solid #d29922;padding:10px 14px;border-radius:6px}
.bot{display:inline-block;width:44px;height:44px;background-size:600% 100%;background-position:0 0;vertical-align:middle}
.chip{display:inline-flex;align-items:center;gap:4px;background:#161b22;border:1px solid #30363d;border-radius:6px;padding:0 8px 0 0;margin:2px;text-decoration:none;color:#e6edf3}
.item{display:inline-block;width:30px;height:30px;background:url(${ART}items.webp);background-size:700% ${ROWS * 100}%;vertical-align:middle}
.part{display:inline-flex;align-items:center;gap:4px;margin-right:10px;white-space:nowrap}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #30363d;padding:4px 8px;text-align:left;vertical-align:middle}th{color:#9da7b3;font-weight:600}
dl{display:grid;grid-template-columns:110px 1fr;gap:4px 12px;margin:.5em 0 0}dt{color:#9da7b3}dd{margin:0}
.effect,.form{background:#161b22;border:1px solid #30363d;border-left:4px solid var(--c);border-radius:10px;padding:16px;margin:16px 0}
.effect{display:flex;gap:20px}
.show{flex:0 0 220px;height:220px;border-radius:8px;background:radial-gradient(circle,#2a3240,#10151c);display:grid;place-items:center}
.fx{background-repeat:no-repeat}
.text{flex:1}h3{margin:0 0 .3em;display:flex;align-items:center;gap:10px;color:var(--c)}
h3 img{width:44px;height:44px}
.users{display:flex;flex-wrap:wrap;gap:4px}
.grades{display:flex;gap:16px;flex-wrap:wrap}.grades figure{margin:0;text-align:center;background:#161b22;border-radius:8px;padding:8px}.grades .bot{width:150px;height:150px}
.cards{display:grid;grid-template-columns:repeat(auto-fill,minmax(250px,1fr));gap:16px}
.card{display:block;background:#161b22;border:1px solid #30363d;border-radius:10px;padding:16px;text-decoration:none;color:#e6edf3}
.card b{font-size:1.2em;color:#79c0ff}
.tree td{text-align:center}.tree .chip{flex-direction:column;padding:4px 8px}.tree .bot{width:64px;height:64px}
.form{display:grid;grid-template-columns:minmax(0,560px) 1fr;gap:20px;scroll-margin-top:60px}
.form h2{grid-column:1/-1;margin:0;border:0;display:flex;align-items:center;gap:12px;color:var(--c)}
.form h2 small{color:#9da7b3;font-weight:400;font-size:.6em}
.stage canvas{width:100%;aspect-ratio:2/1;border-radius:8px;background:radial-gradient(ellipse at 50% 85%,#2c3646,#0f141b 70%);display:block}
.stage .ctl{display:flex;gap:6px;flex-wrap:wrap;margin-top:8px}
.stage button{background:#21262d;color:#e6edf3;border:1px solid #30363d;border-radius:6px;padding:4px 10px;cursor:pointer;font:inherit}
.stage button.on{background:#1f6feb;border-color:#1f6feb}
.stats{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;margin:8px 0}
.stats div{background:#0d1117;border-radius:6px;padding:4px 8px}.stats small{display:block;color:#9da7b3}
@media (max-width:800px){.effect{flex-direction:column}.show{flex-basis:auto;width:100%}.form{grid-template-columns:1fr}}
</style></head><body>
<header><div><b>Metal EVO Wiki</b>${nav}<a href="../play/">▶ เล่นเกม</a><a href="../">ant-kingdom</a></div></header>
<main>
${body}
<p class="lead">สร้างจากข้อมูลของเกมด้วย <code>npm run evo-wiki</code> · ภาพจากงานศิลป์ของเจ้าของเกม</p>
</main>${script}</body></html>
`);
}

// ---------- effects.html ----------
const sprite = (file: string, e: { frames: number; columns: number }, ms: number, size: number): string =>
  `<div class="fx" style="width:${size}px;height:${size}px;background-image:url(${ART}${file}.webp);background-size:${e.columns * 100}% ${Math.ceil(e.frames / e.columns) * 100}%" data-frames="${e.frames}" data-cols="${e.columns}" data-ms="${Math.round(ms)}"></div>`;

function effectCard(key: string, title: string, icon: string, what: string, users: FormId[]): string {
  const e = EFFECTS[key]!;
  const ms = frameMs(e, { ...profile(users[0]!), speed: 1 });
  return `<article class="effect" style="--c:${e.color}">
  <div class="show">${sprite(`fx-${key}`, e, ms, 220)}</div>
  <div class="text">
    <h3><img src="${ART}icon-${icon}.webp" alt=""> ${esc(title)}</h3>
    <p>${esc(what)}</p>
    <dl>
      <dt>ในสนาม</dt><dd>${where(FORMS[users[0]!].line, e.attach)}${e.directional ? " · หันตามทิศที่หุ่นหัน" : ""}</dd>
      <dt>ใน battle</dt><dd>${e.attach === "caster" ? "ที่หุ่นของเรา" : "ที่มดฝั่งตรงข้าม"}</dd>
      <dt>ภาพ</dt><dd>${e.frames} เฟรม · เฟรมกระทบคือเฟรมที่ ${e.impactFrame + 1} · ยาวราว ${((ms * e.frames) / 1000).toFixed(2)} วินาทีในเกม</dd>
      <dt>ร่างที่ใช้</dt><dd class="users">${users.map(formLink).join("")}</dd>
    </dl>
  </div>
</article>`;
}
const lineCards = LINES.map((l) => {
  const users = ids.filter((id) => FORMS[id].line === l && !ULTIMATE[id]);
  const maps = TRIBES.filter((t) => TRIBE[t].line === l).map((t) => `${TRIBE[t].name} (ธาตุ${ELEMENT[t]})`);
  return effectCard(`skill-${LINE[l].pic}`, `${LINE[l].skill} · สาย ${LINE[l].name}`, `skill-${LINE[l].pic}`, `${LINE[l].what}${maps.length ? ` · สายของด่าน ${maps.join(", ")}` : " · ร่างเริ่มต้น"}`, users);
}).join("\n");
const ultCards = ids.filter((id) => ULTIMATE[id]).map((id) => {
  const l = FORMS[id].line;
  return effectCard(`ult-${id}`, `${ULTIMATE[id]} · ท่าไม้ตายของ ${FORMS[id].name}`, `ult-${id}`, `${ULT_LOOK[id] ?? ""} · ผลในกติกาเหมือน ${LINE[l].skill} (${LINE[l].what})`, [id]);
}).join("\n");
const fxRows = ids.map((id) => {
  const p = profile(id);
  return `<tr><td>${formLink(id)}</td><td>T${FORMS[id].tier}</td><td>${skillName(id)}</td><td>${p.scale}×</td><td>${p.repeat}${p.repeat > 1 ? ` (ห่าง ${p.staggerMs} ms)` : ""}</td><td>${p.shakePx} px</td></tr>`;
}).join("\n");
const gradeRows = RARITY.map((r, g) => `<tr><td>${GRADE_NAME[g]}</td><td>${r.fxScale}×</td><td>+${r.extraParticles}</td><td>${r.shakeMultiplier}×</td></tr>`).join("\n");

const flipbook = `<script>
for (const el of document.querySelectorAll(".fx")) {
  const n = +el.dataset.frames, cols = +el.dataset.cols, rows = Math.ceil(n / cols);
  let i = 0;
  const step = () => {
    const c = i % cols, r = Math.floor(i / cols);
    el.style.backgroundPosition = (cols > 1 ? c / (cols - 1) * 100 : 0) + "% " + (rows > 1 ? r / (rows - 1) * 100 : 0) + "%";
    el.style.opacity = i < n ? "1" : "0";
    i = (i + 1) % (n + 4); // a short rest after each play
  };
  step(); setInterval(step, +el.dataset.ms);
}
</script>`;

// ---------- forms.html ----------
/** Everything the stage needs to play a form: its effect, timings and target ant. */
const STAGE = Object.fromEntries(ids.map((id) => {
  const p = profile(id);
  const e = EFFECTS[p.effect]!;
  const ant = mapsOf(id)[0] ?? "ember";
  return [id, {
    tier: FORMS[id].tier, top: topGrade(id), fx: `fx-${p.effect}`, frames: e.frames, cols: e.columns, impact: e.impactFrame,
    ms: Math.round(frameMs(e, p)), anchor: e.anchor, attach: e.attach, dir: e.directional, color: e.color,
    scale: p.scale * (e.frames > 6 ? 1.25 : 1), repeat: p.repeat, stagger: p.staggerMs, shake: p.shakePx, ant: `ant-${ant}-worker`,
  }];
}));

function formCard(id: FormId): string {
  const f = FORMS[id];
  const s = stats(id);
  const p = profile(id);
  const color = EFFECTS[p.effect]!.color;
  const maps = mapsOf(id);
  const next = ids.filter((x) => FORMS[x].recipes.some((r) => r.from === id));
  const recipes = f.recipes.map((r) =>
    `<tr><td>${formLink(r.from)}${r.cross ? "<br><small>ข้ามสาย · Seed มากขึ้น</small>" : ""}</td><td>${item(r.seed, ` ×${r.seeds}`)}${r.parts.map((n) => item(n.item, n.fragments > 1 ? ` (${n.fragments} เศษ)` : "")).join("")}</td></tr>`).join("");
  const top = topGrade(id);
  return `<article class="form" id="${id}" style="--c:${color}">
<h2>${bot(id)} ${f.name} <small>Tier ${f.tier} · ${tierName(f.tier)} · สาย ${LINE[f.line].name}${maps.length ? ` · ด่าน ${maps.map((t) => `${TRIBE[t].name} ${TRIBE[t].place}`).join(" / ")}` : ""}</small></h2>
<div class="stage" data-id="${id}">
  <canvas width="640" height="320"></canvas>
  <div class="ctl">${GRADE_NAME.slice(0, top + 1).map((g, i) => `<button data-grade="${i}"${i ? "" : ' class="on"'}>${g}</button>`).join("")}<button data-pause>⏸ หยุด</button></div>
</div>
<div>
  <h3><img src="${ART}icon-${skillIcon(id)}.webp" alt=""> ${esc(skillName(id))}${ULTIMATE[id] ? " <small>(ท่าไม้ตาย)</small>" : ""}</h3>
  <p>${esc(ULTIMATE[id] ? `${ULT_LOOK[id] ?? ""} · ผลเหมือน ${LINE[f.line].skill}: ${LINE[f.line].what}` : LINE[f.line].what)}</p>
  <div class="stats">
    <div><small>HP</small>${s.hp}</div><div><small>ดาเมจต่อครั้ง</small>${Math.round(s.damage)}</div><div><small>ตีทุก</small>${s.every} วินาที</div>
    <div><small>ความเร็ว</small>${s.speed} px/วิ</div><div><small>ระยะตี</small>${s.reach} px</div><div><small>สกิลทุก</small>${s.skill} วินาที</div>
  </div>
  <dl>
    <dt>ตีปกติ</dt><dd>${esc(LINE[f.line].hit)}</dd>
    <dt>effect</dt><dd>ขนาด ${p.scale}× · ${p.repeat} ครั้ง · จอสั่น ${p.shakePx} px · <a href="effects.html">ดู effect ทั้งหมด</a></dd>
    <dt>เกรด</dt><dd>${top ? `ถึง ${GRADE_NAME[top]} · เพดาน Tune-up ${TUNE_CAP[top]} ต่อค่า` : "Normal เท่านั้น"}${f.tier === 1 ? " · Tune-up ไม่ได้" : ""}</dd>
    ${maps.length ? `<dt>ฟาร์มของ</dt><dd>ด่าน ${maps.map((t) => TRIBE[t].name).join(" หรือ ")} ระดับ ${f.tier - 1} ให้ชิ้นส่วนของร่างนี้</dd>` : ""}
    <dt>วิวัฒน์ต่อเป็น</dt><dd>${next.length ? next.map(formLink).join("") : "ร่างสุดท้ายของสาย"}</dd>
  </dl>
  ${recipes ? `<table><thead><tr><th>วิวัฒน์จาก</th><th>สูตร (Seed + ชิ้นส่วนอย่างละ 1)</th></tr></thead><tbody>${recipes}</tbody></table>` : "<p class=\"lead\">ร่างเริ่มต้นของทุกคน</p>"}
</div>
</article>`;
}

const stageScript = `<script>
const ART = ${JSON.stringify(ART)}, DATA = ${JSON.stringify(STAGE)}, RARITY = ${JSON.stringify(RARITY)}, GRADES = ${JSON.stringify(GRADES)};
const imgs = {};
const img = (n) => imgs[n] ??= Object.assign(new Image(), { src: ART + n + ".webp" });
// The V9 sheets: six 256 px cells looking left (idle, walk A, walk B, attack, damaged, die).
function cell(g, sheet, k, x, feet, size, right) {
  const im = img(sheet); if (!im.complete || !im.naturalWidth) return;
  const c = im.naturalWidth / 6;
  g.save(); g.translate(x, feet); if (right) g.scale(-1, 1);
  g.drawImage(im, k * c, 0, c, c, -size / 2, -size * 0.97, size, size); g.restore();
}
class Stage {
  constructor(el) {
    this.d = DATA[el.dataset.id]; this.g = el.querySelector("canvas").getContext("2d");
    this.grade = 0; this.t0 = 0; this.paused = false; this.bits = [];
    for (const b of el.querySelectorAll("[data-grade]")) b.onclick = () => {
      this.grade = +b.dataset.grade; this.t0 = performance.now();
      for (const o of el.querySelectorAll("[data-grade]")) o.classList.toggle("on", o === b);
    };
    const p = el.querySelector("[data-pause]");
    p.onclick = () => { this.paused = !this.paused; p.textContent = this.paused ? "▶ เล่น" : "⏸ หยุด"; if (!this.paused) this.t0 = performance.now(); };
    img(this.d.fx); img(this.d.ant); img("fx-aura");
    for (let i = 0; i <= this.d.top; i++) img(this.sheet(i));
  }
  sheet(g = this.grade) { return "bot-" + this.id() + (g ? "-" + GRADES[g] : ""); }
  id() { return this.g.canvas.closest(".stage").dataset.id; }
  draw(now) {
    if (this.paused) return;
    const d = this.d, g = this.g, r = RARITY[this.grade];
    const W = 640, feet = 288, size = (168 + d.tier * 8) * 0.9, hx = 165, ax = 470;
    const start = 900, fxLen = d.frames * d.ms + (d.repeat - 1) * d.stagger, hit = start + d.impact * d.ms;
    const loop = start + fxLen + 900;
    if (!this.t0) this.t0 = now;
    const t = (now - this.t0) % loop;
    // the robot: idle, two steps, then the attack pose while the effect plays
    const frame = t < 300 ? 0 : t < start ? (Math.floor(t / 150) % 2 ? 2 : 1) : t < start + fxLen + 150 ? 3 : 0;
    const lunge = frame === 3 ? Math.min(1, (t - start) / 80) * 18 : 0;
    // a hit shakes the stage and makes the ant flinch
    const since = t - hit, shook = since >= 0 && since < 220;
    const amp = shook ? (4 + 2.4 * d.shake) * r.shakeMultiplier * 0.5 * (1 - since / 220) : 0;
    if (shook && since < 20 && this.bits.length < 200) for (let i = 0; i < 6 + r.extraParticles * 3; i++) {
      const a = Math.random() * 6.28, v = 60 + Math.random() * 180;
      const at = d.attach === "caster" ? [hx + 40, feet - size * 0.45] : [ax, feet - 60];
      this.bits.push({ x: at[0], y: at[1], vx: Math.cos(a) * v, vy: Math.sin(a) * v - 60, life: 1, c: [d.color, "#fff6d8", "#ffd94a"][i % 3] });
    }
    g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, W, 320);
    g.translate((Math.random() - 0.5) * amp, (Math.random() - 0.5) * amp);
    for (const [x, w] of [[hx, 70], [ax, 56]]) { g.fillStyle = "#00000055"; g.beginPath(); g.ellipse(x, feet, w, 14, 0, 0, 6.29); g.fill(); }
    if (this.grade === 3) { const im = img("fx-aura"); if (im.complete) { const s = size * (1.08 + 0.03 * Math.sin(now / 380)); g.globalAlpha = 0.85; g.drawImage(im, hx - s / 2, feet + 8 - s * 0.9, s, s); g.globalAlpha = 1; } }
    cell(g, this.sheet(), frame, hx + lunge, feet, size, true);
    const flinch = since >= 0 && since < 320;
    cell(g, d.ant, flinch ? 4 : Math.floor(now / 400) % 2 ? 0 : 0, ax + (flinch ? 10 : 0), feet, 150, false);
    // the effect, in the same place the game draws it: on the robot, or on the ant
    const fx = img(d.fx);
    if (fx.complete && fx.naturalWidth) for (let i = 0; i < d.repeat; i++) {
      const k = Math.floor((t - start - i * d.stagger) / d.ms);
      if (k < 0 || k >= d.frames) continue;
      const s = 280 * 0.9 * d.scale * r.fxScale, c = fx.naturalWidth / d.cols, jit = i ? (i % 2 ? 1 : -1) * 30 * Math.ceil(i / 2) : 0;
      const [x, y] = d.attach === "caster" ? [hx + lunge, feet - size * 0.45] : d.attach === "ground-target" ? [ax, feet] : [ax, feet - 70];
      g.save(); g.translate(x + jit, y - (i ? 16 : 0)); if (d.dir) g.scale(-1, 1);
      g.drawImage(fx, (k % d.cols) * c, Math.floor(k / d.cols) * c, c, c, -s * d.anchor[0], -s * d.anchor[1], s, s); g.restore();
    }
    this.bits = this.bits.filter((b) => (b.life -= 0.025) > 0);
    for (const b of this.bits) { b.x += b.vx / 60; b.y += b.vy / 60; b.vy += 5; g.globalAlpha = b.life; g.fillStyle = b.c; g.fillRect(b.x - 2, b.y - 2, 4, 4); }
    g.globalAlpha = 1;
  }
}
const stages = [...document.querySelectorAll(".stage")].map((el) => new Stage(el));
const seen = new Set();
const io = new IntersectionObserver((es) => { for (const e of es) e.isIntersecting ? seen.add(e.target) : seen.delete(e.target); });
for (const s of stages) { s.el = s.g.canvas; io.observe(s.el); }
(function frame(now) { for (const s of stages) if (seen.has(s.el)) s.draw(now); requestAnimationFrame(frame); })(performance.now());
</script>`;

// ---------- index.html ----------
const tree = TRIBES.map((t) => `<tr><th>${TRIBE[t].name}<br><small>${TRIBE[t].place} · ธาตุ${ELEMENT[t]}</small></th><td>${formLink("sprout")}</td>${FAMILY[t].map((id) => `<td>${formLink(id)}</td>`).join("")}</tr>`).join("\n");

mkdirSync(out, { recursive: true });
page("index.html", "หน้าแรก", `<h1>Metal EVO Wiki</h1>
<p class="lead">เกมหุ่นยนต์วิวัฒนาการ: ล้มมด เก็บชิ้นส่วน แล้วแปลงร่างหุ่นของคุณ ข้อมูลทุกหน้าสร้างจากตัวเกมโดยตรง</p>
<div class="cards">
<a class="card" href="forms.html"><b>ร่างทั้ง 20</b><p>ทุกร่างโจมตีให้ดูพร้อม effect สกิล ค่าพลัง สูตรวิวัฒน์ และเกรด</p></a>
<a class="card" href="effects.html"><b>Effect โจมตี</b><p>สกิล 6 สาย และท่าไม้ตาย 5 ร่าง ตกที่ไหน ยาวเท่าไร ร่างไหนใช้</p></a>
<a class="card" href="../play/"><b>▶ เล่นเกม</b><p>เล่นใน browser ได้ทั้งคอมและมือถือ (แนวนอน)</p></a>
</div>
<h2>ต้นไม้วิวัฒนาการ</h2>
<p>ทุกคนเริ่มจาก SPROUT แต่ละด่านมีสายของตัวเอง Tier 2 ถึง 5 · CLAWKIT ไปได้ทั้งสาย EMBER และ GALE · ข้ามสายได้ตอนขึ้น Tier 4 (ใช้ Seed มากขึ้น)</p>
<table class="tree"><thead><tr><th>ด่าน</th><th>T1</th><th>T2</th><th>T3</th><th>T4</th><th>T5</th></tr></thead><tbody>
${tree}
</tbody></table>`);

page("forms.html", "ร่างทั้ง 20", `<h1>ร่างทั้ง 20</h1>
<p class="lead">แต่ละร่างเดินเข้าไปโจมตีมดงานของด่านตัวเองด้วยสกิล effect ตกที่เดียวกับใน battle ของเกม กดปุ่มเกรดเพื่อดูชุดคอสเพลย์ (effect ใหญ่ขึ้นตามเกรด เกรด God มีออร่า)</p>
<p>${ids.map(formLink).join("")}</p>
${ids.map(formCard).join("\n")}`, stageScript);

page("effects.html", "Effect โจมตี", `<h1>Effect โจมตี</h1>
<p class="lead">ทุกร่างมีสกิล 1 ท่า (ปุ่ม Space ในสนาม หรือ SKILL ใน battle) ร่าง tier 5 แต่ละร่างมีท่าไม้ตายของตัวเอง ภาพเล่นด้วยความเร็วเดียวกับในเกม</p>
<p class="note">Effect เป็นภาพอย่างเดียว ดาเมจ ระยะ และจังหวะโดนมาจากกติกาของเกม ใน battle เฟรมกระทบตรงกับจังหวะที่ดาเมจเข้า</p>
<h2>สกิล 6 สาย</h2>
${lineCards}
<h2>ท่าไม้ตาย tier 5</h2>
${ultCards}
<h2>ขนาดและแรงสั่นของแต่ละร่าง</h2>
<table><thead><tr><th>ร่าง</th><th>Tier</th><th>สกิล</th><th>ขนาด</th><th>จำนวนครั้ง</th><th>จอสั่น</th></tr></thead><tbody>
${fxRows}
</tbody></table>
<h2>เกรด (Set Cosplay)</h2>
<p>เกรดที่สวมอยู่ทำให้ effect ใหญ่ขึ้น มีประกายเพิ่ม และจอสั่นแรงขึ้น เกรด God มีออร่ารอบตัวด้วย</p>
<div class="grades">${[0, 1, 2, 3].map((g) => `<figure>${bot("ramclaw", g)}<figcaption>RAMCLAW ${GRADE_NAME[g]}</figcaption></figure>`).join("")}</div>
<table><thead><tr><th>เกรด</th><th>ขนาด effect</th><th>ประกายเพิ่ม</th><th>แรงสั่น</th></tr></thead><tbody>
${gradeRows}
</tbody></table>`, flipbook);

console.log(`docs/wiki: index.html, forms.html (${ids.length} forms), effects.html (${LINES.length} skills, ${Object.keys(ULTIMATE).length} ultimates)`);
