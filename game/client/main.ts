/** The browser side: shows snapshots and sends commands. It decides nothing about the match. */
import type { Command } from "../sim/command.ts";
import { RULES, TICKS_PER_SECOND } from "../sim/config.ts";
import { UPGRADES, upgradeCost } from "../sim/progress.ts";
import { BUILDABLE, type Focus, type GameEvent, type Player, type Slot, type Stance } from "../sim/types.ts";
import type { Snapshot, Welcome } from "../sim/view.ts";
import { Renderer } from "./render.ts";
import {
  BUILD_INFO, BUILDING, itemEffect, itemName, missionText, PERK, SLOT_NAME, UPGRADE_INFO, WHY_SITE, whyUpgrade,
} from "./text.ts";

const $ = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;
const all = (selector: string): HTMLButtonElement[] => [...document.querySelectorAll<HTMLButtonElement>(selector)];
const renderer = new Renderer($<HTMLCanvasElement>("world"), $<HTMLCanvasElement>("map"));

let socket: WebSocket | null = null;
let welcome: Welcome | null = null;
let snap: Snapshot | null = null;
let paused = true;
let retries = 0;
/** The number of soldiers asked for, shown at once and not only when the server answers. */
let wanted = 0;
let wantedUntil = 0;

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
      snap = m;
      renderer.push(m);
      m.events.forEach(announce);
      updatePanel(m);
    }
  };
  ws.onclose = (e) => {
    if (socket !== ws) return;
    if (e.code === 4000) return toast("เกมนี้ถูกเปิดในแท็บอื่นแล้ว", "bad");
    if (e.code === 4001) return toast("เซิร์ฟเวอร์เต็ม ลองใหม่ภายหลัง", "bad");
    if (retries++ === 0) toast("การเชื่อมต่อหลุด กำลังต่อใหม่", "bad");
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
const ACTIONS: Record<string, () => void> = {
  Space: () => send({ t: "strike" }),
  KeyB: toggleBase,
  KeyP: () => setPaused(!paused),
  KeyQ: () => send({ t: "stance", s: snap?.stance === "follow" ? "guard" : "follow" }),
  Minus: () => changeSoldiers(-1),
  Equal: () => changeSoldiers(1),
  Digit1: () => send({ t: "perk", i: 0 }),
  Digit2: () => send({ t: "perk", i: 1 }),
  Digit3: () => send({ t: "perk", i: 2 }),
};
for (const k of BUILDABLE) ACTIONS[`Key${BUILD_INFO[k].key}`] = () => send({ t: "build", k });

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
  else if (ACTIONS[e.code]) {
    if (!e.repeat) ACTIONS[e.code]!();
  } else return;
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
for (const b of all("[data-stance]")) onClick(b, () => send({ t: "stance", s: b.dataset.stance as Stance }));
for (const b of all("[data-focus]")) onClick(b, () => send({ t: "focus", f: b.dataset.focus as Focus }));
onClick($("less"), () => changeSoldiers(-1));
onClick($("more"), () => changeSoldiers(1));
onClick($("strike"), () => send({ t: "strike" }));
onClick($("base"), toggleBase);
onClick($("pause"), () => setPaused(!paused));
onClick($("skip"), () => send({ t: "skip" }));

function changeSoldiers(by: number): void {
  wanted = Math.max(0, Math.min(RULES.popMax, wanted + by));
  wantedUntil = performance.now() + 600;
  send({ t: "soldiers", n: wanted });
  $("count").textContent = String(wanted);
}

function toggleBase(): void {
  const panel = $("basePanel");
  panel.hidden = !panel.hidden;
  $("base").setAttribute("aria-expanded", String(!panel.hidden));
}

function setPaused(on: boolean): void {
  paused = on;
  send({ t: "pause", on });
  $("pause").firstChild!.textContent = on ? "เล่นต่อ" : "พัก";
  renderer.paused = on;
}

/** One row of the base panel: name, cost, and a line that explains it or says what is missing. */
function row(list: string, act: () => void): (name: string, cost: string, line: string, ok: boolean) => void {
  const b = document.createElement("button");
  const [n, c, l] = [document.createElement("span"), document.createElement("em"), document.createElement("small")];
  b.append(n, c, l);
  onClick(b, act);
  $(list).append(b);
  return (name, cost, line, ok) => {
    n.textContent = name;
    c.textContent = cost;
    l.textContent = line;
    b.disabled = !ok;
  };
}
const upgradeRows = UPGRADES.map((k) => [k, row("upgradeList", () => send({ t: "upgrade", k }))] as const);
const buildRows = BUILDABLE.map((k) => [k, row("buildList", () => send({ t: "build", k }))] as const);

// --------------------------------------------------------------------- panel

const clock = (ticks: number): string => {
  const s = Math.ceil(ticks / TICKS_PER_SECOND);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
};
const set = (id: string, text: string | number): void => {
  const el = $(id);
  if (el.textContent !== String(text)) el.textContent = String(text);
};

function updatePanel(s: Snapshot): void {
  set("food", Math.floor(s.food));
  set("wood", Math.floor(s.wood));
  set("pop", `${s.pop}/${s.cap}`);
  set("time", clock(RULES.maxTicks - s.tick));
  set("nestLevel", s.nestLevel);
  set("mood", ["สงบ", "ระวังตัว", "โกรธ"][s.anger]!);
  $("anger").dataset.level = String(s.anger);

  // People: what was asked for, and what is really happening.
  if (performance.now() > wantedUntil) wanted = s.soldiersWanted;
  set("count", wanted);
  const why = s.wood < RULES.equipWood ? "รอไม้" : "กำลังเตรียม";
  set("soldierText", `ทหารตอนนี้ ${s.soldiers}${s.soldiers < wanted ? ` (${why})` : ""}`);
  const j = s.jobs;
  const parts: [string, number][] = [["อาหาร", j.food], ["ไม้", j.wood], ["สร้าง", j.build], ["หลบมด", j.hide], ["ว่าง", j.idle]];
  set("workerText", `คนงาน: ${parts.filter((p) => p[1]).map((p) => `${p[0]} ${p[1]}`).join(" · ") || "ไม่มี"}`);
  for (const b of all("[data-stance]")) b.setAttribute("aria-pressed", String(b.dataset.stance === s.stance));
  for (const b of all("[data-focus]")) b.setAttribute("aria-pressed", String(b.dataset.focus === s.focus));
  $<HTMLButtonElement>("strike").disabled = s.strike > 0 || s.respawn > 0;
  $("strike").querySelector("small")!.textContent = s.strike > 0 ? clock(s.strike) : "Space";

  // Mission
  const m = missionText(s.mission);
  set("missionTitle", `${m.title}  (${s.mission.done}/${s.mission.goal})`);
  set("missionHint", m.hint);
  $("missionBar").style.width = `${(100 * s.mission.done) / s.mission.goal}%`;
  set("reward", `รางวัล: ${rewardText(s.mission)}`);

  // Hero
  set("level", s.hero.level);
  const life = `ชีวิต ${s.hero.hp}/${s.hero.maxHp}`;
  const full = s.hero.capped && s.hero.xp >= s.hero.next;
  set("xpText", full ? life : `XP ${s.hero.xp}/${s.hero.next} · ${life}`);
  $("xpBar").style.width = `${Math.min(100, (100 * s.hero.xp) / s.hero.next)}%`;
  set("capText", !full ? "" : s.base.hall < 3 ? "อัปเกรดศูนย์กลางก่อน จึงจะขึ้นเลเวลต่อได้" : "เลเวลสูงสุดแล้ว");
  for (const el of document.querySelectorAll<HTMLElement>("[data-slot]")) {
    const slot = el.dataset.slot as Slot;
    const item = s.gear[slot];
    const text = item ? `${itemName(item)} ${itemEffect(item)}` : SLOT_NAME[slot];
    if (el.textContent !== text) el.textContent = text;
    if (item) el.dataset.tier = String(item.tier);
    else delete el.dataset.tier;
  }
  showPerks(s);
  updateBase(s);
  if (s.result && !$<HTMLDialogElement>("end").open) showEnd(s);
}

const rewardText = (m: { food: number; wood: number; xp: number; item: boolean }): string =>
  [m.food && `อาหาร ${m.food}`, m.wood && `ไม้ ${m.wood}`, `XP ${m.xp}`, m.item && "ของสวมใส่"].filter(Boolean).join(" · ");

function updateBase(s: Snapshot): void {
  let ready = false;
  for (const [k, show] of upgradeRows) {
    const why = s.upgrades[k];
    if (why === null) ready = true;
    const cost = upgradeCost({ base: s.base } as Player, k);
    show(
      `${UPGRADE_INFO[k].name} ระดับ ${s.base[k]}`,
      cost ? `อาหาร ${cost.food} · ไม้ ${cost.wood}` : "",
      why === null || why === "cost" ? UPGRADE_INFO[k].what : whyUpgrade(why, s.base.hall),
      why === null,
    );
  }
  for (const [k, show] of buildRows) {
    const cost = RULES.buildings[k].wood;
    const why = s.respawn > 0 ? "blocked" : s.site[k];
    show(
      `${BUILDING[k]} (${BUILD_INFO[k].key})`, `ไม้ ${cost}`,
      why ? WHY_SITE[why] ?? why : BUILD_INFO[k].what, !why && s.wood >= cost,
    );
  }
  $("base").classList.toggle("ready", ready);
}

let shownOffer = "";
function showPerks(s: Snapshot): void {
  const key = JSON.stringify([s.offer, s.perks]);
  if (key === shownOffer) return;
  shownOffer = key;
  $("perks").hidden = s.offer.length === 0;
  $("perks").querySelector("div")!.replaceChildren(...s.offer.map((k, i) => {
    const b = document.createElement("button");
    const what = document.createElement("small");
    what.textContent = `${PERK[k].what} · ปุ่ม ${i + 1}`;
    b.append(PERK[k].name, what);
    onClick(b, () => send({ t: "perk", i }));
    return b;
  }));
}

function announce(e: GameEvent): void {
  renderer.effect(e);
  switch (e.t) {
    case "raid":
      return toast("ทัพมดกำลังมุ่งหน้ามาที่เขตของคุณ", "bad");
    case "nest":
      return toast(`รังมดโตเป็นระดับ ${e.level} ทหารมดแข็งแรงขึ้น`, "bad");
    case "heroDown":
      return toast(`ฮีโร่ล้ม จะกลับมาใน ${RULES.respawnTicks / TICKS_PER_SECOND} วินาที`, "bad");
    case "heroBack":
      return toast("ฮีโร่กลับมาแล้ว");
    case "built":
      return toast(`สร้าง${BUILDING[e.kind]}เสร็จแล้ว`);
    case "destroyed":
      return toast(`เสีย${BUILDING[e.kind]}ไปหนึ่งแห่ง`, "bad");
    case "denied":
      return toast(`สร้างไม่ได้: ${WHY_SITE[e.why] ?? e.why}`, "bad");
    case "mission":
      return toast(`ภารกิจสำเร็จ ได้ ${rewardText(e.mission)}`, "good");
    case "level":
      return toast(`ฮีโร่ขึ้นเป็นเลเวล ${e.level}`, "good");
    case "upgraded":
      return toast(`${UPGRADE_INFO[e.kind].name}เป็นระดับ ${e.level} แล้ว`, "good");
    case "item":
      return e.kept
        ? toast(`สวม${itemName(e.item)} (${itemEffect(e.item)})`, "good")
        : toast(`มี${SLOT_NAME[e.item.slot]}ที่ดีเท่ากันหรือดีกว่าแล้ว แลกเป็นไม้ ${RULES.loot.salvage * e.item.tier}`);
  }
}

function toast(text: string, kind: "" | "bad" | "good" = ""): void {
  const box = $("toasts");
  if ((box.lastElementChild as HTMLElement | null)?.textContent === text) return;
  const el = document.createElement("div");
  el.className = `panel ${kind}`;
  el.textContent = text;
  box.append(el);
  while (box.children.length > 4) box.firstElementChild!.remove();
  setTimeout(() => el.remove(), 4000);
}

function showEnd(s: Snapshot): void {
  const [title, text] = {
    win: ["นางพญาล้มแล้ว คุณชนะ", `ใช้เวลา ${clock(s.tick)} นาที`],
    lose: ["ฐานของคุณถูกทำลาย", "ลองวางหอไว้ใกล้ศูนย์กลาง และเหลือทหารเฝ้าฐานไว้บ้าง"],
    time: ["หมดเวลา นางพญายังอยู่", "ลองทำภารกิจและอัปเกรดให้เร็วขึ้น เพราะรังมดก็โตขึ้นเรื่อยๆ"],
  }[s.result!]!;
  set("endTitle", title!);
  set("endText", text!);
  const rows: [string, number][] = [
    ["เลเวลฮีโร่", s.hero.level], ["ภารกิจที่สำเร็จ", s.stats.missions], ["ของที่เก็บได้", s.stats.gathered],
    ["มดที่ล้ม", s.stats.kills], ["คนที่เสียไป", s.stats.lost], ["สิ่งที่สร้าง", s.stats.built],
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
for (const [id, same] of [["again", false], ["same", true]] as const) {
  onClick($(id), () => {
    $<HTMLDialogElement>("end").close();
    newMatch(same ? welcome?.seed : undefined);
  });
}
$("end").addEventListener("cancel", (e) => e.preventDefault());

const seed = new URLSearchParams(location.search).get("seed");
if (sessionStorage.getItem("token")) {
  paused = false;
  connect(resume());
} else {
  intro.showModal();
  connect(seed ? `seed=${seed}` : "");
}
