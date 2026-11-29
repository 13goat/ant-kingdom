# 0029 — Phase 4b scope: why does PPO collapse, and can it be made stable?

- **Status:** **parked** (2026-11-29) — superseded by ADR 0030 (rival colonies and an RL queen, the owner's proposal).
  The questions below stay open for when self-play or learned communication needs them. Originally decided
  2026-11-28 (option 1 of 4).
- **Size:** big (direction of the project).

## Context

v1.5.0 ended with two results. PPO-trained brains are equivalent to the evolved rules within ±3%, and training is
unstable: every long run collapsed, under per-ant reward (P1, P3) and under colony reward (P5), and one of five
experiment runs degraded within 45 updates. Free-riding explains part of the per-ant collapse. Why colony reward
collapses was never tested (REPORT §43, §49).

## Options

| | What | Trade-off |
|---|---|---|
| **A (chosen)** | Phase 4b: a bounded study of the collapse — diagnose first, then try a small number of standard fixes, with a stop rule set in advance | Phase 5 needs multi-agent RL that trains stably, so this comes first. May end in a null result, but its cost is capped |
| B | Phase 5: learned communication | Most novel. Builds on the same PPO that is known to collapse |
| C | Evolution in the predator world (E2) | Low risk, proven tools, a strong baseline for later RL. No new ML technique |
| D | Phase 3b: life cycles in the world | Many new world mechanics (the R2–R4 risk); slow, noisy learning |

## Decision

Option A. Three questions, in order. A later question is asked only if the earlier one is answered:

1. **Why does training collapse?** Diagnosis with controls, before any new method.
2. **Does a fix make training stable?** At most three candidate fixes, chosen from the diagnosis.
3. **Once stable, does RL beat the rules?** Only then is a pre-registered experiment on fresh test maps considered.

## Stop rule (set now)

- **No stable fix:** if no candidate passes the stability criterion of M4b.2, the phase closes with the diagnosis as
  its result.
- **Stable but no gain:** if training is stable but shows no gain of at least +3% over the imitation brain on
  validation maps within the budget, the phase closes with "stable, no headroom found". Test maps are not used.
- **Machine-time cap:** about 12 hours of pilots in total. Going beyond it is the owner's decision.
- **Release:** every outcome is reported and released as v1.6.0.

## Consequences

- **World, metric and baseline are Phase 4's:** E1, food in 1,200 ticks, `configs/evolved.toml`, with the imitation
  brain as the fair reference.
- **Seeds:**
  - training maps 211–300, reused;
  - training seeds from 6 upward (0–5 are used);
  - pilot validation on maps **351–370**;
  - maps 371–400 reserved for checkpoint selection in a possible experiment;
  - test maps **461–490** reserved and locked.
- **The engine and the rule-based path do not change.**
- Spec: `docs/Learn/Spec/PHASE4B.md`.
