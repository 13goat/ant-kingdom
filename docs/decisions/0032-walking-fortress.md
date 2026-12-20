# 0032 — The game becomes a walking fortress with two verbs

- **Status:** decided by the owner on 2026-12-20, after playing G1 round 2.
- **Size:** big (what the game is).
- **Changes:** ADR 0031 points 1 and 5 for this game mode. The split "TypeScript game, Python offline lab" stays.

## Context

The owner played the kingdom game twice. Round 1 left them indifferent. Round 2 added upgrades, levels, loot and
missions, and was "not fun yet": it asks for too much thinking about what to build, when, and what to develop.
They asked for a hyper-casual game: one or two things to do, scenery that changes, ants that choose their soldiers
cleverly, no win or lose but only how long you last, and a button to call the ants. Then: no hero, a robot fortress.

## Decision

1. **The player is the fortress.** It walks slowly and shoots by itself. Base and character are one thing.
2. **Two verbs: walk, and call the ants.** Cards (one of three, the game waits) are the only other choice.
3. **One question carries the game: call now, or wait?** Called ants drop 1.5 times as much. The nest grows with
   time whether the player calls or not, so waiting is not safe.
4. **The queen learns during the game.** After each wave she compares how much each kind of ant hurt the robot for its
   price, and sends more of what worked. The screen says so. She does not read the player's cards.
5. **Scenery is only a picture.** It never changes a rule.
6. **It runs in the browser.** With one player and no shared ranking, there is nothing to protect. The rules stay
   seeded and without drawing (`game/fort/sim.ts`), so they can move to the server if that changes.
7. The kingdom game stays playable at `/kingdom`, but is not developed further.

## Not chosen

| Option | Why not |
|---|---|
| A fortress that cannot move | leaves one verb, and nothing to do during a wave |
| A shop or upgrade tree | brings back "what to build, when" |
| Scoring kills | rewards calling without thinking; time alone makes the player weigh it |

## Consequences

- Alliances and PvP (G2) and progress between rounds (G3) are on hold until the core is fun.
- The lab may tune `QueenParams` in `game/fort/sim.ts`, never `RULES`.
- This is the last of the two redesign rounds allowed by the stop rule. If the owner does not want another round, the
  next step is to question the direction, not to add content.
