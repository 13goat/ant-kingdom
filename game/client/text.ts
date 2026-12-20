/** Every Thai word that depends on the state of the game. */
import { RULES } from "../sim/config.ts";
import type { Buildable, BuildingKind, Item, Mission, PerkId, UpgradeKind } from "../sim/types.ts";

const pct = (v: number): string => `${Math.round(v * 100)}%`;
const B = RULES.buildings;

export const BUILDING: Record<BuildingKind, string> = {
  hall: "ศูนย์กลาง", outpost: "ค่าย", tower: "หอ", house: "บ้าน", farm: "ไร่",
};
export const BUILD_INFO: Record<Buildable, { key: string; what: string }> = {
  outpost: { key: "E", what: `ขยายเขต ให้เก็บของได้ไกลขึ้น และอยู่ได้อีก ${B.outpost.pop} คน` },
  house: { key: "H", what: `อยู่ได้อีก ${B.house.pop} คน` },
  farm: { key: "F", what: "ให้อาหารเรื่อยๆ โดยไม่ต้องมีคนเก็บ" },
  tower: { key: "T", what: "ยิงมดที่เข้าใกล้" },
};
export const UPGRADE_INFO: Record<UpgradeKind, { name: string; what: string }> = {
  hall: { name: "ศูนย์กลาง", what: `ฝึกคนเร็วขึ้น ${pct(RULES.upgrades.hall.effect)} อยู่ได้อีก ${RULES.upgrades.hall.pop} คน ฮีโร่ขึ้นได้อีก ${RULES.hero.levelsPerHall} เลเวล` },
  tools: { name: "เครื่องมือ", what: `คนงานเก็บของเร็วขึ้น ${pct(RULES.upgrades.tools.effect)}` },
  weapons: { name: "อาวุธทหาร", what: `ทหารตีแรงขึ้น ${pct(RULES.upgrades.weapons.effect)}` },
  armor: { name: "เกราะทหาร", what: `ทหารอึดขึ้น ${pct(RULES.upgrades.armor.effect)}` },
};
export const WHY_SITE: Record<string, string> = {
  blocked: "ตรงนี้มีสิ่งกีดขวาง", crowded: "ชิดสิ่งก่อสร้างอื่นเกินไป", nest: "ใกล้รังมดเกินไป",
  close: "ใกล้ค่ายอื่นเกินไป ลองไปแถวขอบเขต", far: "อยู่นอกเขตของคุณ", wood: "ไม้ไม่พอ",
  farms: "ไร่ครบแล้ว อัปเกรดศูนย์กลางเพื่อเพิ่ม",
};
export function whyUpgrade(why: "max" | "hall" | "outposts" | "cost", hallLevel: number): string {
  if (why === "max") return "ขั้นสูงสุดแล้ว";
  if (why === "hall") return "ต้องอัปเกรดศูนย์กลางก่อน";
  if (why === "outposts") return `ต้องมีค่าย ${RULES.upgrades.hall.outposts[hallLevel - 1]} แห่งก่อน`;
  return "ของยังไม่พอ";
}

const R = RULES.perks;
export const PERK: Record<PerkId, { name: string; what: string }> = {
  blade: { name: "ดาบคม", what: `ฮีโร่ตีแรงขึ้น ${pct(R.blade)}` },
  vigor: { name: "ร่างแกร่ง", what: `พลังชีวิต +${R.vigor}` },
  swift: { name: "ฝีเท้าไว", what: `เดินเร็วขึ้น ${pct(R.swift)}` },
  wide: { name: "ฟาดกว้าง", what: "ท่าฟาดกินวงกว้างขึ้น" },
  quick: { name: "ฟาดถี่", what: `ท่าฟาดพร้อมเร็วขึ้น ${pct(R.quick)}` },
  leader: { name: "ผู้นำ", what: `ทหารตีแรงขึ้น ${pct(R.leader)}` },
  carrier: { name: "ตะกร้าใหญ่", what: `คนงานขนได้เพิ่ม +${R.carrier}` },
};

const ITEMS = {
  weapon: ["ดาบไม้", "ดาบเหล็ก", "ดาบอำพัน"],
  head: ["หมวกใบไม้", "หมวกเหล็ก", "มงกุฎเขามด"],
  cloak: ["ผ้าคลุมหญ้า", "ผ้าคลุมฟ้า", "ผ้าคลุมปีกแมลง"],
};
export const SLOT_NAME = { weapon: "อาวุธ", head: "หมวก", cloak: "ผ้าคลุม" };
export const itemName = (i: Item): string => ITEMS[i.slot][i.tier - 1]!;
export function itemEffect(i: Item): string {
  const v = RULES.gear[i.slot][i.tier - 1]!;
  return i.slot === "weapon" ? `ตี +${v}` : i.slot === "head" ? `ชีวิต +${v}` : `เร็ว +${pct(v)}`;
}

export function missionText(m: Mission): { title: string; hint: string } {
  switch (m.kind) {
    case "wood":
      return { title: `เก็บไม้ ${m.goal}`, hint: 'คนงานเก็บให้เอง กด "เน้นไม้" ด้านล่างจะเร็วขึ้น' };
    case "gather":
      return { title: `เก็บของรวม ${m.goal}`, hint: "อาหารหรือไม้ก็ได้ ยิ่งมีค่ายและคนงานมาก ยิ่งเร็ว" };
    case "kill":
      return { title: `ล้มมด ${m.goal} ตัว`, hint: 'มดอยู่ทางกลางแผนที่ กด "ตามฉัน" เพื่อพาทหารไปด้วย' };
    case "outpost":
      return { title: `มีค่าย ${m.goal} แห่ง`, hint: "เดินไปแถวเส้นประขอบเขต แล้วกด E" };
    case "house":
      return { title: "สร้างบ้าน 1 หลัง", hint: "ยืนในเขตของคุณ แล้วกด H บ้านทำให้มีคนได้มากขึ้น" };
    case "soldiers":
      return { title: `มีทหาร ${m.goal} คน`, hint: `กด + ที่ช่องทหารด้านล่าง ทหารหนึ่งคนใช้ไม้ ${RULES.equipWood}` };
    case "upgrade":
      return { title: "อัปเกรด 1 ครั้ง", hint: "กด B เปิดหน้าฐาน แล้วเลือกสิ่งที่อยากให้ดีขึ้น" };
    case "hall":
      return { title: `ศูนย์กลางระดับ ${m.goal}`, hint: "กด B แล้วอัปเกรดศูนย์กลาง ต้องมีค่ายและของให้พอ" };
  }
}
