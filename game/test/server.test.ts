import assert from "node:assert/strict";
import type { AddressInfo } from "node:net";
import { after, before, test } from "node:test";
import { WebSocket } from "ws";
import { start } from "../server/main.ts";
import type { Snapshot, Welcome } from "../sim/view.ts";

let running: Awaited<ReturnType<typeof start>>;
let base: string;
before(async () => {
  running = await start(0, "127.0.0.1");
  base = `127.0.0.1:${(running.server.address() as AddressInfo).port}`;
});
after(() => running.stop());

type Message = Welcome | Snapshot;

/** A connection that keeps every message, and can wait for one. */
function open(query: string, origin?: string) {
  const ws = new WebSocket(`ws://${base}/?${query}`, origin ? { origin } : {});
  const seen: Message[] = [];
  let wake = (): void => {};
  ws.on("message", (d) => {
    seen.push(JSON.parse(String(d)) as Message);
    wake();
  });
  const until = async <T extends Message>(ok: (m: Message) => m is T): Promise<T> => {
    for (let i = 0; ; i++) {
      while (i >= seen.length) await new Promise<void>((r) => (wake = r));
      const m = seen[i]!;
      if (ok(m)) return m;
    }
  };
  return { ws, seen, until };
}
const isWelcome = (m: Message): m is Welcome => m.t === "welcome";
const pastTick = (n: number) => (m: Message): m is Snapshot => m.t === "snap" && m.tick > n;

test("a player joins, commands, leaves and comes back to the same match", { timeout: 20000 }, async () => {
  const a = open("seed=1234");
  const hello = await a.until(isWelcome);
  assert.equal(hello.seed, 1234);
  a.ws.send("not json");
  a.ws.send(JSON.stringify({ t: "stance", s: "follow" }));
  const s = await a.until((m): m is Snapshot => m.t === "snap" && m.stance === "follow");
  a.ws.close();
  await new Promise((r) => a.ws.once("close", r));

  const room = running.rooms.get(hello.token)!;
  while (room.socket) await new Promise((r) => setTimeout(r, 5));
  const stopped = room.game.tick;
  await new Promise((r) => setTimeout(r, 350));
  assert.equal(room.game.tick, stopped, "the match waits while nobody is there");

  const b = open(`token=${hello.token}`);
  assert.equal((await b.until(isWelcome)).token, hello.token);
  const again = await b.until(pastTick(s.tick));
  assert.equal(again.stance, "follow");
  b.ws.close();
});

test("another web site cannot connect", { timeout: 10000 }, async () => {
  const { ws } = open("", "http://evil.example");
  const error = await new Promise<Error>((r) => ws.once("error", r));
  assert.match(error.message, /401/);
});

test("only the game's own files are served", async () => {
  assert.equal((await fetch(`http://${base}/`)).status, 200);
  for (const path of ["/../package.json", "/..%2fpackage.json", "/server/main.ts", "/evo/art.py", "/evo/..%2fart.py", "/evo/nothing.webp"]) {
    assert.equal((await fetch(`http://${base}${path}`)).status, 404);
  }
});
