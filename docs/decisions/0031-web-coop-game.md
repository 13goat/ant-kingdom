# 0031 — A web kingdom game, with Python as its lab

- **Status:** decided by the owner on 2026-12-20. (An earlier draft of the same day described a raid on a dungeon-like
  nest; the owner replaced it with a kingdom game before any code was written.)
- **Changed by:** ADR 0032 (the game is now a walking fortress that runs in the browser; the Python lab stays offline).
- **Size:** big (direction of the project, second language).
- **Supersedes:** ADR 0030 (Phase 5) as the next phase. Phase 5 is **parked**: its ideas (rival kingdoms, castes, an RL
  queen) return inside the game, in milestone G4.

## Context

The owner wants the project to become something people use, not only a study of training.

| Question | Decided | Not chosen |
|---|---|---|
| What kind of game | top-down, real-time kingdom building with a hero, against an ant kingdom that lives its own life | raiding a nest room by room; turn-based |
| People and people | alliances **and** fighting each other | co-op only |
| World | **rounds** of 45 minutes first; a world that lasts a season only if rounds are fun | a permanent online world from the start |
| Control | the player walks the **hero**; the population follows a few **standing orders** (first built as four policies; split into soldiers, stance and gathering after the owner found policies confusing) | ordering every unit by hand |
| Language | TypeScript for the game, Python for the ML | all in Python |

The open question was where the line between the two languages runs.

## Options

| | Option | For | Against |
|---|---|---|---|
| A | Python simulates the live game, the browser only draws | reuses the tested engine; 425 ticks/s is fast enough for a room | the engine has no players, building or armies, so much is new anyway; movement prediction in the browser would need a second copy of the rules |
| B | TypeScript game; Python called over an API during play | feels like "ML as a service" | the queen's decisions depend on a network call; if Python is down she stops; two services to host |
| **C** | **TypeScript game; Python only offline, as the lab** | one copy of the game rules; the game runs without Python; the lab can be slow or off | the ant behaviour must be written again in TypeScript |

## Decision: C

1. **The rules of the game exist once, in TypeScript** (`game/sim`): no drawing, no network, seeded and deterministic.
   The server runs them as the authority, and the lab runs them without a screen.
2. **The lab trains on the real game.** Python starts headless matches in Node (`game/lab/headless.ts --jsonl`), sends
   queen settings and reads back results. It does not train on the old Python world: a queen tuned there would be tuned
   for a different game.
3. **The lab hands over files, not live answers.** `game/config/queen-rules.json` is the first such file, written by hand.
4. **The lab may tune decisions, never physics** (as ADR 0020): `QueenParams` is open to it, `RULES` is not.
5. **The server is the authority from the first milestone,** even with one player, and sends each player only what they
   can see. Adding other players to a game that trusts the browser would mean rewriting it.
6. **The queen knows only what her ants report.** A worker that sees a stranger must get home alive with the news.

## What is reused

| Idea reused, rewritten in TypeScript | Reused as code, in G4 | Not used by the game |
|---|---|---|
| food trails, alarm, roles, queen priorities | the evolution loop (`evolve.py` only needs an object that scores genomes), experiment discipline | the pygame viewer, the Phase 4 worker brain (trained to forage, not to face players) |

The gene list in `genome.py` names fields of the Python config, so the game needs its own list.

## Consequences

- v1.5.0 stays as it is: the Python world and its pinned hashes are not touched.
- Python and TypeScript do not match bit for bit, and are not meant to. Earlier findings (REPORT) are about the Python
  world and do not carry over to the game without a new test.
- A balance found with bots is only a guess until real players confirm it.
- The game is an original one. Known games may inspire the genre, never names, art, maps, units or characters.
- The ADR numbers 0031–0034 named in `PHASE5.md` are no longer reserved.
- Spec: `docs/Learn/Spec/GAME.md`.
