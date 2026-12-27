/**
 * The Metal EVO wiki on GitHub Pages: docs/wiki/index.html, one page of skill effects with moving pictures.
 * Written from the game's own data (forms, skill text, config/fx.json), so it says what the game does.
 * Pictures come from docs/play/evo/, so run `npm run evo-site` first when the art changes.
 *   npm run evo-wiki
 */
import { mkdirSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { FORMS, GRADE_NAME, TRIBE, type FormId, type Line } from "./data.ts";
import { EFFECTS, RARITY, frameMs, profile } from "./fx.ts";
import { ELEMENT, LINE, ULTIMATE } from "./text.ts";

const out = fileURLToPath(new URL("../../docs/wiki/", import.meta.url));
const esc = (s: string): string => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");
const ids = Object.keys(FORMS) as FormId[];
const LINES = Object.keys(LINE) as Line[];

/** Where the field draws it: field.ts aims by line (assault at the nearest ant, artillery mid-crowd, the rest at the robot). */
function where(l: Line, attach: string): string {
  if (l === "assault") return "มดที่ใกล้ที่สุด (ถ้าไม่มีมดใกล้ ตกหน้าหุ่น)";
  if (l === "artillery") return "พื้นกลางกลุ่มมดที่ใกล้ ตกช้ากว่าการกด 0.45 วินาทีเหมือนกระสุนที่ลอยไป";
  return attach === "caster" ? "ที่ตัวหุ่น และเคลื่อนตามหุ่น" : "ที่ตัวหุ่น ตรงจุดที่กดสกิล";
}
/** What each ultimate looks like, in the owner's words for the pack; the rules are those of the form's line. */
const ULT_LOOK: Partial<Record<FormId, string>> = {
  siegemane: "มงกุฎพลังของราชาสิงห์ ถล่มเป้าด้วยแรงระเบิดสีทอง",
  stratorex: "พายุจากฟ้า เครื่องยนต์เทอร์ไบน์ฉีกอากาศเป็นวง",
  caldera: "ภูเขาไฟปะทุ ลาวาพุ่งจากพื้นเป็นวงกว้าง",
  bastion: "ป้อมไททันกางโล่พลังงานรอบตัว",
  abysscoil: "น้ำวนจากห้วงลึก ดูดและบดทุกอย่างรอบตัว",
};

const sprite = (file: string, e: { frames: number; columns: number; fps: number }, ms: number, size: number): string =>
  `<div class="fx" style="width:${size}px;height:${size}px;background-image:url(../play/evo/${file}.webp);background-size:${e.columns * 100}% ${Math.ceil(e.frames / e.columns) * 100}%" data-frames="${e.frames}" data-cols="${e.columns}" data-ms="${Math.round(ms)}"></div>`;
const bot = (id: FormId, grade = 0): string =>
  `<div class="bot" title="${FORMS[id].name}" style="background-image:url(../play/evo/bot-${id}${grade ? `-${["", "high", "special", "god"][grade]}` : ""}.webp)"></div>`;

function effectCard(key: string, title: string, icon: string, what: string, users: FormId[]): string {
  const e = EFFECTS[key]!;
  const p = profile(users[0]!);
  const ms = frameMs(e, { ...p, speed: 1 });
  return `<article class="effect" style="--c:${e.color}">
  <div class="show">${sprite(`fx-${key}`, e, ms, 220)}</div>
  <div class="text">
    <h3><img src="../play/evo/icon-${icon}.webp" alt=""> ${esc(title)}</h3>
    <p>${esc(what)}</p>
    <dl>
      <dt>ในสนาม</dt><dd>${where(FORMS[users[0]!].line, e.attach)}${e.directional ? " · หันตามทิศที่หุ่นหัน" : ""}</dd>
      <dt>ใน battle</dt><dd>${e.attach === "caster" ? "ที่หุ่นของเรา" : "ที่มดฝั่งตรงข้าม"}</dd>
      <dt>ภาพ</dt><dd>${e.frames} เฟรม · เฟรมกระทบคือเฟรมที่ ${e.impactFrame + 1} · ยาวราว ${((ms * e.frames) / 1000).toFixed(2)} วินาทีในเกม</dd>
      <dt>ร่างที่ใช้</dt><dd class="users">${users.map((id) => `<span>${bot(id)}<b>${FORMS[id].name}</b></span>`).join("")}</dd>
    </dl>
  </div>
</article>`;
}

const lineCards = LINES.map((l) => {
  const users = ids.filter((id) => FORMS[id].line === l && !ULTIMATE[id]);
  const key = `skill-${LINE[l].pic}`;
  const tribes = (Object.keys(TRIBE) as (keyof typeof TRIBE)[]).filter((t) => TRIBE[t].line === l).map((t) => `${TRIBE[t].name} (ธาตุ${ELEMENT[t]})`);
  return effectCard(key, `${LINE[l].skill} · สาย ${LINE[l].name}`, `skill-${LINE[l].pic}`, `${LINE[l].what}${tribes.length ? ` · สายของด่าน ${tribes.join(", ")}` : " · ร่างเริ่มต้น"}`, users);
}).join("\n");

const ultCards = ids.filter((id) => ULTIMATE[id]).map((id) => {
  const l = FORMS[id].line;
  return effectCard(`ult-${id}`, `${ULTIMATE[id]} · ท่าไม้ตายของ ${FORMS[id].name}`, `ult-${id}`, `${ULT_LOOK[id] ?? ""} · ผลในกติกาเหมือน ${LINE[l].skill} (${LINE[l].what})`, [id]);
}).join("\n");

const rows = ids.map((id) => {
  const f = FORMS[id];
  const p = profile(id);
  return `<tr><td>${bot(id)}</td><td>${f.name}</td><td>T${f.tier}</td><td>${ULTIMATE[id] ?? LINE[f.line].skill}</td><td>${p.scale}×</td><td>${p.repeat}${p.repeat > 1 ? ` (ห่าง ${p.staggerMs} ms)` : ""}</td><td>${p.shakePx} px</td></tr>`;
}).join("\n");

const grades = RARITY.map((r, g) => `<tr><td>${GRADE_NAME[g]}</td><td>${r.fxScale}×</td><td>+${r.extraParticles}</td><td>${r.shakeMultiplier}×</td></tr>`).join("\n");

const page = `<!DOCTYPE html>
<html lang="th"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Metal EVO Wiki · Effect โจมตี</title>
<style>
body{margin:0;background:#0d1117;color:#e6edf3;font:16px/1.6 system-ui,"Segoe UI",Tahoma,sans-serif}
main{max-width:1100px;margin:0 auto;padding:24px}
a{color:#79c0ff}h1{margin:.2em 0}h2{margin-top:2em;border-bottom:1px solid #30363d;padding-bottom:.3em}
.lead{color:#9da7b3}
.effect{display:flex;gap:20px;background:#161b22;border:1px solid #30363d;border-left:4px solid var(--c);border-radius:10px;padding:16px;margin:16px 0}
.show{flex:0 0 220px;height:220px;border-radius:8px;background:radial-gradient(circle,#2a3240,#10151c);display:grid;place-items:center}
.fx{background-repeat:no-repeat;image-rendering:auto}
.text{flex:1}.text h3{margin:0 0 .3em;display:flex;align-items:center;gap:10px;color:var(--c)}
.text h3 img{width:44px;height:44px}
dl{display:grid;grid-template-columns:110px 1fr;gap:4px 12px;margin:.5em 0 0}dt{color:#9da7b3}dd{margin:0}
.users{display:flex;flex-wrap:wrap;gap:8px}.users span{display:flex;align-items:center;gap:4px;background:#0d1117;border-radius:6px;padding:2px 8px 2px 2px}
.bot{width:44px;height:44px;background-size:600% 100%;background-position:0 0}
table{border-collapse:collapse;width:100%}th,td{border-bottom:1px solid #30363d;padding:4px 8px;text-align:left}th{color:#9da7b3;font-weight:600}
.grades{display:flex;gap:16px;flex-wrap:wrap}.grades figure{margin:0;text-align:center;background:#161b22;border-radius:8px;padding:8px}.grades .bot{width:150px;height:150px}
.note{background:#1c2430;border-left:4px solid #d29922;padding:10px 14px;border-radius:6px}
@media (max-width:700px){.effect{flex-direction:column}.show{flex-basis:auto;width:100%}}
</style></head><body><main>
<p><a href="../">← ant-kingdom</a> · <a href="../play/">▶ เล่น Metal EVO</a></p>
<h1>Metal EVO Wiki · Effect โจมตี</h1>
<p class="lead">ทุกร่างมีสกิล 1 ท่า (ปุ่ม Space ในสนาม หรือ SKILL ใน battle) ร่าง tier 5 แต่ละร่างมีท่าไม้ตายของตัวเอง ภาพด้านล่างเล่นด้วยความเร็วเดียวกับในเกม ภาพทั้งหมดมาจากชุด Combat FX ของเจ้าของ</p>
<p class="note">Effect เป็นภาพอย่างเดียว ดาเมจ ระยะ และจังหวะโดนมาจากกติกาของเกม ใน battle เฟรมกระทบตรงกับจังหวะที่ดาเมจเข้า</p>
<h2>สกิล 6 สาย</h2>
${lineCards}
<h2>ท่าไม้ตาย tier 5</h2>
${ultCards}
<h2>ขนาดและแรงสั่นของแต่ละร่าง</h2>
<p>ร่างที่ใหญ่ขึ้นมี effect ใหญ่ขึ้น บางร่างยิงหลายครั้ง และจอสั่นแรงขึ้น</p>
<table><thead><tr><th></th><th>ร่าง</th><th>Tier</th><th>สกิล</th><th>ขนาด</th><th>จำนวนครั้ง</th><th>จอสั่น</th></tr></thead><tbody>
${rows}
</tbody></table>
<h2>เกรด (Set Cosplay)</h2>
<p>เกรดที่สวมอยู่ทำให้ effect ใหญ่ขึ้น มีประกายเพิ่ม และจอสั่นแรงขึ้น เกรด God มีออร่ารอบตัวด้วย</p>
<div class="grades">${[0, 1, 2, 3].map((g) => `<figure>${bot("ramclaw", g)}<figcaption>RAMCLAW ${GRADE_NAME[g]}</figcaption></figure>`).join("")}</div>
<table><thead><tr><th>เกรด</th><th>ขนาด effect</th><th>ประกายเพิ่ม</th><th>แรงสั่น</th></tr></thead><tbody>
${grades}
</tbody></table>
<p class="lead">สร้างจากข้อมูลของเกมด้วย <code>npm run evo-wiki</code></p>
</main>
<script>
for (const el of document.querySelectorAll(".fx")) {
  const n = +el.dataset.frames, cols = +el.dataset.cols, rows = Math.ceil(n / cols);
  let i = 0;
  const step = () => {
    const c = i % cols, r = Math.floor(i / cols);
    el.style.backgroundPosition = (cols > 1 ? c / (cols - 1) * 100 : 0) + "% " + (rows > 1 ? r / (rows - 1) * 100 : 0) + "%";
    i = (i + 1) % (n + 4); // a short rest after each play
    if (i >= n) el.style.opacity = "0"; else el.style.opacity = "1";
  };
  step(); setInterval(step, +el.dataset.ms);
}
</script></body></html>
`;
mkdirSync(out, { recursive: true });
writeFileSync(`${out}index.html`, page);
console.log(`docs/wiki/index.html: ${LINES.length} skills, ${Object.keys(ULTIMATE).length} ultimates, ${ids.length} forms`);
