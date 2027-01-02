/**
 * The Metal EVO wiki on GitHub Pages, written from the game's own data (forms, recipes, skill text, config/fx.json),
 * so it says what the game does:
 *   docs/wiki/index.html    the start page
 *   docs/wiki/forms.html    all 20 forms, each attacking with its own skill effect
 *   docs/wiki/ants.html     the ants of all five maps: worker, carrier, soldier, queen
 *   docs/wiki/items.html    seeds, evolution parts and utility items
 *   docs/wiki/effects.html  every skill and ultimate effect
 *   docs/wiki/robots.html   the 50 new robots of Metal EVO: Tactics (ADR 0034), sheet by sheet; pictures from robots_art.py
 * Pictures come from docs/play/evo/, so run `npm run evo-site` first when the art changes.
 *   npm run evo-wiki
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import utilityPlan from "./config/utility.json";
import { FAMILY, FORMS, GRADE_NAME, GRADES, ITEMS, TRIBE, TRIBES, TUNE, TUNE_CAP, dropLevel, edge, whereFrom, itemId, itemName, levelPower, stats, table, tierName, topGrade, type FormId, type Item, type Line, type Tribe } from "./data.ts";
import { KINDS, RULES, TACTICS } from "./field.ts";
import { DANGER, MUTANT_CLASS, MUTANT_FRAME_MS, MUTANT_PIVOT, MUTANTS, attackName, mutantBattle, mutantLoot } from "./mutant.ts";
import { EFFECTS, GOD, RARITY, frameMs, profile } from "./fx.ts";
import { PACK, ROBOT_GRADE_NAME, ROBOTS, ROLES } from "./robots.ts";
import { ELEMENT, KIND, LINE, TACTIC, ULTIMATE } from "./text.ts";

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
  const nav = [["index.html", "หน้าแรก"], ["forms.html", "ร่างทั้ง 20"], ["ants.html", "มดทุกตัว"], ["mutants.html", "มดกลายพันธุ์"], ["items.html", "ไอเทม"], ["effects.html", "Effect โจมตี"], ["robots.html", "ตัวละครใหม่"]]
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
.tribe{scroll-margin-top:60px}.tribe h2{color:var(--c)}.tribe h2 small{color:#9da7b3;font-weight:400;font-size:.6em}
.ants{display:grid;grid-template-columns:repeat(auto-fill,minmax(500px,1fr));gap:12px}
.ant{display:flex;gap:14px;background:#161b22;border:1px solid #30363d;border-top:3px solid var(--c);border-radius:10px;padding:12px}
.ant h3{color:var(--c)}.ant p{margin:.2em 0 .5em;color:#c9d1d9}.ant table{font-size:.9em;margin-bottom:6px}.ant th,.ant td{white-space:nowrap;padding:3px 6px}
.antstage{flex:0 0 auto;text-align:center}.antstage canvas{display:block;border-radius:8px;background:radial-gradient(ellipse at 50% 85%,#2c3646,#0f141b 70%);width:180px}
.antstage .pose{color:#9da7b3}
.godrow{display:flex;gap:18px;flex-wrap:wrap}.godform{margin:14px 0;padding:10px 14px;border:1px solid #ffd94a55;border-radius:10px;background:#ffd94a0c}.godform h4{margin:0 0 8px;color:#ffd94a}.godform .godrow{gap:10px}.godform .godrow figure{width:118px}.godrow figure{margin:0;width:220px;text-align:center}.godrow .fxbox{width:max-content;margin:auto;background:#0b1018;border-radius:10px}
.mutants td{text-align:center;vertical-align:top}.mutsrc{color:#ff4d6d;white-space:nowrap}.mstrike{border-radius:10px;display:block;margin:auto}.mutants .mstrike{margin-bottom:4px}.mcard{border-left:4px solid var(--c);padding:4px 0 8px 16px;margin:22px 0}.mrow{display:grid;grid-template-columns:300px 1fr 230px;gap:18px;align-items:start}@media(max-width:900px){.mrow{grid-template-columns:1fr}}.mstats{display:grid;grid-template-columns:auto 1fr;gap:4px 14px;margin:8px 0}.mstats dt{color:#9da7b3}.mstats dd{margin:0}.steps li{margin:4px 0}.shots{display:flex;gap:12px;flex-wrap:wrap}.shots figure{margin:0;flex:1;min-width:260px}.shots img{width:100%;border-radius:8px}.shots figcaption{color:#9da7b3;font-size:13px}.mutants .antstage canvas{width:150px;margin:auto}
.items td .item{width:36px;height:36px}
.utils{display:grid;grid-template-columns:repeat(auto-fill,minmax(330px,1fr));gap:12px}
.util{background:#161b22;border:1px solid #30363d;border-top:3px solid #3fb950;border-radius:10px;padding:12px}
.util.later{border-top-color:#6e7681;opacity:.8}.util h3{color:#e6edf3;flex-wrap:wrap}.util h3 .item{width:40px;height:40px}
.util p{margin:.2em 0}.tag{font-size:.65em;padding:1px 8px;border-radius:10px;background:#30363d;color:#c9d1d9;font-weight:400}.tag.on{background:#238636;color:#fff}
@media (max-width:800px){.ant{flex-direction:column}.ants{grid-template-columns:1fr}}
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
const sprite = (file: string, e: { frames: number; columns: number; loop?: boolean }, ms: number, size: number): string =>
  `<div class="fx" style="width:${size}px;height:${size}px;background-image:url(${ART}${file}.webp);background-size:${e.columns * 100}% ${Math.ceil(e.frames / e.columns) * 100}%" data-frames="${e.frames}" data-cols="${e.columns}" data-ms="${Math.round(ms)}"${e.loop ? " data-loop" : ""}></div>`;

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
const godWhere: Record<string, string> = { "caster-forward": "ด้านหน้าหุ่น ตามทิศที่ฟัน", "ground-target": "ที่พื้นตรงจุดที่โดน", target: "ที่มดที่โดน", caster: "ที่ตัวหุ่น", "ground-caster": "วงที่พื้นรอบเท้า วนตลอด" };
const godCards = Object.entries(GOD).map(([id, gfx]) => {
  const cell = (key: string, what: string): string => {
    const e = EFFECTS[key]!;
    const ms = key === gfx.ultimate ? frameMs(e, { ...profile(id as FormId), speed: 1 }) : 1000 / e.fps;
    return `<figure><div class="fxbox">${sprite(`fx-${key}`, e, ms, 200)}</div><figcaption><b>${esc(e.name ?? key)}</b><br><small>${what} · ${godWhere[e.attach] ?? e.attach} · ${e.frames} เฟรม${e.loop ? "" : ` · ยาว ${((ms * e.frames) / 1000).toFixed(2)} วินาที`}</small></figcaption></figure>`;
  };
  return `<article class="godfx" id="god-${id}"><h3>${formLink(id as FormId)} <small>God</small></h3><div class="godrow">${cell(gfx.attack, "โจมตีปกติ")}${cell(gfx.ultimate, "ท่าไม้ตาย (แทนของเดิม)")}${cell(gfx.aura, "ออร่า")}</div></article>`;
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
    i = (i + 1) % (n + ("loop" in el.dataset ? 0 : 4)); // a short rest after each play, unless it loops (auras)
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
    god: GOD[id] ? (() => {
      const u = EFFECTS[GOD[id]!.ultimate]!, a = EFFECTS[GOD[id]!.aura]!;
      return { fx: `fx-${GOD[id]!.ultimate}`, frames: u.frames, cols: u.columns, impact: u.impactFrame, ms: Math.round(frameMs(u, { ...p, speed: 1 })), anchor: u.anchor, attach: u.attach, scale: u.scale, dir: u.directional,
        aura: `fx-${GOD[id]!.aura}`, auraFrames: a.frames, auraMs: Math.round(1000 / a.fps), auraScale: a.scale,
        atk: (() => { const k = EFFECTS[GOD[id]!.attack]!; return { fx: `fx-${GOD[id]!.attack}`, frames: k.frames, impact: k.impactFrame, ms: Math.round(1000 / k.fps), anchor: k.anchor, attach: k.attach, scale: k.scale, dir: k.directional }; })() };
    })() : null,
  }];
}));

/** Tier 5 forms: the God pack's three effects, playing, with names and where they go. */
function godBlock(id: FormId): string {
  const gfx = GOD[id]!;
  const fig = (key: string, what: string): string => {
    const e = EFFECTS[key]!;
    const ms = key === gfx.ultimate ? frameMs(e, { ...profile(id), speed: 1 }) : 1000 / e.fps;
    return `<figure><div class="fxbox">${sprite(`fx-${key}`, e, ms, 110)}</div><figcaption><b>${esc(e.name ?? key)}</b><br><small>${what}</small></figcaption></figure>`;
  };
  return `<div class="godform"><h4>✦ God Combat FX <small>เมื่อใส่ชุด God · กดปุ่ม God ที่ฉากด้านซ้ายเพื่อดูในฉาก</small></h4>
<div class="godrow">${fig(gfx.attack, "ทุกการโจมตีปกติ")}${fig(gfx.ultimate, "ท่าไม้ตาย (แทนของเดิม)")}${fig(gfx.aura, "วงออร่าที่พื้น")}</div>
<p class="lead">ภาพอย่างเดียว ดาเมจเท่าเดิม · <a href="effects.html#god-${id}">รายละเอียดใน Effect โจมตี</a></p></div>`;
}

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
  ${GOD[id] ? godBlock(id) : ""}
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
    if (this.d.god) { img(this.d.god.fx); img(this.d.god.aura); img(this.d.god.atk.fx); }
    for (let i = 0; i <= this.d.top; i++) img(this.sheet(i));
  }
  sheet(g = this.grade) { return "bot-" + this.id() + (g ? "-" + GRADES[g] : ""); }
  id() { return this.g.canvas.closest(".stage").dataset.id; }
  draw(now) {
    if (this.paused) return;
    // tier 5 in God: the God pack's ultimate, once, at its size against the robot, and its ground aura
    const G = this.grade === 3 && this.d.god;
    const d = G ? { ...this.d, ...G, repeat: 1, color: "#ffd94a" } : this.d, g = this.g, r = G ? { fxScale: 1, extraParticles: 4, shakeMultiplier: 1 } : RARITY[this.grade];
    const W = 640, feet = 288, size = (168 + d.tier * 8) * 0.9, hx = 165, ax = 470;
    // God (tier 5): a basic attack with the God pack's effect first, then the ultimate
    const A = G ? G.atk : null, aStart = 700, aLen = A ? A.frames * A.ms : 0, aHit = aStart + (A ? A.impact * A.ms : 0);
    const start = G ? aStart + aLen + 650 : 900, fxLen = d.frames * d.ms + (d.repeat - 1) * d.stagger, hit = start + d.impact * d.ms;
    const loop = start + fxLen + 900;
    if (!this.t0) this.t0 = now;
    const t = (now - this.t0) % loop;
    // the robot: idle, two steps, then the attack pose while the effect plays
    const attacking = A && t >= aStart && t < aStart + aLen + 100;
    const frame = t < 300 ? 0 : attacking ? 3 : t < start ? (Math.floor(t / 150) % 2 ? 2 : 1) : t < start + fxLen + 150 ? 3 : 0;
    const lunge = frame === 3 ? Math.max(0, Math.min(1, (t - (attacking ? aStart : start)) / 80)) * 18 : 0;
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
    if (G) { const im = img(G.aura); if (im.complete && im.naturalWidth) { const c = im.naturalWidth / 6, k = Math.floor(now / G.auraMs) % G.auraFrames, s = size * G.auraScale; g.drawImage(im, k * c, 0, c, c, hx - s / 2, feet - 4 - s / 2, s, s); } }
    else if (this.grade === 3) { const im = img("fx-aura"); if (im.complete) { const s = size * (1.08 + 0.03 * Math.sin(now / 380)); g.globalAlpha = 0.85; g.drawImage(im, hx - s / 2, feet + 8 - s * 0.9, s, s); g.globalAlpha = 1; } }
    cell(g, this.sheet(), frame, hx + lunge, feet, size, true);
    const aSince = A ? t - aHit : -1;
    const flinch = (since >= 0 && since < 320) || (aSince >= 0 && aSince < 260);
    cell(g, d.ant, flinch ? 4 : Math.floor(now / 400) % 2 ? 0 : 0, ax + (flinch ? 10 : 0), feet, 150, false);
    // God basic attack: in front of the robot (or on the ant's ground), as the game draws it
    if (A) {
      const im = img(A.fx), k = Math.floor((t - aStart) / A.ms);
      if (im.complete && im.naturalWidth && k >= 0 && k < A.frames) {
        const s = 280 * 0.9 * A.scale * 0.9, c = im.naturalWidth / A.frames;
        const [x, y] = A.attach === "ground-target" ? [ax, feet] : [hx + 150, feet - size * 0.4];
        g.save(); g.translate(x, y); if (A.dir) g.scale(-1, 1);
        g.drawImage(im, k * c, 0, c, c, -s * A.anchor[0], -s * A.anchor[1], s, s); g.restore();
      }
    }
    // the effect, in the same place the game draws it: on the robot, or on the ant
    const fx = img(d.fx);
    if (fx.complete && fx.naturalWidth) for (let i = 0; i < d.repeat; i++) {
      const k = Math.floor((t - start - i * d.stagger) / d.ms);
      if (k < 0 || k >= d.frames) continue;
      const s = G ? 280 * 0.9 * d.scale * 0.75 : 280 * 0.9 * d.scale * r.fxScale, c = fx.naturalWidth / d.cols, jit = i ? (i % 2 ? 1 : -1) * 30 * Math.ceil(i / 2) : 0;
      const [x, y] = d.attach === "caster" ? [hx + lunge, G ? feet - 8 : feet - size * 0.45] : d.attach === "ground-target" ? [ax, feet] : [ax, feet - 70];
      g.save(); g.translate(x + jit, y - (i ? 16 : 0)); if (d.dir) g.scale(-1, 1);
      g.drawImage(fx, (k % d.cols) * c, Math.floor(k / d.cols) * c, c, c, -s * d.anchor[0], -s * d.anchor[1], s, s); g.restore();
    }
    // God grade: a golden glow and two rings where the skill lands (the same as draw.ts goldBurst)
    if (this.grade === 3 && !G && since >= 0 && since < 520) {
      const u0 = since / 520, s = 280 * 0.9 * d.scale * r.fxScale, fade = (1 - u0) * (1 - u0);
      const [x, y] = d.attach === "caster" ? [hx + lunge, feet - size * 0.45] : d.attach === "ground-target" ? [ax, feet - s * 0.3] : [ax, feet - 70];
      g.save(); g.globalCompositeOperation = "lighter";
      const rr = s * (0.35 + 0.3 * u0), gl = g.createRadialGradient(x, y, 0, x, y, rr);
      gl.addColorStop(0, "rgba(255,246,200," + 0.9 * fade + ")"); gl.addColorStop(0.4, "rgba(255,205,70," + 0.55 * fade + ")"); gl.addColorStop(1, "rgba(255,170,30,0)");
      g.fillStyle = gl; g.beginPath(); g.arc(x, y, rr, 0, 6.29); g.fill();
      for (const [delay, k, c] of [[0, 0.75, "255,217,74"], [0.18, 0.55, "255,250,225"]]) {
        const u = (u0 - delay) / (1 - delay); if (u <= 0) continue;
        g.strokeStyle = "rgba(" + c + "," + (1 - u) * 0.95 + ")"; g.lineWidth = Math.max(1, s * 0.05 * (1 - u));
        g.beginPath(); g.arc(x, y, s * (0.15 + k * u), 0, 6.29); g.stroke();
      }
      g.restore();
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

// ---------- ants.html ----------
const ON = (phase?: string): boolean => phase !== "P1"; // the game runs utility phase P0 only
const UDROP = (utilityPlan as { drops: { enemy: string; base: Record<string, number>; rolls: { id: string; chance: number; qty: number; phase?: string }[] }[] }).drops;
function coins(enemy: string): string {
  const d = UDROP.find((x) => x.enemy === enemy)!;
  const base = Object.entries(d.base).map(([id, n]) => [itemId(id), n] as const).filter(([i]) => ["gearCoin", "scrap"].includes(i));
  return [...base.map(([i, n]) => item(i, ` ×${n}`)), ...d.rolls.filter((r) => ON(r.phase)).map((r) => item(itemId(r.id), ` ${r.chance}%`))].join("");
}
const POSES = ["ยืน", "เดิน A", "เดิน B", "โจมตี", "โดนตี", "ล้ม"];
const antStage = (sheet: string, big = false): string =>
  `<div class="antstage"><canvas width="${big ? 300 : 240}" height="${big ? 240 : 190}" data-sheet="${sheet}"></canvas><small class="pose"></small></div>`;
const num = (x: number): string => (Math.round(x * 10) / 10).toString();

function tribeSection(t: Tribe): string {
  const T = TRIBE[t];
  const m = T.ants;
  const beats = TRIBES.find((u) => edge(t, u) > 1)!;
  const weak = TRIBES.find((u) => edge(u, t) > 1)!;
  const r = RULES.ants;
  const mods = [["HP", m.hp], ["ความเร็ว", m.speed], ["กัด", m.bite], ["กรด", m.spit]].filter(([, v]) => v !== 1).map(([k, v]) => `${k} ×${v}`).join(" · ") || "ไม่มีจุดเด่น";
  const lv = [1, 2, 3, 4, 5];
  const levels = lv.map((L) => {
    const tb = table(t, L);
    const p = levelPower(L);
    const parts = [tb.seed, tb.signature, tb.heart, tb.weapon, tb.core].filter((x): x is Item => !!x).map((i) => item(i, "")).join("");
    return `<tr><td>${L}</td><td>×${num(p)}</td><td>${Math.round(100 * p)} / ${Math.round(15 * p ** 0.85)}</td><td>${Math.round(170 * p)} / ${Math.round(19 * p ** 0.85)}</td><td>${formLink(tb.form)}</td><td>${parts}</td></tr>`;
  }).join("");
  const card = (sheet: string, title: string, role: string, body: string, big = false): string =>
    `<article class="ant">${antStage(sheet, big)}<div><h3>${title}</h3><p>${role}</p>${body}</div></article>`;
  return `<section class="tribe" id="${t}" style="--c:${T.color}">
<h2>${T.name} <small>${T.place} · ธาตุ${ELEMENT[t]} · สาย ${LINE[T.line].name}</small></h2>
<p>จุดเด่นของมด: <b>${mods}</b> · ชนะทาง ${TRIBE[beats].name} (ธาตุ${ELEMENT[beats]}) · แพ้ทาง ${TRIBE[weak].name} (ธาตุ${ELEMENT[weak]}) <small>(ดาเมจ ×1.3 เมื่อได้เปรียบ ×0.8 เมื่อเสียเปรียบ)</small></p>
<div class="ants">
${card(`ant-${t}-worker`, "มดงาน · Worker", "มาเป็นฝูงในสนาม ทั้งแบบวิ่งเร็วกัดระยะใกล้ และแบบพ่นกรดจากไกล", `<table>
<tr><th></th><th>HP</th><th>ดาเมจ</th><th>ความเร็ว</th><th>ระยะ</th><th>ตีทุก</th></tr>
<tr><td>${esc(KIND.runner)}</td><td>${num(r.runner.hp * m.hp)}</td><td>${num(r.runner.damage * m.bite)}</td><td>${num(r.runner.speed * m.speed)}</td><td>${r.runner.reach}</td><td>${r.runner.every} วิ</td></tr>
<tr><td>${esc(KIND.spitter)}</td><td>${num(r.spitter.hp * m.hp)}</td><td>${num(r.spitter.damage * m.spit)}</td><td>${num(r.spitter.speed * m.speed)}</td><td>${r.spitter.reach}</td><td>${r.spitter.every} วิ</td></tr>
</table><dl><dt>ดรอป</dt><dd>${coins("Worker")}<br>Seed ${RULES.drop.seed * 100}% · เศษ Signature ${RULES.drop.signature * 100}% · เศษ Weapon ${RULES.drop.weapon * 100}% (ระดับ 3 ขึ้นไป)</dd></dl>`)}
${card(`ant-${t}-bonus`, "มดแบก · Carrier", `โผล่มาแบกชิ้นส่วน (ทุกด่านมี 1 ตัวใน wave 2 และอาจมีเพิ่ม ${RULES.carrier.chance * 100}% ต่อฝูง) เห็นผู้เล่นแล้ววิ่งหนี`, `<dl>
<dt>ล้มได้</dt><dd>โดน ${RULES.carrier.hits} ครั้งก็ล้ม ไม่ว่าแรงแค่ไหน</dd>
<dt>วิ่ง</dt><dd>${RULES.carrier.speed} px/วิ แล้วค่อยๆ ช้าลง · มองเห็นในระยะ ${RULES.carrier.sight} px · หนีกลับรังหลัง ${RULES.carrier.stay} วินาที</dd>
<dt>ดรอป</dt><dd>Signature ทั้งชิ้นที่แบกอยู่ ${coins("Bonus")}</dd>
<dt>ระวัง</dt><dd>จับได้แล้วทหารที่คุ้มกันจะซุ่มโจมตี (battle กับ Soldier) · Radar ชี้ตำแหน่งมดแบกได้</dd></dl>`)}
${card(`ant-${t}-soldier`, "ทหาร · Soldier", "ในสนามคือมดตัวใหญ่ที่เดินช้าแต่กัดแรง และเป็นศัตรูใน battle เมื่อจับมดแบกได้", `<table>
<tr><th></th><th>HP</th><th>ดาเมจ</th><th>ความเร็ว</th><th>ตีทุก</th></tr>
<tr><td>${esc(KIND.brute)} (สนาม)</td><td>${num(r.brute.hp * m.hp)}</td><td>${num(r.brute.damage * m.bite)}</td><td>${num(r.brute.speed * m.speed)}</td><td>${r.brute.every} วิ</td></tr>
</table><dl><dt>battle</dt><dd>HP 100 · พลัง 15 (ระดับ 1) · เดาท่าผู้เล่นได้ปานกลาง</dd>
<dt>ดรอป</dt><dd>ในสนาม: ชุดซ่อม ${RULES.kit.chance * 100}% · ชนะ battle: ${coins("Soldier")} · เศษ Weapon 1–3 และ Weapon ทั้งชิ้น 5% (ระดับ 3 ขึ้นไป)</dd></dl>`)}
${card(`ant-${t}-queen`, "ราชินี · Queen", "บอสท้ายด่าน มาหลัง wave 3 เมื่อเก็บของบนพื้นหมดแล้ว", `<dl>
<dt>battle</dt><dd>HP 170 · พลัง 19 (ระดับ 1) · เดาท่าผู้เล่นแม่นที่สุด</dd>
<dt>เรียนรู้</dt><dd>ระหว่างเล่น ราชินีจดว่ามดแบบไหน (${KINDS.map((k) => KIND[k]).join(", ")}) และกลยุทธ์ไหน (${TACTICS.map((k) => TACTIC[k]).join(", ")}) ทำให้คุณเจ็บที่สุด แล้วส่งฝูงต่อไปแบบนั้น · ใน battle มดจำท่าที่คุณชอบกด</dd>
<dt>ดรอป</dt><dd>เฉพาะตอนชนะ: ${coins("Queen")} · Seed ×1 · เศษ Heart 1 (ระดับ 2 ขึ้นไป) · เศษ Legendary Core 5% (ระดับ 4 ขึ้นไป)</dd></dl>`, true)}
</div>
<h3>ตามระดับของด่าน</h3>
<table><thead><tr><th>ระดับ</th><th>มดแรงขึ้น</th><th>Soldier HP / พลัง</th><th>Queen HP / พลัง</th><th>ของสำหรับร่าง</th><th>ชิ้นส่วนที่ดรอป</th></tr></thead><tbody>${levels}</tbody></table>
</section>`;
}

const MUT_ROLE: Record<string, string> = { dark: "เกราะหนา เดินช้า ตีเข้ายากที่สุด", death: "โจมตีแรงที่สุด เคียวคู่ฟันหนัก", mad: "เร็วมาก พุ่งไปมาไม่เป็นทาง (มาตั้งแต่ร่าง tier 3)", berserk: "ยิ่งเจ็บยิ่งแรง พลังโจมตีจาก ×2 ไปถึง ×5" };
const MUT_TIP: Record<string, string> = {
  dark: "ตีเข้าน้อย แต่ตีเราเบา · ไล่ช้าที่สุด เดินหนีพ้นได้ง่าย ถ้าโดนจับให้เตรียมสู้ยาว",
  death: "ตีแรงที่สุด อย่าให้มันอ่านทางได้ · ไล่ด้วยความเร็วพอๆ กับหุ่นช้า หลบเข้าทางโล่งแล้วหนีพ้น",
  mad: "เร็วกว่าหุ่นทุกร่าง หนียาก แต่พุ่งไม่เป็นทาง เบี่ยงหลบตอนมันพุ่ง · ใน battle HP น้อยที่สุด จบเร็ว",
  berserk: "ยิ่ง HP เหลือน้อยยิ่งแรง ช่วงท้ายอันตรายที่สุด · ไล่เร็ว ใช้ Rocket Boost ช่วยหนีได้",
};
const mutantCard = (k: (typeof MUTANTS)[number]): string => {
  const c = MUTANT_CLASS[k];
  const rows = Array.from({ length: 5 }, (_, i) => {
    const b = mutantBattle(k, i + 1);
    return `<tr><td>${i + 1}</td><td>${b.hp}</td><td>${num(b.power)}${b.rage > 1 ? ` → ${num(b.power * b.rage)}` : ""}</td></tr>`;
  }).join("");
  const g = mutantBattle(k, 1).guard;
  return `<article class="mcard" id="${k}" style="--c:${c.color}">
<h2 style="color:${c.color}">${c.label} <small>${esc(c.role)}</small></h2>
<div class="mrow">${antStage(`mutant-ember-${k}`, true)}
<div><p>${esc(MUT_ROLE[k]!)}</p>
<dl class="mstats"><dt>ไล่ด้วยความเร็ว</dt><dd>${Math.round(DANGER.speed * c.spd)} px/วิ${k === "mad" ? " (พุ่งเป็นช่วง)" : ""} · หุ่นเดิน 235–325</dd>
<dt>ไล่นาน</dt><dd>${Math.round(c.seconds * DANGER.time)} วินาที แล้วหายไป</dd>
<dt>เกราะ</dt><dd>${g > 1 ? `ดาเมจที่เราทำ ÷${num(g)}` : "ไม่มี"}</dd>
${k === "mad" ? `<dt>ออกเมื่อ</dt><dd>ใช้ร่าง tier ${DANGER.madTier} ขึ้นไป</dd>` : ""}
<dt>ค่าในชุดภาพ</dt><dd>HP ${c.hp} · ATK ${Array.isArray(c.atk) ? c.atk.join("–") : c.atk} · DEF ${c.def} · SPD ${c.spd}</dd></dl>
<p class="note">${esc(MUT_TIP[k]!)}</p></div>
<table class="mlv"><thead><tr><th>ระดับ</th><th>HP</th><th>พลัง${k === "berserk" ? " (เต็ม → ใกล้ตาย)" : ""}</th></tr></thead><tbody>${rows}</tbody></table></div>
</article>`;
};
/** One row a map: the whole part a beaten mutant of each level leaves (the coins are the same everywhere). */
const mutantPart = (t: Tribe, lv: number): Item => Object.keys(mutantLoot(t, lv).bag).find((x) => x !== "gearCoin") as Item;
const mutantLootRows = (): string => TRIBES.map((t) => `<tr><th style="color:${TRIBE[t].color}">${TRIBE[t].name}</th>${Array.from({ length: 5 }, (_, i) => `<td>${item(mutantPart(t, i + 1), "")}</td>`).join("")}</tr>`).join("");
/** Which maps and levels a mutant leaves this part on. */
const MUT_LOOT = new Map<Item, string[]>();
for (const t of TRIBES) for (let lv = 1; lv <= 5; lv++) {
  const p = mutantPart(t, lv);
  MUT_LOOT.set(p, [...(MUT_LOOT.get(p) ?? []), `${TRIBE[t].name} ระดับ ${lv}`]);
}

function mutantPage(): string {
  const grid = TRIBES.map((t) => `<tr><th style="color:${TRIBE[t].color}">${TRIBE[t].name}<br><small>${TRIBE[t].place}</small></th>${MUTANTS.map((k) => `<td>${antStage(`mutant-${t}-${k}`)}<small>${esc(attackName(t, k))}</small></td>`).join("")}</tr>`).join("");
  const loot = mutantLootRows();
  const shot = (f: string, cap: string): string => `<figure><img src="../Project/results/evo-playtest/shots/${f}.jpg" alt="${esc(cap)}" loading="lazy"><figcaption>${esc(cap)}</figcaption></figure>`;
  return `<h1>⚠ มดกลายพันธุ์ <small>Danger Event</small></h1>
<p class="lead">มดกลายพันธุ์ 4 แบบ × 5 เผ่า โผล่มากลางด่านแล้ววิ่งไล่หุ่น หนีพ้นก็หายไป โดนจับก็ต้องสู้ 1 ต่อ 1 ในฉากที่มืดกว่าราชินี</p>
<p>${MUTANTS.map((k) => `<a class="chip" href="#${k}" style="padding:2px 10px;color:${MUTANT_CLASS[k].color}">${MUTANT_CLASS[k].label}</a>`).join("")}<a class="chip" href="#all" style="padding:2px 10px">ทั้ง 20 ตัว</a><a class="chip" href="#loot" style="padding:2px 10px">ของรางวัล</a></p>
<h2>เกิดอะไรขึ้น</h2>
<ol class="steps">
<li><b>เมื่อไร:</b> ใช้ร่าง tier ${DANGER.minTier} ขึ้นไป แต่ละรอบมีโอกาส ${DANGER.chance * 100}% · ออกใน wave 2 หรือ 3 หลังเริ่ม wave ${DANGER.delay[0]}–${DANGER.delay[1]} วินาที · เป็นมดเผ่าของด่านนั้น</li>
<li><b>ไล่:</b> ขึ้นป้าย ⚠ DANGER มันออกจากประตูที่ไกลจากหุ่นที่สุด แล้ววิ่งตามหาทางมาหาหุ่น · เหนือหัวมีวงนับเวลา ขอบจอมืดลงเมื่อมันเข้าใกล้</li>
<li><b>หนีพ้น:</b> หมดเวลาแล้วมันหายไปเอง · ราชินีมาเมื่อไรมันก็หายไป</li>
<li><b>โดนจับ:</b> เข้า battle 1 ต่อ 1 กติกาเดียวกับทหารและราชินี (ATTACK ชนะ SKILL, SKILL ชนะ GUARD, GUARD ชนะ ATTACK)</li>
<li><b>แพ้:</b> รอบไม่จบ กลับสนามด้วย HP ${DANGER.lostHp * 100}% ของที่เก็บมายังอยู่ครบ</li>
<li><b>ชนะ:</b> ได้ชิ้นส่วนหายาก 1 ชิ้นเต็ม และ Gear Coin ${DANGER.coins} · ไม่ให้ Legendary Core</li>
</ol>
<p class="note">รอบที่ไม่มีมดกลายพันธุ์เล่นเหมือนเดิมทุกอย่าง การสุ่มของ event แยกจากการสุ่มอื่นในเกม · หลังจบ battle หุ่นอยู่ยงคงกระพันสั้นๆ ไม่โดนจับซ้ำทันที</p>
<div class="shots">${shot("danger-field", "ในสนาม: มันไล่หุ่น")}${shot("danger-battle", "battle: ฉากมืดและแถบ HP สีม่วง")}${shot("danger-strike", "ท่าโจมตีของมัน")}</div>
${MUTANTS.map(mutantCard).join("\n")}
<h2 id="all">ทั้ง 20 ตัว และชื่อท่าโจมตี</h2>
<table class="mutants"><thead><tr><th></th>${MUTANTS.map((k) => `<th style="color:${MUTANT_CLASS[k].color}">${MUTANT_CLASS[k].label}</th>`).join("")}</tr></thead><tbody>${grid}</tbody></table>
<h2 id="loot">ของรางวัลเมื่อชนะ</h2>
<p>ชิ้นส่วนเต็ม 1 ชิ้นของด่านและระดับนั้น: Heart ถ้าระดับนั้นมี ไม่มีก็ Weapon ไม่มีก็ Signature · บวก Gear Coin ${DANGER.coins} ทุกครั้ง</p>
<table class="mutants"><thead><tr><th>ด่าน</th>${Array.from({ length: 5 }, (_, i) => `<th>ระดับ ${i + 1}</th>`).join("")}</tr></thead><tbody>${loot}</tbody></table>`;
}

const MUTANT_PIVOT_Y = MUTANT_PIVOT[1];
const antScript = `<script>
const ART = ${JSON.stringify(ART)}, POSES = ${JSON.stringify(POSES)};
// idle, three steps, attack, idle, hurt, idle, fall: 160 ms a beat
const SEQ = [0,0,0,1,2,1,2,1,2,3,3,3,0,0,4,4,0,0,5,5,5,5,5];
// mutants: breathe (0, 1), then strike: wind-up, impact, follow-through, recover
const MSEQ = [0,1,0,1,0,1,2,3,3,4,5,0,1,0,1];
const MPOSE = ["ยืน", "ยืน", "ง้าง", "ปะทะ", "ตามแรง", "กลับท่า"];
const items = [...document.querySelectorAll(".antstage")].map((el) => {
  const c = el.querySelector("canvas"); const im = new Image(); im.src = ART + c.dataset.sheet + ".webp";
  return { el, c, g: c.getContext("2d"), im, label: el.querySelector(".pose"), last: -1 };
});
const seen = new Set();
const io = new IntersectionObserver((es) => { for (const e of es) e.isIntersecting ? seen.add(e.target) : seen.delete(e.target); });
for (const s of items) io.observe(s.c);
(function frame(now) {
  const beat = Math.floor(now / 160) % SEQ.length;
  for (const s of items) {
    const mutant = s.c.dataset.sheet.startsWith("mutant-");
    const k = mutant ? MSEQ[beat % MSEQ.length] : SEQ[beat];
    if (!seen.has(s.c) || !s.im.complete || !s.im.naturalWidth || s.last === beat) continue;
    s.last = beat;
    const { g, c, im } = s, W = c.width, H = c.height, size = H * 1.05, cell = im.naturalWidth / 6;
    const lunge = k === 3 ? -14 : k === 4 ? 8 : 0;
    g.clearRect(0, 0, W, H);
    g.fillStyle = "#00000055"; g.beginPath(); g.ellipse(W / 2, H - 14, W * 0.28, 9, 0, 0, 6.29); g.fill();
    if (mutant) g.drawImage(im, k * cell, 0, cell, cell, W / 2 - size * 0.5, H - 10 - size * ${MUTANT_PIVOT_Y}, size, size);
    else g.drawImage(im, k * cell, 0, cell, cell, W / 2 - size / 2 + lunge, H - 10 - size * 0.97, size, size);
    s.label.textContent = (mutant ? MPOSE : POSES)[k];
  }
  requestAnimationFrame(frame);
})(performance.now());
</script>`;

// ---------- items.html ----------
type PlanItemW = { id: string; name: string; th: string; group: string; mode: string[]; priority: string; effect: string; rule: string; source: string; cost?: Record<string, number>; cap?: number | null };
const UITEMS = (utilityPlan as unknown as { items: PlanItemW[]; pouch: { slots: number; maxTotal: number; maxPerItem: number }; tutorial: Record<string, number> });
const CAT_TH: Record<string, string> = { Signature: "Signature", Heart: "Heart", Weapon: "Weapon", "Legendary Core": "Legendary Core" };
/** Where a category of part comes from, in the game's rules. */
const SOURCE: Record<string, string> = {
  Signature: `มดงาน: เศษ ${RULES.drop.signature * 100}% · มดแบก: ทั้งชิ้น`,
  Heart: "ราชินี: เศษ 1 ชิ้นเมื่อชนะ",
  Weapon: `มดงาน: เศษ ${RULES.drop.weapon * 100}% · ทหาร: เศษ 1–3 และทั้งชิ้น 5% เมื่อชนะ`,
  "Legendary Core": "ราชินี: เศษ 5% เมื่อชนะ",
};
const MODE_TH: Record<string, string> = { field: "สนาม", battle: "battle", lab: "Lab" };
const users = (i: Item): FormId[] => ids.filter((id) => FORMS[id].recipes.some((r) => r.seed === i || r.parts.some((p) => p.item === i)));
const mapsFor = (i: Item): string => {
  const lv = dropLevel(i);
  const maps = whereFrom(i);
  return maps.length ? `${maps.map((t) => TRIBE[t].name).join(" / ")} ระดับ ${lv}` : "—";
};

function partRows(tier: number): string {
  const rows: string[] = [];
  for (const id of ids.filter((x) => FORMS[x].tier === tier)) {
    const r = FORMS[id].recipes.find((x) => !x.cross)!;
    for (const p of r.parts) {
      rows.push(`<tr><td>${item(p.item, "")}</td><td>${CAT_TH[p.category]}</td><td>${p.fragments}</td><td>${users(p.item).map(formLink).join("")}</td><td>${SOURCE[p.category]}${MUT_LOOT.has(p.item) ? ` · <a class="mutsrc" href="#mutant">⚠ มดกลายพันธุ์: ทั้งชิ้น</a>` : ""}</td><td>${mapsFor(p.item)}</td></tr>`);
    }
  }
  return rows.join("\n");
}
const SEEDS = ITEMS.filter((i) => i.endsWith("Seed"));
const seedRows = SEEDS.map((s) => {
  const u = users(s);
  const plain = u.filter((id) => FORMS[id].recipes.some((r) => r.seed === s && !r.cross));
  return `<tr><td>${item(s, "")}</td><td>${plain.map(formLink).join("")}</td><td>${mapsFor(s)}</td></tr>`;
}).join("\n");
const seedCount = [1, 2, 3, 4, 5].slice(1).map((t) => {
  const r = FORMS[ids.find((x) => FORMS[x].tier === t)!].recipes.find((x) => !x.cross)!;
  return `T${t} ใช้ ${r.seeds} เมล็ด`;
}).join(" · ");

const ENEMY_TH: Record<string, string> = { Worker: "มดงาน", Bonus: "มดแบก", Soldier: "ทหาร", Queen: "ราชินี" };
/** Where an item comes from in the game today (phase P0), not in the plan. */
function gameSource(u: PlanItemW): string {
  const out: string[] = [];
  const start = UITEMS.tutorial[u.id];
  if (start) out.push(`เริ่มเกม ×${start}`);
  if (u.cost) out.push("สร้างที่ Workshop");
  if (itemId(u.id) === "gearCoin") out.push(`มดกลายพันธุ์ ×${DANGER.coins}`);
  for (const d of UDROP) {
    const n = d.base[u.id];
    if (n) out.push(`${ENEMY_TH[d.enemy]} ×${n}`);
    for (const r of d.rolls) if (r.id === u.id && ON(r.phase)) out.push(`${ENEMY_TH[d.enemy]} ${r.chance}%`);
  }
  return out.join(" · ");
}
function utilCard(u: PlanItemW): string {
  const inGame = u.priority === "P0";
  const id = itemId(u.id);
  const cost = u.cost ? Object.entries(u.cost).map(([k, n]) => item(itemId(k), ` ×${n}`)).join("") : "";
  return `<article class="util${inGame ? "" : " later"}">
  <h3>${item(id, "")} <small>${esc(u.th)}</small> ${inGame ? '<span class="tag on">ในเกม</span>' : '<span class="tag">ยังไม่มีในเกม (P1)</span>'}</h3>
  <p><b>${esc(u.effect)}</b></p><p class="lead">${esc(u.rule)}</p>
  <dl><dt>ใช้ที่</dt><dd>${u.mode.map((m) => MODE_TH[m] ?? m).join(", ")}</dd>
  ${cost ? `<dt>สร้างที่ Workshop</dt><dd>${cost}</dd>` : ""}
  ${u.group === "active" ? `<dt>ใส่กระเป๋า</dt><dd>ได้ไม่เกิน ${u.cap ?? UITEMS.pouch.maxPerItem} ชิ้น</dd>` : ""}
  <dt>ได้จาก</dt><dd>${inGame ? gameSource(u) : `${esc(u.source)} <small>(ตามแผน)</small>`}</dd></dl>
</article>`;
}
const actives = UITEMS.items.filter((u) => u.group === "active").sort((a, b) => a.priority.localeCompare(b.priority));
const others = UITEMS.items.filter((u) => u.group !== "active").sort((a, b) => a.priority.localeCompare(b.priority));

// ---------- index.html ----------
const tree = TRIBES.map((t) => `<tr><th>${TRIBE[t].name}<br><small>${TRIBE[t].place} · ธาตุ${ELEMENT[t]}</small></th><td>${formLink("sprout")}</td>${FAMILY[t].map((id) => `<td>${formLink(id)}</td>`).join("")}</tr>`).join("\n");

mkdirSync(out, { recursive: true });
page("index.html", "หน้าแรก", `<h1>Metal EVO Wiki</h1>
<p class="lead">เกมหุ่นยนต์วิวัฒนาการ: ล้มมด เก็บชิ้นส่วน แล้วแปลงร่างหุ่นของคุณ ข้อมูลทุกหน้าสร้างจากตัวเกมโดยตรง</p>
<div class="cards">
<a class="card" href="forms.html"><b>ร่างทั้ง 20</b><p>ทุกร่างโจมตีให้ดูพร้อม effect สกิล ค่าพลัง สูตรวิวัฒน์ และเกรด</p></a>
<a class="card" href="ants.html"><b>มดทุกตัว</b><p>มด 5 เผ่า × 4 แบบ ท่าทางเคลื่อนไหว ค่าพลัง ของที่ดรอป และราชินีที่เรียนรู้</p></a>
<a class="card" href="mutants.html"><b>⚠ มดกลายพันธุ์</b><p>Danger Event: มด 20 ตัวที่ไล่จับหุ่น ค่าพลังแต่ละระดับ วิธีรับมือ และของรางวัล</p></a>
<a class="card" href="items.html"><b>ไอเทม</b><p>Seed ชิ้นส่วนวิวัฒน์ทุกชิ้น และ Utility ทั้ง 16 ชนิด ได้จากไหน ใช้กับอะไร</p></a>
<a class="card" href="effects.html"><b>Effect โจมตี</b><p>สกิล 6 สาย และท่าไม้ตาย 5 ร่าง ตกที่ไหน ยาวเท่าไร ร่างไหนใช้</p></a>
<a class="card" href="robots.html"><b>ตัวละครใหม่ (Tactics)</b><p>Spritesheet ของหุ่นใหม่ ${ROBOTS.length} แบบ ทุกเกรด ท่าละ 6 ท่า สำหรับเกมหลักใหม่ที่กำลังพัฒนา ยังไม่อยู่ในเกมที่เล่นได้ตอนนี้</p></a>
<a class="card" href="../play/"><b>▶ เล่นเกม</b><p>เล่นใน browser ได้ทั้งคอมและมือถือ (แนวนอน)</p></a>
</div>
<h2>ต้นไม้วิวัฒนาการ</h2>
<p>ทุกคนเริ่มจาก SPROUT แต่ละด่านมีสายของตัวเอง Tier 2 ถึง 5 · CLAWKIT ไปได้ทั้งสาย EMBER และ GALE · ข้ามสายได้ตอนขึ้น Tier 4 (ใช้ Seed มากขึ้น)</p>
<table class="tree"><thead><tr><th>ด่าน</th><th>T1</th><th>T2</th><th>T3</th><th>T4</th><th>T5</th></tr></thead><tbody>
${tree}
</tbody></table>`);

page("forms.html", "ร่างทั้ง 20", `<h1>ร่างทั้ง 20</h1>
<p class="lead">แต่ละร่างเดินเข้าไปโจมตีมดงานของด่านตัวเองด้วยสกิล effect ตกที่เดียวกับใน battle ของเกม กดปุ่มเกรดเพื่อดูชุดคอสเพลย์ (effect ใหญ่ขึ้นตามเกรด เกรด God มีออร่าและแสงทองตอนกระทบ · ร่าง tier 5 เกรด God ตีปกติด้วย God Combat FX ก่อน แล้วตามด้วยท่าไม้ตายชุด God)</p>
<p>${ids.map(formLink).join("")}</p>
${ids.map(formCard).join("\n")}`, stageScript + flipbook);

page("ants.html", "มดทุกตัว", `<h1>มดทุกตัว</h1>
<p class="lead">แต่ละด่านมีมดเผ่าของตัวเอง 4 แบบ ภาพแสดงท่าทั้ง 6 ท่าที่ใช้ในเกม ค่าในตารางเป็นระดับ 1 และ wave 1 · wave หลังแรงขึ้น และระดับที่สูงขึ้นคูณค่าตามตารางท้ายแต่ละเผ่า</p>
<p>${TRIBES.map((t) => `<a class="chip" href="#${t}" style="padding:2px 10px">${TRIBE[t].name}</a>`).join("")}</p>
<p><a class="chip" href="mutants.html" style="padding:2px 10px;color:#ff4d6d">⚠ มดกลายพันธุ์ (Danger Event) มีหน้าของตัวเอง</a></p>
${TRIBES.map(tribeSection).join("\n")}`, antScript);

page("mutants.html", "มดกลายพันธุ์", mutantPage(), antScript);

page("items.html", "ไอเทม", `<h1>ไอเทม</h1>
<p class="lead">ของมี 3 กลุ่ม: Seed และชิ้นส่วนสำหรับวิวัฒน์ร่าง, Utility ที่ใช้ระหว่างเล่น และวัตถุดิบสำหรับสร้าง Utility · ชิ้นส่วนส่วนใหญ่ดรอปเป็นเศษ เศษครบแล้วประกอบเป็นชิ้นเต็มให้อัตโนมัติ</p>
<p>${["seeds", "t2", "t3", "t4", "t5", "mutant", "utility", "materials"].map((a, i) => `<a class="chip" style="padding:2px 10px${a === "mutant" ? ";color:#ff4d6d" : ""}" href="#${a}">${["Seed", "ชิ้นส่วน T2", "ชิ้นส่วน T3", "ชิ้นส่วน T4", "ชิ้นส่วน T5", "⚠ ของจากมดกลายพันธุ์", "Utility", "วัตถุดิบ"][i]}</a>`).join("")}</p>
<p class="note">สูตรวิวัฒน์ = Seed + ชิ้นส่วนเต็มของร่างนั้นอย่างละ 1 · ผสมสำเร็จ 100% เมื่อของครบ · ชิ้นส่วนของร่างที่มีแล้วใช้ Tune-up ร่างนั้น (เลเวล n ใช้ n ชิ้น + Gear Coin ${TUNE.coins}n) หรือผสมซ้ำเพื่อเลื่อนเกรด</p>
<h2 id="seeds">Seed</h2>
<p>ทุกสูตรใช้ Seed ของสายร่างปลายทาง: ${seedCount} · ทางข้ามสายตอนขึ้น T4 ใช้ Seed ของร่างปลายทางมากขึ้น (จำนวนปกติ + 4) · ได้จากมดงาน ${RULES.drop.seed * 100}% และราชินี 1 เมล็ดทุกครั้งที่ชนะ</p>
<table class="items"><thead><tr><th>Seed</th><th>ใช้วิวัฒน์เป็น</th><th>ด่านที่ดรอปได้ตั้งแต่</th></tr></thead><tbody>${seedRows}</tbody></table>
${[2, 3, 4, 5].map((t) => `<h2 id="t${t}">ชิ้นส่วน Tier ${t}</h2>
<table class="items"><thead><tr><th>ชิ้นส่วน</th><th>ประเภท</th><th>เศษต่อชิ้น</th><th>ใช้กับร่าง</th><th>ได้จาก</th><th>ด่าน</th></tr></thead><tbody>${partRows(t)}</tbody></table>`).join("\n")}
<h2 id="mutant">⚠ ของจากมดกลายพันธุ์</h2>
<p>ชนะมดกลายพันธุ์ใน <a href="mutants.html">Danger Event</a> (ใช้ร่าง tier ${DANGER.minTier} ขึ้นไป โอกาส ${DANGER.chance * 100}% ต่อรอบ) ได้ชิ้นส่วนหายาก <b>1 ชิ้นเต็ม</b> ไม่ต้องสะสมเศษ และ Gear Coin ${DANGER.coins} ทุกครั้ง · ชิ้นที่ได้คือ Heart ของด่านและระดับนั้น ถ้าระดับนั้นไม่มี Heart ได้ Weapon ไม่มีก็ได้ Signature · ไม่ให้ Legendary Core · ในตารางชิ้นส่วนด้านบน ชิ้นที่ได้จากทางนี้มีป้าย <span class="mutsrc">⚠ มดกลายพันธุ์</span></p>
<table class="mutants"><thead><tr><th>ด่าน</th>${Array.from({ length: 5 }, (_, i) => `<th>ระดับ ${i + 1}</th>`).join("")}</tr></thead><tbody>${mutantLootRows()}</tbody></table>
<h2 id="utility">Utility</h2>
<p>จัดใส่กระเป๋าภารกิจที่ Lab ก่อนออกเล่น: ไม่เกิน ${UITEMS.pouch.slots} ชนิด รวม ${UITEMS.pouch.maxTotal} ชิ้น · ของในกระเป๋าเก็บไว้ข้ามรอบ · เริ่มเกมได้ ${Object.entries(UITEMS.tutorial).map(([k, n]) => `${itemName(itemId(k))} ×${n}`).join(" และ ")} · กดใช้ด้วยปุ่ม 4 5 6 หรือแตะไอคอน · ใน battle การใช้ไอเทมนับเป็น 1 เทิร์น</p>
<div class="utils">${actives.map(utilCard).join("")}</div>
<h2 id="materials">วัตถุดิบและของใช้ใน Lab</h2>
<p>Gear Coin ใช้สร้าง Utility และจ่ายค่า Tune-up · Scrap ใช้สร้าง Utility · ดูจำนวนที่มดแต่ละแบบให้ได้ใน <a href="ants.html">มดทุกตัว</a></p>
<div class="utils">${others.map(utilCard).join("")}</div>`);

// ---------- effects.html: mutant strikes ----------
/** A mutant's strike at the game's frame timings, in the dark battle tone. */
const strike = (sheet: string, w: number, h: number): string => `<canvas class="mstrike" width="${w}" height="${h}" data-sheet="${sheet}"></canvas>`;
const STRIKE_TH = ["ยืน", "ยืน", "ง้าง", "ปะทะ", "ตามแรง", "กลับท่า"];
const mutantFx = MUTANTS.map((k) => {
  const c = MUTANT_CLASS[k];
  return `<article class="effect" id="m-${k}" style="--c:${c.color}">
  <div class="show">${strike(`mutant-ember-${k}`, 260, 220)}</div>
  <div class="text">
    <h3 style="color:${c.color}">${c.label} <small>${esc(c.role)}</small></h3>
    <p>${esc(MUT_ROLE[k]!)}</p>
    <dl>
      <dt>ท่าโจมตี</dt><dd>${TRIBES.map((t) => `<span class="chip" style="color:${TRIBE[t].color}">${esc(attackName(t, k))}</span>`).join(" ")}</dd>
      <dt>ใน battle</dt><dd>เล่นท่าฟาดทุกครั้งที่มันเลือก ATTACK หรือ SKILL (ท่า SKILL มีสายฟ้าสีเผ่าพุ่งเข้าหาด้วย) · ตอน GUARD มันยืนหายใจ · ตัวใหญ่ ${c.renderScale}× ของภาพ</dd>
      <dt>ในสนาม</dt><dd>วิ่งไล่ในท่ายืน มีวงแดงกะพริบใต้ตัวและวงนับเวลาเหนือหัว · ไม่มีท่าโจมตีในสนาม จับได้แล้วเข้า battle</dd>
    </dl>
  </div>
</article>`;
}).join("\n");
const mutantGrid = `<table class="mutants"><thead><tr><th></th>${MUTANTS.map((k) => `<th style="color:${MUTANT_CLASS[k].color}">${MUTANT_CLASS[k].label}</th>`).join("")}</tr></thead><tbody>${TRIBES.map((t) => `<tr><th style="color:${TRIBE[t].color}">${TRIBE[t].name}</th>${MUTANTS.map((k) => `<td>${strike(`mutant-${t}-${k}`, 170, 140)}<small>${esc(attackName(t, k))}</small></td>`).join("")}</tr>`).join("")}</tbody></table>`;
const strikeScript = `<script>
{
const ART = ${JSON.stringify(ART)}, MS = ${JSON.stringify(MUTANT_FRAME_MS)}, PIVOT = ${MUTANT_PIVOT[1]}, TH = ${JSON.stringify(STRIKE_TH)};
// idle twice, then the strike frames at the game's timings, then a rest
const SEQ = [0, 1, 0, 1, 2, 3, 4, 5, 0, 1];
const total = SEQ.reduce((a, k) => a + MS[k], 0);
const els = [...document.querySelectorAll(".mstrike")].map((c, i) => ({ c, g: c.getContext("2d"), im: Object.assign(new Image(), { src: ART + c.dataset.sheet + ".webp" }), off: i * 137 }));
const seen = new Set();
const io = new IntersectionObserver((es) => { for (const e of es) e.isIntersecting ? seen.add(e.target) : seen.delete(e.target); });
for (const s of els) io.observe(s.c);
(function frame(now) {
  for (const s of els) {
    if (!seen.has(s.c) || !s.im.complete || !s.im.naturalWidth) continue;
    let t = (now + s.off) % total, i = 0;
    while (t >= MS[SEQ[i]]) { t -= MS[SEQ[i]]; i++; }
    const k = SEQ[i], { g, c, im } = s, W = c.width, H = c.height, size = H * 1.15, cell = im.naturalWidth / 6;
    // the dark battle tone: a dim stage, red at the edges
    g.fillStyle = "#0a0410"; g.fillRect(0, 0, W, H);
    const v = g.createRadialGradient(W / 2, H / 2, H * 0.25, W / 2, H / 2, W * 0.7);
    v.addColorStop(0, "#d0201000"); v.addColorStop(1, "rgba(150,10,40,0.55)"); g.fillStyle = v; g.fillRect(0, 0, W, H);
    g.fillStyle = "#00000088"; g.beginPath(); g.ellipse(W / 2, H - 12, W * 0.3, 8, 0, 0, 6.29); g.fill();
    const shake = k === 3 ? (Math.random() - 0.5) * 6 : 0;
    g.drawImage(im, k * cell, 0, cell, cell, W / 2 - size / 2 + shake, H - 8 - size * PIVOT, size, size);
    if (k === 3) { g.strokeStyle = "rgba(255,240,220," + (1 - t / MS[3]) + ")"; g.lineWidth = 3; g.beginPath(); g.arc(W * 0.22, H * 0.62, 10 + 30 * t / MS[3], 0, 6.29); g.stroke(); }
    g.fillStyle = "#ffffffaa"; g.font = "12px sans-serif"; g.fillText(TH[k], 8, 16);
  }
  requestAnimationFrame(frame);
})(performance.now());
}
</script>`;

page("effects.html", "Effect โจมตี", `<h1>Effect โจมตี</h1>
<p class="lead">ทุกร่างมีสกิล 1 ท่า (ปุ่ม Space ในสนาม หรือ SKILL ใน battle) ร่าง tier 5 แต่ละร่างมีท่าไม้ตายของตัวเอง ภาพเล่นด้วยความเร็วเดียวกับในเกม</p>
<p><a class="chip" href="#god" style="padding:2px 10px">God Combat FX</a><a class="chip" href="#mutant" style="padding:2px 10px;color:#ff4d6d">⚠ มดกลายพันธุ์</a></p>
<p class="note">Effect เป็นภาพอย่างเดียว ดาเมจ ระยะ และจังหวะโดนมาจากกติกาของเกม ใน battle เฟรมกระทบตรงกับจังหวะที่ดาเมจเข้า</p>
<h2>สกิล 6 สาย</h2>
${lineCards}
<h2>ท่าไม้ตาย tier 5</h2>
${ultCards}
<h2 id="god">God Combat FX · ร่าง tier 5 เกรด God</h2>
<p>ร่าง tier 5 ทั้ง 5 ร่างเมื่อสวมชุด God ได้ effect ชุดใหม่: ทุกการโจมตีปกติ (ในสนามและท่า ATTACK ใน battle) มี effect ของตัวเอง ท่าไม้ตายเปลี่ยนเป็นภาพใหม่ และมีวงออร่าที่พื้นรอบเท้าแทนออร่าทองแบบเดิม · ร่าง tier 4 เกรด God ยังใช้ออร่าและแสงทองแบบเดิม</p>
${godCards}
<h2 id="mutant">⚠ มดกลายพันธุ์ · ท่าโจมตี</h2>
<p>มดกลายพันธุ์ไม่มี effect แยก ท่าโจมตีคือภาพ 4 จังหวะของตัวมันเองจากชุดภาพ: ง้าง ${MUTANT_FRAME_MS[2]} ms → ปะทะ ${MUTANT_FRAME_MS[3]} ms → ตามแรง ${MUTANT_FRAME_MS[4]} ms → กลับท่า ${MUTANT_FRAME_MS[5]} ms · ใน battle ฉากมืดลงและขอบจอแดงเต้นเป็นจังหวะ ภาพด้านล่างเล่นด้วยความเร็วเดียวกับในเกม · ค่าพลังและของรางวัลอยู่ในหน้า <a href="mutants.html">มดกลายพันธุ์</a></p>
${mutantFx}
<h3>ทั้ง 20 ตัว</h3>
${mutantGrid}
<h2>ขนาดและแรงสั่นของแต่ละร่าง</h2>
<table><thead><tr><th>ร่าง</th><th>Tier</th><th>สกิล</th><th>ขนาด</th><th>จำนวนครั้ง</th><th>จอสั่น</th></tr></thead><tbody>
${fxRows}
</tbody></table>
<h2>เกรด (Set Cosplay)</h2>
<p>เกรดที่สวมอยู่ทำให้ effect ใหญ่ขึ้น มีประกายเพิ่ม และจอสั่นแรงขึ้น เกรด God มีออร่ารอบตัว และแสงทองกับวงคลื่นทองตรงจุดที่สกิลกระทบ (ร่าง tier 5 ใช้ <a href="#god">God Combat FX</a> แทน) (ดูได้ที่ปุ่ม God ในหน้า <a href="forms.html">ร่างทั้ง 20</a>)</p>
<div class="grades">${[0, 1, 2, 3].map((g) => `<figure>${bot("ramclaw", g)}<figcaption>RAMCLAW ${GRADE_NAME[g]}</figcaption></figure>`).join("")}</div>
<table><thead><tr><th>เกรด</th><th>ขนาด effect</th><th>ประกายเพิ่ม</th><th>แรงสั่น</th></tr></thead><tbody>
${gradeRows}
</tbody></table>`, flipbook + strikeScript);

console.log(`docs/wiki: index.html, forms.html (${ids.length} forms), ants.html (${TRIBES.length * 4} ants), mutants.html (${TRIBES.length * MUTANTS.length} mutants), items.html (${ITEMS.length} items), effects.html (${LINES.length} skills, ${Object.keys(ULTIMATE).length} ultimates, ${Object.keys(GOD).length} God sets, ${MUTANTS.length} mutant strikes)`);

// ---------- robots.html: the new robots of Metal EVO: Tactics ----------
const RPOSE: Record<string, string> = { Idle: "ยืน", "Move-A": "เดิน A", "Move-B": "เดิน B", Attack: "โจมตี", Damaged: "โดนตี", Die: "ล้ม" };
const poseName = (p: string): string => { if (!RPOSE[p]) throw new Error(`unknown pose ${p}`); return RPOSE[p]; };
const sheets = ROBOTS.reduce((n, r) => n + r.grades.length, 0);
const gods = ROBOTS.filter((r) => r.grades.includes("god"));

function robotCard({ id, grades }: (typeof ROBOTS)[number]): string {
  const r = ROLES[id];
  return `<article class="robot" id="r${id}" data-id="${id}"${r ? " data-first" : ""}${grades.includes("god") ? " data-god" : ""}>
  <h2>${id}${r ? ` ${r.role}` : ""} <small>${r ? "รุ่นแรก" : "ยังไม่กำหนดบทบาท"}</small></h2>
  <div class="rtop"><div class="rstage"><canvas width="256" height="256" role="img" aria-label="หุ่น ${id} เคลื่อนไหว"></canvas><small class="pose"></small></div>
  <div><div class="ctl">${grades.map((g) => `<button type="button" data-grade="${g}"${g === "normal" ? ' class="on"' : ""}>${ROBOT_GRADE_NAME[g]}</button>`).join("")}</div>
  ${r ? `<dl><dt>เกราะ</dt><dd>${r.armor}</dd><dt>โจมตี</dt><dd>${r.attack}</dd><dt>HP · ATK</dt><dd>${r.hp} · ${r.atk}</dd><dt>ระยะ</dt><dd>${r.range}</dd><dt>ยิงทุก</dt><dd>${r.every} วินาที</dd><dt>ความเร็ว</dt><dd>${r.speed}</dd><dt>Supply</dt><dd>${r.supply}</dd><dt>จุดเด่น</dt><dd>${r.note}</dd></dl>` : ""}</div></div>
  <a class="rsheet" href="robots/${id}-normal.webp" title="เปิดไฟล์ spritesheet"><img loading="lazy" width="1536" height="256" src="robots/${id}-normal.webp" alt="Spritesheet ของหุ่น ${id}"></a>
  <div class="rposes">${PACK.poses.map((p) => `<span>${poseName(p)}</span>`).join("")}</div>
</article>`;
}

const robotScript = `<script>
const POSES = ${JSON.stringify(PACK.poses.map(poseName))}, CELL = ${PACK.cell};
// idle, walk, attack, hurt, fall: 160 ms a beat
const SEQ = [0,0,0,1,2,1,2,1,2,3,3,3,0,0,4,4,0,0,5,5,5,5,5];
const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
let pose = still ? 0 : -1, right = false;
const bots = [...document.querySelectorAll(".robot")].map((el) => {
  const c = el.querySelector("canvas");
  return { el, c, g: c.getContext("2d"), im: el.querySelector(".rsheet img"), link: el.querySelector(".rsheet"), label: el.querySelector(".pose"), last: "" };
});
function wear(b, grade) {
  const has = b.el.querySelector('[data-grade="' + grade + '"]');
  if (!has) return;
  for (const x of b.el.querySelectorAll("[data-grade]")) x.classList.toggle("on", x === has);
  b.im.src = b.link.href = "robots/" + b.el.dataset.id + "-" + grade + ".webp";
  b.last = "";
}
for (const b of bots) b.el.addEventListener("click", (e) => { const g = e.target.dataset.grade; if (g) wear(b, g); });
const choose = (row, pick) => document.getElementById(row).addEventListener("click", (e) => {
  const x = e.target.closest("button"); if (!x) return;
  for (const o of e.currentTarget.children) if (o.tagName === "BUTTON") o.classList.toggle("on", o === x);
  pick(x.dataset.v);
});
choose("show", (v) => {
  for (const b of bots) b.el.hidden = v !== "all" && !(v in b.el.dataset);
  document.getElementById("count").textContent = bots.filter((b) => !b.el.hidden).length;
});
choose("grade", (v) => { for (const b of bots) wear(b, v); });
choose("pose", (v) => { pose = +v; });
choose("face", (v) => { right = v === "right"; });
const seen = new Set();
const io = new IntersectionObserver((es) => { for (const e of es) e.isIntersecting ? seen.add(e.target) : seen.delete(e.target); });
for (const b of bots) io.observe(b.c);
(function frame(now) {
  const k = pose < 0 ? SEQ[Math.floor(now / 160) % SEQ.length] : pose;
  for (const b of bots) {
    const key = k + "|" + right + "|" + b.im.src;
    if (b.last === key || !seen.has(b.c) || !b.im.complete || !b.im.naturalWidth) continue;
    b.last = key;
    b.g.setTransform(1, 0, 0, 1, 0, 0);
    b.g.clearRect(0, 0, CELL, CELL);
    if (right) b.g.setTransform(-1, 0, 0, 1, CELL, 0);
    b.g.drawImage(b.im, k * CELL, 0, CELL, CELL, 0, 0, CELL, CELL);
    b.label.textContent = POSES[k];
  }
  requestAnimationFrame(frame);
})(performance.now());
</script>`;

const pick = (v: string, name: string, on = false): string => `<button type="button" data-v="${v}"${on ? ' class="on"' : ""}>${name}</button>`;
page("robots.html", "ตัวละครใหม่", `<style>
.ctl{display:flex;gap:6px;flex-wrap:wrap;align-items:center}.ctl>span{color:#9da7b3;min-width:64px}
.ctl button{background:#21262d;color:#e6edf3;border:1px solid #30363d;border-radius:6px;padding:4px 10px;cursor:pointer;font:inherit}.ctl button.on{background:#1f6feb;border-color:#1f6feb}
.rbar{display:grid;gap:8px;margin:16px 0}
.robots{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(100%,500px),1fr));gap:16px}
.robot{background:#161b22;border:1px solid #30363d;border-radius:10px;padding:14px;scroll-margin-top:60px;min-width:0}.robot[hidden]{display:none}
.robot h2{margin:0 0 8px;border:0;padding:0;font-size:1.25em}.robot h2 small{color:#9da7b3;font-weight:400;font-size:.65em}
.rtop{display:flex;gap:14px;flex-wrap:wrap}.rstage{text-align:center}.rstage canvas{display:block;width:200px;height:200px;border-radius:8px;background:radial-gradient(ellipse at 50% 85%,#2c3646,#0f141b 70%)}.rstage .pose{color:#9da7b3}
.rtop>div:last-child{flex:1;min-width:200px}.robot dl{grid-template-columns:76px 1fr;gap:0 10px;font-size:.92em}
.rsheet{display:block;margin-top:10px;border-radius:8px;background:#2a3240}.rsheet img{display:block;width:100%;height:auto}
.rposes{display:grid;grid-template-columns:repeat(6,1fr);text-align:center;color:#9da7b3;font-size:.8em}
</style>
<h1>ตัวละครใหม่</h1>
<p class="lead">หุ่น ${ROBOTS.length} แบบ รวม ${sheets} spritesheet จากชุดภาพ ${PACK.pack} · คลิกที่แถบภาพเพื่อเปิดไฟล์เต็ม</p>
<p class="note">หุ่นชุดนี้เป็นของเกมหลักใหม่ Metal EVO: Tactics ที่กำลังพัฒนา ยังไม่อยู่ในเกมที่เล่นได้ตอนนี้ (หุ่นของเกมปัจจุบันอยู่ที่ <a href="forms.html">ร่างทั้ง 20</a>) · ${Object.keys(ROLES).length} แบบเป็นหุ่นรุ่นแรกและมีค่าพลังจาก Prototype V3 ซึ่งจะปรับอีก ที่เหลือยังไม่มีบทบาท · เกรด God มี ${gods.length} แบบ: ${gods.map((r) => `<a href="#r${r.id}">${r.id}</a>`).join(", ")}</p>
<div class="rbar">
<div class="ctl" id="show"><span>แสดง</span>${pick("all", "ทั้งหมด", true)}${pick("first", "หุ่นรุ่นแรก")}${pick("god", "มีเกรด God")}</div>
<div class="ctl" id="grade"><span>เกรด</span>${pick("normal", "Normal", true)}${pick("high", "High")}${pick("premium", "Premium")}${pick("god", "God")}</div>
<div class="ctl" id="pose"><span>ท่า</span>${pick("-1", "เล่นวน", true)}${PACK.poses.map((p, i) => pick(`${i}`, poseName(p))).join("")}</div>
<div class="ctl" id="face"><span>หันหน้า</span>${pick("left", "ซ้าย (ต้นฉบับ)", true)}${pick("right", "ขวา (ฝ่ายผู้เล่น)")}</div>
</div>
<p class="lead">แสดง <span id="count">${ROBOTS.length}</span> แบบ</p>
<div class="robots">
${ROBOTS.map(robotCard).join("\n")}
</div>`, robotScript);
