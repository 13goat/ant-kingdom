/** The only things a player can tell the game. Everything else is decided by the server. */
import { RULES } from "./config.ts";
import { UPGRADES } from "./progress.ts";
import { BUILDABLE, type Buildable, type Focus, type Stance, type UpgradeKind } from "./types.ts";

export type Command =
  | { t: "move"; x: number; y: number }
  | { t: "strike" }
  | { t: "soldiers"; n: number }
  | { t: "stance"; s: Stance }
  | { t: "focus"; f: Focus }
  | { t: "build"; k: Buildable }
  | { t: "upgrade"; k: UpgradeKind }
  | { t: "perk"; i: number }
  | { t: "skip" };

/** Turn untrusted data into a command, or null. */
export function parseCommand(raw: unknown): Command | null {
  if (typeof raw !== "object" || raw === null) return null;
  const m = raw as Record<string, unknown>;
  switch (m.t) {
    case "move": {
      if (typeof m.x !== "number" || typeof m.y !== "number") return null;
      if (!Number.isFinite(m.x) || !Number.isFinite(m.y)) return null;
      const clamp = (v: number): number => Math.max(-1, Math.min(1, v));
      return { t: "move", x: clamp(m.x), y: clamp(m.y) };
    }
    case "strike":
      return { t: "strike" };
    case "skip":
      return { t: "skip" };
    case "soldiers":
      return Number.isInteger(m.n) ? { t: "soldiers", n: Math.max(0, Math.min(RULES.popMax, m.n as number)) } : null;
    case "stance":
      return m.s === "guard" || m.s === "follow" ? { t: "stance", s: m.s } : null;
    case "focus":
      return m.f === "auto" || m.f === "food" || m.f === "wood" ? { t: "focus", f: m.f } : null;
    case "build":
      return BUILDABLE.includes(m.k as Buildable) ? { t: "build", k: m.k as Buildable } : null;
    case "upgrade":
      return UPGRADES.includes(m.k as UpgradeKind) ? { t: "upgrade", k: m.k as UpgradeKind } : null;
    case "perk":
      return m.i === 0 || m.i === 1 || m.i === 2 ? { t: "perk", i: m.i } : null;
    default:
      return null;
  }
}
