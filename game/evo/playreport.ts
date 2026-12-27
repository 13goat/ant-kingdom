/**
 * The page that shows what playtest.ts found. notes.html beside it is written by hand and goes on top.
 *   npx tsx evo/playreport.ts     writes the page again from results.json, without playing
 */
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { FORMS, TRIBE, type FormId } from "./data.ts";
import type { Results } from "./playtest.ts";

const esc = (s: string): string => s.replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]!);
const WHAT: Record<string, string> = {
  cards: "เลือกการ์ด", wave1: "Wave 1", wave2: "Wave 2", wave3: "Wave 3", carrier: "เจอ Carrier",
  "battle-soldier": "Battle กับทหาร", "battle-queen": "Battle กับราชินี", result: "ผลของรอบ", evolved: "วิวัฒน์แล้ว",
};
/** A thumbnail. The viewer shows `title` and `note` under the big picture; without script the link still opens the file. */
const pic = (src: string, text: string, title = text, note = ""): string =>
  `<a class="pic" href="${src}" data-title="${esc(title)}" data-note="${esc(note)}"><img src="${src}" alt="${esc(text)}" loading="lazy"><span>${esc(text)}</span></a>`;

/** The picture viewer. Each .pics block is one album, so the arrows stay inside one result. */
const VIEWER = `<dialog id="viewer" aria-label="ดูภาพ">
<div class="stage"><img id="v-img" alt=""><button id="v-prev" type="button" aria-label="ภาพก่อนหน้า">‹</button><button id="v-next" type="button" aria-label="ภาพถัดไป">›</button><button id="v-close" type="button" aria-label="ปิด">×</button></div>
<div class="caption" aria-live="polite"><p><b id="v-title"></b> <span id="v-count"></span></p><p id="v-note"></p></div>
</dialog>
<script>
(() => {
  const $ = (id) => document.getElementById(id);
  const box = $("viewer"), img = $("v-img");
  let album = [], at = 0, startX = null;
  const show = (i) => {
    at = (i + album.length) % album.length;
    const a = album[at];
    img.src = a.href;
    img.alt = a.dataset.title;
    $("v-title").textContent = a.dataset.title;
    $("v-note").textContent = a.dataset.note;
    $("v-count").textContent = album.length > 1 ? (at + 1) + " / " + album.length : "";
    $("v-prev").hidden = $("v-next").hidden = album.length < 2;
    if (album.length > 1) for (const d of [1, -1]) new Image().src = album[(at + d + album.length) % album.length].href;
  };
  document.addEventListener("click", (e) => {
    const a = e.target.closest("a.pic");
    if (!a || e.ctrlKey || e.metaKey || e.shiftKey) return;
    e.preventDefault();
    album = [...a.closest(".pics").querySelectorAll("a.pic")];
    show(album.indexOf(a));
    box.showModal();
    document.documentElement.style.overflow = "hidden";
  });
  $("v-prev").onclick = () => show(at - 1);
  $("v-next").onclick = () => show(at + 1);
  $("v-close").onclick = () => box.close();
  box.addEventListener("click", (e) => { if (e.target === box || e.target.classList.contains("stage")) box.close(); });
  box.addEventListener("keydown", (e) => {
    if (e.key === "ArrowLeft") show(at - 1);
    else if (e.key === "ArrowRight") show(at + 1);
    else return;
    e.preventDefault();
  });
  img.addEventListener("touchstart", (e) => { startX = e.touches.length === 1 ? e.touches[0].clientX : null; }, { passive: true });
  img.addEventListener("touchend", (e) => {
    if (startX === null) return;
    const dx = e.changedTouches[0].clientX - startX;
    startX = null;
    if (Math.abs(dx) > 40) show(at + (dx < 0 ? 1 : -1));
  });
  box.addEventListener("close", () => {
    document.documentElement.style.overflow = "";
    album[at].focus();
  });
})();
</script>`;

export function report(r: Results, notes: string): string {
  const passed = r.checks.filter((c) => c.ok).length;
  const won = r.runs.filter((x) => x.won).length;
  const rows = r.runs.map((x) => `<tr><td><b>${TRIBE[x.tribe].name}</b></td><td>${x.n}</td><td>${esc(x.form)}</td>
<td class="${x.won ? "yes" : "no"}">${x.won ? "ชนะ" : x.duels.at(-1) === "queen" ? "แพ้ราชินี" : `แพ้ใน wave ${x.wave}`}</td>
<td>${x.seconds}</td><td>${x.kills}</td><td>${x.cards}</td><td>${x.duels.map((d) => (d === "queen" ? "ราชินี" : "ทหาร")).join(", ") || "ไม่มี"}</td>
<td>${x.parts}</td><td>${x.evolved ? FORMS[x.evolved as FormId].name : "ยังไม่ได้"}</td></tr>`).join("\n");
  const albums = r.runs.map((x, i) => `<details${i ? "" : " open"}><summary>${TRIBE[x.tribe].name} รอบที่ ${x.n}: ${x.won ? "ชนะ" : "แพ้"}${x.evolved ? ` แล้ววิวัฒน์เป็น ${FORMS[x.evolved as FormId].name}` : ""}</summary>
<p>${esc(x.lesson)}</p><div class="pics">${x.shots.map((s) => {
    const what = WHAT[s.replace(/^.*play-\w+-\d-|\.jpg$/g, "")] ?? s;
    return pic(s, what, `${TRIBE[x.tribe].name} รอบที่ ${x.n}: ${what}`,
      `ร่าง ${x.form} · ผลของรอบนี้: ${x.won ? "ชนะ" : "แพ้"} · ${x.seconds} วินาที · ล้มมด ${x.kills} ตัว · ${x.lesson}`);
  }).join("")}</div></details>`).join("\n");
  const tests = [...new Set(r.checks.map((c) => c.group))].map((g) => {
    const of = r.checks.filter((c) => c.group === g);
    return `<h3>${esc(g)} <small>ผ่าน ${of.filter((c) => c.ok).length} จาก ${of.length}</small></h3>
<div class="scroll"><table><thead><tr><th>ผล</th><th>ตรวจอะไร</th><th>ควรเป็น</th><th>ที่เห็นจริง</th><th>วิธี</th></tr></thead><tbody>
${of.map((c) => `<tr><td class="${c.ok ? "yes" : "no"}">${c.ok ? "ผ่าน" : "ไม่ผ่าน"}</td><td>${esc(c.name)}</td><td>${esc(c.expect)}</td><td>${esc(c.got)}</td><td>${c.staged ? "จัดฉาก" : "ปกติ"}</td></tr>`).join("\n")}
</tbody></table></div>
<div class="pics">${of.flatMap((c) => c.shots.map((s) => pic(s, c.name, `${c.ok ? "ผ่าน" : "ไม่ผ่าน"}: ${c.name}`, `ควรเป็น: ${c.expect} · ที่เห็นจริง: ${c.got}`))).join("")}</div>`;
  }).join("\n");
  return `<!DOCTYPE html>
<html lang="th"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Metal EVO: ผลทดสอบใน browser</title>
<style>
:root { --ink: #1f2c31; --soft: #5c6b70; --line: #d8cdb6; --paper: #fbf6ea; --card: #fffdf7; --teal: #1d4a55; --yes: #1f6b36; --no: #a32a1c; }
* { box-sizing: border-box; }
body { margin: 0; background: var(--paper); color: var(--ink); font: 17px/1.65 "Leelawadee UI", "Noto Sans Thai", system-ui, sans-serif; }
header { background: var(--teal); color: #fff4dc; padding: 36px 20px; }
header > * { max-width: 1080px; margin-inline: auto; }
main { max-width: 1120px; margin-inline: auto; }
h1 { margin-block: 0 6px; font-size: 34px; line-height: 1.25; }
header p { margin-block: 0; }
main { padding: 8px 20px 60px; }
h2 { margin: 44px 0 10px; font-size: 25px; }
h3 { margin: 30px 0 8px; font-size: 19px; }
h3 small { color: var(--soft); font-weight: 400; margin-left: 6px; }
main p, main li { max-width: 76ch; }
table { border-collapse: collapse; width: 100%; background: var(--card); font-size: 15.5px; }
th, td { text-align: left; vertical-align: top; padding: 8px 12px; border-bottom: 1px solid var(--line); }
th { color: var(--soft); font-weight: 600; white-space: nowrap; }
.scroll { overflow-x: auto; }
.yes, .no { font-weight: 700; white-space: nowrap; }
.yes { color: var(--yes); }
.no { color: var(--no); }
.videos { display: grid; grid-template-columns: repeat(auto-fill, minmax(320px, 1fr)); gap: 14px; margin: 14px 0; }
.videos figure { margin: 0; } .videos video { width: 100%; border-radius: 8px; background: #000; } .videos figcaption { font-weight: 600; }
.pics { display: grid; grid-template-columns: repeat(auto-fill, minmax(250px, 1fr)); gap: 14px; margin: 14px 0; }
.pic { color: var(--soft); text-decoration: none; font-size: 14px; }
.pic img { display: block; width: 100%; aspect-ratio: 16 / 9; object-fit: contain; background: #14262c; border-radius: 6px; }
.pic:focus-visible, summary:focus-visible { outline: 3px solid #b8741a; outline-offset: 3px; }
.pic { cursor: zoom-in; }
#viewer { width: min(1240px, 100vw); max-width: none; max-height: none; height: 100dvh; margin: auto; padding: 12px; border: 0; background: none; color: #fff4dc; }
#viewer[open] { display: flex; flex-direction: column; justify-content: center; gap: 10px; }
#viewer::backdrop { background: #0e1a1e; }
.stage { position: relative; flex: 0 1 auto; min-height: 0; display: flex; justify-content: center; }
.stage img { display: block; max-width: 100%; max-height: 100%; min-height: 0; object-fit: contain; border-radius: 6px; touch-action: pan-y pinch-zoom; }
.stage button { position: absolute; width: 48px; height: 48px; padding: 0 0 4px; border: 0; border-radius: 50%; background: rgb(10 20 24 / .75); color: #fff4dc; font: 30px/1 system-ui, sans-serif; cursor: pointer; }
.stage button[hidden] { display: none; }
.stage button:hover { background: var(--teal); }
.stage button:focus-visible { outline: 3px solid #f0b04a; outline-offset: 2px; }
#v-prev, #v-next { top: calc(50% - 24px); }
#v-prev { left: 8px; }
#v-next { right: 8px; }
#v-close { top: 8px; right: 8px; }
@media (min-width: 700px) { .stage, .caption { padding-inline: 64px; } }
.caption { flex: none; max-height: 35dvh; overflow-y: auto; }
.caption p { max-width: none; margin: 0; }
#v-count { margin-left: 8px; opacity: .75; white-space: nowrap; }
#v-note { font-size: 15.5px; opacity: .9; }
details { border-bottom: 1px solid var(--line); padding: 10px 0; }
summary { cursor: pointer; font-weight: 600; }
code { background: #efe6d0; padding: 1px 6px; border-radius: 4px; }
</style></head><body>
<header><h1>Metal EVO: ผลทดสอบใน browser</h1><p>${r.date} · ${esc(r.browser)} ผ่าน Playwright · ตรวจผ่าน ${passed} จาก ${r.checks.length} ข้อ · error ${r.errors.length} ครั้ง</p></header>
<main>
${notes}
<h2>เล่นจริงด้วยปุ่ม ${r.runs.length} รอบ</h2>
<p>ผู้เล่นอัตโนมัติเริ่มจาก SPROUT ใหม่ในแต่ละแผนที่ ใช้ปุ่มจริงและไม่แก้ค่าใดในเกม เล่นแผนที่ละ 3 รอบ และวิวัฒน์ทันทีที่ชิ้นส่วนพอ ชนะ ${won} จาก ${r.runs.length} รอบ</p>
<div class="scroll"><table><thead><tr><th>แผนที่</th><th>รอบ</th><th>ร่าง</th><th>ผล</th><th>วินาทีในสนาม</th><th>มดที่ล้ม</th><th>การ์ด</th><th>Battle</th><th>ชิ้นส่วน</th><th>วิวัฒน์เป็น</th></tr></thead><tbody>
${rows}
</tbody></table></div>
${r.videos?.length ? `<h3>วิดีโอการเล่นจริง</h3>
<p>อัดจาก browser ระหว่างทดสอบ แผนที่ละไฟล์ ครบทั้ง 3 รอบ รวมหน้าผลรอบและการวิวัฒน์ · อัดใหม่ด้วย <code>npm run evo-play -- video</code></p>
<div class="videos">${r.videos.map((v) => `<figure><video controls preload="none" poster="${esc(r.runs.find((x) => x.tribe === v.tribe)?.shots[0] ?? "")}" src="${esc(v.file)}"></video><figcaption>${TRIBE[v.tribe].name}</figcaption></figure>`).join("")}</div>` : ""}
${albums}
<h2>ตรวจทีละอย่าง</h2>
<p>"จัดฉาก" คือตั้งค่าบางอย่างก่อน เช่น วางมดหรือใส่ชิ้นส่วน แล้วจึงใช้ปุ่มจริง</p>
${tests}
<h2>ความลื่น</h2>
<div class="scroll"><table><thead><tr><th>มดในสนาม</th><th>ค่ากลางต่อเฟรม</th><th>95% ของเฟรมไม่เกิน</th><th>เฟรมที่ช้าที่สุด</th></tr></thead><tbody>
${r.perf.map((p) => `<tr><td>${p.ants}</td><td>${p.median.toFixed(1)} ms</td><td>${p.p95.toFixed(1)} ms</td><td>${p.worst.toFixed(1)} ms</td></tr>`).join("\n")}
</tbody></table></div>
<p>60 ภาพต่อวินาทีเท่ากับราว 16.7 ms ต่อเฟรม วัดบนคอมพิวเตอร์เครื่องนี้แบบไม่แสดงหน้าต่าง ไม่ใช่บนมือถือจริง</p>
<div class="pics">${pic("shots/speed-60.jpg", "มด 60 ตัวพร้อมการ์ดครบ")}</div>
${r.errors.length ? `<h2>Error ที่พบ</h2><ul>${r.errors.map((e) => `<li><code>${esc(e)}</code></li>`).join("")}</ul>` : ""}
</main>
${VIEWER}
</body></html>
`;
}

if (process.argv[1] === fileURLToPath(import.meta.url)) {
  const out = fileURLToPath(new URL("../../docs/Project/results/evo-playtest/", import.meta.url));
  writeFileSync(`${out}index.html`, report(JSON.parse(readFileSync(`${out}results.json`, "utf8")) as Results, readFileSync(`${out}notes.html`, "utf8")));
}
