/** Small made-up sounds; there are no audio files. */
let ctx: AudioContext | null = null;
let muted = false;
const last: Record<string, number> = {};

export function wake(): void {
  ctx ??= new AudioContext();
  void ctx.resume();
}
export function mute(on: boolean): void {
  muted = on;
}

// wave shape, from Hz, to Hz, seconds, volume, shortest gap between two in ms
const SOUNDS = {
  shot: ["square", 420, 160, 0.05, 0.025, 60],
  boom: ["sawtooth", 120, 35, 0.3, 0.12, 100],
  zap: ["sawtooth", 1400, 300, 0.12, 0.035, 100],
  kill: ["triangle", 260, 90, 0.09, 0.07, 45],
  pick: ["sine", 700, 1100, 0.07, 0.05, 50],
  kit: ["sine", 500, 1300, 0.25, 0.1, 50],
  hurt: ["square", 110, 60, 0.12, 0.07, 120],
  offer: ["sine", 520, 1040, 0.35, 0.1, 100],
  card: ["triangle", 300, 900, 0.22, 0.12, 100],
  horn: ["sawtooth", 95, 140, 0.7, 0.1, 300],
  end: ["sawtooth", 260, 40, 1.1, 0.14, 500],
} as const satisfies Record<string, readonly [OscillatorType, number, number, number, number, number]>;

export function play(name: keyof typeof SOUNDS): void {
  if (!ctx || muted) return;
  const [type, from, to, length, volume, gap] = SOUNDS[name];
  const now = performance.now();
  if (now - (last[name] ?? -1e9) < gap) return;
  last[name] = now;
  const t = ctx.currentTime;
  const tone = ctx.createOscillator();
  const gain = ctx.createGain();
  tone.type = type;
  tone.frequency.setValueAtTime(from * (0.94 + Math.random() * 0.12), t);
  tone.frequency.exponentialRampToValueAtTime(to, t + length);
  gain.gain.setValueAtTime(volume, t);
  gain.gain.exponentialRampToValueAtTime(0.0001, t + length);
  tone.connect(gain).connect(ctx.destination);
  tone.start(t);
  tone.stop(t + length);
}
