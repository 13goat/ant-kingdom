/**
 * Plays Metal EVO in a real browser (Edge, through Playwright) and writes a report with screenshots.
 *   npm run evo-play              builds the page, then plays and checks
 * "Played" runs come from keys only: the player reads the game, but nothing in it is changed.
 * "Staged" checks set the scene first (ants, parts, health), then use the real buttons.
 */
import { execFileSync } from "node:child_process";
import { existsSync, mkdirSync, readFileSync, rmSync, writeFileSync } from "node:fs";
import { cpus } from "node:os";
import { fileURLToPath } from "node:url";
import { chromium, type Browser, type BrowserContextOptions, type Page } from "playwright-core";
import { start } from "../server/main.ts";
import { PAY } from "./battle.ts";
import { steer } from "./bots.ts";
import { flee } from "./auto.ts";
import { FORM_IDS, FORMS, ITEMS, TRIBES, type Tribe } from "./data.ts";
import { RULES } from "./field.ts";
import { report } from "./playreport.ts";

export interface Check { group: string; name: string; expect: string; got: string; ok: boolean; staged: boolean; shots: string[] }
export interface Run {
  tribe: Tribe; n: number; form: string; won: boolean; wave: number; seconds: number; kills: number; cards: number;
  duels: string[]; parts: number; lesson: string; evolved: string; frame: number; shots: string[];
}
export interface Results {
  date: string; browser: string;
  perf: { ants: number; median: number; p95: number; worst: number }[];
  runs: Run[]; checks: Check[]; errors: string[];
  /** One video for each map, all three runs; paths relative to the report. */
  videos?: { tribe: Tribe; file: string }[];
}

const OUT = fileURLToPath(new URL("../../docs/Project/results/evo-playtest/", import.meta.url));
const PORT = 8127;
const HOME = `http://127.0.0.1:${PORT}/`;
const errors: string[] = [];
const checks: Check[] = [];
const runs: Run[] = [];
const videos: { tribe: Tribe; file: string }[] = [];
/** `npm run evo-play -- video` films the map runs; without it the last videos stay in the report. */
const FILM = process.argv.includes("video");

async function open(browser: Browser, o: BrowserContextOptions = {}, before?: string): Promise<Page> {
  const context = await browser.newContext({ viewport: { width: 1280, height: 720 }, ...o });
  if (before) await context.addInitScript(before);
  const page = await context.newPage();
  // While filming, a screenshot or a click now and then waits on the video encoder: give it longer.
  page.setDefaultTimeout(FILM ? 60_000 : 15_000);
  page.on("pageerror", (e) => errors.push(`page: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error") errors.push(`console: ${m.text()}`); });
  page.on("response", (r) => { if (r.status() >= 400) errors.push(`http ${r.status()}: ${r.url()}`); });
  await page.goto(HOME);
  await page.waitForSelector("#loading", { state: "hidden" });
  return page;
}
const ev = <T = unknown>(p: Page, code: string): Promise<T> => p.evaluate(code) as Promise<T>;
const until = (p: Page, code: string): Promise<unknown> => p.waitForFunction(code);
async function shot(p: Page, name: string): Promise<string> {
  await p.screenshot({ path: `${OUT}shots/${name}.jpg`, type: "jpeg", quality: 78 });
  return `shots/${name}.jpg`;
}
const settle = (p: Page): Promise<void> => p.waitForTimeout(350); // let a short animation end before a picture
/** The fusion show: a tap skips to the new form, the next closes it. */
async function closeFuse(p: Page): Promise<void> {
  await p.waitForSelector("#fuse", { state: "visible" });
  for (let i = 0; i < 3 && await p.locator("#fuse").isVisible(); i++) await p.click("#fuse");
  await p.waitForSelector("#fuse", { state: "hidden" });
}

// -------------------------------------------------------------------- playing with keys only

/** The bot's own way of walking, but it only says where it wants to go: the keys do the walking. */
const BRAIN = `window.__name = (f) => f; window.wish = (() => { const RULES = ${JSON.stringify(RULES)}; const flee = ${flee.toString()}; const steer = ${steer.toString()};
  return () => { let way = [0, 0]; steer(Object.create(evo.field(), { walk: { value: (x, y) => { way = [x, y]; } } })); return way; }; })(); 0`;

interface Look {
  screen: "result" | "vs" | "cards" | "battle" | "field"; way: [number, number]; wave: number; canSkill: boolean; near: number;
  left: number; hp: number; carrier: boolean; sign: string; can: boolean; ready: boolean; duel: string | null;
}
const LOOK = `(() => { const f = evo.field(), b = evo.battle(), on = (id) => !document.getElementById(id).hidden;
  const screen = on("result") ? "result" : on("vs") ? "vs" : on("cards") ? "cards" : b ? "battle" : "field";
  return { screen, way: screen === "field" && !f.result ? wish() : [0, 0], wave: f.wave, canSkill: f.canSkill,
    near: f.ants.filter((a) => Math.hypot(a.x - f.hero.x, a.y - f.hero.y) < 230).length, left: f.left, hp: f.hero.hp / f.maxHp, carrier: !!f.carrier,
    sign: b ? b.sign : "", can: b ? b.can("skill") : false, ready: !!b && !b.result && !document.querySelector("[data-move=attack]").disabled, duel: f.duel }; })()`;

async function playRun(p: Page, tribe: Tribe, n: number): Promise<Run> {
  const shots: string[] = [];
  const seen = new Set<string>();
  const picture = async (what: string): Promise<void> => {
    if (seen.has(what)) return;
    seen.add(what);
    shots.push(await shot(p, `play-${tribe}-${n}-${what}`));
  };
  await p.click("#enter");
  await until(p, "evo.field()");
  await ev(p, "window.frames_ = []; window.lastF = performance.now(); requestAnimationFrame(function go(n) { frames_.push(n - lastF); lastF = n; if (evo.field()) requestAnimationFrame(go); }); 0");
  const form = (await p.textContent("#name"))!;
  const held = new Set<string>();
  const hold = async (want: Set<string>): Promise<void> => {
    for (const k of [...held]) if (!want.has(k)) { held.delete(k); await p.keyboard.up(k); }
    for (const k of want) if (!held.has(k)) { held.add(k); await p.keyboard.down(k); }
  };
  const duels: string[] = [];
  let inDuel = false;
  let called = 0;
  for (const end = Date.now() + 420_000; Date.now() < end;) {
    const s = await ev<Look>(p, LOOK);
    if (s.screen === "result") break;
    if (s.screen !== "field") await hold(new Set());
    if (s.screen === "field") inDuel = false;
    if (s.screen === "cards") {
      await p.waitForTimeout(330); // the game ignores a choice in the first 0.3 s
      await picture("cards");
      await p.keyboard.press("Digit1");
    } else if (s.screen === "battle" && s.ready) {
      if (!inDuel) duels.push(s.duel!);
      inDuel = true;
      await picture(`battle-${s.duel}`);
      // Answer what the body language says; when the skill rests, attack.
      await p.keyboard.press(s.sign === "attack" ? "KeyG" : s.sign === "guard" && s.can ? "KeyS" : "KeyA");
    } else if (s.screen === "field") {
      const [x, y] = s.way;
      const want = new Set<string>();
      if (x > 0.35) want.add("KeyD");
      if (x < -0.35) want.add("KeyA");
      if (y > 0.35) want.add("KeyS");
      if (y < -0.35) want.add("KeyW");
      await hold(want);
      if (s.near >= 3 && s.canSkill) await p.keyboard.press("Space");
      if (s.left < 5 && s.hp > 0.6 && Date.now() - called > 1000) {
        called = Date.now();
        await p.keyboard.press("KeyE");
      }
      if (s.near >= 2 && s.wave) await picture(`wave${s.wave}`);
      if (s.carrier) await picture("carrier");
    }
    await p.waitForTimeout(50);
  }
  await hold(new Set());
  await p.waitForSelector("#result:not([hidden])");
  await settle(p);
  await picture("result");
  const r = await ev<Pick<Run, "won" | "wave" | "seconds" | "kills" | "cards" | "parts" | "lesson" | "frame">>(p, `(() => { const f = evo.field(); const t = frames_.slice().sort((a, b) => a - b);
    return { won: f.result === "win", wave: f.wave, seconds: Math.round(f.time), kills: f.kills, cards: f.cards, parts: Object.values(f.found).reduce((a, b) => a + b, 0),
      lesson: document.getElementById("lesson").textContent, frame: t[t.length >> 1] }; })()`);
  return { tribe, n, form, ...r, duels, evolved: "", shots };
}

/** A new player on one map: three runs, evolving as soon as the parts really found allow it. */
async function playMap(browser: Browser, tribe: Tribe): Promise<void> {
  const p = await open(browser, FILM ? { recordVideo: { dir: `${OUT}videos/raw`, size: { width: 960, height: 540 } } } : {});
  await ev(p, BRAIN);
  await p.click(`.tribe:nth-child(${TRIBES.indexOf(tribe) + 1})`);
  for (let n = 1; n <= 3; n++) {
    const run = await playRun(p, tribe, n);
    runs.push(run);
    const evolve = p.locator("#resultButtons button", { hasText: /^(EVOLVE|ประกอบชิ้นส่วน):/ });
    if (await evolve.count()) {
      await evolve.click();
      // Put fragments together, as a player would, then evolve.
      for (let i = 0; i < 8 && (await p.locator("#about button", { hasText: "ประกอบ" }).count()); i++) await p.locator("#about button", { hasText: "ประกอบ" }).first().click();
      await p.locator("#about button", { hasText: "EVOLVE" }).first().click();
      run.evolved = await ev<string>(p, "evo.save().active");
      await closeFuse(p);
      await settle(p);
      run.shots.push(await shot(p, `play-${tribe}-${n}-evolved`));
      await p.click("#evoBack");
    } else await p.locator("#resultButtons button", { hasText: "เลือกแผนที่" }).click();
  }
  await p.context().close();
  if (!FILM) return;
  const raw = `${OUT}videos/raw/${tribe}.webm`;
  await p.video()!.saveAs(raw);
  const file = `videos/play-${tribe}.mp4`;
  execFileSync("uv", ["run", "--no-project", "--with", "imageio-ffmpeg", "python", fileURLToPath(new URL("video.py", import.meta.url)), raw, `${OUT}${file}`]);
  videos.push({ tribe, file });
}

// -------------------------------------------------------------------- checks

type Result = [ok: boolean, got: string, shots?: string[]];
async function check(group: string, name: string, expect: string, staged: boolean, go: () => Promise<Result>): Promise<void> {
  try {
    const [ok, got, shots = []] = await go();
    checks.push({ group, name, expect, got, ok, staged, shots });
  } catch (e) {
    checks.push({ group, name, expect, got: `หยุดกลางทาง: ${(e as Error).message.split("\n")[0]}`, ok: false, staged, shots: [] });
  }
}
/** Leave the field for the map screen: pick a card if one is offered, pause, quit. Returns why not, if it could not. */
async function quitRun(p: Page): Promise<string> {
  for (let i = 0; i < 20 && !(await p.locator("#quit").isVisible()); i++) {
    if (await p.locator("#result:not([hidden])").count()) {
      // The run is over already: its result screen leads back to the maps.
      await p.locator("#resultButtons button", { hasText: "เลือกแผนที่" }).click();
      return "";
    }
    if (await p.locator("#cards:not([hidden])").count()) { await p.waitForTimeout(400); await p.click("#choices button:nth-child(1)"); }
    else if (!(await p.locator("#paused:not([hidden])").count())) await p.keyboard.press("KeyP");
    await p.waitForTimeout(250);
  }
  if (!(await p.locator("#quit").isVisible())) {
    const why = await ev<string>(p, "JSON.stringify({ result: evo.field() && evo.field().result, battle: !!evo.battle(), shown: [...document.querySelectorAll('section:not([hidden]), [id]:not([hidden]).on')].map((e) => e.id) })");
    return `ปุ่มออกไม่ขึ้น ${why}`;
  }
  await p.click("#quit");
  return "";
}
const yes = (b: boolean): string => (b ? "ใช่" : "ไม่");
/** A field where no ants come until the check asks for them. */
const enterQuiet = async (p: Page): Promise<void> => {
  await p.click("#enter");
  await until(p, "evo.field()");
  await ev(p, "evo.field().nextOwn = 99; 0");
};
/** Put `n` strong ants round the player. */
const ring = (n: number, far: number): string => `(() => { const f = evo.field(); f.ants = []; for (let i = 0; i < ${n}; i++) { const t = i * 2 * Math.PI / ${n};
  const a = f.hatch("brute", 0, false, f.hero.x + Math.cos(t) * ${far}, f.hero.y + Math.sin(t) * ${far}); a.hp = a.max = 1e5; f.ants.push(a); } return 0; })()`;
const MY_TURN = "!!evo.battle() && !evo.battle().result && !document.querySelector('[data-move=attack]').disabled";
/** Start a battle the way the field does: a caught carrier, or an empty third wave. */
const startFight = async (p: Page, what: "soldier" | "queen"): Promise<void> => {
  await ev(p, what === "soldier"
    ? "(() => { const f = evo.field(); const a = f.hatch('runner', 0, false, 836, 490, true); a.hp = 0; f.ants = [a]; return 0; })()"
    : "Object.assign(evo.field(), { ants: [], squads: [], wave: 3, squadsSent: 3, resting: false }); 0");
  await until(p, MY_TURN);
};
const attackUntilOver = async (p: Page, each = "0"): Promise<void> => {
  for (let i = 0; i < 40; i++) {
    await until(p, `${MY_TURN} || !evo.battle() || evo.battle().result`);
    if (!(await ev(p, MY_TURN))) return;
    await ev(p, each);
    await p.click("[data-move=attack]");
  }
};

async function fieldChecks(b: Browser): Promise<void> {
  const G = "สนาม";
  const p = await open(b);
  await check("หน้าเลือกแผนที่", "เปลี่ยนแผนที่ได้ครบ 5 เผ่า", "ชื่อเปลี่ยนตามเผ่าที่เลือก", false, async () => {
    const names: string[] = [];
    const shots: string[] = [];
    for (const [i, t] of TRIBES.entries()) {
      await p.click(`.tribe:nth-child(${i + 1})`);
      names.push((await p.textContent("#place"))!);
      if (i === 0 || i === 4) {
        await settle(p);
        shots.push(await shot(p, `select-${t}`));
      }
    }
    return [new Set(names).size === 5, names.join(" · "), shots];
  });
  await check("หน้าเลือกแผนที่", "ระดับที่ยังไม่เปิดกดไม่ได้", "ผู้เล่นใหม่เลือกได้แค่ระดับ 1", false, async () => {
    const locked = await p.locator("#levels button:disabled").count();
    return [locked === 4, `ล็อก ${locked} จาก 5 ระดับ`];
  });
  await enterQuiet(p);
  await check(G, "เดินด้วยปุ่มและหยุดเมื่อปล่อย", "กด D แล้วไปทางขวา ปล่อยแล้วหยุด", false, async () => {
    const x0 = await ev<number>(p, "evo.field().hero.x");
    await p.keyboard.down("KeyD");
    await p.waitForTimeout(400);
    await p.keyboard.up("KeyD");
    await p.waitForTimeout(100);
    const x1 = await ev<number>(p, "evo.field().hero.x");
    await p.waitForTimeout(150);
    const stopped = x1 === (await ev<number>(p, "evo.field().hero.x"));
    return [x1 > x0 + 50 && stopped, `ไปทางขวา ${Math.round(x1 - x0)} หน่วย · หยุดนิ่ง: ${yes(stopped)}`];
  });
  await check(G, "โจมตีเองเมื่อมดเข้าใกล้", "มดเสียเลือดโดยไม่ต้องกดอะไร", true, async () => {
    await ev(p, ring(3, 110));
    await until(p, "evo.field().ants.some((a) => a.hp < a.max)");
    return [true, "มดเสียเลือดเอง", [await shot(p, "field-fight")]];
  });
  await check(G, "สกิลตีโดน แล้วผลักมดออก", "โดนครบ ผลักไปราว 170 หน่วย แล้วสกิลต้องพัก", true, async () => {
    await ev(p, "evo.field().nextSkill = 0; evo.field().cool.hit = 99; 0");
    await ev(p, ring(6, 130));
    await p.keyboard.press("Space");
    const r = await ev<{ hurt: number; far: number; rest: boolean }>(p, `(() => { const f = evo.field(); return { hurt: f.ants.filter((a) => a.hp < a.max).length,
      far: Math.max(...f.ants.map((a) => Math.hypot(a.x - f.hero.x, a.y - f.hero.y))), rest: !f.canSkill }; })()`);
    const s = await shot(p, "field-skill");
    return [r.hurt === 6 && r.far > 200 && r.far < 320 && r.rest, `โดน ${r.hurt} จาก 6 ตัว · จากระยะ 130 ไปอยู่ที่ ${Math.round(r.far)} · สกิลพักอยู่: ${yes(r.rest)}`, [s]];
  });
  await check(G, "LEVEL UP หยุดเกมและให้เลือกการ์ด", "เวลาหยุด มี 3 ใบ เลือกแล้วติดตัว", true, async () => {
    await ev(p, "evo.field().ants = []; evo.field().gems = 8; 0");
    await p.waitForSelector("#cards:not([hidden])");
    await settle(p);
    const t = await ev<number>(p, "evo.field().tick");
    await p.waitForTimeout(200);
    const frozen = t === (await ev<number>(p, "evo.field().tick"));
    const n = await p.locator("#choices button").count();
    const s = await shot(p, "field-cards");
    await p.click("#choices button:nth-child(2)");
    const fitted = await ev<number>(p, "Object.values(evo.field().level).reduce((a, b) => a + b, 0)");
    return [frozen && n === 3 && fitted === 1, `เวลาหยุด: ${yes(frozen)} · ให้เลือก ${n} ใบ · ติดตัว ${fitted} ใบ`, [s]];
  });
  await check(G, "พักเกมด้วย P", "เวลาหยุด และกดเล่นต่อได้", false, async () => {
    await p.keyboard.press("KeyP");
    const t = await ev<number>(p, "evo.field().tick");
    await p.waitForTimeout(250);
    const same = t === (await ev<number>(p, "evo.field().tick"));
    const s = await shot(p, "field-pause");
    await p.click("#resume");
    await until(p, `evo.field().tick > ${t}`);
    return [same, `เวลาหยุด: ${yes(same)} · เล่นต่อได้`, [s]];
  });
  await check(G, "ตี Carrier ครบ 3 ครั้ง", "ได้ชิ้นส่วนที่มันแบกทั้งชิ้น แล้วเข้า battle กับทหาร", true, async () => {
    await ev(p, "(() => { const f = evo.field(); f.hero.x = 836; f.hero.y = 490; f.cool.hit = 99; f.ants = [f.hatch('runner', 0, false, 600, 490, true)]; return 0; })()");
    await until(p, "evo.field().carrier && evo.field().carrier.found");
    await settle(p);
    const s = await shot(p, "field-carrier");
    await ev(p, "window.chase = setInterval(() => { const f = evo.field(), c = f && f.carrier; if (c) { f.hero.x = c.x - 40; f.hero.y = c.y; f.cool.hit = Math.min(f.cool.hit, 0.3); } }, 5); 0");
    await p.waitForSelector("#vs:not([hidden])");
    await ev(p, "clearInterval(chase)");
    await settle(p);
    const s2 = await shot(p, "field-ambush");
    const [name, got] = await ev<[string, number]>(p, "[evo.field().prizes.signature, evo.field().found[evo.field().prizes.signature] || 0]");
    await p.waitForSelector("#fight:not([hidden])");
    return [got === 1, `ได้ ${name} ${got} ชิ้น แล้วเข้า battle`, [s, s2]];
  });
  await p.context().close();
}

async function autoChecks(b: Browser): Promise<void> {
  const G = "AUTO";
  const p = await open(b);
  await enterQuiet(p);
  await check(G, "ผู้เล่นใหม่ยังใช้ AUTO ไม่ได้", "ปุ่มล็อก กดแล้วบอกว่าต้องชนะเองก่อน", false, async () => {
    await p.keyboard.press("KeyT");
    const on = await ev<boolean>(p, "evo.save().auto");
    const text = await p.locator("#autoText").textContent();
    const more = await p.locator("#bannerMore").textContent();
    const s = await shot(p, "auto-locked");
    return [!on && !!text?.includes("🔒") && !!more?.includes("ด้วยตัวเอง"), `เปิดได้: ${yes(on)} · ปุ่ม: ${text} · บอกว่า: ${more}`, [s]];
  });
  await ev(p, "evo.save().beat.ember = 1; evo.save().opinions.ember.kinds.brute = 1.9; evo.show(); 0");
  await p.click("#enter");
  await until(p, "evo.field()");
  await ev(p, "evo.field().nextOwn = 99; 0");
  const queen = await ev<string>(p, "JSON.stringify(evo.field().opinion)");
  await check(G, "ชนะระดับนั้นแล้ว AUTO เดินและเก็บของเอง", "ไม่กดอะไร หุ่นเดินไปเก็บชิ้นส่วน", true, async () => {
    await p.click("#auto");
    await ev(p, "(() => { const f = evo.field(); f.loot.push({ x: f.hero.x + 380, y: f.hero.y, gem: 0, kit: false, item: 'crimsonSeed', rich: false, pulled: false }); return 0; })()");
    await until(p, "(evo.field().found.crimsonSeed || 0) >= 1");
    const s = await shot(p, "auto-on");
    return [await ev<boolean>(p, "evo.save().auto"), "เดินไปเก็บ Crimson Seed ได้เอง", [s]];
  });
  await check(G, "กดปุ่มเดินแล้วคุมเองได้ทันที", "กด A ค้าง หุ่นไปทางซ้าย", false, async () => {
    const x0 = await ev<number>(p, "evo.field().hero.x");
    await p.keyboard.down("KeyA");
    await p.waitForTimeout(400);
    await p.keyboard.up("KeyA");
    const x1 = await ev<number>(p, "evo.field().hero.x");
    return [x1 < x0 - 50, `ไปทางซ้าย ${Math.round(x0 - x1)} หน่วย`];
  });
  await check(G, "การต่อสู้ยังต้องเล่นเอง", "AUTO ไม่กดท่าแทน เทิร์นไม่เดินเอง", true, async () => {
    await startFight(p, "soldier");
    await p.waitForTimeout(1500);
    const turn = await ev<number>(p, "evo.battle().turn");
    // Win the staged battle: losing it would end the run.
    await attackUntilOver(p, "(() => { const b = evo.battle(); b.you.hp = b.you.max; b.you.power = 1000; return 0; })()");
    return [turn === 1, `ผ่านไป 1.5 วินาที ยังอยู่เทิร์น ${turn}`];
  });
  await check(G, "ราชินีไม่จำนิสัยของ AUTO", "ออกจากรอบแล้วความจำของราชินีเท่าเดิม", true, async () => {
    // AUTO keeps playing; a lost run would hide the quit button, so the hero cannot fall here.
    await ev(p, "evo.field().hero.safe = 1e9; 0");
    await until(p, "!evo.battle()");
    await ev(p, "evo.field().hero.safe = 1e9; evo.field().opinion.kinds.runner = 1.7; 0");
    const why = await quitRun(p);
    if (why) return [false, why];
    const after = await ev<string>(p, "JSON.stringify(evo.save().opinions.ember)");
    return [after === queen, after === queen ? "เท่าเดิม" : `เปลี่ยนเป็น ${after}`];
  });
  await p.context().close();
}

async function utilityChecks(b: Browser): Promise<void> {
  const G = "เศษ Workshop และกระเป๋า";
  const p = await open(b);
  await check(G, "ประกอบเศษเป็นชิ้นส่วน", "เศษ 9 ใช้ 8 เหลือ 1 และได้ชิ้นส่วน 1 ชิ้น", true, async () => {
    await ev(p, "Object.assign(evo.save(), { forms: ['sprout', 'clawkit', 'blazefang'], active: 'blazefang' }); evo.save().frags.hydraulicArm = 9; 0");
    await p.click("#toEvo");
    await p.click("[aria-label=RAMCLAW]", { force: true });
    await settle(p);
    const s1 = await shot(p, "craft-before");
    const row = p.locator("#about .need", { hasText: "Hydraulic Arm" }).first();
    await row.locator("button", { hasText: "ประกอบ" }).click();
    const [frags, whole] = await ev<[number, number]>(p, "[evo.save().frags.hydraulicArm, evo.save().bag.hydraulicArm]");
    await p.click("#evoBack");
    return [frags === 1 && whole === 1, `เหลือเศษ ${frags} · ได้ชิ้นส่วน ${whole}`, [s1]];
  });
  await check(G, "Workshop ประกอบ Repair Kit", "Scrap 3 และ Gear Coin 6 หายไป ได้ Repair Kit 1", true, async () => {
    await ev(p, "Object.assign(evo.save().bag, { scrap: 5, gearCoin: 10 }); 0");
    await p.click("#toShop");
    await settle(p);
    const s1 = await shot(p, "shop");
    await p.locator("#recipes .recipe", { hasText: "Repair Kit" }).locator("button").click();
    const bag = await ev<Record<string, number>>(p, "evo.save().bag");
    return [bag.scrap === 2 && bag.gearCoin === 4 && bag.repairKit === 1, `Scrap ${bag.scrap} · Gear Coin ${bag.gearCoin} · Repair Kit ${bag.repairKit}`, [s1]];
  });
  await check(G, "จัดกระเป๋า", "ชนิดที่ 4 ใส่ไม่ได้ ใส่ชนิดเดิมเพิ่มได้", false, async () => {
    await ev(p, "Object.assign(evo.save().bag, { rocketBoost: 2, energyShield: 1 }); 0");
    await p.click("#shopBack");
    await p.click("#toShop");
    const plus = (name: string) => p.locator("#packing .recipe", { hasText: name }).locator("button", { hasText: "+" });
    await plus("Rocket Boost").click();
    const fourthOff = await plus("Energy Shield").isDisabled();
    await plus("Repair Kit").click();
    const pouch = await ev<Record<string, number>>(p, "evo.save().pouch");
    const s1 = await shot(p, "shop-pouch");
    return [fourthOff && pouch.repairKit === 3 && pouch.rocketBoost === 1, `กระเป๋า ${JSON.stringify(pouch)} · ชนิดที่ 4 กดไม่ได้: ${yes(fourthOff)}`, [s1]];
  });
  await p.click("#shopBack");
  await enterQuiet(p);
  await check(G, "Radar ในสนาม", "ไม่มี Carrier ไม่เสียของ · มี Carrier ชี้ทางและหัก 1", true, async () => {
    const key = async (item: string): Promise<void> => {
      const k = await ev<number>(p, `[...document.querySelectorAll('#pouch .use')].findIndex((b) => b.dataset.item === '${item}')`);
      await p.keyboard.press(`Digit${k + 4}`);
    };
    await key("radar");
    const kept = await ev<number>(p, "evo.save().pouch.radar || 0");
    await ev(p, "(() => { const f = evo.field(); f.ants = [f.hatch('runner', 0, false, 1300, 300, true)]; return 0; })()");
    await key("radar");
    await p.waitForTimeout(300);
    const [left, on] = await ev<[number, boolean]>(p, "[evo.save().pouch.radar || 0, evo.field().radarOn]");
    const s1 = await shot(p, "field-radar");
    return [kept === 1 && left === 0 && on, `ไม่มี Carrier: เหลือ ${kept} · มี Carrier: เหลือ ${left} ลูกศรชี้: ${yes(on)}`, [s1]];
  });
  await check(G, "Repair Kit ใน battle", "ใช้แทนท่า 1 เทิร์น เลือดเพิ่ม และหักของ 1", true, async () => {
    await startFight(p, "soldier");
    await ev(p, "evo.battle().you.hp = 20; 0");
    await p.click("#items .use");
    await until(p, "!document.getElementById('tally').classList.contains('on') && evo.battle() && evo.battle().turn === 2 || !evo.battle()");
    const [turn, kits] = await ev<[number, number]>(p, "[evo.battle() ? evo.battle().turn : 0, evo.save().pouch.repairKit || 0]");
    const s1 = await shot(p, "battle-item");
    await attackUntilOver(p);
    return [turn === 2 && kits === 2, `ไปเทิร์น ${turn} · Repair Kit เหลือ ${kits} จาก 3`, [s1]];
  });
  await check(G, "Tune-up ร่างที่มีแล้ว", "กด + ที่ HP แล้วได้ระดับ 1 เสียชิ้นส่วน 1 กับ Coin 10 และ HP ในสนามเพิ่ม 3%", true, async () => {
    await until(p, "!evo.battle()");
    const out = await quitRun(p);
    if (out) return [false, out];
    await ev(p, "(() => { const s = evo.save(); Object.assign(s, { forms: ['sprout', 'clawkit', 'blazefang'], active: 'blazefang' }); Object.assign(s.bag, { blazeHeart: 4, gearCoin: 50 }); return 0; })()");
    await p.click("#toEvo");
    await p.click("[aria-label=BLAZEFANG]", { force: true });
    await settle(p);
    await p.click(".tune [data-stat=hp] .plus");
    await settle(p);
    const s1 = await shot(p, "tune-up");
    const [hp, hearts, coins] = await ev<[number, number, number]>(p, "[evo.save().tune.blazefang?.hp ?? 0, evo.save().bag.blazeHeart ?? 0, evo.save().bag.gearCoin ?? 0]");
    await p.click("#evoBack");
    await p.click("#enter");
    await until(p, "evo.field()");
    const max = await ev<number>(p, "evo.field().maxHp");
    await quitRun(p);
    return [hp === 1 && hearts === 3 && coins === 40 && max === 216, `ระดับ HP ${hp} · Blaze Heart เหลือ ${hearts} · Coin เหลือ ${coins} · HP สนาม ${max} (ไม่อัป 210)`, [s1]];
  });
  await check(G, "ผสมร่างเดิมซ้ำเพื่อเลื่อนเกรด", "CLAWKIT เป็น High ใส่ชุดใหม่ และ Tune-up ได้ถึง 15", true, async () => {
    await ev(p, "(() => { const s = evo.save(); Object.assign(s.bag, { amberSeed: 1, featherClaw: 1 }); return 0; })()");
    await p.click("#toEvo");
    await p.click("[aria-label=CLAWKIT]", { force: true });
    await settle(p);
    const s1 = await shot(p, "grade-before");
    await p.locator("#about button", { hasText: "ผสมซ้ำ: HIGH" }).click();
    await p.waitForTimeout(1200);
    const s2 = await shot(p, "grade-fuse");
    await closeFuse(p);
    await settle(p);
    const s3 = await shot(p, "grade-after");
    const [grade, look, pips] = await ev<[number, number, number]>(p, "[evo.save().grade.clawkit ?? 0, document.querySelector('.grades .on')?.dataset.grade, document.querySelector('.tune [data-stat=hp] .pips').textContent.length]");
    await p.click("#evoBack");
    return [grade === 1 && Number(look) === 1 && pips === 15, `เกรด ${grade} · ใส่ชุด ${look} · ช่อง Tune-up ${pips}`, [s1, s2, s3]];
  });
  await check(G, "ชุด God และไอคอนใหม่", "RAMCLAW God มีออร่าในสนามและ battle ปุ่มสกิลและการ์ดใช้ไอคอน V9", true, async () => {
    await ev(p, "(() => { const s = evo.save(); s.forms.push('ramclaw'); s.active = 'ramclaw'; s.grade.ramclaw = 3; return 0; })()");
    await enterQuiet(p);
    await settle(p);
    const skill = await ev<string>(p, "document.getElementById('skill').style.backgroundImage");
    const s1 = await shot(p, "god-field");
    await ev(p, "(() => { const f = evo.field(); f.nextSkill = 0; const a = f.hatch('runner', 0, false, f.hero.x + 150, f.hero.y); a.hp = a.max = 1e5; f.ants.push(a); return 0; })()");
    await p.keyboard.press("Space");
    await p.waitForTimeout(80);
    const sFx = await shot(p, "god-skill-fx");
    await ev(p, "evo.field().gems = 8; 0");
    await p.waitForSelector("#cards:not([hidden])");
    await settle(p);
    const cardPics = await ev<number>(p, "[...document.querySelectorAll('#choices .icon')].filter((e) => e.style.backgroundImage.includes('icon-card-')).length");
    const s2 = await shot(p, "cards-icons");
    await p.click("#choices button:nth-child(1)");
    await startFight(p, "soldier");
    const s3 = await shot(p, "god-battle");
    await attackUntilOver(p, "(() => { const b = evo.battle(); b.you.hp = b.you.max; b.you.power = 1000; return 0; })()");
    await quitRun(p);
    const ok = skill.includes("icon-skill-rocket-salvo") && cardPics === 3;
    return [ok, `ปุ่มสกิล: ${skill.match(/icon-[\w-]+/)?.[0] ?? "ไม่มี"} · การ์ดมีภาพ ${cardPics} จาก 3`, [s1, sFx, s2, s3]];
  });
  await check(G, "God Combat FX ร่าง tier 5", "SIEGEMANE God มีวงออร่าที่พื้น effect ตอนโจมตีปกติ และท่าไม้ตายชุดใหม่ ทั้งในสนามและ battle", true, async () => {
    await ev(p, "(() => { const s = evo.save(); for (const f of ['siegemane', 'bastion']) if (!s.forms.includes(f)) s.forms.push(f); s.active = 'siegemane'; s.grade.siegemane = 3; s.grade.bastion = 3; return 0; })()");
    await enterQuiet(p);
    await settle(p);
    await ev(p, "(() => { const f = evo.field(); const a = f.hatch('brute', 0, false, f.hero.x + 120, f.hero.y); a.hp = a.max = 1e5; f.ants = [a]; return 0; })()");
    await until(p, "evo.field().time - evo.field().hero.swing < 0.1");
    await p.waitForTimeout(110);
    const s1 = await shot(p, "godfx-field-attack");
    await ev(p, "evo.field().nextSkill = 0; 0");
    await p.keyboard.press("Space");
    // the ultimate's impact frame
    await p.waitForFunction("evo.stage().fxs.some((f) => f.name.includes('ultimate') && evo.stage().last >= f.at + 3 * f.ms)", null, { polling: 5 });
    const s2 = await shot(p, "godfx-field-ultimate");
    await startFight(p, "soldier");
    await ev(p, "(() => { const b = evo.battle(); b.you.hp = b.you.max = 1e5; b.ant.hp = b.ant.max = 1e5; return 0; })()");
    await settle(p);
    const s3 = await shot(p, "godfx-battle");
    await p.click("[data-move=attack]");
    await p.waitForTimeout(470);
    const s4 = await shot(p, "godfx-battle-attack");
    await until(p, MY_TURN);
    await p.click("[data-move=skill]");
    await p.waitForTimeout(470);
    const s5 = await shot(p, "godfx-battle-ultimate");
    await attackUntilOver(p, "(() => { const b = evo.battle(); b.you.hp = b.you.max; b.you.power = 1e6; return 0; })()");
    await quitRun(p);
    // Bastion: its ultimate is drawn on the robot itself
    await ev(p, "(() => { const s = evo.save(); s.active = 'bastion'; return 0; })()");
    await enterQuiet(p);
    await startFight(p, "soldier");
    await ev(p, "(() => { const b = evo.battle(); b.you.hp = b.you.max = 1e5; b.ant.hp = b.ant.max = 1e5; return 0; })()");
    await p.click("[data-move=skill]");
    await p.waitForTimeout(470);
    const s6 = await shot(p, "godfx-bastion-ultimate");
    await attackUntilOver(p, "(() => { const b = evo.battle(); b.you.hp = b.you.max; b.you.power = 1e6; return 0; })()");
    await quitRun(p);
    const got = await ev<string[]>(p, "[...new Set(performance.getEntriesByType('resource').map((r) => r.name.match(/fx-god-[a-z-]+/)?.[0]).filter(Boolean))].sort()");
    await ev(p, "(() => { const s = evo.save(); s.active = 'ramclaw'; return 0; })()");
    const want = ["god-attack-siegemane", "god-aura-siegemane", "god-ultimate-siegemane", "god-aura-bastion", "god-ultimate-bastion"];
    return [want.every((w) => got.includes(`fx-${w}`)), `โหลดภาพ God FX ${got.length} ชุด: ${got.map((x) => x.slice(7)).join(", ")}`, [s1, s2, s3, s4, s5, s6]];
  });
  await check(G, "Danger Event: มดกลายพันธุ์", "มดกลายพันธุ์ไล่จับหุ่น ฉาก battle มืดลง แพ้แล้วเสียแค่ HP ไม่จบรอบ", true, async () => {
    await ev(p, "(() => { const s = evo.save(); s.grade.ramclaw = 0; return 0; })()");
    await enterQuiet(p);
    await ev(p, "(() => { const f = evo.field(); const x = f.hero.x + 460, y = f.hero.y; f.mutant = { kind: 'berserk', x, y, px: x, py: y, face: -1, until: f.time + 20, turn: 0, dx: 0, dy: 0, rush: 1 }; f.events.push({ t: 'mutant' }); return 0; })()");
    await p.waitForTimeout(700);
    const s1 = await shot(p, "danger-field");
    await until(p, MY_TURN);
    const name = await ev<string>(p, "document.getElementById('antName').textContent");
    const s2 = await shot(p, "danger-battle");
    await ev(p, "(() => { const b = evo.battle(); b.you.hp = 1; return 0; })()");
    await p.click("[data-move=attack]");
    await p.waitForTimeout(420);
    const s3 = await shot(p, "danger-strike");
    await until(p, "!evo.battle() || !!evo.battle().result");
    await p.waitForTimeout(1200);
    const s4 = await shot(p, "danger-lost");
    await until(p, "!evo.battle()");
    const [result, hp, max] = await ev<[string | null, number, number]>(p, "[evo.field().result, evo.field().hero.hp, evo.field().maxHp]");
    await quitRun(p);
    const ok = name.includes("BERSERK") && result === null && hp === Math.round(max * 0.15);
    return [ok, `ศัตรู: ${name} · แพ้แล้วรอบยังเล่นต่อ: ${result === null ? "ใช่" : "ไม่"} · HP ${hp}/${max}`, [s1, s2, s3, s4]];
  });
  await p.context().close();
}

async function battleChecks(b: Browser): Promise<void> {
  const G = "Battle";
  const p = await open(b);
  await enterQuiet(p);
  await startFight(p, "soldier");
  const MOVES = ["attack", "guard", "skill"] as const;
  for (const mine of MOVES) {
    for (const theirs of MOVES) {
      const edge = Math.sign(PAY[mine][theirs] - PAY[theirs][mine]);
      const expect = edge > 0 ? "มดเสียเลือดมากกว่าเรา" : edge < 0 ? "เราเสียเลือดมากกว่ามด" : "เสียเลือดเท่ากัน";
      await check(G, `${mine.toUpperCase()} เจอ ${theirs.toUpperCase()}`, expect, true, async () => {
        await until(p, MY_TURN);
        // Equal strength and a fixed choice for the ant, to see the rule alone.
        await ev(p, `(() => { const b = evo.battle(); for (const s of [b.you, b.ant]) Object.assign(s, { hp: 1000, max: 1000, power: 20, wait: 0 }); b.plan = "${theirs}"; document.querySelector("[data-move=skill]").disabled = false; return 0; })()`);
        await p.click(`[data-move=${mine}]`);
        const [you, ant] = await ev<[number, number]>(p, "[1000 - evo.battle().you.hp, 1000 - evo.battle().ant.hp]");
        await p.waitForSelector("#tally.on");
        const shots = edge > 0 ? [await shot(p, `battle-${mine}-${theirs}`)] : [];
        return [Math.sign(ant - you) === edge, `เราเสีย ${you} · มดเสีย ${ant}`, shots];
      });
    }
  }
  await check(G, "สกิลต้องพัก 2 เทิร์น", "ใช้แล้วกดซ้ำทันทีไม่ได้", true, async () => {
    await until(p, MY_TURN);
    await ev(p, "evo.battle().you.wait = 0; document.querySelector('[data-move=skill]').disabled = false; 0");
    const free: boolean[] = [];
    for (const m of ["skill", "guard", "guard"]) {
      await until(p, MY_TURN);
      await p.click(`[data-move=${m}]`);
      await until(p, MY_TURN);
      free.push(await p.isEnabled("[data-move=skill]"));
      if (m === "skill") await shot(p, "battle-rest");
    }
    return [free.join() === "false,false,true", `กดได้หลังผ่านไป ${free.indexOf(true)} เทิร์น`, ["shots/battle-rest.jpg"]];
  });
  await check(G, "ชนะทหารแล้วกลับสนาม", "ได้ชิ้นส่วนและเล่นต่อได้", true, async () => {
    const t = await ev<number>(p, "evo.field().tick");
    await attackUntilOver(p, "evo.battle().ant.hp = 1; evo.battle().you.hp = 1000; 0");
    await p.waitForSelector("#vs:not([hidden])");
    await settle(p);
    const more = (await p.textContent("#vsMore"))!;
    const s = await shot(p, "battle-won");
    await p.waitForSelector("#hud:not([hidden])");
    await until(p, `evo.field().tick > ${t}`);
    return [more.startsWith("ได้"), more, [s]];
  });
  await check(G, "แพ้ราชินีแล้วจบรอบ", "ขึ้น DEFEATED และของที่เก็บได้ในด่านเข้า save ตอนจบด่าน", true, async () => {
    await startFight(p, "queen");
    await settle(p);
    const s = await shot(p, "battle-queen");
    const bag = await ev<string>(p, "JSON.stringify(evo.save().bag)");
    await attackUntilOver(p, "evo.battle().you.hp = 1; 0");
    await p.waitForSelector("#result:not([hidden])");
    await settle(p);
    const title = (await p.textContent("#resultTitle"))!;
    // The save is what it was before the run, plus everything the field found.
    const kept = await ev<boolean>(p, `(() => { const want = ${bag}; const f = evo.field(); const now = evo.save().bag;
      for (const [i, n] of Object.entries(f.found)) want[i] = (want[i] ?? 0) + n;
      return Object.keys(f.found).length > 0 && Object.keys(want).length === Object.keys(now).length && Object.keys(want).every((i) => want[i] === now[i]); })()`);
    return [title === "DEFEATED" && kept, `${title} · ของในด่านเข้า save ครบ: ${yes(kept)}`, [s, await shot(p, "battle-lost")]];
  });
  await p.context().close();
}

async function evolutionChecks(b: Browser): Promise<void> {
  const G = "วิวัฒน์และ save";
  const p = await open(b);
  const state = "JSON.stringify([evo.save().forms, evo.save().bag, evo.save().active])";
  await p.click("#toEvo");
  await check(G, "ชิ้นส่วนไม่พอ", "ไม่มีปุ่ม EVOLVE", false, async () => {
    await p.click("[aria-label=FINBIT]");
    await settle(p);
    const n = await p.locator("#about button").count();
    return [n === 0, n ? "มีปุ่มทั้งที่ของไม่พอ" : "ไม่มีปุ่ม และบอกว่าขาดอะไร", [await shot(p, "evo-short")]];
  });
  await check(G, "วิวัฒน์ครบ 20 ร่างด้วยปุ่มจริง", "ทุกร่างไปถึงได้", true, async () => {
    await ev(p, `for (const i of ${JSON.stringify(ITEMS)}) evo.save().bag[i] = 99; 0`);
    const shots: string[] = [];
    for (const f of FORM_IDS.slice(1)) {
      await p.click(`[aria-label=${FORMS[f].name}]`, { force: true }); // forms that are ready pulse
      await p.locator("#about button", { hasText: "EVOLVE" }).first().click();
      if (f === "siegemane") {
        await p.waitForTimeout(900); // the parts are in the air
        shots.push(await shot(p, "evo-fusing"));
        await p.waitForTimeout(2600); // the show has ended by itself
        shots.push(await shot(p, "evo-now"));
      }
      await closeFuse(p);
    }
    const n = await ev<number>(p, "evo.save().forms.length");
    return [n === 20, `ได้ ${n} จาก 20 ร่าง`, [...shots, await shot(p, "evo-all")]];
  });
  await check(G, "การวิวัฒน์ใช้ชิ้นส่วน", "ชิ้นส่วนลดลงและไม่ติดลบ", true, async () => {
    const bag = Object.values(await ev<Record<string, number>>(p, "evo.save().bag"));
    const used = bag.filter((n) => n < 99).length;
    return [used > 0 && bag.every((n) => n >= 0), `ใช้ไป ${used} ชนิด ชนิดที่เหลือน้อยสุดมี ${Math.min(...bag)} จาก 99`];
  });
  await check(G, "เปิดหน้าใหม่แล้ว save ยังอยู่", "ร่างและชิ้นส่วนเท่าเดิม", false, async () => {
    const was = await ev<string>(p, state);
    await p.reload();
    await p.waitForSelector("#loading", { state: "hidden" });
    const same = was === (await ev<string>(p, state));
    return [same, `เท่าเดิม: ${yes(same)}`];
  });
  for (const form of FORM_IDS.filter((f) => FORMS[f].tier === 5)) {
    const { name, tribe } = FORMS[form];
    await check("ร่าง tier 5", `สกิลของ ${name}`, "มดเสียเลือด หรือโล่ทำงาน", true, async () => {
      await ev(p, `evo.save().active = "${form}"; evo.show(); 0`);
      await p.click(`.tribe:nth-child(${TRIBES.indexOf(tribe!) + 1})`);
      await enterQuiet(p);
      await ev(p, "evo.field().cool.hit = 99; 0"); // only the skill may hurt
      await ev(p, ring(8, 150));
      await p.keyboard.press("Space");
      await p.waitForTimeout(180);
      const s = await shot(p, `form-${form}`);
      await p.waitForTimeout(900);
      const [hurt, shield] = await ev<[number, boolean]>(p, "(() => { const f = evo.field(); return [f.ants.reduce((a, x) => a + x.max - x.hp, 0), f.hero.shield > f.time]; })()");
      return [hurt > 0 || shield, shield ? "โล่ทำงาน" : `ดาเมจรวม ${Math.round(hurt)}`, [s]];
    });
  }
  await p.context().close();
  await check(G, "save เสียหาย", "เกมยังเปิดได้ด้วย save ใหม่", true, async () => {
    const q = await open(b, {}, "localStorage.setItem('metal-evo', '{broken')");
    const forms = await ev<string>(q, "evo.save().forms.join()");
    await q.context().close();
    return [forms === "sprout", `เริ่มใหม่ที่ ${forms.toUpperCase()}`];
  });
}

/** What is kept, and when: loot at the end of a run only, and the save as a code in the player's hands. */
async function saveChecks(b: Browser): Promise<void> {
  const G = "การบันทึก";
  const p = await open(b);
  const stored = "JSON.parse(localStorage.getItem('metal-evo') ?? '{}')";
  await check(G, "ของกลางด่านยังไม่เข้า save", "เก็บ Scrap 3 ในสนาม: save ยังไม่มี · ออกกลางด่าน: ไม่ได้ของ", true, async () => {
    await enterQuiet(p);
    await ev(p, "evo.field().gain('scrap', 3); 0");
    await until(p, "document.querySelectorAll('#gains .gain').length > 0 || evo.field().events.length === 0");
    const during = await ev<number>(p, `(evo.save().bag.scrap ?? 0) + (${stored}.bag?.scrap ?? 0)`);
    await p.keyboard.press("KeyP");
    await p.waitForSelector("#paused:not([hidden])");
    const s = await shot(p, "save-pause");
    const why = await quitRun(p);
    const after = await ev<number>(p, `(evo.save().bag.scrap ?? 0) + (${stored}.bag?.scrap ?? 0)`);
    return [!why && during === 0 && after === 0, `${why || "ออกจากด่านแล้ว"} · Scrap ใน save ระหว่างเล่น ${during} หลังออก ${after}`, [s]];
  });
  await check(G, "จบด่านแล้วของเข้า save", "ชนะราชินี: Scrap 3 อยู่ใน save และยังอยู่หลังเปิดหน้าใหม่", true, async () => {
    await enterQuiet(p);
    await ev(p, "evo.field().gain('scrap', 3); 0");
    await startFight(p, "queen");
    await attackUntilOver(p, "evo.battle().ant.hp = 1; evo.battle().you.hp = 1000; 0");
    await p.waitForSelector("#result:not([hidden])");
    await settle(p);
    const s = await shot(p, "save-result");
    const [scrap, runs] = await ev<[number, number]>(p, `[${stored}.bag?.scrap ?? 0, ${stored}.runs]`);
    await p.reload();
    await p.waitForSelector("#loading", { state: "hidden" });
    const back = await ev<number>(p, "evo.save().bag.scrap ?? 0");
    return [scrap >= 3 && runs === 1 && back === scrap, `Scrap ใน save ${scrap} · รอบที่เล่น ${runs} · หลังเปิดหน้าใหม่ ${back}`, [s]];
  });
  await check(G, "รหัส save: เริ่มใหม่แล้วโหลดคืน", "กดครั้งเดียวไม่ลบ · กดสองครั้งลบ · วางรหัสเดิมแล้วได้ save เดิม · รหัสผิดไม่เปลี่ยนอะไร", false, async () => {
    const state = "JSON.stringify(evo.save())";
    const was = await ev<string>(p, state);
    await p.click("#toSave");
    await settle(p);
    const s1 = await shot(p, "save-panel");
    const code = await p.inputValue("#saveCode");
    await p.click("#saveNew");
    const once = was === (await ev<string>(p, state));
    const s2 = await shot(p, "save-ask");
    await p.click("#saveNew");
    const wiped = await ev<boolean>(p, `evo.save().runs === 0 && !evo.save().bag.scrap && ${stored}.runs === 0`);
    await p.fill("#saveCode", "MEVO.not-a-save");
    await p.click("#saveLoad");
    await p.click("#saveLoad");
    const refused = await ev<boolean>(p, "evo.save().runs === 0");
    await p.fill("#saveCode", `${code.slice(0, 30)}\n${code.slice(30)}`);
    await p.click("#saveLoad");
    const asked = await ev<boolean>(p, "evo.save().runs === 0");
    await p.click("#saveLoad");
    const same = was === (await ev<string>(p, state)) && was === (await ev<string>(p, `JSON.stringify(${stored})`));
    await p.click("#saveBack");
    const shut = await p.locator("#saves").isHidden();
    return [code.startsWith("MEVO.") && once && wiped && refused && asked && same && shut,
      `กดครั้งเดียวไม่ลบ: ${yes(once)} · กดสองครั้งลบ: ${yes(wiped)} · รหัสผิดถูกปฏิเสธ: ${yes(refused)} · โหลดต้องกดยืนยัน: ${yes(asked)} · ได้ save เดิมคืน: ${yes(same)}`, [s1, s2]];
  });
  await p.context().close();
}

/** Can every button be reached, on every screen? Something may lie over it. */
async function reachChecks(b: Browser): Promise<void> {
  const p = await open(b);
  const covered = (): Promise<[number, string[]]> => ev(p, `(() => { const all = [...document.querySelectorAll("button")].filter((e) => e.checkVisibility());
    return [all.length, all.filter((e) => { const r = e.getBoundingClientRect(); return !e.contains(document.elementFromPoint(r.left + r.width / 2, r.top + r.height / 2)); }).map((e) => e.id || e.getAttribute("aria-label") || e.textContent)]; })()`);
  const look = (screen: string, go: () => Promise<unknown>): Promise<void> => check("ปุ่มกดถึงจริง", `หน้า ${screen}`, "ไม่มีอะไรบังปุ่ม", false, async () => {
    await go();
    const [n, bad] = await covered();
    return [n > 0 && !bad.length, bad.length ? `ถูกบัง: ${bad.join(", ")}` : `กดถึงครบ ${n} ปุ่ม`];
  });
  await look("เลือกแผนที่", async () => undefined);
  await look("EVOLUTION", () => p.click("#toEvo"));
  await check("ปุ่มกดถึงจริง", "ย้อนกลับจาก EVOLUTION", "กลับไปหน้าเลือกแผนที่", false, async () => {
    await p.click("#evoBack");
    const back = await p.isVisible("#select");
    return [back, `กลับแล้ว: ${yes(back)}`];
  });
  await look("สนาม", () => enterQuiet(p));
  await look("battle", () => startFight(p, "soldier"));
  await p.context().close();
}

async function screenChecks(b: Browser): Promise<void> {
  const G = "มือถือและหน้าจอ";
  const p = await open(b, { viewport: { width: 844, height: 390 }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
  const cdp = await p.context().newCDPSession(p);
  const touch = (type: "touchStart" | "touchMove" | "touchEnd", at: { x: number; y: number }[] = []): Promise<unknown> => cdp.send("Input.dispatchTouchEvent", { type, touchPoints: at });
  await check(G, "แตะเลือกแผนที่และ ENTER", "เข้าสนามด้วยการแตะ", false, async () => {
    await p.tap(".tribe:nth-child(3)");
    await settle(p);
    const s = await shot(p, "phone-select");
    await p.tap("#enter");
    await until(p, "evo.field()");
    return [true, `เข้าสนาม ${await ev<string>(p, "evo.field().tribe.toUpperCase()")} ได้`, [s]];
  });
  await check(G, "ภาพพอดีจอมือถือ", "กระดานอยู่ในจอทั้งหมด ใน 4 ขนาดจอ", false, async () => {
    const got: string[] = [];
    let fits = true;
    for (const [width, height] of [[667, 375], [844, 390], [915, 412], [1180, 820]] as const) {
      const q = await open(b, { viewport: { width, height }, hasTouch: true, isMobile: true, deviceScaleFactor: 2 });
      const r = await ev<number[]>(q, `(() => { const r = document.getElementById("board").getBoundingClientRect(); return [r.left, r.top, r.right, r.bottom]; })()`);
      const ok = r[0]! > -1 && r[1]! > -1 && r[2]! < width + 1 && r[3]! < height + 1;
      fits &&= ok;
      got.push(`${width}×${height} ${ok ? "พอดี" : "ล้น"}`);
      await q.context().close();
    }
    return [fits, got.join(" · ")];
  });
  await check(G, "แตะค้างเป็นคันโยก", "ลากขวาแล้วไปขวา ปล่อยแล้วหยุด", false, async () => {
    const x0 = await ev<number>(p, "evo.field().hero.x");
    await touch("touchStart", [{ x: 300, y: 230 }]);
    await touch("touchMove", [{ x: 350, y: 230 }]);
    await settle(p);
    const seen = await p.isVisible("#stick");
    const s = await shot(p, "phone-stick");
    await touch("touchEnd");
    await p.waitForTimeout(100);
    const x1 = await ev<number>(p, "evo.field().hero.x");
    await p.waitForTimeout(150);
    const stopped = x1 === (await ev<number>(p, "evo.field().hero.x"));
    return [seen && x1 > x0 + 40 && stopped, `เห็นคันโยก: ${yes(seen)} · ไปขวา ${Math.round(x1 - x0)} หน่วย · หยุดนิ่ง: ${yes(stopped)}`, [s]];
  });
  await check(G, "ปุ่มใหญ่พอสำหรับนิ้ว", "ด้านที่แคบที่สุดไม่ต่ำกว่า 44 px", true, async () => {
    const side = (q: string): Promise<number> => ev<number>(p, `(() => { const r = document.querySelector("${q}").getBoundingClientRect(); return Math.round(Math.min(r.width, r.height)); })()`);
    const size: [string, number][] = [["เรียกมด", await side("#call")], ["สกิล", await side("#skill")], ["พัก", await side("#pause")]];
    await ev(p, "evo.field().gems = 8; 0");
    await p.waitForSelector("#cards:not([hidden])");
    await settle(p);
    size.push(["การ์ด", await side("#choices button")]);
    return [size.every(([, n]) => n >= 44), size.map(([q, n]) => `${q} ${n}`).join(" · "), [await shot(p, "phone-cards")]];
  });
  await check(G, "จอแนวตั้ง", "ขอให้หมุนเครื่อง", false, async () => {
    await p.setViewportSize({ width: 390, height: 844 });
    await settle(p);
    const asks = await p.isVisible("#turn");
    return [asks, `แสดงคำขอ: ${yes(asks)}`, [await shot(p, "phone-portrait")]];
  });
  await p.context().close();
  await check(G, "จอ 1920×1080", "ไม่มีปุ่มล้นจอ", false, async () => {
    const q = await open(b, { viewport: { width: 1920, height: 1080 } });
    await q.click(".tribe:nth-child(4)");
    await settle(q);
    const over = await ev<number>(q, `[...document.querySelectorAll("#select button")].filter((e) => { const r = e.getBoundingClientRect(); return r.left < 0 || r.top < 0 || r.right > innerWidth + 1 || r.bottom > innerHeight + 1; }).length`);
    const s = await shot(q, "big-select");
    await q.context().close();
    return [!over, `ล้นจอ ${over} ปุ่ม`, [s]];
  });
  for (const old of ["fort", "kingdom"]) {
    await check("เกมก่อนหน้า", `/${old} ยังเล่นได้`, "กดเริ่มแล้วเวลาเดิน", false, async () => {
      const q = await open(b);
      await q.goto(HOME + old);
      await q.click("#play");
      const t = await q.textContent("#time");
      await until(q, `document.getElementById("time").textContent !== ${JSON.stringify(t)}`);
      const s = await shot(q, `old-${old}`);
      await q.context().close();
      return [true, "เวลาเดิน", [s]];
    });
  }
}

/** Alone, before anything else runs. */
async function speed(b: Browser): Promise<Results["perf"]> {
  const p = await open(b, { viewport: { width: 1366, height: 768 } });
  await enterQuiet(p);
  const out: Results["perf"] = [];
  for (const n of [15, 60]) {
    out.push(await ev(p, `new Promise((done) => { const f = evo.field(); f.gems = -1e6; for (const c in f.level) f.level[c] = 3;
      const keep = () => { f.hero.hp = f.maxHp; while (f.ants.length < ${n}) f.ants.push(f.hatch(["runner", "brute", "spitter"][f.ants.length % 3], 0, true, 300 + (f.ants.length * 97) % 1000, 480)); for (const a of f.ants) a.hp = a.max; };
      const t = []; let prev = performance.now(); const go = (now) => { keep(); t.push(now - prev); prev = now; if (t.length < 360) return requestAnimationFrame(go);
        t.splice(0, 60); t.sort((a, b) => a - b); done({ ants: ${n}, median: t[150], p95: t[285], worst: t[299] }); }; requestAnimationFrame(go); })`));
  }
  await shot(p, "speed-60");
  await p.context().close();
  return out;
}

rmSync(`${OUT}shots`, { recursive: true, force: true });
mkdirSync(`${OUT}shots`, { recursive: true });
if (FILM) rmSync(`${OUT}videos`, { recursive: true, force: true });
const server = await start(PORT, "127.0.0.1");
const browser = await chromium.launch({ channel: "msedge", headless: true });
try {
  const perf = await speed(browser);
  // Every player and every set of checks has its own browser context, so saves never mix.
  // Filming costs a lot of CPU: fewer players at once, or clicks start to time out.
  const at = Math.min(FILM ? 2 : 5, Math.max(1, Math.floor(cpus().length / 3)));
  const maps = process.argv.includes("checks") ? [] : [...TRIBES];
  await Promise.all(Array.from({ length: at }, async () => {
    for (let t = maps.shift(); t; t = maps.shift()) await playMap(browser, t);
  }));
  await Promise.all([fieldChecks, autoChecks, utilityChecks, battleChecks, evolutionChecks, saveChecks, reachChecks, screenChecks].map((go) => go(browser)));

  runs.sort((a, b) => TRIBES.indexOf(a.tribe) - TRIBES.indexOf(b.tribe) || a.n - b.n);
  rmSync(`${OUT}videos/raw`, { recursive: true, force: true });
  if (!FILM) {
    // Keep the videos of the last filmed run while their files are still there.
    try {
      const last = (JSON.parse(readFileSync(`${OUT}results.json`, "utf8")) as Results).videos ?? [];
      videos.push(...last.filter((v) => existsSync(`${OUT}${v.file}`)));
    } catch {
      // No earlier results.
    }
  }
  videos.sort((a, b) => TRIBES.indexOf(a.tribe) - TRIBES.indexOf(b.tribe));
  const results: Results = { date: new Date().toLocaleDateString("sv"), browser: `Edge ${browser.version()}`, perf, runs, checks, errors, videos };
  writeFileSync(`${OUT}results.json`, JSON.stringify(results, null, 1));
  let notes = "";
  try {
    notes = readFileSync(`${OUT}notes.html`, "utf8");
  } catch {
    // Nobody has written notes yet.
  }
  writeFileSync(`${OUT}index.html`, report(results, notes));
  for (const r of runs) console.log(r.tribe, r.n, r.form, r.won ? "won" : `lost in wave ${r.wave}`, `${r.seconds}s kills ${r.kills} cards ${r.cards} duels [${r.duels}] parts ${r.parts} frame ${r.frame.toFixed(1)} evolved ${r.evolved}`);
  for (const c of checks) console.log(c.ok ? "ok  " : "FAIL", c.group, "|", c.name, "|", c.got);
  console.log(JSON.stringify(perf), "side by side", at, "errors", errors);
} finally {
  await browser.close();
  server.stop();
}
process.exit(checks.every((c) => c.ok) && !errors.length ? 0 : 1);
