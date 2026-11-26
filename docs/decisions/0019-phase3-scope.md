# 0019 — Phase 3 scope: colony-level evolution first

- **Status:** decided — chosen by the owner on 2026-11-26 (option A of three).
- **Size:** big (direction of the project).

## Context

After v1.3.0 the owner asked two fair questions: the project is meant to be about ML, yet every release so far
has been rule-based behaviour and mechanism fixes; and should the ants not be game-style objects?

Both were answered in the planning discussion. No ML existed yet: Phases 1–2 built the environment, a
rule-based baseline and the experimental method. And ants are deliberately plain data with the brain kept
separate (`Observation → Decision`, PLAN §5), so that the brain can be replaced by something learned.

The original roadmap's Phase 3 was persona traits, probabilistic decisions, birth/ageing/death and genetics
inside the world.

## Options

| | What | Trade-off |
|---|---|---|
| **A (chosen)** | Evolve the hand-set behaviour parameters as a colony-level genome: run many colonies, score, select, mutate. In-world birth/death deferred to an optional Phase 3b | Real ML from the first milestone; no new mechanics in the world; no heavy dependencies. Less "life-like" than the roadmap |
| B | Skip to Phase 4: Gymnasium + SB3 on one narrow task | Most conventional ML; needs PyTorch, hard to debug, and no tuned rule-based opponent to compare with |
| C | The original Phase 3 in full | Most new mechanics, highest risk of repeating the R2–R4 cycle, ML arrives latest |

## Decision

Option A, then Phase 4 (RL). The follow-up soldier experiment suggested in REPORT §27 is parked.

## Consequences

- The engine is not changed in M3.1–M3.3: a genome is a set of allowed config values. Earlier results keep
  reproducing bit for bit.
- A genome may touch behaviour only, never the world's physics (ADR 0020).
- Evolution needs three disjoint seed sets (train / validation / test), none overlapping seeds 1–10 or 101–130.
- The evolved parameters become the stronger rule-based baseline that Phase 4's learned policy must beat.
- Spec: `docs/Learn/Spec/PHASE3.md` (draft until fitness and environment are decided, ADR 0021).
