/**
 * The server. It serves Metal EVO and the fortress game, which run in the browser (one player, nothing to cheat),
 * and runs the matches of the earlier kingdom game at /kingdom, where it decides everything.
 * A browser sends commands and receives what its player may see; nothing else it says is believed.
 *
 *   npm start                  http://localhost:8080, this computer only
 *   HOST=0.0.0.0 npm start     open to the local network
 */
import { randomInt, randomUUID } from "node:crypto";
import { readFileSync } from "node:fs";
import { readFile } from "node:fs/promises";
import { createServer, type Server } from "node:http";
import { WebSocketServer, type WebSocket } from "ws";
import { parseCommand, type Command } from "../sim/command.ts";
import { TICKS_PER_SECOND, type QueenParams } from "../sim/config.ts";
import { Game } from "../sim/game.ts";
import { View } from "../sim/view.ts";

const FILES: Record<string, [string, string]> = {
  "/": ["evo/index.html", "text/html; charset=utf-8"],
  "/feedback/": ["../docs/feedback/index.html", "text/html; charset=utf-8"], // the page testers write to us on
  "/evo.js": ["client/dist/evo.js", "text/javascript; charset=utf-8"],
  // The earlier games, kept playable: the walking fortress and the kingdom (G1).
  "/fort": ["fort/index.html", "text/html; charset=utf-8"],
  "/fort.js": ["client/dist/fort.js", "text/javascript; charset=utf-8"],
  "/kingdom": ["client/index.html", "text/html; charset=utf-8"],
  "/main.js": ["client/dist/main.js", "text/javascript; charset=utf-8"],
};
const MAX_ROOMS = 50;
const MAX_QUEUE = 40; // commands a player may have waiting for one tick
const KEEP_EMPTY_MS = 10 * 60 * 1000;

/** One match with one player (G1). The match stands still while the player is away. */
export class Room {
  readonly token = randomUUID();
  readonly game: Game;
  readonly view: View;
  socket: WebSocket | null = null;
  paused = false;
  emptySince = Date.now();
  private queue: Command[] = [];

  constructor(seed: number, queen: QueenParams) {
    this.game = new Game(seed, queen, 1);
    this.view = new View(this.game, 1);
  }

  join(socket: WebSocket): void {
    this.socket?.close(4000, "opened somewhere else");
    this.socket = socket;
    this.queue = [];
    this.paused = false;
    this.send(this.view.welcome(this.token));
    this.send(this.view.snapshot());
  }

  leave(socket: WebSocket): void {
    if (this.socket !== socket) return; // an old connection, already replaced
    this.socket = null;
    this.emptySince = Date.now();
    this.game.command(1, { t: "move", x: 0, y: 0 });
  }

  receive(raw: unknown): void {
    if (typeof raw === "object" && raw !== null && (raw as { t?: unknown }).t === "pause") {
      this.paused = (raw as { on?: unknown }).on === true;
      return;
    }
    const c = parseCommand(raw);
    if (c && this.queue.length < MAX_QUEUE) this.queue.push(c);
  }

  tick(): void {
    if (!this.socket || this.paused || this.game.result) return;
    this.game.clearEvents();
    for (const c of this.queue) this.game.command(1, c);
    this.queue = [];
    this.game.step();
    this.send(this.view.snapshot());
  }

  private send(message: unknown): void {
    // A browser that cannot keep up skips snapshots instead of falling further behind.
    if (this.socket?.readyState === 1 && this.socket.bufferedAmount < 500_000) {
      this.socket.send(JSON.stringify(message));
    }
  }
}

export function start(port: number, host: string): Promise<{ server: Server; rooms: Map<string, Room>; stop: () => void }> {
  const queen = JSON.parse(
    readFileSync(new URL("../config/queen-rules.json", import.meta.url), "utf8"),
  ) as QueenParams;
  const rooms = new Map<string, Room>();

  const server = createServer((req, res) => {
    const path = (req.url ?? "/").split("?")[0]!;
    const art = /^\/evo\/([\w-]+\.webp)$/.exec(path);
    const file = art ? ([`evo/art/${art[1]}`, "image/webp"] as const) : FILES[path];
    if (!file) {
      res.writeHead(404).end();
      return;
    }
    readFile(new URL(`../${file[0]}`, import.meta.url)).then(
      (body) => res.writeHead(200, { "content-type": file[1], "cache-control": "no-cache" }).end(body),
      () => res.writeHead(art ? 404 : 500).end(art ? "" : "The page is not built yet: run npm run build"),
    );
  });

  const wss = new WebSocketServer({
    server,
    maxPayload: 4096,
    // Only our own page may open a connection, not some other site in the same browser.
    verifyClient: ({ origin, req }: { origin?: string; req: { headers: { host?: string } } }) => {
      if (!origin) return true;
      return URL.canParse(origin) && new URL(origin).host === req.headers.host;
    },
  });
  wss.on("connection", (socket, req) => {
    socket.on("error", () => socket.close());
    const query = new URL(req.url ?? "/", "http://local").searchParams;
    let room = rooms.get(query.get("token") ?? "");
    if (!room) {
      if (rooms.size >= MAX_ROOMS) {
        socket.close(4001, "server full");
        return;
      }
      const asked = query.get("seed");
      const seed = asked && /^\d{1,9}$/.test(asked) ? Number(asked) : randomInt(1_000_000);
      room = new Room(seed, queen);
      rooms.set(room.token, room);
    }
    const joined = room;
    joined.join(socket);
    socket.on("close", () => joined.leave(socket));
    socket.on("message", (data) => {
      try {
        joined.receive(JSON.parse(String(data)));
      } catch {
        // not JSON: ignore it
      }
    });
  });

  // Fixed steps: if the computer stalls, catch up a little, then let the rest go.
  const stepMs = 1000 / TICKS_PER_SECOND;
  let next = performance.now() + stepMs;
  const timer = setInterval(() => {
    const now = performance.now();
    if (now - next > 500) next = now;
    for (; next <= now; next += stepMs) {
      for (const [token, room] of rooms) {
        try {
          room.tick();
        } catch (error) {
          console.error(`room seed ${room.game.seed}, tick ${room.game.tick}:`, error);
          room.socket?.close(1011, "the match crashed");
          rooms.delete(token);
        }
        if (!room.socket && Date.now() - room.emptySince > KEEP_EMPTY_MS) rooms.delete(token);
      }
    }
  }, 10);

  return new Promise((resolve, reject) => {
    server.once("error", reject);
    server.listen(port, host, () => {
      const stop = (): void => {
        clearInterval(timer);
        for (const c of wss.clients) c.terminate();
        wss.close();
        server.close();
      };
      resolve({ server, rooms, stop });
    });
  });
}

if (process.argv[1]?.replaceAll("\\", "/").endsWith("server/main.ts")) {
  const port = Number(process.env.PORT ?? 8080);
  const host = process.env.HOST ?? "127.0.0.1";
  start(port, host).then(
    () => console.log(`Ant Kingdom: http://localhost:${port}`),
    (error: Error) => {
      console.error(`Cannot start on port ${port}: ${error.message}`);
      process.exit(1);
    },
  );
}
