/** Every word the player reads. */
import type { Kind, Offer } from "./sim.ts";

export const CARD: Record<Offer, { icon: string; name: string; what: string }> = {
  power: { icon: "💥", name: "กระสุนหนัก", what: "ปืนหลักแรงขึ้น" },
  rapid: { icon: "🔫", name: "ยิงรัว", what: "ปืนหลักยิงเร็วขึ้น" },
  cannon: { icon: "💣", name: "ปืนใหญ่", what: "ระเบิดเป็นวง เหมาะกับตัวหนัก" },
  flame: { icon: "🔥", name: "วงไฟ", what: "เผามดที่เข้ามาใกล้" },
  tesla: { icon: "⚡", name: "สายฟ้า", what: "ช็อตต่อกันหลายตัว" },
  drone: { icon: "🛸", name: "โดรน", what: "บินวนรอบตัวและชนมด" },
  armor: { icon: "🛡️", name: "เกราะ", what: "พลังชีวิตมากขึ้น เจ็บน้อยลง" },
  repair: { icon: "🔧", name: "ซ่อมตัวเอง", what: "ฟื้นพลังชีวิตตลอดเวลา" },
  legs: { icon: "🦿", name: "ขากล", what: "เดินเร็วขึ้น" },
  radar: { icon: "📡", name: "เรดาร์", what: "ยิงไกลขึ้น ดูดของไกลขึ้น" },
  fix: { icon: "❤️", name: "ซ่อมใหญ่", what: "พลังชีวิตเต็ม" },
};
export const ANT: Record<Kind, string> = { swarm: "ฝูงมดเร็ว", heavy: "มดตัวหนัก", spitter: "มดพ่นกรด" };
export const TIP: Record<Kind, string> = { swarm: "อย่าให้ล้อม", heavy: "มันช้า เดินหนีได้", spitter: "ขยับตลอดเพื่อหลบกรด" };
export const SCENE = ["ทุ่งหญ้า", "ฝนตก", "กลางคืน", "ฤดูแล้ง", "ใต้ดิน"];
export const clock = (s: number): string => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
