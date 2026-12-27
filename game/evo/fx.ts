/**
 * The owner's combat effects (Metal-EVO-V9-Combat-FX): which effect each form's skill plays, and how big,
 * how often and how hard it shakes. Pictures only: damage and timing of hits stay in field.ts and battle.ts.
 * config/fx.json is written by art.py from the pack's manifest.
 */
import fx from "./config/fx.json";
import type { FormId } from "./data.ts";

export interface Effect {
  frames: number; columns: number; impactFrame: number; fps: number;
  anchor: [number, number]; attach: "caster" | "target" | "ground-target"; directional: boolean; color: string;
}
export interface Profile { effect: string; scale: number; repeat: number; staggerMs: number; speed: number; shakePx: number }
export const EFFECTS = fx.effects as unknown as Record<string, Effect>;
export const RARITY = fx.rarity as { fxScale: number; extraParticles: number; shakeMultiplier: number }[];

/** A tier 5 form plays its ultimate, the others their line's skill. */
export function profile(id: FormId): Profile {
  const p = (fx.profiles as Record<string, { skill: string; ultimate: string | null; scale: number; repeat: number; staggerMs: number; speedMultiplier: number; shakePx: number }>)[id]!;
  return { effect: p.ultimate ?? p.skill, scale: p.scale, repeat: p.repeat, staggerMs: p.staggerMs, speed: p.speedMultiplier, shakePx: p.shakePx };
}
/** Milliseconds a frame of an effect stays on screen for a form. */
export const frameMs = (e: Effect, p: Profile): number => Math.max(1000 / (e.fps * p.speed), MIN_MS / e.frames);
/** The pack's six-frame skills last about 0.4 s; in play that was too quick to see. Each effect lasts at least this. */
const MIN_MS = 560;
