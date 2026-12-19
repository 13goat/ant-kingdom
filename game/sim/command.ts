/** The only things a player can tell the game. Everything else is decided by the server. */
import { POLICIES, type Policy } from "./config.ts";

export type Command =
  | { t: "move"; x: number; y: number }
  | { t: "strike" }
  | { t: "policy"; p: Policy }
  | { t: "build"; k: "outpost" | "tower" };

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
    case "policy":
      return typeof m.p === "string" && Object.hasOwn(POLICIES, m.p)
        ? { t: "policy", p: m.p as Policy }
        : null;
    case "build":
      return m.k === "outpost" || m.k === "tower" ? { t: "build", k: m.k } : null;
    default:
      return null;
  }
}
