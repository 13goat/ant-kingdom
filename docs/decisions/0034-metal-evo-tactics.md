# 0034 — Metal EVO: Tactics. A real-time army battle against the ants becomes the main game

- **Status:** decided by the owner on 2027-01-02 (requirement interview). Nothing is built yet.
- **Size:** big (what the game is).
- **Changes:** ADR 0033 for the main page. ADR 0033 is not edited: its game stays playable and becomes the bonus mode.
- **Gameplay for screen design:** [Spec/TACTICS.md](../Learn/Spec/TACTICS.md). **Plan:** [PLAN.md](../Project/PLAN.md), milestones T0–T7.

## Context

Metal EVO (ADR 0033) is stable and is with testers. The owner finds that it does not reach a peak of fun, and made a
new direction outside the repository, now in `docs/GameConcept`:

- `4GamePlayStagies/`: Gameplay V3 (a document and a standalone HTML prototype). The player commands up to six robots:
  free placement, drawn routes, groups that keep their shape, automatic attacks, stances and tactical cards.
  The owner played V2 and V3 and found them more fun.
- `5Metal-Character/`: sprite pack R35. 50 robot designs in Normal, High and Premium, and 5 in God; six poses each
  (Idle, Move-A, Move-B, Attack, Damaged, Die), 256 px cells, looking left, with a manifest.

The owner's reasons:

1. **ML should carry more weight and sit where it matters.** In ADR 0033 the ants learn from one player's few games,
   so the models had to stay tiny.
2. **A game should end in under a minute.**
3. **Robots should look like neutral military hardware**, so that "Kingdom" reads as a war between two species and
   suits players who like military planning.
4. **The way robots are developed stays**, because upgrading stays.

Three things in Gameplay V3 do not match this, and the interview settled them: its enemies are robots, its battle
lasts 90 s, and it leaves progression open ("part customization is not the core").

## Decision

1. **The main mode is the real-time tactical battle of Gameplay V3.** Choose a mission, build an army within a supply
   budget, place it freely (no grid), give routes, delays and stances, start, and keep commanding while robots attack
   by themselves. Tactical cards are played during the battle without a pause. The rules and numbers of V3 are the
   starting point; its numbers are playtest values.
2. **The enemy is an ant army, never robots.** Ants get military roles of their own (front line, swarm, ranged,
   support, elite, queen), drawn with the art of the five tribes and the mutants. The roles are a proposal in
   TACTICS.md and are fixed at milestone T1.
3. **A battle lasts at most 60 s.** Planning before the battle is not timed. Speeds, ranges and damage of V3 are
   rescaled for this at T1 and checked with bots at T4.
4. **Development keeps its mechanics and moves to the new robots.** Fragments make parts, parts unlock a robot,
   Tune-up raises HP, ATK and DEF, and fusing a robot again raises its grade: Normal, High, Premium, God. A grade is
   a look and a higher Tune-up cap, as in ADR 0033. There is no tier 1–5 tree: a robot differs by role, not by tier.
5. **ML is the ant commander.** It is trained offline by self-play on the headless rules and shipped as a fixed
   model. It chooses the ant army, where it stands and how it moves during the battle. It is compared with a
   rule-based commander under a pre-registered test, with the discipline of ADR 0011 and ADR 0028. The algorithm,
   the observation and the test get their own ADRs at T5.
6. **The old game is the bonus mode.** Field and duel of ADR 0033 stay as they are, with their 20 forms, recipes and
   saves. The bonus mode gives support items only (Gear Coin, Scrap, tactical cards). Robot parts of the main mode
   come from missions only, so nobody has to play the bonus mode to advance.
7. **Saves stay valid.** Everything a version 2 save holds keeps its meaning and is used by the bonus mode. The army
   of the main mode starts empty in a new part of the save (version 3). Ids that saves hold are never removed or
   renamed (`game/test/save-ids.json`).
8. **The first release is small:** the ten robots of V3 (03, 05, 11, 13, 17, 18, 28, 34, 38, 44), mouse and keyboard
   on a computer. Touch and the other forty robots come later. All five God designs (05, 13, 34, 38, 44) are among
   the ten.
9. **The new rules are a module of their own** (`game/tactics/`), apart from `game/evo/`. Like `field.ts` they do
   not draw, do not read the clock, and take all chance from one seeded generator, so the same seed and the same
   orders give the same battle. That is what lets bots and training run them thousands of times.

### Decided by Claude (small; the owner can overrule)

- The battlefield uses the 1672 × 941 logic size of the existing maps, not V3's 1120 × 620, so the five map
  pictures can be backgrounds. V3's distances are converted at T1.
- The grade id in code stays `special`; the main mode shows it as "Premium". Nothing in saves is renamed.
- When time runs out the side with the larger share of its starting health wins. V3 counted survivors first, which
  is unfair when ants outnumber robots. An equal share is not a win.

## Alternatives

| Alternative | Why not |
|---|---|
| Keep robots as enemies (V3 as built) | Loses the war between species, and the ants are what the project is about |
| Ants with the three kinds of ADR 0033 only | Too little variety for army building to mean anything |
| Sort the 50 robots into tiers 1–5 and keep the tree | V3 sets robots apart by role; tiers would make rarity the only difference again |
| Convert old progress into the new game | An exchange rate to design and test, for a handful of testers; nothing is lost by keeping it in the bonus mode |
| Ants that learn from each player (as in ADR 0033) | One player gives too little data; self-play gives thousands of battles. May be added on top later |
| All 50 robots at once | Balance and training cost grow with the roster; ten are already known to be fun |
| Edit `game/evo/` in place | The old game must stay playable and its saves valid |

## Consequences

- Two games share one save and one page. The architecture page (`metal-evo-architecture.html`) must follow at T7.
- The balance of V3 (robots against robots, 90 s) cannot be reused as it is. Ant numbers are new work and are the
  main risk to the fun: **the owner plays at the end of T4, before ML and progression are built.**
- The rules must be fast and deterministic from the first day, because training depends on them.
- Sprites look left, so the player's robots are mirrored. There is no guard pose: a stance is shown by a marker.
- GAME.md stays the specification of the old game; TACTICS.md is the specification of the new one.

## Open (asked when the milestone needs it)

- Ant roles and how many ants face six robots (T1, checked by bots at T4).
- Starting robots, what a mission drops, and the cost of unlock, Tune-up and grade for the new robots (T6).
- How cards are earned and how many are taken into a battle (T6).
- Where training runs: in TypeScript on the rules themselves, or in Python through a bridge (T5).
