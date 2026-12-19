# 0030 — Phase 5: rival colonies, and a queen that learns

- **Status:** **parked** on 2026-12-20, superseded by ADR 0031. Was decided — proposed by the owner on 2026-11-29. The four questions below were answered with the
  recommended option, except question 2, where the owner chose all four levers, including traits.
- **Size:** big (direction of the project, roadmap reordered).
- **Supersedes:** ADR 0029 (Phase 4b), which is **parked**, not cancelled. Its questions about multi-agent PPO stay
  open, for when self-play or learned communication needs them.

## Context

Phase 4 found three things:

- **Many learners collapse.** With 200 ants learning at once, the reward is hard to divide fairly and the ants
  free-ride, so training breaks down.
- **The rules are hard to beat.** Strong rules in a calm world (E1) may leave little room for learning to win at all.
- **Small single learners work.** One ant learning on a small map learned well.

The owner's proposal:

- **Workers keep the rules.** Every worker stays rule-based, and the queen becomes the learner.
- **Predators give way to a rival colony.** When ants of two colonies meet and are not friendly, they fight.
- **The queen's decisions shape the colony's development:** its castes, how aggressive it is, the traits of its ants,
  and how it looks.

ADR 0024 had dropped "the queen as the learner" because, in E1, "the situation hardly changes, so there may be
nothing to learn". A rival colony changes the situation all the time.

## Why this addresses Phase 4's findings

| Phase 4 finding | In this design |
|---|---|
| 200 learners: credit is hard to assign, ants free-ride, training collapses | **one learner** (the queen). Workers are rule-based, evolved and stable |
| Delayed reward; data goes stale | about 25–200 queen decisions per episode, rewarded by the colony's own outcome |
| Strong rules in a calm world may leave no headroom | the best settings now **depend on the situation** (rival's behaviour, encounters, losses), which fixed rules and fixed evolved settings cannot match everywhere |

## Decisions (owner, 2026-11-29)

| # | Question | Chosen | Not chosen |
|---|---|---|---|
| 1 | How colonies meet | **On the real map**: two nests on one map, shared food, fights when hostile ants are adjacent. Encounter frequency follows from the map and the distance between nests | abstract random raid events; both |
| 2 | What the queen controls | **All four**: caste ratio of new ants, aggression stance, the four existing priorities, and **traits** (colony-level investments that change ants' abilities and appearance) | — |
| 3 | Opponents for the RL queen | **Rule queens with several personalities** (aggressive, defensive, expansionist, …). Train against some, test against **personalities never seen in training** | self-play (next step, after this) |
| 4 | Phase 4b | **Parked** | do 4b first |

## Consequences

- **Roadmap reordered.** The old Phase 5 (multi-agent coordination and learned communication) moves later. Rival
  colonies (old Phase 8) and births (part of old Phases 3b and 6) come forward, in the reduced form this question
  needs.
- **Three releases, one layer at a time:**
  - **v1.6.0 — the world:** rival colonies, combat and births;
  - **v1.7.0 — development:** traits, queen levers, rule personalities, an evolved queen;
  - **v1.8.0 — the RL queen,** in a pre-registered experiment.
- **No regressions:** with one colony and the new mechanics off, every earlier result must reproduce bit for bit
  (pinned hashes, as ADR 0010).
- **Physics can't be gamed.** Traits are **investments with costs**, never free physics. The genome rule of ADR 0020
  applies: a learner may choose *between* options the world offers; it may not change the world's rules.
- **New seed range:** 501+. Two nests change map generation, and no earlier map is reused.
- Spec: `docs/Learn/Spec/PHASE5.md`.
