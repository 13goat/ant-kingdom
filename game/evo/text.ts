/** What the player reads. Names stay in English, as in the concept; explanations are Thai. */
import type { Move } from "./battle.ts";
import type { FormId, Line, Tribe } from "./data.ts";
import type { Kind, Offer, Tactic } from "./field.ts";

/** `pic` is the owner's V9 card icon, art/icon-card-<pic>.webp. */
export const CARD: Record<Offer, { pic: string; name: string; what: string }> = {
  power: { pic: "power", name: "POWER", what: "โจมตีแรงขึ้น" },
  rapid: { pic: "overclock", name: "OVERCLOCK", what: "โจมตีถี่ขึ้น" },
  reach: { pic: "reach", name: "REACH", what: "ตีไกลขึ้น ดูดของไกลขึ้น" },
  rocket: { pic: "rocket", name: "ROCKET", what: "ยิงจรวดระเบิดเป็นวง" },
  flame: { pic: "flame-ring", name: "FLAME RING", what: "เผามดที่อยู่รอบตัว" },
  arc: { pic: "tesla", name: "TESLA", what: "สายฟ้ากระโดดหลายตัว" },
  drone: { pic: "drone", name: "DRONE", what: "โดรนบินวนและชนมด" },
  armor: { pic: "armor", name: "ARMOR", what: "พลังชีวิตมากขึ้น เจ็บน้อยลง" },
  repair: { pic: "repair", name: "REPAIR", what: "ฟื้นพลังชีวิตตลอดเวลา" },
  legs: { pic: "servo", name: "SERVO", what: "เดินเร็วขึ้น" },
  fix: { pic: "full-repair", name: "FULL REPAIR", what: "พลังชีวิตเต็ม" },
};
export const KIND: Record<Kind, string> = { runner: "ฝูงเร็ว", brute: "ตัวใหญ่", spitter: "ตัวพ่นกรด" };
export const TACTIC: Record<Tactic, string> = { rush: "บุกตรงเข้ามา", flank: "ตีขนาบสองข้าง", surround: "ล้อมทุกทาง" };

export const LINE: Record<Line, { name: string; hit: string; skill: string; pic: string; what: string }> = {
  origin: { name: "Origin", hit: "กัดระยะใกล้", skill: "Roar", pic: "roar", what: "คำรามผลักมดรอบตัวกระเด็น" },
  assault: { name: "Assault", hit: "กรงเล็บหนัก ตีกวาดด้านหน้า", skill: "Rocket Salvo", pic: "rocket-salvo", what: "ยิงจรวดใส่มดใกล้ตัวหลายลูก" },
  speed: { name: "Speed", hit: "ข่วนถี่และเดินเร็ว", skill: "Sonic Dive", pic: "sonic-dive", what: "พุ่งทะลุฝูงมดโดยไม่เจ็บ" },
  artillery: { name: "Artillery", hit: "ยิงกระสุนระเบิดจากไกล", skill: "Magma Burst", pic: "magma-burst", what: "ระเบิดวงใหญ่ แล้วทิ้งบ่อไฟไว้" },
  defense: { name: "Defense", hit: "กระแทกรอบตัว พลังชีวิตสูง", skill: "Iron Fortress", pic: "iron-fortress", what: "ตั้งโล่ รับแทบไม่เจ็บและสะท้อนกลับ" },
  tactical: { name: "Tactical", hit: "ฟาดหางไกล ทำให้มดช้าลง", skill: "Abyss Reaper", pic: "abyss-reaper", what: "ดึงมดเข้ามาแล้วกวาด" },
};
/** Tier 5 skills have their own names and icons (art/icon-ult-<form>.webp); the same effect as their line's. */
export const ULTIMATE: Partial<Record<FormId, string>> = {
  siegemane: "King Breaker", stratorex: "Sky Dominion", caldera: "Volcanic Cataclysm", bastion: "Titan Bulwark", abysscoil: "Leviathan Vortex",
};
export const ELEMENT: Record<Tribe, string> = { ember: "ไฟ", gale: "ลม", venom: "กรด", boulder: "ดิน", tide: "น้ำ" };

export const MOVE: Record<Move, string> = { attack: "ATTACK", guard: "GUARD", skill: "SKILL" };
export const SIGN: Record<Move, string> = { attack: "ย่อตัวเตรียมพุ่ง", guard: "หดตัวตั้งรับ", skill: "ก้ามเรืองแสง รวบรวมพลัง" };
/** RESULT[yours][the ant's] */
export const RESULT: Record<Move, Record<Move, string>> = {
  attack: { attack: "ปะทะกันตรงๆ", guard: "มันตั้งรับแล้วสวนกลับ!", skill: "ตีขัดจังหวะสำเร็จ!" },
  guard: { attack: "รับไว้แล้วสวนกลับ!", guard: "ต่างคนต่างตั้งรับ", skill: "สกิลทะลุโล่ของคุณ!" },
  skill: { attack: "โดนขัดจังหวะ!", guard: "ทะลุการป้องกัน!", skill: "สกิลชนสกิล!" },
};
export const clock = (s: number): string => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
