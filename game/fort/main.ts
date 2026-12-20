/** The page: keys, buttons, the clock, and what is written on the screen. The rules are in sim.ts. */
import { CARDS, Fort, HZ, KINDS, MAX_LEVEL, type Event } from "./sim.ts";
import { mute, play, wake } from "./sound.ts";
import { ANT, CARD, clock, SCENE, TIP } from "./text.ts";
import { SCENE_SECONDS, View } from "./view.ts";

const $ = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;
const view = new View($<HTMLCanvasElement>("field"));
const asked = new URLSearchParams(location.search).get("seed");
const newGame = (): Fort => new Fort(asked && /^\d{1,9}$/.test(asked) ? Number(asked) : Math.floor(Math.random() * 1e9));

let fort = newGame();
let playing = false;
let paused = false;
let quiet = false;
let late = 0; // seconds of play not simulated yet
let last = 0;
let scene = 0;
let endAt = 0;
let offeredAt = 0;
let hush = 0;
const keys = new Set<string>();
let finger: { x: number; y: number } | null = null;

// A private window may refuse storage: then there is simply no record.
const store = {
  get best(): number {
    try { return Number(localStorage.getItem("fort-best")) || 0; } catch { return 0; }
  },
  set best(v: number) {
    try { localStorage.setItem("fort-best", String(v)); } catch { /* no record */ }
  },
};

// -------------------------------------------------------------------- playing

function begin(): void {
  wake();
  fort = newGame();
  view.reset();
  [playing, paused, late, scene, endAt] = [true, false, 0, 0, 0];
  for (const id of ["start", "end", "cards", "paused"]) $(id).hidden = true;
  $("hud").hidden = false;
  fitted();
  say("เดินด้วย W A S D หรือแตะค้าง หุ่นยิงเอง", "พร้อมแล้วกด Space เรียกมด ได้ของมากกว่ารอมันมาเอง", false, 9000);
}

function call(): void {
  if (playing && !paused) fort.call();
}

function choose(i: number): void {
  // A short wait, so that a tap meant for the fight does not choose by accident.
  if (!playing || paused || performance.now() - offeredAt < 300) return;
  if (!fort.choose(i)) return;
  $("cards").hidden = true;
  fitted();
  hear();
}

function pause(on: boolean): void {
  if (!playing || fort.over) return;
  paused = on;
  $("paused").hidden = !on;
}

function steer(): void {
  const down = (...codes: string[]): number => Number(codes.some((c) => keys.has(c)));
  let x = down("KeyD", "ArrowRight") - down("KeyA", "ArrowLeft");
  let y = down("KeyS", "ArrowDown") - down("KeyW", "ArrowUp");
  if (!x && !y && finger) {
    [x, y] = [finger.x - innerWidth / 2, finger.y - innerHeight / 2];
    if (Math.hypot(x, y) < 18) x = y = 0;
  }
  fort.walk(x, y);
}

function hear(): void {
  for (const e of fort.events) {
    view.event(e);
    react(e);
  }
  fort.events = [];
}

function react(e: Event): void {
  if (e.t === "shot" || e.t === "boom" || e.t === "zap" || e.t === "kill" || e.t === "hurt" || e.t === "card") play(e.t);
  else if (e.t === "pick") play(e.kit ? "kit" : "pick");
  else if (e.t === "wave") {
    play("horn");
    const { main, called, learned } = e.wave;
    say(
      `${called ? "คุณเรียก" : "มดบุกมาเอง!"} ${ANT[main]}`,
      learned ? `ราชินีจำได้ว่ามันทำคุณเจ็บที่สุด · ${TIP[main]}` : TIP[main],
      !called,
    );
  } else if (e.t === "offer") offer();
  else if (e.t === "end") {
    play("end");
    view.explode(fort.robot.x, fort.robot.y);
    endAt = performance.now() + 1100;
  }
}

function offer(): void {
  play("offer");
  offeredAt = performance.now();
  $("choices").replaceChildren(...fort.offer.map((o, i) => {
    const b = document.createElement("button");
    const level = o === "fix" ? 0 : fort.level[o];
    const parts = {
      icon: CARD[o].icon,
      name: CARD[o].name,
      what: CARD[o].what,
      pips: o === "fix" ? "" : level ? "●".repeat(level + 1) + "○".repeat(MAX_LEVEL - level - 1) : "ใหม่!",
      key: String(i + 1),
    };
    for (const [cls, text] of Object.entries(parts)) {
      const s = document.createElement("span");
      s.className = cls;
      s.textContent = text;
      b.append(s);
    }
    b.onclick = () => choose(i);
    return b;
  }));
  $("cards").hidden = false;
}

function finish(): void {
  endAt = 0;
  playing = false;
  const best = store.best;
  const record = fort.time > best;
  if (record) store.best = fort.time;
  $("endTime").textContent = clock(fort.time);
  $("record").textContent = !record ? `สถิติของคุณ ${clock(best)}` : best ? "สถิติใหม่!" : "สถิติแรกของคุณ";
  const feared = KINDS.reduce((a, b) => (fort.opinion[b] > fort.opinion[a] ? b : a));
  $("endStats").textContent = `ล้มมด ${fort.kills} ตัว · เรียกมด ${fort.called} ครั้ง · การ์ด ${fort.cards} ใบ`;
  $("lesson").textContent = `ราชินีเชื่อว่าตัวที่ปราบคุณได้ดีที่สุดคือ${ANT[feared]}`;
  $("hud").hidden = true;
  $("end").hidden = false;
}

// -------------------------------------------------------------------- the screen

function say(title: string, more: string, danger = false, ms = 3800): void {
  $("bannerTitle").textContent = title;
  $("bannerMore").textContent = more;
  $("banner").classList.toggle("danger", danger);
  $("banner").classList.add("show");
  clearTimeout(hush);
  hush = window.setTimeout(() => $("banner").classList.remove("show"), ms);
}

function fitted(): void {
  $("fitted").textContent = CARDS.filter((c) => fort.level[c]).map((c) => `${CARD[c].icon}${fort.level[c]}`).join("  ");
}

function hud(): void {
  $("time").textContent = clock(fort.time);
  $("kills").textContent = `ล้มมด ${fort.kills}`;
  $("hpBar").style.width = `${(fort.robot.hp / fort.maxHp) * 100}%`;
  $("hpText").textContent = `${Math.ceil(fort.robot.hp)} / ${fort.maxHp}`;
  $("scrapBar").style.width = `${Math.min(100, (fort.scrap / fort.cardPrice) * 100)}%`;
  const wait = fort.nextCall - fort.time;
  $<HTMLButtonElement>("call").disabled = wait > 0;
  $("call").classList.toggle("calm", wait <= 0 && !fort.ants.length && !fort.waves.length);
  $("callMore").textContent = wait > 0 ? `อีก ${Math.ceil(wait)} วินาที` : "ได้ของ ×1.5";
  const s = Math.floor(fort.time / SCENE_SECONDS);
  if (s !== scene) {
    scene = s;
    $("scene").textContent = SCENE[s % SCENE.length]!;
    $("scene").classList.remove("show");
    void $("scene").offsetWidth; // restart the animation
    $("scene").classList.add("show");
  }
}

function frame(now: number): void {
  const running = (): boolean => playing && !paused && !fort.offer.length && !fort.over;
  const dt = Math.min(0.1, Math.max(0, now - last) / 1000);
  last = now;
  if (running()) late += dt;
  while (running() && late >= 1 / HZ) {
    late -= 1 / HZ;
    steer();
    fort.step();
    hear();
  }
  if (endAt && now > endAt) finish();
  view.draw(fort, now, running() ? Math.min(1, late * HZ) : 1);
  if (playing) hud();
  requestAnimationFrame(frame);
}

// -------------------------------------------------------------------- input

addEventListener("keydown", (e) => {
  // Space would press the focused button and scroll; arrows would scroll.
  if (e.code === "Space" || e.code.startsWith("Arrow")) e.preventDefault();
  if (e.repeat) return;
  keys.add(e.code);
  if (e.code === "Space") {
    if (!$("start").hidden || !$("end").hidden) begin();
    else call();
  } else if (/^(Digit|Numpad)[123]$/.test(e.code)) choose(Number(e.code.slice(-1)) - 1);
  else if (e.code === "KeyP" || e.code === "Escape") pause(!paused);
  else if (e.code === "KeyM") sound();
});
addEventListener("keyup", (e) => keys.delete(e.code));
addEventListener("blur", () => {
  keys.clear();
  finger = null;
});
document.addEventListener("visibilitychange", () => document.hidden && pause(true));

const field = $("field");
field.addEventListener("pointerdown", (e) => {
  field.setPointerCapture(e.pointerId);
  finger = { x: e.clientX, y: e.clientY };
});
field.addEventListener("pointermove", (e) => {
  if (finger) finger = { x: e.clientX, y: e.clientY };
});
for (const t of ["pointerup", "pointercancel"] as const) field.addEventListener(t, () => (finger = null));
field.addEventListener("contextmenu", (e) => e.preventDefault());

function sound(): void {
  quiet = !quiet;
  mute(quiet);
  $("sound").textContent = quiet ? "🔇" : "🔊";
}
$("call").addEventListener("click", call);
$("sound").addEventListener("click", sound);
$("pause").addEventListener("click", () => pause(true));
$("resume").addEventListener("click", () => pause(false));
$("play").addEventListener("click", begin);
$("again").addEventListener("click", begin);

if (store.best) $("best").textContent = `สถิติของคุณ ${clock(store.best)}`;
(window as unknown as { fort: () => Fort }).fort = () => fort; // to look at a game from the console
requestAnimationFrame(frame);
