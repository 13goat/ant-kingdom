/**
 * The robots of Metal EVO: Tactics (ADR 0034), for the wiki. Which sheets exist comes from the owner's R35 packs
 * (config/robots.json, made by robots_art.py). Roles and numbers are the playtest values of the V3 prototype
 * (docs/Learn/Spec/TACTICS.md, section 7); the other forty robots have none yet.
 */
import pack from "./config/robots.json";

export const ROBOT_GRADES = ["normal", "high", "premium", "god"] as const;
export type RobotGrade = (typeof ROBOT_GRADES)[number];
export const ROBOT_GRADE_NAME: Record<RobotGrade, string> = { normal: "Normal", high: "High", premium: "Premium", god: "God" };
export const PACK = pack;
export const ROBOTS = Object.entries(pack.robots)
  .map(([id, grades]) => ({ id, grades: ROBOT_GRADES.filter((g) => (grades as string[]).includes(g)) }))
  .sort((a, b) => a.id.localeCompare(b.id));

export interface Role {
  role: string; armor: "Light" | "Medium" | "Heavy"; attack: "Kinetic" | "Energy" | "Missile" | "Artillery";
  hp: number; atk: number; range: number; every: number; speed: number; supply: number; note: string;
}
export const ROLES: Record<string, Role> = {
  "03": { role: "Assault", armor: "Medium", attack: "Kinetic", hp: 125, atk: 18, range: 105, every: 1, speed: 49, supply: 3, note: "แนวหน้า" },
  "05": { role: "Blaster", armor: "Medium", attack: "Energy", hp: 108, atk: 23, range: 205, every: 1.15, speed: 37, supply: 3, note: "ยิงกลาง" },
  "11": { role: "Scout", armor: "Light", attack: "Kinetic", hp: 79, atk: 13, range: 105, every: 0.65, speed: 83, supply: 2, note: "Dodge 28%" },
  "13": { role: "Aerial", armor: "Light", attack: "Missile", hp: 90, atk: 19, range: 180, every: 1, speed: 60, supply: 3, note: "Air · Dodge 14%" },
  "17": { role: "Missile", armor: "Medium", attack: "Missile", hp: 115, atk: 28, range: 280, every: 1.8, speed: 28, supply: 4, note: "Air · ดาเมจกระจาย" },
  "18": { role: "Bulwark", armor: "Heavy", attack: "Kinetic", hp: 218, atk: 14, range: 115, every: 1.15, speed: 25, supply: 4, note: "แนวรับ" },
  "28": { role: "Striker", armor: "Medium", attack: "Energy", hp: 132, atk: 21, range: 170, every: 0.9, speed: 42, supply: 3, note: "ยิงกลาง" },
  "34": { role: "Siege", armor: "Heavy", attack: "Missile", hp: 173, atk: 38, range: 290, every: 2, speed: 22, supply: 5, note: "ดาเมจกระจาย" },
  "38": { role: "Artillery", armor: "Heavy", attack: "Artillery", hp: 153, atk: 34, range: 315, every: 1.75, speed: 26, supply: 5, note: "ยิงไกล" },
  "44": { role: "Support", armor: "Light", attack: "Energy", hp: 95, atk: 14, range: 200, every: 1.3, speed: 40, supply: 3, note: "Air · ซ่อมเพื่อน" },
};
for (const id of Object.keys(ROLES)) if (!ROBOTS.some((r) => r.id === id)) throw new Error(`robot ${id} has a role but no sheet`);
