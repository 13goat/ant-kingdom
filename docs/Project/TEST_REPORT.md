# Test Report — v1.0.0

> Written for: the project owner, to see how the release was verified and re-run any check.
> Raw evidence: [results/acceptance.md](results/acceptance.md) · [results/baseline-summary.md](results/baseline-summary.md) ·
> [results/baseline-runs.csv](results/baseline-runs.csv) · screenshot [img/viewer.png](img/viewer.png)

## 1. Summary

| Check | Result |
|-------|--------|
| Automated tests | **172 passed**, 0 failed, 0 skipped — `uv run pytest` (~13 s) |
| Lint | clean — `uv run ruff check .` |
| Phase 1 acceptance criteria | **11 / 11 passed** — `uv run python scripts/acceptance.py` |
| Independent code review | 0 serious bugs; 6 issues found, all fixed with a regression test each |
| Deployment gates | 5 / 5 passed — `scripts/deploy.ps1` |
| Production vs development | result hash bit-identical (`67b97552778ff2af` at 600 ticks) |

## 2. Test suite

| File | Tests | What it guards |
|------|------:|----------------|
| `test_architecture.py` | 6 | Layering: who may import whom; no global RNG; pygame only in `render/`; no wall clock in logic |
| `test_config.py` | 11 | Frozen configs, unknown keys rejected, bounds, complete-file rule, density cap 0.35 |
| `test_rng.py` | 4 | Same seed → same stream; snapshot is a copy and restores exactly |
| `test_world.py` | 36 | Deterministic generation, nest placement, density, food totals, **all food reachable (20 seeds vs an independent flood fill)** |
| `test_pathfinding.py` | 27 | **A\* length equals BFS oracle** (15 maps × 25 pairs), detours, unreachable goals, LRU cache, cache invalidation on terrain change |
| `test_policy.py` | 19 | One test per priority rule; low energy outranks food; empty-memory deadlock rule; explaining never changes a decision |
| `test_engine.py` | 17 | Clock, pause/step, speed clamp, hash sequences, metric row k = state after k ticks, conservation checks |
| `test_simulation.py` | 22 | Foraging loop in both modes, no wall-walking, **save→load→resume equals straight run (both modes)**, starvation, collapse, queen death, decision log |
| `test_io.py` | 23 | CSV/JSONL sinks, atomic snapshots, every CLI command, the review regressions |
| `test_viewer.py` | 7 | Window opens and draws; Space/Right/+/-/S/L/Esc reach the engine; tick rate follows wall time |

Techniques used, and why:

- **Oracle tests** — a slow, obviously-correct implementation (BFS) checks the fast one (A\*, flood fill).
- **Hash-sequence tests** — reproducibility is checked *every tick*, not just at the end, so a transient divergence cannot hide.
- **Invariant checks during tests** — the shared test config turns on `check_invariants`, so food conservation, no-wall-standing, energy bounds and capacity are asserted every tick of every behaviour test.
- **"Observation does not disturb the experiment"** — enabling decision explanations or disabling the path cache must not change the state hash.

## 3. Acceptance against the Phase 1 specification

From [results/acceptance.md](results/acceptance.md) (commit `62d88af`, idle machine):

| # | Criterion | Evidence |
|---|-----------|----------|
| 1 | pytest + ruff clean | 172 passed, ruff clean |
| 2 | Seed 42, 1,000 ticks twice: same hash every tick | 1,000 / 1,000 matched |
| 3 | pygame only in `render/` | no leaks; also enforced by a test |
| 4 | 200 ants, 100×100, 10,000 ticks < 60 s | **23.5 s (425 TPS)** |
| 5 | Food collected > 0 at tick 5,000, cumulative never falls | 2,000 at tick 5,000; non-decreasing over 201 samples |
| 6 | Baseline recorded | [results/baseline-summary.md](results/baseline-summary.md) |
| 7 | Viewer + panel + 6 keys | automated: 7 viewer tests pass. **Visual check: see §5** |
| 8 | Explain ant 5: record with reasons every tick | 20 / 20 ticks, all with perception, action, reasons |
| 9 | Save at 500 → load → 1,000 equals straight 1,000 | `44cb21e9a6b96e12` both |
| 10 | Queen death ends the run with an event | `queen_dead`, exactly one tick after death, one event |
| 11 | ≥ 3 ADRs | 6 |

## 4. Independent review

A separate agent with no prior context reviewed `src/` against the specification and tried to break
determinism and save/load. It stress-tested resume across **96 configurations × 3 cut points**
(seeds, both navigation modes, densities 0 and 0.3, carry capacity 1 and 3, heavy starvation,
`explore_persistence` 0 and 0.85, cache disabled), comparing tick by tick to 300 ticks with
invariants on — all matched. It found no serious bugs and six smaller issues:

| # | Finding | Fix | Regression test |
|---|---------|-----|-----------------|
| 1 | Metric row `k` held the state after `k+1` ticks; headless wrote a duplicate last row | Collect after the tick increment; record row 0 at start; skip duplicate | `test_metric_row_k_describes_the_state_after_k_ticks`, `test_headless_writes_no_duplicate_final_row` |
| 2 | `--load` silently ignored `--seed/--mode/--config` | Reject the combination with a clear message | `test_load_rejects_seed_mode_and_config` |
| 3 | Valid-JSON-but-incomplete snapshot crashed with `KeyError` | Re-raised as `ValueError("malformed snapshot …")` | `test_incomplete_snapshot_is_a_clean_error` |
| 4 | `--seed -1` bypassed validation (`model_copy` skips it) | Overrides rebuilt through `model_validate` | `test_negative_seed_is_rejected_by_validation` |
| 5 | Bad `--ticks` left an empty output folder; same-second runs could collide | Validate first; microseconds in default folder name | `test_bad_ticks_leave_no_output_folder` |
| 6 | Viewer tick rate followed frame count, not wall time | Accumulator driven by measured frame time, capped at 0.25 s | `test_tick_rate_follows_wall_time_not_frame_count` |

Finding 1 also showed that the M1.1 lesson had taught the wrong reasoning; the lesson now carries a
correction box.

## 5. What was **not** verified automatically

| Item | Status |
|------|--------|
| The viewer *looks* right (colours, legibility, carrying ants distinct) | Checked by Claude from a screenshot ([img/viewer.png](img/viewer.png)); **needs the owner's eyes on a real display** |
| Smoothness at 60 FPS on a real display | Not measurable under the dummy video driver |
| Behaviour on other operating systems | Only Windows 11 was tested |
| Runs longer than 10,000 ticks | Not tested; nothing suggests a problem, but it is unverified |

## 6. Deployment

`scripts/deploy.ps1` gates, all passed on 2026-11-24:

1. `ruff check` clean
2. `pytest` all passed
3. `uv build` produced `antkingdom-1.0.0-py3-none-any.whl`
4. `uv tool install` **pinned to `uv.lock`** via exported constraints
5. Smoke tests of the *installed* command from a temp folder outside the repo: version; headless run with
   the built-in config; resume equals straight run; **production hash equals development hash**; viewer draws

The first deploy attempt installed numpy 2.5.5 / pydantic 2.14.4 / pygame-ce 2.5.8 instead of the
locked 2.5.1 / 2.13.4 / 2.5.7, because `uv tool install` does not read `uv.lock`. Results happened to
match, but only by luck, so the pin and the dev-vs-prod hash gate were added.

## 7. How to re-run everything

```powershell
uv run pytest                                  # 172 tests
uv run ruff check .
uv run python scripts/acceptance.py            # writes runs/acceptance.md
uv run python scripts/baseline.py              # ~5 min, writes runs/baseline/
powershell -ExecutionPolicy Bypass -File scripts/deploy.ps1
```
