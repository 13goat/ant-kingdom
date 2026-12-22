/** The autopilot: plays the field for the player once they have beaten a map themself. Bots use it too. */
import { RULES, type Field } from "./field.ts";

export const CALLERS: Record<string, (f: Field) => boolean> = {
  never: () => false,
  always: () => true,
  ready: (f) => f.left < 5 && f.hero.hp > f.maxHp * 0.6,
};

/** Keep ants at arm's length, leave acid, pick things up. */
export function steer(f: Field): void {
  const h = f.hero;
  const reach = Math.min(f.reach, 300);
  let best = -1e9;
  let way: [number, number] = [0, 0];
  for (let i = 0; i <= 16; i++) {
    const [dx, dy] = i === 16 ? [0, 0] : [Math.cos((i * Math.PI) / 8), Math.sin((i * Math.PI) / 8)];
    const [x, y] = [h.x + dx * 75, h.y + dy * 75];
    if (!f.open(x, y) || !f.open(h.x + dx * 35, h.y + dy * 35)) continue;
    let score = i === 16 ? -0.2 : 0;
    let nearest = 1e9;
    for (const a of f.ants) {
      const d = Math.hypot(a.x - x, a.y - y);
      if (a.carrier) {
        if (a.found || d < 600) score -= d / 250;
        continue;
      }
      nearest = Math.min(nearest, d);
      const danger = a.kind === "spitter" ? 0 : RULES.ants[a.kind].size + RULES.hero.size + 45;
      if (d < danger) score -= ((danger - d) / 20) * (a.kind === "brute" ? 2 : 1);
    }
    if (nearest < 1e9) score -= Math.max(0, nearest - reach * 0.85) / 60;
    for (const s of f.acid) if (Math.hypot(s.tx - x, s.ty - y) < 85) score -= 3;
    for (const l of f.loot) {
      const d = Math.hypot(l.x - x, l.y - y);
      if (d < 400) score += (l.item ? 2 : 0.6) / (1 + d / 60);
    }
    score -= (Math.hypot(x - 836, y - 500) / 836) * 0.8;
    if (score > best) [best, way] = [score, [dx, dy]];
  }
  f.walk(...way);
}

/** Three ants or more within reach. */
export const wantsSkill = (f: Field): boolean => f.canSkill && f.ants.filter((a) => Math.hypot(a.x - f.hero.x, a.y - f.hero.y) < 230).length >= 3;
