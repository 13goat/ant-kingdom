/** The browser side: shows snapshots and sends commands. It decides nothing about the match. */
import type { Command } from "../sim/command.ts";
import { POLICIES, RULES, TICKS_PER_SECOND, type Policy } from "../sim/config.ts";
import type { GameEvent } from "../sim/types.ts";
import type { Snapshot, Welcome } from "../sim/view.ts";
import { Renderer } from "./render.ts";

const $ = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;
const renderer = new Renderer($<HTMLCanvasElement>("world"), $<HTMLCanvasElement>("map"));

let socket: WebSocket | null = null;
let welcome: Welcome | null = null;
let paused = true;
let retries = 0;

// ---------------------------------------------------------------- connection

function connect(query: string): void {
  const ws = new WebSocket(`${location.protocol === "https:" ? "wss" : "ws"}://${location.host}/?${query}`);
  socket = ws;
  ws.onmessage = (e) => {
    const m = JSON.parse(e.data as string) as Welcome | Snapshot;
    if (m.t === "welcome") {
      welcome = m;
      retries = 0;
      sessionStorage.setItem("token", m.token);
      renderer.begin(m);
      setPaused(paused);
    } else {
      renderer.push(m);
      m.events.forEach(announce);
      updatePanel(m);
    }
  };
  ws.onclose = (e) => {
    if (socket !== ws) return;
    if (e.code === 4000) return toast("เกมนี้ถูกเปิดในแท็บอื่นแล้ว", true);
    if (e.code === 4001) return toast("เซิร์ฟเวอร์เต็ม ลองใหม่ภายหลัง", true);
    if (retries++ === 0) toast("การเชื่อมต่อหลุด กำลังต่อใหม่", true);
    setTimeout(() => connect(resume()), Math.min(5000, 500 * retries));
  };
}

const resume = (): string => `token=${sessionStorage.getItem("token") ?? ""}`;

function newMatch(seed?: number): void {
  const old = socket;
  socket = null;
  old?.close();
  sessionStorage.removeItem("token");
  paused = false;
  connect(seed === undefined ? "" : `seed=${seed}`);
}

function send(c: Command | { t: "pause"; on: boolean }): void {
  if (socket?.readyState === WebSocket.OPEN) socket.send(JSON.stringify(c));
}

// --------------------------------------------------------------------- input

const held = new Set<string>();
let pointer: { x: number; y: number } | null = null;
let sent = "0,0";
const KEYS: Record<string, [number, number]> = {
  KeyW: [0, -1], ArrowUp: [0, -1], KeyS: [0, 1], ArrowDown: [0, 1],
  KeyA: [-1, 0], ArrowLeft: [-1, 0], KeyD: [1, 0], ArrowRight: [1, 0],
};
const POLICY_KEYS: Record<string, Policy> = {
  Digit1: "gather", Digit2: "expand", Digit3: "defend", Digit4: "march",
};

/** Send the walking direction, only when it changed. */
function steer(): void {
  let x = 0;
  let y = 0;
  for (const k of held) {
    x += KEYS[k]![0];
    y += KEYS[k]![1];
  }
  if (!x && !y && pointer) {
    const to = renderer.toWorld(pointer.x, pointer.y);
    const hero = renderer.hero;
    if (hero && Math.hypot(to.x - hero.x, to.y - hero.y) > 0.6) [x, y] = [to.x - hero.x, to.y - hero.y];
  }
  const len = Math.hypot(x, y) || 1;
  const now = `${(x / len).toFixed(2)},${(y / len).toFixed(2)}`;
  if (now === sent) return;
  sent = now;
  send({ t: "move", x: x / len, y: y / len });
}

const inDialog = (): boolean => $<HTMLDialogElement>("intro").open || $<HTMLDialogElement>("end").open;

// `code` is the place on the keyboard, so this also works with a Thai layout.
addEventListener("keydown", (e) => {
  if (inDialog() || e.ctrlKey || e.metaKey || e.altKey) return;
  if (KEYS[e.code]) held.add(e.code);
  else if (e.repeat) return;
  else if (POLICY_KEYS[e.code]) send({ t: "policy", p: POLICY_KEYS[e.code]! });
  else if (e.code === "Space") send({ t: "strike" });
  else if (e.code === "KeyE") send({ t: "build", k: "outpost" });
  else if (e.code === "KeyT") send({ t: "build", k: "tower" });
  else if (e.code === "KeyP") setPaused(!paused);
  else return;
  e.preventDefault();
  steer();
});
addEventListener("keyup", (e) => {
  if (held.delete(e.code)) steer();
});
addEventListener("blur", () => {
  held.clear();
  pointer = null;
  steer();
});
const world = $("world");
world.addEventListener("pointerdown", (e) => {
  world.setPointerCapture(e.pointerId);
  pointer = { x: e.clientX, y: e.clientY };
});
world.addEventListener("pointermove", (e) => {
  if (pointer) pointer = { x: e.clientX, y: e.clientY };
});
for (const type of ["pointerup", "pointercancel"]) {
  world.addEventListener(type, () => {
    pointer = null;
  });
}
world.addEventListener("contextmenu", (e) => e.preventDefault());
setInterval(steer, 100);

/** Buttons give the keyboard back, or Space would press them again. */
function onClick(el: HTMLElement, act: () => void): void {
  el.addEventListener("click", () => {
    act();
    el.blur();
  });
}
const policyButtons = [...document.querySelectorAll<HTMLButtonElement>("[data-policy]")];
for (const b of policyButtons) onClick(b, () => send({ t: "policy", p: b.dataset.policy as Policy }));
for (const k of ["outpost", "tower"] as const) {
  onClick($(k), () => send({ t: "build", k }));
}
onClick($("strike"), () => send({ t: "strike" }));
onClick($("pause"), () => setPaused(!paused));

function setPaused(on: boolean): void {
  paused = on;
  send({ t: "pause", on });
  $("pause").firstChild!.textContent = on ? "เล่นต่อ" : "พัก";
  renderer.paused = on;
}

// --------------------------------------------------------------------- panel

const clock = (ticks: number): string => {
  const s = Math.ceil(ticks / TICKS_PER_SECOND);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};

function updatePanel(s: Snapshot): void {
  $("food").textContent = String(Math.floor(s.food));
  $("wood").textContent = String(Math.floor(s.wood));
  $("pop").textContent = `${s.pop}/${s.cap}`;
  $("soldiers").textContent = String(s.soldiers);
  $("time").textContent = clock(RULES.maxTicks - s.tick);
  const anger = $("anger");
  anger.dataset.level = String(s.anger);
  anger.querySelector("b")!.textContent = ["สงบ", "ระวังตัว", "โกรธ"][s.anger]!;
  for (const b of policyButtons) b.setAttribute("aria-pressed", String(b.dataset.policy === s.policy));
  for (const k of ["outpost", "tower"] as const) {
    // The button says whether the spot under the hero will do, before any wood is spent.
    const why = s.site[k];
    $<HTMLButtonElement>(k).disabled = s.respawn > 0 || why !== null || s.wood < RULES.buildings[k].wood;
    $(k).querySelector("small")!.textContent =
      why === null ? `${k === "outpost" ? "E" : "T"} · ไม้ ${RULES.buildings[k].wood}` : SHORT[why] ?? why;
  }
  $<HTMLButtonElement>("strike").disabled = s.strike > 0 || s.respawn > 0;
  $("strike").querySelector("small")!.textContent = s.strike > 0 ? clock(s.strike) : "Space";
  if (s.result && !$<HTMLDialogElement>("end").open) showEnd(s);
}

const WHY: Record<string, string> = {
  wood: "ไม้ไม่พอ",
  blocked: "ตรงนี้มีสิ่งกีดขวาง",
  nest: "ใกล้รังมดเกินไป",
  close: "ใกล้ค่ายอื่นเกินไป",
  far: "ไกลจากเขตของคุณเกินไป",
};
const SHORT: Record<string, string> = {
  blocked: "มีสิ่งกีดขวาง", nest: "ใกล้รังไป", close: "ใกล้ค่ายไป", far: "ไกลเขตไป",
};
const NAME = { hall: "ศูนย์บัญชาการ", outpost: "ค่าย", tower: "หอ" };

function announce(e: GameEvent): void {
  renderer.effect(e);
  if (e.t === "raid") toast("ทัพมดกำลังมุ่งหน้ามาที่เขตของคุณ", true);
  else if (e.t === "heroDown") toast(`ฮีโร่ล้ม จะกลับมาใน ${RULES.respawnTicks / TICKS_PER_SECOND} วินาที`, true);
  else if (e.t === "heroBack") toast("ฮีโร่กลับมาแล้ว");
  else if (e.t === "built") toast(`สร้าง${NAME[e.kind]}เสร็จแล้ว`);
  else if (e.t === "destroyed") toast(`เสีย${NAME[e.kind]}ไปหนึ่งแห่ง`, true);
  else if (e.t === "denied") toast(`สร้างไม่ได้: ${WHY[e.why] ?? e.why}`, true);
}

function toast(text: string, bad = false): void {
  const box = $("toasts");
  if ((box.lastElementChild as HTMLElement | null)?.textContent === text) return;
  const el = document.createElement("div");
  el.className = `panel${bad ? " bad" : ""}`;
  el.textContent = text;
  box.append(el);
  while (box.children.length > 4) box.firstElementChild!.remove();
  setTimeout(() => el.remove(), 4000);
}

function showEnd(s: Snapshot): void {
  const [title, text] = {
    win: ["นางพญาล้มแล้ว คุณชนะ", `ใช้เวลา ${clock(s.tick)} นาที`],
    lose: ["ค่ายของคุณถูกทำลาย", "ลองวางหอไว้ใกล้ศูนย์บัญชาการ หรือฆ่ามดงานก่อนที่มันจะกลับไปรายงาน"],
    time: ["หมดเวลา นางพญายังอยู่", "ลองขยายเขตให้เร็วขึ้น เพื่อให้มีกองทัพใหญ่พอก่อนที่รังจะโต"],
  }[s.result!]!;
  $("endTitle").textContent = title!;
  $("endText").textContent = text!;
  const rows: [string, number][] = [
    ["ของที่เก็บได้", s.stats.gathered], ["มดที่ล้ม", s.stats.kills],
    ["คนที่เสียไป", s.stats.lost], ["สิ่งที่สร้าง", s.stats.built],
  ];
  $("endStats").replaceChildren(...rows.map(([k, v]) => {
    const tr = document.createElement("tr");
    for (const t of [k, v.toLocaleString()]) tr.append(Object.assign(document.createElement("td"), { textContent: t }));
    return tr;
  }));
  $<HTMLDialogElement>("end").showModal();
}

// --------------------------------------------------------------------- start

const intro = $<HTMLDialogElement>("intro");
onClick($("play"), () => intro.close());
intro.addEventListener("close", () => setPaused(false));
for (const [id, seed] of [["again", false], ["same", true]] as const) {
  onClick($(id), () => {
    $<HTMLDialogElement>("end").close();
    newMatch(seed ? welcome?.seed : undefined);
  });
}
$("end").addEventListener("cancel", (e) => e.preventDefault());
for (const b of policyButtons) {
  b.title = `ทหารราว ${Math.round(POLICIES[b.dataset.policy as Policy].soldiers * 100)}% ของประชากร`;
}

const seed = new URLSearchParams(location.search).get("seed");
if (sessionStorage.getItem("token")) {
  paused = false;
  connect(resume());
} else {
  intro.showModal();
  connect(seed ? `seed=${seed}` : "");
}
