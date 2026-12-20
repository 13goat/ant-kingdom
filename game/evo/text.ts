/** What the player reads. Names stay in English, as in the concept; explanations are Thai. */
import type { Move } from "./battle.ts";
import type { FormId, Line, Tribe } from "./data.ts";
import type { Kind, Offer, Tactic } from "./field.ts";

export const CARD: Record<Offer, { icon: string; name: string; what: string }> = {
  power: { icon: "💥", name: "POWER", what: "โจมตีแรงขึ้น" },
  rapid: { icon: "⚙️", name: "OVERCLOCK", what: "โจมตีถี่ขึ้น" },
  reach: { icon: "🧲", name: "REACH", what: "ตีไกลขึ้น ดูดของไกลขึ้น" },
  rocket: { icon: "🚀", name: "ROCKET", what: "ยิงจรวดระเบิดเป็นวง" },
  flame: { icon: "🔥", name: "FLAME RING", what: "เผามดที่อยู่รอบตัว" },
  arc: { icon: "⚡", name: "TESLA", what: "สายฟ้ากระโดดหลายตัว" },
  drone: { icon: "🛸", name: "DRONE", what: "โดรนบินวนและชนมด" },
  armor: { icon: "🛡️", name: "ARMOR", what: "พลังชีวิตมากขึ้น เจ็บน้อยลง" },
  repair: { icon: "🔧", name: "REPAIR", what: "ฟื้นพลังชีวิตตลอดเวลา" },
  legs: { icon: "🦿", name: "SERVO", what: "เดินเร็วขึ้น" },
  fix: { icon: "❤️", name: "FULL REPAIR", what: "พลังชีวิตเต็ม" },
};
export const KIND: Record<Kind, string> = { runner: "ฝูงเร็ว", brute: "ตัวใหญ่", spitter: "ตัวพ่นกรด" };
export const TACTIC: Record<Tactic, string> = { rush: "บุกตรงเข้ามา", flank: "ตีขนาบสองข้าง", surround: "ล้อมทุกทาง" };

export const LINE: Record<Line, { name: string; hit: string; skill: string; what: string }> = {
  origin: { name: "Origin", hit: "กัดระยะใกล้", skill: "Roar", what: "คำรามผลักมดรอบตัวกระเด็น" },
  assault: { name: "Assault", hit: "กรงเล็บหนัก ตีกวาดด้านหน้า", skill: "Rocket Salvo", what: "ยิงจรวดใส่มดใกล้ตัวหลายลูก" },
  speed: { name: "Speed", hit: "ข่วนถี่และเดินเร็ว", skill: "Sonic Dive", what: "พุ่งทะลุฝูงมดโดยไม่เจ็บ" },
  artillery: { name: "Artillery", hit: "ยิงกระสุนระเบิดจากไกล", skill: "Magma Burst", what: "ระเบิดวงใหญ่ แล้วทิ้งบ่อไฟไว้" },
  defense: { name: "Defense", hit: "กระแทกรอบตัว พลังชีวิตสูง", skill: "Iron Fortress", what: "ตั้งโล่ รับแทบไม่เจ็บและสะท้อนกลับ" },
  tactical: { name: "Tactical", hit: "ฟาดหางไกล ทำให้มดช้าลง", skill: "Abyss Reaper", what: "ดึงมดเข้ามาแล้วกวาด" },
};
/** Ultimate skills have their own names in the concept. */
export const ULTIMATE: Partial<Record<FormId, string>> = { siegemane: "King Breaker" };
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
