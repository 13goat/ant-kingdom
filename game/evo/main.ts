/** The page: screens, keys and buttons. The rules are in field.ts, battle.ts and meta.ts. */
import { mute, play as sound, wake } from "../fort/sound.ts";
import { Rng } from "../sim/rng.ts";
import { Battle, type BattleItem, type Move, type Round } from "./battle.ts";
import { dropLevel, edge, FORM_IDS, FORMS, FRAGMENTS, itemName, ITEMS, MAX_LEVEL, GRADE_NAME, sheet, stats, table, tierName, topGrade, TRIBE, TRIBES, TUNE, TUNE_CAP, TUNE_STATS, tuned, tuneParts, whereFrom, type Bag, type Recipe, type TuneStat, type Category, type FormId, type Item, type Tribe } from "./data.ts";
import { POUCH, pouchProblem, utility, UTILITIES } from "./utility.ts";
import { load, Stage, TURN } from "./draw.ts";
import { CARD_MAX, CARDS, duelSetup, Field, HZ, QUEEN, RULES, type Event } from "./field.ts";
import { attackName, DANGER, MUTANT_CLASS, mutantLoot, type MutantKind } from "./mutant.ts";
import { assemble, bank, craft, evolve, mayAuto, missing, newSave, pack, queenLoot, readCode, readSave, saveCode, soldierLoot, spareParts, tune, tuneCap, tuneCost, tuneOf, tuneProblem, gradeOf, gradeProblem, gradeUp, lookOf, wear, type Loot, type Save } from "./meta.ts";
import { CALLERS, steer as autopilot, wantsSkill } from "./auto.ts";
import { CARD, clock, ELEMENT, KIND, LINE, MOVE, RESULT, SIGN, TACTIC, ULTIMATE } from "./text.ts";

const $ = <T extends HTMLElement = HTMLElement>(id: string): T => document.getElementById(id) as T;
function make(tag: string, cls: string, text = ""): HTMLElement {
  const e = document.createElement(tag);
  e.className = cls;
  e.textContent = text;
  return e;
}
const ROWS = Math.ceil(ITEMS.length / 7);
/** An item's picture; a fragment wears a puzzle piece. */
function icon(item: Item, frag = false): HTMLElement {
  const e = make("span", `item${frag ? " frag" : ""}`);
  const i = ITEMS.indexOf(item);
  e.style.backgroundPosition = `${((i % 7) / 6) * 100}% ${(Math.floor(i / 7) / (ROWS - 1)) * 100}%`;
  e.title = `${itemName(item)}${frag ? " (เศษ)" : ""}`;
  return e;
}
const MONEY: Item[] = ["gearCoin", "scrap"];
/** A recipe that could be used now, or after putting fragments together. */
function nextStep(): { form: FormId; now: boolean } | null {
  let later: FormId | null = null;
  for (const f of FORM_IDS) {
    if (save.forms.includes(f)) continue;
    for (const r of FORMS[f].recipes) {
      const why = missing(save, r);
      if (!why) return { form: f, now: true };
      if (why === "parts" && r.parts.every((p) => (save.bag[p.item] ?? 0) >= 1 || (save.frags[p.item] ?? 0) >= p.fragments)) later ??= f;
    }
  }
  return later ? { form: later, now: false } : null;
}
const plural = (n: number): string => (n > 1 ? ` ×${n}` : "");
/** "Power Claw ×2, 🧩 Blaze Heart ×3" */
const lootText = (l: Loot): string => [
  ...(Object.entries(l.bag) as [Item, number][]).map(([i, n]) => `${itemName(i)}${plural(n)}`),
  ...(Object.entries(l.frags) as [Item, number][]).map(([i, n]) => `🧩 ${itemName(i)}${plural(n)}`),
].join(", ");
/** A form's picture; one the player has wears its chosen grade. */
const bot = (e: HTMLElement, id: FormId, grade = save.forms.includes(id) ? lookOf(save, id) : 0): void => { e.style.backgroundImage = `url(evo/${sheet(id, grade)}.webp)`; };
const skillName = (id: FormId): string => ULTIMATE[id] ?? LINE[FORMS[id].line].skill;
const skillIcon = (id: FormId): string => `evo/icon-${ULTIMATE[id] ? `ult-${id}` : `skill-${LINE[FORMS[id].line].pic}`}.webp`;

// -------------------------------------------------------------------- state

const KEY = "metal-evo";
let save = newSave();
try {
  save = readSave(localStorage.getItem(KEY));
} catch { /* no storage: play without keeping */ }
function keep(): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(save));
  } catch { /* no storage */ }
}

const stage = new Stage($<HTMLCanvasElement>("stage"));
const rng = new Rng(Math.floor(Math.random() * 2 ** 31));
const asked = new URLSearchParams(location.search).get("seed");

let tribe: Tribe = "ember";
let danger = 1;
let field: Field | null = null;
let battle: Battle | null = null;
let queen = false; // whom the battle is against
let foe: MutantKind | null = null; // or a mutant (Danger Event)
let round: Round | null = null; // the turn being shown
let turnAge = 0;
let held = 0; // seconds during which a title covers the game
let afterHold: (() => void) | null = null;
let paused = false;
let quiet = false;
let late = 0; // seconds of play not simulated yet
let last = 0;
let offeredAt = 0;
let hush = 0;
/** Autoplay was on at some moment of this run: the queen then forgets what she learned in it, as it was not you she fought. */
let autoUsed = false;
let queenBefore = "";
const autoAllowed = (): boolean => !!field && mayAuto(save, tribe, danger);
const autoOn = (): boolean => save.auto && autoAllowed();
const keys = new Set<string>();
let finger: { id: number; x: number; y: number; u: number; v: number } | null = null;

const SCREENS = ["select", "evo", "shop", "hud", "fight"] as const;
function show(screen: (typeof SCREENS)[number]): void {
  for (const s of SCREENS) $(s).hidden = s !== screen;
}
const covered = (): boolean => ["cards", "vs", "paused", "result", "loading"].some((c) => !$(c).hidden);

// -------------------------------------------------------------------- choosing a map

function showSelect(): void {
  field = null;
  battle = null;
  show("select");
  $("tribes").replaceChildren(...TRIBES.map((t, i) => {
    const b = make("button", `tribe${t === tribe ? " on" : ""}`);
    b.style.top = `${178 + i * 148}px`;
    b.style.backgroundImage = `url(evo/ui-${t}.webp)`;
    b.append(make("span", "middle", `0${i + 1} ${TRIBE[t].name}`));
    if (save.open[t] > 1) b.append(make("i", "glow", `LV ${save.open[t]}`));
    b.onclick = () => {
      tribe = t;
      danger = Math.min(save.open[t], FORMS[save.active].tier);
      showSelect();
    };
    return b;
  }));
  const info = TRIBE[tribe];
  $("preview").style.backgroundImage = `url(evo/map-${tribe}.webp)`;
  $("place").textContent = `${info.name} ${info.place.toUpperCase()}`;
  $("carrier").style.backgroundImage = `url(evo/ant-${tribe}-bonus.webp)`;
  const prize = table(tribe, Math.min(danger, save.open[tribe])).signature;
  $("prize").replaceChildren(icon(prize), make("span", "", itemName(prize)));
  $("packed").replaceChildren(...pouchItems().map((i) => {
    const e = make("div", "slot");
    e.append(icon(i), make("b", "", String(save.pouch[i])));
    return e;
  }));
  danger = Math.min(danger, save.open[tribe]);
  $("levels").replaceChildren(...Array.from({ length: MAX_LEVEL }, (_, i) => {
    const b = make("button", `level${i + 1 === danger ? " on" : ""}`, i < save.open[tribe] ? String(i + 1) : "🔒") as HTMLButtonElement;
    b.disabled = i >= save.open[tribe];
    b.setAttribute("aria-label", `ระดับ ${i + 1}`);
    b.onclick = () => {
      danger = i + 1;
      showSelect();
    };
    return b;
  }));
  const me = FORMS[save.active];
  bot($("pilotBot"), me.id);
  $("pilotName").textContent = me.name;
  const e = edge(me.tribe, tribe);
  $("pilotEdge").textContent = e > 1 ? "▲ ธาตุได้เปรียบ" : e < 1 ? "▼ ธาตุเสียเปรียบ" : "ธาตุไม่มีผล";
  $("toEvo").textContent = nextStep() ? "EVOLUTION ✨" : "EVOLUTION";
}

function enter(): void {
  wake();
  const seed = asked && /^\d{1,9}$/.test(asked) ? Number(asked) : rng.int(1e9);
  const f = new Field(seed, tribe, danger, save.active, save.opinions[tribe], QUEEN, tuneOf(save, save.active));
  stage.look = lookOf(save, save.active);
  stage.reset();
  [paused, late, held, finger] = [false, 0, 0, null];
  keys.clear();
  for (const c of ["cards", "vs", "paused", "result"]) $(c).hidden = true;
  $("gains").replaceChildren();
  $("name").textContent = FORMS[save.active].name;
  portrait($("face"), save.active);
  $("skillText").textContent = skillName(save.active);
  $("skill").style.backgroundImage = `url(${skillIcon(save.active)}), url(evo/ui-attack.webp)`;
  field = f;
  pouchButtons();
  [autoUsed, queenBefore] = [false, JSON.stringify(f.opinion)];
  fitted();
  show("hud");
  if (autoOn()) say("AUTO", "หุ่นเดินและเก็บของเอง · แตะหรือกดปุ่มเดินเมื่อไรก็คุมเองได้ทันที · การต่อสู้ยังเป็นของคุณ", 6000);
  else say("เตรียมตัว", "เดินด้วย WASD หรือแตะค้าง ตัวคุณโจมตีเอง · กด E เรียกมดก่อนเวลาได้ของ ×1.5", 6000);
}
function portrait(e: HTMLElement, id: FormId): void {
  bot(e, id);
  e.style.backgroundSize = "840% 140%"; // the first V9 cell, close up on the head
  e.style.backgroundPosition = "2.3% 85%";
  e.style.transform = "scaleX(-1)";
}

// -------------------------------------------------------------------- the field

const call = (): void => { if (!covered()) field?.call(); };
const skill = (): void => { if (!covered() && field?.skill()) hear(); };

function choose(i: number): void {
  // A short wait, so that a tap meant for the fight does not choose by accident.
  if (!field || $("cards").hidden || performance.now() - offeredAt < 300 || !field.choose(i)) return;
  $("cards").hidden = true;
  fitted();
  hear();
}

function steer(): void {
  const down = (...codes: string[]): number => Number(codes.some((c) => keys.has(c)));
  let x = down("KeyD", "ArrowRight") - down("KeyA", "ArrowLeft");
  let y = down("KeyS", "ArrowDown") - down("KeyW", "ArrowUp");
  if (!x && !y && finger) {
    [x, y] = [(finger.u - finger.x) / 60, (finger.v - finger.y) / 60];
    if (Math.hypot(x, y) < 0.2) x = y = 0;
    else if (Math.hypot(x, y) < 1) [x, y] = [x / Math.hypot(x, y), y / Math.hypot(x, y)];
  }
  const f = field!;
  if (x || y || !autoOn()) return f.walk(x, y); // a finger or a key always wins over the autopilot
  autoUsed = true;
  if (f.tick % 5 === 0) autopilot(f);
  if (f.tick % HZ === 0 && CALLERS.ready!(f)) call();
  if (wantsSkill(f)) skill();
  if (f.offer.length && performance.now() - offeredAt > 1200) choose(0); // time enough to pick yourself
}

function autoButton(): void {
  const b = $("auto");
  const ok = autoAllowed();
  b.classList.toggle("on", autoOn());
  b.classList.toggle("shut", !ok);
  $("autoText").textContent = ok ? (save.auto ? "AUTO ON" : "AUTO") : "🔒 AUTO";
  $("autoMore").textContent = ok ? "[T]" : `ชนะ LV ${danger} เองก่อน`;
}
function toggleAuto(): void {
  if (!field || battle) return;
  if (!autoAllowed()) return say("AUTO ยังล็อกอยู่", `ชนะ ${TRIBE[tribe].name} ระดับ ${danger} ด้วยตัวเองหนึ่งครั้ง แล้วระดับนี้จะเล่นอัตโนมัติได้`);
  save.auto = !save.auto;
  keep();
  autoButton();
  say(save.auto ? "AUTO ON" : "AUTO OFF", save.auto ? "หุ่นเดิน เก็บของ เรียกมดเอง · การต่อสู้กับทหารและราชินียังเป็นของคุณ" : "กลับมาคุมเองแล้ว");
}

function hear(): void {
  const f = field!;
  for (const e of f.events) {
    stage.event(e, f); // what is found stays in the field until the run ends: see finish()
    react(e, f);
  }
  f.events = [];
}

function react(e: Event, f: Field): void {
  switch (e.t) {
    case "swing": case "lob": return sound("shot");
    case "boom": case "zap": case "kill": case "hurt": case "card": return sound(e.t);
    case "skill": return sound("boom");
    case "pick": return sound(e.what === "kit" ? "kit" : "pick");
    case "item": return MONEY.includes(e.item) ? undefined : gained(e.item, e.n, e.frag);
    case "use": return sound("kit");
    case "offer": return offer(f);
    case "squad": {
      sound("horn");
      const s = e.squad;
      return say(`${s.called ? "คุณเรียก: " : ""}${KIND[s.main]}`, `${TACTIC[s.tactic]}${s.learned ? " · ราชินีจำได้ว่าวิธีนี้ทำคุณเจ็บ" : ""}`);
    }
    case "clear":
      return f.wave < 3 ? say(`WAVE ${f.wave} CLEAR`, "พร้อมเมื่อไร กด E หรือปุ่มมดเพื่อเริ่ม wave ต่อไป") : undefined;
    case "carrier": return say("⭐ CARRIER", "มันแบกชิ้นส่วนหายากมา ไล่ตีให้ได้ 3 ครั้ง");
    case "found": return say("⭐ มันเห็นคุณแล้ว!", `จับให้ได้ใน ${RULES.carrier.stay} วินาที`);
    case "escaped": return say("CARRIER หนีไปได้", "");
    case "mutant": {
      const m = f.mutant!;
      sound("horn");
      const c = MUTANT_CLASS[m.kind];
      return say(`⚠ DANGER: ${c.label}`, `${attackName(tribe, m.kind)} · มันไล่คุณ! หนีให้พ้น ${Math.round(c.seconds * DANGER.time)} วินาที แล้วมันจะหายไปเอง`, 4200);
    }
    case "gone": return say("หนีพ้นแล้ว!", "มดกลายพันธุ์หายไปแล้ว");
    case "duel": {
      queen = f.duel === "queen";
      foe = f.duel === "mutant" ? f.foe : null;
      sound("horn");
      if (foe) return hold("DANGER!", `${MUTANT_CLASS[foe].label} จับคุณได้ · ${attackName(tribe, foe)}`, 1.6, startBattle);
      return hold(queen ? "QUEEN" : "AMBUSH!", queen ? `ราชินี ${TRIBE[tribe].name} ออกมาเอง` : "ทหารคุ้มกันของ Carrier มาถึงแล้ว", 1.6, startBattle);
    }
    case "end": return f.result === "loss" ? sound("end") : undefined;
  }
}

function gained(item: Item, n = 1, frag = false): void {
  sound("kit");
  const g = make("div", "gain");
  g.append(icon(item, frag), make("span", "", `${itemName(item)}${frag ? " (เศษ)" : ""}${plural(n)}`));
  $("gains").prepend(g);
  setTimeout(() => g.remove(), 4000);
}

const pic = (src: string): HTMLElement => {
  const e = make("span", "icon");
  e.style.backgroundImage = `url(${src})`;
  return e;
};
function offer(f: Field): void {
  sound("offer");
  offeredAt = performance.now();
  $("choices").replaceChildren(...f.offer.map((o, i) => {
    const b = make("button", "card plain");
    b.style.animationDelay = `${i * 0.05}s`;
    const level = o === "fix" ? 0 : f.level[o];
    b.append(make("kbd", "", String(i + 1)), pic(`evo/icon-card-${CARD[o].pic}.webp`), make("span", "name", CARD[o].name), make("span", "what", CARD[o].what),
      make("span", "pips", o === "fix" ? "" : level ? "●".repeat(level + 1) + "○".repeat(CARD_MAX - level - 1) : "ใหม่!"));
    b.onclick = () => choose(i);
    return b;
  }));
  $("cards").hidden = false;
}

function say(title: string, more: string, ms = 3400): void {
  $("bannerTitle").textContent = title;
  $("bannerMore").textContent = more;
  $("banner").classList.add("on");
  clearTimeout(hush);
  hush = window.setTimeout(() => $("banner").classList.remove("on"), ms);
}
function fitted(): void {
  $("fitted").replaceChildren(...CARDS.filter((c) => field!.level[c]).map((c) => {
    const e = make("span", "fit");
    e.title = CARD[c].name;
    e.append(pic(`evo/icon-card-${CARD[c].pic}.webp`), make("b", "", String(field!.level[c])));
    return e;
  }));
}

function hud(f: Field): void {
  const width = (id: string, part: number): void => { $(id).style.transform = `scaleX(${Math.max(0, Math.min(1, part))})`; };
  width("hp", f.hero.hp / f.maxHp);
  width("xp", f.gems / f.cardPrice);
  $("hpText").textContent = `${Math.ceil(f.hero.hp)} / ${f.maxHp}`;
  $("wave").textContent = `WAVE ${Math.max(1, f.wave)} / ${RULES.waves.length}   ${clock(f.time)}`;
  $("left").textContent = f.resting ? `อีก ${Math.max(0, Math.ceil(f.nextOwn - f.time))} วินาที` : `เหลือ ${f.left}`;
  const more = f.resting || f.squadsSent < 3;
  $<HTMLButtonElement>("call").disabled = !more || f.time < f.nextCall;
  $("call").classList.toggle("calm", more && f.time >= f.nextCall && !f.left);
  $("callText").textContent = more ? "เรียกมด [E]" : "มาครบแล้ว";
  const wait = Math.max(0, (f.nextSkill - f.time) / f.stats.skill);
  $("cool").style.background = wait ? `conic-gradient(#0b1419c0 ${wait * 360}deg, transparent 0)` : "none";
  $<HTMLButtonElement>("skill").disabled = wait > 0;
  autoButton();
  for (const b of document.querySelectorAll<HTMLButtonElement>("#pouch .use")) {
    const item = b.dataset.item as Item;
    const until = item === "rocketBoost" ? f.boostUntil : item === "radar" ? f.radarUntil : -1;
    const left = Math.max(0, until - f.time) / (utility(item)?.params.durationSec ?? 1);
    b.querySelector<HTMLElement>(".time")!.style.background = left ? `conic-gradient(#36c9a8a0 ${left * 360}deg, transparent 0)` : "none";
    b.querySelector("b")!.textContent = String(save.pouch[item] ?? 0);
    b.disabled = !save.pouch[item];
  }
}

// -------------------------------------------------------------------- the pouch

/** What is packed, in the pouch's own order. */
const pouchItems = (): Item[] => (Object.keys(save.pouch) as Item[]).filter((i) => save.pouch[i]! > 0);
function usePouch(item: Item, used: () => boolean, why: string): void {
  if (!save.pouch[item]) return;
  if (!used()) return say(itemName(item), why, 1800);
  save.pouch[item]! -= 1;
  if (!save.pouch[item]) delete save.pouch[item];
  keep();
  sound("kit");
}
/** Field buttons, one for each packed item; keys 4, 5 and 6. */
function pouchButtons(): void {
  $("pouch").replaceChildren(...pouchItems().filter((i) => utility(i)?.mode.includes("field")).map((item, k) => {
    const b = make("button", "use") as HTMLButtonElement;
    b.dataset.item = item;
    b.append(make("div", "time"), icon(item), make("b", ""), make("kbd", "", String(k + 4)));
    b.onclick = () => useInField(item);
    return b;
  }));
}
function useInField(item: Item): void {
  const f = field;
  if (!f || covered()) return;
  if (item === "rocketBoost") usePouch(item, () => f.boost(), "ยังทำงานอยู่");
  else if (item === "radar") usePouch(item, () => f.radar(), f.carrier ? "ยังทำงานอยู่" : "ยังไม่มี Carrier ในด่าน · ไม่เสียของ");
  else if (item === "repairKit") usePouch(item, () => f.repair(), "เลือดเต็มอยู่แล้ว · ไม่เสียของ");
  hear();
}
/** Battle buttons for what can be used there. */
function itemButtons(): void {
  const b = battle;
  $("items").replaceChildren(...pouchItems().filter((i) => utility(i)?.mode.includes("battle")).map((item) => {
    const e = make("button", "use") as HTMLButtonElement;
    e.append(make("div", "time"), icon(item), make("b", "", String(save.pouch[item])));
    e.disabled = !b || !!round || !!b.result;
    e.title = itemName(item);
    e.onclick = () => useInBattle(item as BattleItem);
    return e;
  }));
}
function useInBattle(item: BattleItem): void {
  if (!battle || round || covered() || !save.pouch[item]) return;
  const before = { you: battle.you.hp, ant: battle.ant.hp };
  const r = battle.use(item, utility(item)?.params);
  if (!r) return say(itemName(item), item === "repairKit" ? "เลือดเต็มอยู่แล้ว · ไม่เสียของ" : "เกราะยังทำงานอยู่ · ไม่เสียของ", 1800);
  usePouch(item, () => true, "");
  startRound(r, before);
}

/** A title over the standing game, then something happens. */
function hold(title: string, more: string, seconds: number, then: () => void): void {
  $("vsTitle").textContent = title;
  $("vsMore").textContent = more;
  $("vs").hidden = false;
  [held, afterHold] = [seconds, then];
}

// -------------------------------------------------------------------- the battle

function startBattle(): void {
  const f = field!;
  battle = new Battle(duelSetup(f), save.memory, rng);
  round = null;
  stage.reset();
  show("fight");
  const me = FORMS[f.form];
  $("youName").textContent = me.name;
  $("antName").textContent = foe ? `${TRIBE[tribe].name} ${MUTANT_CLASS[foe].label}` : `${TRIBE[tribe].name} ${queen ? "QUEEN" : "SOLDIER"}`;
  portrait($("youFace"), f.form);
  const face = $("antFace").style;
  face.backgroundImage = foe ? `url(evo/mutant-${tribe}-${foe}.webp)` : `url(evo/ant-${tribe}-${queen ? "queen" : "soldier"}.webp)`;
  face.backgroundSize = foe ? "900% 150%" : "840% 140%";
  face.backgroundPosition = foe ? "1% 62%" : "0.6% 70%";
  $("fight").classList.toggle("danger", !!foe);
  $("skillMove").textContent = skillName(f.form);
  $("skillMove").style.fontSize = skillName(f.form).length > 9 ? "20px" : "";
  $("tally").classList.remove("on");
  ask();
}

/** Show the ant's sign and wait for the player. */
function ask(): void {
  const b = battle!;
  const s = $("sign");
  s.hidden = false;
  s.replaceChildren(make("div", "", `ท่าที: ${SIGN[b.sign]}`));
  const hint = make("div", "", `น่าจะ ${MOVE[b.sign]} · แต่บางครั้งมันหลอก`);
  hint.style.cssText = "font-size:20px;font-weight:600";
  s.append(hint);
  bars();
}
function bars(): void {
  const b = battle!;
  for (const [id, side] of [["you", b.you], ["ant", b.ant]] as const) {
    $(`${id}Hp`).style.transform = `scaleX(${side.hp / side.max})`;
    $(`${id}Text`).textContent = `${Math.ceil(side.hp)} / ${side.max}`;
  }
  $("turnText").textContent = `TURN ${b.turn}`;
  for (const m of document.querySelectorAll<HTMLButtonElement>(".move")) {
    m.disabled = !!round || !b.can(m.dataset.move as Move);
  }
  itemButtons();
  if (b.you.wait && !round) $("skillMove").textContent = `รออีก ${b.you.wait} เทิร์น`;
  else $("skillMove").textContent = skillName(field!.form);
}

function move(m: Move): void {
  if (!battle || round || covered()) return;
  const before = { you: battle.you.hp, ant: battle.ant.hp };
  const r = battle.play(m);
  if (!r) return;
  startRound(r, before);
}
function startRound(r: Round, before: { you: number; ant: number }): void {
  if (!battle) return;
  const m = r.you;
  [round, turnAge] = [r, 0];
  stage.startTurn();
  sound(m === "skill" ? "zap" : "shot");
  $("sign").hidden = true;
  for (const b of document.querySelectorAll<HTMLButtonElement>(".move")) b.disabled = true;
  itemButtons();
  // The bars move when the blow lands, not before.
  $("youHp").style.transform = `scaleX(${before.you / battle.you.max})`;
  $("antHp").style.transform = `scaleX(${before.ant / battle.ant.max})`;
}

let told = false;
function tickBattle(dt: number): void {
  if (!round || !battle) return;
  turnAge += dt;
  if (turnAge >= TURN.strike && !told) {
    told = true;
    const r = round;
    sound(r.hurtYou > r.hurtAnt ? "hurt" : "boom");
    const read = r.guess === null ? "" : r.guess === r.you ? `มันเดาทางคุณถูก (${MOVE[r.guess]})` : `มันเดาว่าคุณจะ ${MOVE[r.guess]} แต่ผิด`;
    const head = r.you === "item" ? `ใช้ ${itemName(r.item!)}` : RESULT[r.you][r.ant];
    const shield = r.blocked ? ` · เกราะรับไว้ ${r.blocked}` : "";
    $("tally").replaceChildren(document.createTextNode(head), make("small", "", `มัน ${MOVE[r.ant]}${r.sign !== r.ant ? " (หลอก!)" : ""}${read ? ` · ${read}` : ""}${shield}`));
    $("tally").classList.add("on");
    bars();
  }
  if (turnAge < TURN.end + (battle.result ? 0.7 : 0)) return;
  [round, told] = [null, false];
  $("tally").classList.remove("on");
  if (battle.result) endBattle();
  else ask();
}

function endBattle(): void {
  const f = field!;
  const won = battle!.result === "win";
  keep(); // the ants remember, win or lose
  const was = foe;
  const loot: Loot = !won ? { bag: {}, frags: {} } : was ? mutantLoot(tribe, danger) : queen ? queenLoot(tribe, danger, rng) : soldierLoot(tribe, danger, rng);
  f.afterDuel(won, battle!.you.hp);
  const back = (): void => {
    battle = null;
    foe = null;
    $("fight").classList.remove("danger");
    stage.reset();
    show("hud");
    f.gainAll(loot);
    hear();
    if (f.result) finish();
  };
  if (won && !queen) {
    sound("card");
    hold("VICTORY", `ได้ ${lootText(loot)} · กลับไปสู้ต่อ`, 1.6, back);
  } else if (was) hold("รอดมาได้", `แพ้มดกลายพันธุ์ · HP เหลือ ${Math.round(DANGER.lostHp * 100)}% · ของที่เก็บมายังอยู่ครบ`, 1.8, back);
  else back();
}

// -------------------------------------------------------------------- the end of a run

function finish(): void {
  const f = field!;
  const won = f.result === "win";
  save.runs++;
  let opened = false;
  if (autoUsed) Object.assign(f.opinion, JSON.parse(queenBefore)); // she learned nothing about you from the autopilot
  else if (won) save.beat[tribe] = Math.max(save.beat[tribe], danger);
  if (won && !autoUsed && danger === save.open[tribe] && danger < MAX_LEVEL) {
    save.open[tribe]++;
    opened = true;
  }
  bank(save, f.found, f.fragsFound);
  keep();
  sound(won ? "card" : "end");
  $("resultTitle").textContent = won ? "FIELD CLEAR" : "DEFEATED";
  $("resultMore").textContent = `${TRIBE[tribe].name} LV ${danger} · ${clock(f.time)} · ล้มมด ${f.kills} ตัว${opened ? ` · เปิดระดับ ${danger + 1} แล้ว` : ""}${won ? "" : " · ของที่เก็บได้ยังเป็นของคุณ"}`;
  const got = [...(Object.entries(f.found as Bag) as [Item, number][]).map(([i, n]) => [i, n, false] as const),
    ...(Object.entries(f.fragsFound as Bag) as [Item, number][]).map(([i, n]) => [i, n, true] as const)];
  $("prizes").replaceChildren(...got.map(([i, n, frag], k) => {
    const p = make("div", "prize plain");
    p.style.animationDelay = `${k * 0.06}s`;
    p.append(icon(i, frag), make("div", "", `${itemName(i)}${frag ? " (เศษ)" : ""}`), make("b", "", `×${n}`));
    return p;
  }));
  const { kinds, tactics } = f.opinion;
  const top = <K extends string>(o: Record<K, number>): K => (Object.keys(o) as K[]).reduce((a, b) => (o[b] > o[a] ? b : a));
  $("lesson").textContent = `ราชินี ${TRIBE[tribe].name} จำไว้ว่าคุณแพ้ทาง: ${KIND[top(kinds)]} และ${TACTIC[top(tactics)]}`;
  const step = nextStep();
  const button = (cls: string, text: string, go: () => void): HTMLElement => {
    const b = make("button", cls, text);
    b.onclick = () => {
      $("result").hidden = true;
      go();
    };
    return b;
  };
  $("resultButtons").replaceChildren(
    ...(step ? [button("big", `${step.now ? "EVOLVE" : "ประกอบชิ้นส่วน"}: ${FORMS[step.form].name}`, () => showEvo(step.form))] : []),
    button(step ? "flat" : "big", "เล่นอีกรอบ", enter),
    button("flat", "เลือกแผนที่", showSelect),
  );
  $("result").hidden = false;
}

// -------------------------------------------------------------------- evolution

const COLUMN: Record<FormId, number> = {
  sprout: 2, clawkit: 0.5, pebblepop: 2, tuskbud: 3, finbit: 4,
  blazefang: 0, jetgriff: 1, mortoad: 2, mammothrax: 3, torpent: 4, ramclaw: 0, skyrake: 1, jawfort: 2, ironhump: 3, razortide: 4,
  siegemane: 0, stratorex: 1, caldera: 2, bastion: 3, abysscoil: 4,
};
const spot = (f: FormId): [number, number] => [132 + COLUMN[f] * 186, 14 + (FORMS[f].tier - 1) * 156];

function showEvo(picked: FormId = save.active): void {
  field = null;
  show("evo");
  const g = $<HTMLCanvasElement>("wires").getContext("2d")!;
  g.clearRect(0, 0, 1080, 800);
  for (const f of FORM_IDS) {
    for (const r of FORMS[f].recipes) {
      if (r.cross && f !== picked && r.from !== picked) continue; // secret paths show only for the chosen form
      const [[x, y], [u, v]] = [spot(r.from), spot(f)];
      g.beginPath();
      g.moveTo(x + 74, y + 132);
      g.bezierCurveTo(x + 74, y + 150, u + 74, v - 18, u + 74, v);
      g.strokeStyle = save.forms.includes(f) ? "#8ff0c0" : r.cross ? "#ff9ad0" : "#7c98a1";
      g.setLineDash(r.cross ? [10, 8] : []);
      g.lineWidth = 5;
      g.stroke();
    }
  }
  $("tree").replaceChildren(...FORM_IDS.map((f) => {
    const own = save.forms.includes(f);
    const can = !own && FORMS[f].recipes.some((r) => !missing(save, r));
    const b = make("button", `node ${own ? "own" : can ? "can" : "shut"}${f === save.active ? " use" : ""}${f === picked ? " pick" : ""}`);
    const [x, y] = spot(f);
    b.style.left = `${x}px`;
    b.style.top = `${y}px`;
    const pic = make("i", "bot");
    bot(pic, f);
    b.append(pic, make("span", "", own || can ? FORMS[f].name : "???"));
    b.setAttribute("aria-label", FORMS[f].name);
    b.onclick = () => showEvo(f);
    return b;
  }));
  about(picked);
  const evo = (i: Item): boolean => FRAGMENTS[i] !== undefined || i.endsWith("Seed");
  const slots = [
    ...ITEMS.filter((i) => evo(i) && save.bag[i]).map((i) => [i, save.bag[i]!, false] as const),
    ...ITEMS.filter((i) => save.frags[i]).map((i) => [i, save.frags[i]!, true] as const),
  ];
  $("bag").replaceChildren(...(slots.length ? slots.map(([i, n, frag]) => {
    const s = make("div", "slot");
    s.append(icon(i, frag), make("b", "", String(n)));
    return s;
  }) : [make("span", "", "ยังไม่มีชิ้นส่วน ไปล่ามดในแผนที่ก่อน")]));
}

function about(id: FormId): void {
  const f = FORMS[id];
  const own = save.forms.includes(id);
  const s = tuned(stats(id), tuneOf(save, id));
  const box = $("about");
  const pic = make("div", "bot");
  bot(pic, id);
  pic.style.cssText += `;width:230px;height:230px;margin:-14px auto 0;transform:scaleX(-1);${own ? "" : "filter:brightness(0) opacity(.55)"}`;
  const line = (text: string, size: number): HTMLElement => {
    const e = make("div", "", text);
    e.style.cssText = `font-size:${size}px;text-align:center`;
    return e;
  };
  const l = LINE[f.line];
  box.replaceChildren(pic, line(f.name, 40), line(`T${f.tier} ${tierName(f.tier)} · ${l.name}${f.tribe ? ` · ธาตุ${ELEMENT[f.tribe]}` : ""}`, 22),
    line(`HP ${s.hp} · พลังโจมตี ${Math.round(s.damage)} · ความเร็ว ${s.speed}`, 21), line(l.hit, 21), line(`${skillName(id)}: ${l.what}`, 21));
  if (own) {
    box.append(gradePanel(id), tunePanel(id));
    const b = make("button", "big", id === save.active ? "กำลังใช้อยู่" : "ใช้ร่างนี้") as HTMLButtonElement;
    b.style.cssText = "display:block;margin:18px auto 0";
    b.disabled = id === save.active;
    b.onclick = () => {
      save.active = id;
      keep();
      showEvo(id);
    };
    box.append(b);
    return;
  }
  f.recipes.forEach((r, i) => {
    box.append(recipeCard(id, r, `${r.cross ? "เส้นทางข้ามสาย · " : ""}จาก ${FORMS[r.from].name}${save.forms.includes(r.from) ? " ✓" : " (ยังไม่มี)"}`, "EVOLVE", (parts) => {
      if (!evolve(save, id, i)) return;
      keep();
      showEvo(id);
      fuse(r.from, id, parts);
    }));
  });
}

/** What a recipe needs and what the player has, with a button when it is all there. */
function recipeCard(id: FormId, r: Recipe, title: string, label: string, act: (parts: [Item, number, number][]) => void): HTMLElement {
  const line = (text: string, size: number): HTMLElement => {
    const e = make("div", "", text);
    e.style.cssText = `font-size:${size}px;text-align:center`;
    return e;
  };
  const why = missing(save, r);
  const card = make("div", "");
  card.style.cssText = "margin-top:12px;padding:8px 14px;border:3px solid #b79a66;border-radius:14px";
  card.append(line(title, 20));
  const row = (item: Item, frag: boolean, where: string, count: string, short: boolean, extra?: HTMLElement): void => {
    const need = make("div", `need${short ? " no" : ""}`);
    const text = make("span", "", itemName(item));
    text.append(make("small", "", where));
    text.style.cssText = "display:flex;flex-direction:column;line-height:1.15";
    text.lastElementChild!.setAttribute("style", "font-size:16px;opacity:.8");
    need.append(icon(item, frag), text, ...(extra ? [extra] : []), make("b", "", count));
    card.append(need);
  };
  const seeds = save.bag[r.seed] ?? 0;
  row(r.seed, false, `${whereFrom(r.seed).map((t) => TRIBE[t].name).join("/")} · มดงาน 5%, ราชินีให้ 1`, `${seeds}/${r.seeds}`, seeds < r.seeds);
  for (const p of r.parts) {
    const whole = save.bag[p.item] ?? 0;
    const bits = save.frags[p.item] ?? 0;
    const place = `${whereFrom(p.item).map((t) => TRIBE[t].name).join("/")} LV ${dropLevel(p.item)} · ${SOURCE[p.category]}`;
    if (whole >= 1) row(p.item, false, place, "✓", false);
    else {
      let fit: HTMLElement | undefined;
      if (bits >= p.fragments) {
        fit = make("button", "flat", "ประกอบ");
        fit.style.cssText = "min-width:0;height:48px;padding:0 12px;font-size:19px;border-width:3px";
        fit.onclick = () => {
          if (!assemble(save, p.item)) return;
          keep();
          sound("card");
          showEvo(id);
        };
      }
      row(p.item, p.fragments > 1, place, p.fragments > 1 ? `${bits}/${p.fragments}` : "0/1", true, fit);
    }
  }
  if (!why) {
    const b = make("button", "big", label);
    b.style.cssText = `display:block;margin:6px auto;height:80px${label.length > 10 ? ";font-size:30px" : ""}`;
    b.onclick = () => {
      const icons = [...card.querySelectorAll<HTMLElement>(".need .item")];
      act([r.seed, ...r.parts.map((p) => p.item)].flatMap((item, k) =>
        Array.from({ length: k ? 1 : r.seeds }, (_, j): [Item, number, number] => [item, ...onBoard(icons[k], j)])));
    };
    card.append(b);
  }
  return card;
}

/** Grades: fuse the form again for a new look and a higher tune-up cap; any reached look can be worn. */
function gradePanel(id: FormId): HTMLElement {
  const box = make("div", "tune");
  const top = topGrade(id);
  const head = make("div", "head", "เกรด");
  head.append(make("small", "", top ? `Tune-up ได้ถึง ${tuneCap(save, id)} ระดับ` : "ร่างนี้มีเกรดเดียว"));
  box.append(head);
  const chips = make("div", "grades");
  for (let g = 0; g <= top; g++) {
    const c = make("button", `grade${g === lookOf(save, id) ? " on" : ""}`, GRADE_NAME[g]) as HTMLButtonElement;
    c.dataset.grade = String(g);
    c.disabled = g > gradeOf(save, id);
    c.title = c.disabled ? "ยังไม่ได้" : "ใส่ชุดนี้";
    c.onclick = () => {
      if (!wear(save, id, g)) return;
      keep();
      showEvo(id);
    };
    chips.append(c);
  }
  box.append(chips);
  const next = gradeOf(save, id) + 1;
  const r = FORMS[id].recipes[0];
  if (r && next <= top && gradeProblem(save, id) !== "form") {
    box.append(recipeCard(id, r, `ผสม ${FORMS[id].name} ซ้ำ → ${GRADE_NAME[next]}`, `ผสมซ้ำ: ${GRADE_NAME[next].toUpperCase()}`, (parts) => {
      const was = lookOf(save, id);
      if (!gradeUp(save, id)) return;
      keep();
      showEvo(id);
      fuse(id, id, parts, [was, next]);
    }));
  }
  return box;
}

const TUNE_TEXT: Record<TuneStat, { name: string; what: (n: number) => string }> = {
  hp: { name: "HP", what: (n) => `+${Math.round(100 * TUNE.hp * n)}%` },
  atk: { name: "ATK", what: (n) => `+${Math.round(100 * TUNE.atk * n)}%` },
  def: { name: "DEF", what: (n) => `เจ็บน้อยลง ${Math.round(100 * TUNE.def * n)}%` },
};
/** Tune-up: spare parts of a form one has make that form stronger. */
function tunePanel(id: FormId): HTMLElement {
  const box = make("div", "tune");
  const head = make("div", "head", "TUNE-UP");
  box.append(head);
  if (!tuneParts(id).length) {
    box.append(make("p", "", `${FORMS[id].name} ไม่มีชิ้นส่วนของตัวเอง จึงอัปเกรดไม่ได้ · วิวัฒน์เป็นร่างอื่นก่อน`));
    return box;
  }
  head.append(make("small", "", `ชิ้นส่วนของร่างนี้ ${spareParts(save, id)} · Gear Coin ${save.bag.gearCoin ?? 0}`));
  const t = tuneOf(save, id);
  for (const k of TUNE_STATS) {
    const row = make("div", "stat");
    row.dataset.stat = k;
    const why = tuneProblem(save, id, k);
    const c = tuneCost(save, id, k);
    const name = make("b", "", TUNE_TEXT[k].name);
    const now = make("span", "now", t[k] ? TUNE_TEXT[k].what(t[k]) : "-");
    const pips = make("span", "pips", "●".repeat(t[k]) + "○".repeat(tuneCap(save, id) - t[k]));
    const full = gradeOf(save, id) < topGrade(id) ? "เต็ม · เลื่อนเกรดเพื่ออัปต่อ" : "เต็มแล้ว";
    const cost = make("small", why === "parts" || why === "coins" ? "no" : "", why === "max" ? full : `ชิ้นส่วน ${c.parts} · Coin ${c.coins}`);
    const plus = make("button", "plus", "+") as HTMLButtonElement;
    plus.disabled = !!why;
    plus.title = `${TUNE_TEXT[k].name} ระดับ ${t[k] + 1}`;
    plus.onclick = () => {
      if (!tune(save, id, k)) return;
      keep();
      sound("card");
      showEvo(id);
    };
    row.append(name, now, pips, cost, plus);
    box.append(row);
  }
  return box;
}

/** Where each kind of part comes from, as in the crafting plan. */
const SOURCE: Record<Category, string> = {
  Signature: "เศษจากมดงาน 15% · Carrier ให้ทั้งชิ้น",
  Heart: "เศษจากราชินี 1 · เฉพาะตอนชนะ",
  Weapon: "เศษจากทหาร 1–3 · มดงาน 5%",
  "Legendary Core": "เศษจากราชินี 5% · เฉพาะตอนชนะ",
};

// -------------------------------------------------------------------- the workshop

function showShop(): void {
  field = null;
  show("shop");
  $("money").replaceChildren(...MONEY.map((i) => {
    const e = make("span", "row");
    e.style.gap = "6px";
    e.append(icon(i), make("span", "", String(save.bag[i] ?? 0)));
    return e;
  }));
  $("recipes").replaceChildren(...UTILITIES.map((u) => {
    const e = make("div", "recipe");
    const what = make("div", "what", `${itemName(u.id)} · ${u.th}`);
    what.append(make("small", "", u.effect), make("small", "", `ใช้ใน: ${u.mode.map((m) => ({ field: "สนาม", battle: "battle", lab: "Lab" })[m]).join(", ")} · มีอยู่ ${(save.bag[u.id] ?? 0) + (save.pouch[u.id] ?? 0)}`));
    const cost = make("div", "cost");
    for (const [i, n] of Object.entries(u.cost) as [Item, number][]) {
      cost.append(icon(i), make("span", (save.bag[i] ?? 0) < n ? "no" : "", `${save.bag[i] ?? 0}/${n}`));
    }
    const b = make("button", "", "ประกอบ") as HTMLButtonElement;
    b.disabled = Object.entries(u.cost).some(([i, n]) => (save.bag[i as Item] ?? 0) < n!);
    b.onclick = () => {
      if (!craft(save, u.id)) return;
      keep();
      sound("card");
      showShop();
    };
    e.append(icon(u.id), what, cost, b);
    return e;
  }));
  $("pouchRule").textContent = `${POUCH.slots} ชนิด รวมไม่เกิน ${POUCH.maxTotal} ชิ้น ชนิดละไม่เกิน ${POUCH.maxPerItem} · ของในกระเป๋าใช้ได้ทั้งในสนามและ battle และยังอยู่ในกระเป๋าเมื่อจบรอบ`;
  $("packing").replaceChildren(...UTILITIES.map((u) => {
    const e = make("div", "recipe");
    const what = make("div", "what", itemName(u.id));
    what.append(make("small", "", `ในคลัง ${save.bag[u.id] ?? 0}`));
    const n = make("b", "", String(save.pouch[u.id] ?? 0));
    n.style.cssText = "font-size:30px;min-width:40px;text-align:center";
    const step = (text: string, d: 1 | -1): HTMLButtonElement => {
      const b = make("button", "small", text) as HTMLButtonElement;
      const next = { ...save.pouch, [u.id]: (save.pouch[u.id] ?? 0) + d };
      b.disabled = d > 0 ? !save.bag[u.id] || !!pouchProblem(next) : !save.pouch[u.id];
      b.onclick = () => {
        if (!pack(save, u.id, d)) return;
        keep();
        showShop();
      };
      return b;
    };
    e.append(icon(u.id), what, step("−", -1), n, step("+", 1));
    return e;
  }));
}

// -------------------------------------------------------------------- the fusion

/** Where an element's middle is on the board; the j-th copy of a part leaves a little to the side of the first. */
function onBoard(e: HTMLElement | undefined, j: number): [number, number] {
  const b = $("board").getBoundingClientRect();
  const r = e?.getBoundingClientRect();
  if (!r || !r.width) return [1360 + j * 14, 600];
  return [(r.left + r.width / 2 - b.left) / scale + j * 14, (r.top + r.height / 2 - b.top) / scale - j * 10];
}

const MIDDLE = [836, 410] as const; // the middle of the body in #fuse
let fuseTap: (() => void) | null = null;

/**
 * The parts fly one by one into the old form, it shines white and swells, a flash, and the new form stands
 * where it was with its name. A tap skips to the end; the next tap closes it.
 */
function fuse(from: FormId, to: FormId, parts: [Item, number, number][], grades?: [number, number]): void {
  const box = $("fuse");
  const body = (id: FormId, grade?: number): HTMLElement => {
    const e = make("div", "body");
    const pic = make("div", "bot");
    bot(pic, id, grade);
    e.append(pic);
    return e;
  };
  const [rays, old, now, flash] = [make("div", "rays"), body(from, grades?.[0]), body(to, grades?.[1]), make("div", "flash")];
  const words = make("div", "words art glow");
  if (grades) words.append(make("small", "", "เลื่อนเกรดสำเร็จ!"), make("b", "", `${FORMS[to].name} ${GRADE_NAME[grades[1]]}`), make("span", "", `Tune-up ได้ถึง ${TUNE_CAP[grades[1]]} ระดับ`));
  else words.append(make("small", "", "วิวัฒนาการสำเร็จ!"), make("b", "", FORMS[to].name), make("span", "", `${tierName(FORMS[to].tier)} · ${skillName(to)}`));
  const hint = make("div", "hint art glow", "แตะเพื่อไปต่อ");
  const flying = parts.map(([item, x, y]) => {
    const e = icon(item);
    e.style.left = `${x}px`;
    e.style.top = `${y}px`;
    return { e, dx: MIDDLE[0] - x, dy: MIDDLE[1] - y };
  });
  now.style.opacity = "0";
  box.replaceChildren(rays, old, now, ...flying.map((p) => p.e), flash, words, hint);
  box.hidden = false;

  const timers: number[] = [];
  const runs: Animation[] = [];
  const at = (ms: number, then: () => void): void => { timers.push(window.setTimeout(then, ms)); };
  const go = (e: HTMLElement, frames: Keyframe[], ms: number, more: KeyframeAnimationOptions = {}): void => {
    runs.push(e.animate(frames, { duration: ms, easing: "ease-out", fill: "forwards", ...more }));
  };
  let done = false;
  const end = (): void => { // the last picture, whether the show got there or was skipped
    if (done) return;
    done = true;
    for (const t of timers) clearTimeout(t);
    for (const a of runs) a.cancel();
    for (const p of flying) p.e.remove();
    for (const e of [rays, now, words, hint]) e.style.opacity = "1";
    old.style.opacity = "0";
    flash.style.opacity = "0";
  };
  const close = (): void => {
    end();
    box.hidden = true;
    box.replaceChildren();
    fuseTap = null;
  };
  fuseTap = () => (done ? close() : (end(), sound("card")));
  box.onclick = fuseTap;
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) {
    end();
    sound("card");
    return;
  }

  go(old, [{ opacity: 0, transform: "scale(.8)" }, { opacity: 1, transform: "scale(1)" }], 300);
  const FLY = 650;
  const GAP = Math.min(160, 900 / Math.max(1, flying.length));
  flying.forEach(({ e, dx, dy }, k) => {
    const start = 350 + k * GAP;
    const lift = dy - 200; // the arc goes up before it falls into the body
    go(e, [
      { opacity: 0, transform: "translate(0,0) scale(1)" },
      { opacity: 1, transform: "translate(0,-20px) scale(1.4)", offset: 0.15 },
      { opacity: 1, transform: `translate(${dx * 0.5}px,${lift * 0.6}px) scale(1.2) rotate(200deg)`, offset: 0.55 },
      { opacity: 0.3, transform: `translate(${dx}px,${dy}px) scale(.35) rotate(360deg)` },
    ], FLY, { delay: start, easing: "ease-in" });
    at(start + FLY, () => {
      sound("pick");
      runs.push(old.animate([{ filter: "brightness(1)" }, { filter: "brightness(2.6) drop-shadow(0 0 30px #fff)", transform: "scale(1.06)" }, { filter: "brightness(1)" }], 240));
    });
  });
  const charge = 350 + (flying.length - 1) * GAP + FLY + 120;
  at(charge, () => {
    sound("kit");
    go(old, Array.from({ length: 9 }, (_, k) => ({
      transform: `translateX(${k % 2 ? 7 : -7}px) scale(${1 + 0.15 * (k / 8)})`,
      filter: `brightness(${1 - k / 9}) invert(${k / 8}) drop-shadow(0 0 ${k * 6}px #fff)`,
    })), 650, { easing: "ease-in" });
  });
  at(charge + 650, () => {
    sound("boom");
    go(flash, [{ opacity: 0 }, { opacity: 1, offset: 0.25 }, { opacity: 0 }], 750);
  });
  at(charge + 830, () => {
    sound("card");
    go(old, [{ opacity: 0 }, { opacity: 0 }], 1);
    go(now, [{ opacity: 1, transform: "scale(.4)" }, { opacity: 1, transform: "scale(1.18)", offset: 0.6 }, { opacity: 1, transform: "scale(1)" }], 520);
    go(rays, [{ opacity: 0 }, { opacity: 1 }], 500);
  });
  at(charge + 1250, () => go(words, [{ opacity: 0, transform: "translateY(40px)" }, { opacity: 1, transform: "none" }], 400));
  at(charge + 1800, end);
}

// -------------------------------------------------------------------- the clock

function frame(now: number): void {
  const dt = Math.min(0.1, Math.max(0, now - last) / 1000);
  last = now;
  if (held > 0 && !paused && (held -= dt) <= 0) {
    $("vs").hidden = true;
    const then = afterHold;
    afterHold = null;
    then?.();
  }
  const f = field;
  if (battle && f) {
    if (!paused) tickBattle(dt);
    if (battle) stage.battle(battle, queen, tribe, f.form, round, turnAge, now, foe);
  } else if (f) {
    const running = (): boolean => !paused && !f.busy && !covered();
    if (running()) late += dt;
    while (running() && late >= 1 / HZ) {
      late -= 1 / HZ;
      steer();
      f.step();
      hear();
      if (f.result === "loss") setTimeout(() => field === f && finish(), 1000);
    }
    stage.field(f, now, running() ? Math.min(1, late * HZ) : 1);
    hud(f);
  }
  requestAnimationFrame(frame);
}

function pause(on: boolean): void {
  if (!field || field.result || (on && !$("result").hidden)) return;
  paused = on;
  $("paused").hidden = !on;
}

// -------------------------------------------------------------------- input

addEventListener("keydown", (e) => {
  if (e.target instanceof HTMLTextAreaElement) return; // typing a save code
  if (e.code === "Space" || e.code.startsWith("Arrow")) e.preventDefault();
  if (e.repeat) return;
  if (fuseTap && ["Space", "Enter", "Escape"].includes(e.code)) return fuseTap();
  keys.add(e.code);
  if (e.code === "KeyP" || e.code === "Escape") return pause(!paused);
  if (e.code === "KeyM") return toggleSound();
  if (battle) {
    const m = ({ KeyA: "attack", KeyG: "guard", KeyS: "skill", Digit1: "attack", Digit2: "guard", Digit3: "skill" } as const)[e.code as "KeyA"];
    if (m) move(m);
  } else if (field) {
    if (e.code === "Space") skill();
    else if (e.code === "KeyE") call();
    else if (e.code === "KeyT") toggleAuto();
    else if (/^(Digit|Numpad)[456]$/.test(e.code)) {
      const item = pouchItems().filter((i) => utility(i)?.mode.includes("field"))[Number(e.code.slice(-1)) - 4];
      if (item) useInField(item);
    }
    else if (/^(Digit|Numpad)[123]$/.test(e.code)) choose(Number(e.code.slice(-1)) - 1);
  }
});
addEventListener("keyup", (e) => keys.delete(e.code));
addEventListener("blur", () => {
  keys.clear();
  finger = null;
});
document.addEventListener("visibilitychange", () => document.hidden && pause(true));

let scale = 1;
function resize(): void {
  scale = Math.min(document.body.clientWidth / 1672, document.body.clientHeight / 941);
  $("board").style.transform = `scale(${scale}) translate(-50%, -50%)`;
}
addEventListener("resize", resize);
resize();

/** A finger anywhere on the field is a stick. */
const canvas = $("stage");
const at = (e: PointerEvent): [number, number] => {
  const r = canvas.getBoundingClientRect();
  return [(e.clientX - r.left) / scale, (e.clientY - r.top) / scale];
};
canvas.addEventListener("pointerdown", (e) => {
  if (!field || battle) return;
  canvas.setPointerCapture(e.pointerId);
  const [x, y] = at(e);
  finger = { id: e.pointerId, x, y, u: x, v: y };
  $("stick").style.left = `${x}px`;
  $("stick").style.top = `${y}px`;
  $("stick").hidden = false;
});
canvas.addEventListener("pointermove", (e) => {
  if (finger?.id !== e.pointerId) return;
  [finger.u, finger.v] = at(e);
  const [dx, dy] = [finger.u - finger.x, finger.v - finger.y];
  const k = Math.min(1, 60 / (Math.hypot(dx, dy) || 1));
  $("knob").style.transform = `translate(${dx * k}px, ${dy * k}px)`;
});
for (const t of ["pointerup", "pointercancel"] as const) {
  canvas.addEventListener(t, (e) => {
    if (finger?.id !== e.pointerId) return;
    finger = null;
    $("stick").hidden = true;
    $("knob").style.transform = "";
  });
}
document.addEventListener("contextmenu", (e) => e.preventDefault());

function toggleSound(): void {
  quiet = !quiet;
  mute(quiet);
}
$("call").onclick = call;
$("auto").onclick = toggleAuto;
$("skill").onclick = skill;
$("pause").onclick = () => pause(true);
$("resume").onclick = () => pause(false);
$("quit").onclick = () => {
  pause(false);
  if (field && autoUsed) Object.assign(field.opinion, JSON.parse(queenBefore));
  keep();
  [held, round, told] = [0, null, false];
  $("vs").hidden = $("cards").hidden = true;
  showSelect();
};
$("enter").onclick = enter;
$("toEvo").onclick = () => showEvo();
$("toShop").onclick = showShop;
$("shopBack").onclick = showSelect;
$("evoBack").onclick = showSelect;
for (const b of document.querySelectorAll<HTMLButtonElement>(".move")) b.onclick = () => move(b.dataset.move as Move);
// Buttons must not keep the focus, or Space would press them again.
document.addEventListener("click", () => {
  const e = document.activeElement as HTMLElement | null;
  if (!(e instanceof HTMLTextAreaElement)) e?.blur();
});

// -------------------------------------------------------------------- the save, in the player's hands

/** Replacing or wiping a save takes two presses of the same button. */
let armed: "saveLoad" | "saveNew" | null = null;
const SAVE_HELP = "เกมบันทึกเองในเบราว์เซอร์นี้ทุกครั้งที่จบด่าน, Tune-up และ Evolve · คัดลอกรหัสเก็บไว้กัน save หาย หรือเอาไปวางในเครื่องอื่น";
function saveNote(text: string, bad = false): void {
  $("savesMore").textContent = text;
  $("savesMore").style.color = bad ? "#ff9a8a" : "";
}
function arm(which: typeof armed): void {
  armed = which;
  $("saveLoad").textContent = armed === "saveLoad" ? "กดอีกครั้ง: แทนที่ save นี้" : "โหลดรหัสนี้";
  $("saveNew").textContent = armed === "saveNew" ? "กดอีกครั้ง: ลบทุกอย่าง" : "เริ่มใหม่ทั้งหมด";
}
function showSaves(note = SAVE_HELP): void {
  $<HTMLTextAreaElement>("saveCode").value = saveCode(save);
  arm(null);
  saveNote(note);
  $("saves").hidden = false;
}
function replaceSave(next: Save, note: string): void {
  save = next;
  keep();
  danger = Math.min(save.open[tribe], FORMS[save.active].tier);
  showSelect();
  showSaves(note);
}
$("toSave").onclick = () => showSaves();
$("saveBack").onclick = () => { $("saves").hidden = true; };
$("saveCode").oninput = () => arm(null);
$("saveCopy").onclick = async () => {
  const box = $<HTMLTextAreaElement>("saveCode");
  box.value = saveCode(save);
  arm(null);
  box.select();
  try {
    await navigator.clipboard.writeText(box.value);
    saveNote("คัดลอกรหัสแล้ว · เก็บไว้ในโน้ตหรือส่งให้ตัวเอง");
  } catch {
    saveNote(document.execCommand("copy") ? "คัดลอกรหัสแล้ว · เก็บไว้ในโน้ตหรือส่งให้ตัวเอง" : "คัดลอกอัตโนมัติไม่ได้ · เลือกข้อความในกล่องแล้วคัดลอกเอง", false);
  }
};
$("saveLoad").onclick = () => {
  const next = readCode($<HTMLTextAreaElement>("saveCode").value);
  if (!next) return arm(null), saveNote("รหัสนี้ใช้ไม่ได้ · ตรวจว่าวางครบทั้งรหัส เริ่มด้วย MEVO.", true);
  if (JSON.stringify(next) === JSON.stringify(save)) return arm(null), saveNote("รหัสนี้คือ save ที่เล่นอยู่ตอนนี้แล้ว");
  if (armed !== "saveLoad") return arm("saveLoad"), saveNote(`รหัสนี้มี ${next.forms.length} ร่าง เล่นมา ${next.runs} รอบ · save ที่เล่นอยู่ (${save.forms.length} ร่าง ${save.runs} รอบ) จะถูกแทนที่`, true);
  replaceSave(next, "โหลด save จากรหัสแล้ว");
};
$("saveNew").onclick = () => {
  if (armed !== "saveNew") return arm("saveNew"), saveNote("ร่าง ชิ้นส่วน และด่านที่เปิดไว้ทั้งหมดจะหายไป · คัดลอกรหัสเก็บไว้ก่อนถ้ายังอยากได้คืน", true);
  replaceSave(newSave(), "เริ่มใหม่แล้ว");
};

// To look at a game from the console.
(window as unknown as { evo: unknown }).evo = { save: () => save, field: () => field, battle: () => battle, keep, show: showSelect, stage: () => stage }; // for the Playwright checks

load("items", "map-arena", ...TRIBES.flatMap((t) => [`map-${t}`, ...["worker", "soldier", "queen", "bonus"].map((k) => `ant-${t}-${k}`)]), ...FORM_IDS.map((f) => `bot-${f}`)).then(
  () => {
    $("loading").hidden = true;
    danger = Math.min(save.open[tribe], FORMS[save.active].tier);
    showSelect();
    requestAnimationFrame(frame);
  },
  (e: Error) => { $("loadingText").textContent = `โหลดภาพไม่สำเร็จ: ${e.message} ลองเปิดหน้าใหม่`; },
);
