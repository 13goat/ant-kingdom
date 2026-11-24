# 0010 — Phase 2 switched off is Phase 1, bit for bit

- **Status:** decided (M2.1)
- **Size:** medium (Claude) — it is what makes Phase 2 results comparable to Phase 1

## Context

Phase 2 is judged by comparing it with the Phase 1 baseline on the same seeds. That comparison is
only valid if the Phase 1 condition is genuinely unchanged by the new code.

## Decision

1. Disabled features **draw no random numbers** and **change no processing order**.
2. New state (trail layer, message queue, per-ant trail counters, Phase 2 counters) joins the
   **state hash only when its feature is on**. With every Phase 2 feature off, the hash is computed
   from exactly the inputs v1.0.0 used.
3. `configs/phase1_baseline.toml` is the Phase 1 experiment with the Phase 2 sections present but
   disabled. `tests/test_phase1_parity.py` pins its hashes to values recorded from v1.0.0
   (commit `7dd7ebe`): seeds 42 and 3, A\* and greedy, 1,000 ticks.
4. Bookkeeping that does not affect behaviour (food-source discovery ticks, Phase 2 metric columns
   filled with zeros) runs in every condition, so all conditions produce the same CSV columns.

## Consequences

- The parity test must never have its expected values "updated" without a new ADR: a failure means
  Phase 1 behaviour changed.
- Snapshot format became 2; format-1 files are rejected with a message naming v1.0.0.
- `configs/default.toml` now turns pheromone and signals on — that is what `antkingdom run` shows.
