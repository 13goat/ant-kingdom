# Test Report

> Written for: the project owner, to see how each release was verified and re-run any check.
> Sections 1–7: v1.0.0. Section 8: v1.1.0. Section 9: v1.2.0. Section 10: v1.2.1 and v1.3.0.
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

---

## 8. v1.1.0 — Phase 2 communication

| Check | Result |
|-------|--------|
| Automated tests | **214 passed** (+42) — `uv run pytest` |
| Lint | clean |
| v1.1.0 acceptance | **9 / 9** — `uv run python scripts/acceptance_v1_1.py` → [results/acceptance-v1.1.md](results/acceptance-v1.1.md) |
| Independent review | no parity, determinism or save/load bugs; 7 low-severity findings |
| Phase 1 parity | features off = v1.0.0 bit for bit: pinned hashes (4), all 5 baseline seeds over 10,000 ticks, reviewer's tick-by-tick comparison with extracted v1.0.0 source at radii 2 and 5 |

### 8.1 New tests

| File | Tests | What it guards |
|------|------:|----------------|
| `test_phase1_parity.py` | 5 | Phase 2 off reproduces v1.0.0 hashes; the two shipped configs differ only in the Phase 2 switches |
| `test_communication.py` | 36 | Trail refresh/evaporation, gradient preserved on busy paths, smelling uphill (ties, walls, threshold, cooldown), every new policy rule and priority, message bus (range, timing, no self, no dead), trail fades per step from food, a tip reaches a neighbour and is adopted, every acted signal traced to its message, determinism and save/load with messages in flight (both nav modes), FOOD_FOUND not logged for tip adoption |
| `test_viewer.py` | +1 | `P` toggles the pheromone overlay |

### 8.2 Review findings and what happened

| # | Finding | Action |
|---|---------|--------|
| 1 | H2 verdict could call two losses a win; compared different conditions across radii | Fixed: same condition, positive gain required |
| 2 | H1 rule in the script was not the spec's pre-registered rule | Both rules now reported side by side; paired t-test adopted openly — ADR 0011 |
| 3 | Paired analysis silently dropped maps with missing values | Dropped counts now shown per comparison (none occurred) |
| 4 | Tip adoption also logged `FOOD_FOUND` (over-counted discoveries) | Fixed + regression test |
| 5 | Rare re-announcement by former tip followers (2–5 of ~150) | Documented as a known limitation — ADR 0009 |
| 6 | Overlapping food sources split discovery credit | Documented — REPORT §11 |
| 7 | Trail gradient occasionally reverses (4% of steps) | Documented — REPORT §11 |

None of the findings changed simulation behaviour, so the 40 experiment runs did not need repeating;
the analysis was re-run from the saved CSV (`--from-csv`).

### 8.3 Not verified automatically

- The pheromone overlay and the new panel lines on a real display — **needs the owner's eyes**.
---

## 9. v1.2.0 — Phase 2 society

| Check | Result |
|-------|--------|
| Automated tests | **266 passed** (+52 since v1.1.0) |
| Lint | clean |
| v1.2.0 acceptance | **9 / 9** — `uv run python scripts/acceptance_v1_2.py` → [results/acceptance-v1.2.md](results/acceptance-v1.2.md) |
| Parity | v1.2.0 features off = v1.1.0 (4 pinned hashes + reviewer's 32-variant tick-by-tick comparison with extracted v1.1.0 source); everything off = v1.0.0 (10,000 ticks, final hash) |
| Pre-registered experiment | 70 runs; verdicts in REPORT §15 |
| Independent review | 1 serious finding (fixed before results existed), 2 smaller (fixed), 1 reporting gap (fixed) |

### 9.1 New tests

| File | Tests | What it guards |
|------|------:|----------------|
| `test_society.py` | 38 | role dealing and rebalancing; worker danger rules; scout and soldier policies; predator spawn schedule, safe nest, chase, catch rule, **exactly two random draws per move**, wounds; determinism and save/load with everything on (both nav modes, predators alive); predation conserves food; queen priorities and recruitment; **calls persist until done**; queen ignores stale scout memories |
| `test_stats.py` | 8 | paired t-test against a hand computation; verdict directions; dropped pairs; conservative table lookup |
| `test_phase1_parity.py` | +4 (9) | v1.2.0 features off reproduce the v1.1.0 hashes |
| `test_viewer.py` | +1 (10) | every drawn colour — now including scout, soldier, predator — is in the legend |

### 9.2 Review findings and what happened

| # | Finding | Action |
|---|---------|--------|
| 1 | **Answered calls lasted one tick** — soldiers took one step towards a call; warned/recalled workers one step home | Calls became per-ant errands kept until arrival (ADR 0013 rev 1) + 5 regression tests. The first experiment run was stopped **unread** |
| 2 | Stale scout memories could block the queen's EXPLORE forever | Queen checks workers' memories only (ADR 0014 rev 1) + regression test |
| 3 | Summary omitted "seeds in the expected direction", required by the pre-registration | Added (`PairedResult.in_direction`) + test |
| 4 | Queen starts in EXPLORE with 25% scouts; dropped seeds tighten the t threshold | Reported (REPORT §16) |

### 9.3 Problems found by Claude during the work

- The society test fixture was so lethal the colony died at tick ~240, silently shortening the
  determinism and save/load tests; made gentler so they cover predators, fights and the queen together.
- The first acceptance script looped forever when a colony collapsed before the save point
  (finished simulations do not advance); the search is now bounded.
- Two weak tests (an `if` around an assertion; a hard-coded spawn tick) were rewritten to assert unconditionally.

### 9.4 Not verified automatically

- The new glyphs, legend section and panel lines on a real display — **needs the owner's eyes**
  (`antkingdom run --config configs/society.toml`).
---

## 10. v1.2.1 and v1.3.0 — viewer fix, calibrated predators, society re-run R5

**v1.2.1** fixed a viewer crash (a soldier turned worker by the queen kept its GUARDING task for one tick and had
no colour). Fix + a test that draws every role × task pair; 267 passed. The simulation was not affected.

| Check (v1.3.0) | Result |
|-------|--------|
| Automated tests | **292 passed** (+25 since v1.2.1) |
| Lint | clean |
| v1.3.0 acceptance | **9 / 9** — `uv run python scripts/acceptance_v1_3.py` → [results/acceptance-v1.3.md](results/acceptance-v1.3.md) |
| Backward compatibility | new switches off: v1.2.0 and R2 published runs re-run to the same final hash; Phase 1, v1.1.0, v1.2.1 and R2 hashes pinned in tests |
| Pre-registered experiment | R5, 50 runs; verdicts in REPORT §25 |
| Reviews | gate audit before R5 (FAIL → rev 7 → PASS); post-run review of R5 (PASS); release review of REPORT Part IV (see 10.3) |

### 10.1 New tests (all in `test_society.py`)

| Group | What it guards |
|------|----------------|
| Give-up (rev 2) | a predator that never catches anything leaves; a kill resets the clock; off = no departures and the v1.2.1 hash; v1.2.0 snapshots load; save/resume with departures (flee on and off) |
| Keep clear (rev 3) | fleeing and warned ants name the threat; an ant leaving the nest does too; soldiers never avoid; an unsafe step is replaced, a safe one kept; off = the pinned R2 hash |
| Sprint, satiety (rev 4) | extra step on schedule with two draws per step, independent of ants; a full predator leaves; off never fills; save/resume with everything on |
| Review fixes (rev 5–6) | a sprinting predator catches the ant next to it; stacked ants scatter; **a warned ant gets home past an old danger spot** (fails on R4's code); eating and entering predators still draw two numbers per step |
| Soldier hold (rev 7) | a soldier two away holds; an engine test in which it lands the first blow only with the rule on |

Every regression test written after a review was checked to **fail on the pre-fix code** (`git stash push -- src`).

### 10.2 Problems found during the work

| Where | Problem | Caught by |
|---|---|---|
| rev 2 | Adding a config field changed v1.2.0's state hash (the danger config is hashed as JSON) | re-running 4 published runs; fields now hashed only when on |
| rev 4 | A satiety line inserted in the wrong place dropped the give-up idle counter from the hash | the pinned R2 hash test |
| rev 5 | "Warned ants remember the danger spot" froze ants for up to 9,005 ticks; its test checked the wrong thing | R4 review → R4 sealed, rev 6 reverts it |
| R2–R4 | Mechanism artifacts (entrance massacre, overshoot, stacking, frozen ants, chain kills) | independent reviews during each run → sealed unread |
| gate | Soldiers stepping in from distance 2 died before striking (13–18% of deaths) | independent gate audit before R5 → rev 7 |

### 10.3 Release review

Independent reviewer (fresh context) recomputed every number in REPORT Part IV with scipy, checked process claims
against ADRs/WORKLOG/git, re-hashed the sealed files (9/9) and checked release readiness: **no high findings**.
2 medium (exploratory non-soldier counts ignored the smaller worker pool → per-ant share added, t −2.80; §30 note 4
evidence → cited the no-predator match, 8/10) and 5 low (wording, audit figures from both classifiers, a missing `uv run`) — all fixed.

### 10.4 Not verified automatically

- The R5 model on a real display (`antkingdom run --config configs/society.toml`) — **needs the owner's eyes**.

## 11. v1.4.0 — colony-level evolution (Phase 3)

| Check (v1.4.0) | Result |
|-------|--------|
| Automated tests | **357 passed** (+65 since v1.3.0) |
| Lint | clean |
| v1.4.0 acceptance | see the table below — `uv run python scripts/acceptance_v1_4.py` → [results/acceptance-v1.4.md](results/acceptance-v1.4.md) |
| Backward compatibility | the engine did not change; a published R5 run re-runs to the same hash; the hand-set genome gives the pinned v1.1.0 hash |
| Pre-registered experiment | 10 searches + 570 scoring runs; verdicts in REPORT §34 |
| Reviews | gate before the run (FAIL on the decision rule → rewritten → PASS WITH NOTES); post-run review (PASS WITH NOTES, every number recomputed, 7 runs reproduced bit for bit); release review (11.3) |

### 11.1 New tests

| File | What it guards |
|------|----------------|
| `test_genome.py` (33) | the allowlist of 16 behaviour fields is pinned; a gene cannot name physics; `apply` changes only the genes and re-runs the config validators; the hand-set genome reproduces the pinned hash; unit-scale round trips; random genomes reproducible, valid, and drawn without touching the world's random stream; extreme genomes run with invariants on |
| `test_fitness.py` (18) | the three seed sets are disjoint and clear of earlier seeds; other seeds refused; test seeds locked **before anything runs**; an episode is the ordinary simulation (same hash); the half-food tick is exact; a colony that dies out keeps its score; the cache counts the budget; parallel = serial |
| `test_evolve.py` (11) | same search seed → identical generations; the best never gets worse; children sit next to a parent; genomes stay inside their ranges; random search spends exactly the budget; a search cannot reach a test seed; the progress callback changes nothing |
| `test_stats.py` (+2) | Welch's two-sample t-test against a hand computation; verdicts and edge cases |
| `test_architecture.py` | new layer rule: `evolution` may import only config, core and metrics |
| `test_config.py` (+1) | `configs/evolved.toml` loads and equals `default.toml` plus evolution search 14's genome (four values differ; `scout_ratio` stays 0) |

### 11.2 Problems found during the work

| Where | Problem | Caught by |
|---|---|---|
| M3.1 probe | "never rest" scores well if the episode ends before the colony starves (a hole in the fitness) | trying extreme genomes before writing the evaluator → episode length constraint (ADR 0021) |
| M3.2 | `alive` counted the queen | a test of a colony that dies out |
| gate | the first decision rule ignored map-sampling noise: ~29% false positives under a null | independent gate review with a null simulation → rule rewritten before any test seed |
| gate | the run-once guard was written only at the end; saved searches were not verified | gate review → marker before unlocking, stamped and re-scored searches, atomic writes, clean-tree check |
| run | the PC slept for about 50 minutes during search 2 | Windows event log; the process was suspended, not restarted, which the post-run review confirmed |

### 11.3 Release review

Independent reviewer (fresh context) recomputed every number in REPORT Part V and lesson 06 from the raw runs:
all correct. **READY AFTER FIXES:** 2 high (an over-general claim that random search beat the hand-set genome;
a cause of overfitting stated as fact), 5 medium (test count, interpretation of gene agreement stated as
fact, "unlucky" development run, acceptance re-run at the release commit, front pages still at v1.2.0) and
5 low (sleep length, run time, "no scouts", wording) — all fixed. Acceptance re-run at the release commit.

### 11.4 Not verified automatically

- The evolved colony on a real display (`antkingdom run --config configs/evolved.toml`) — **needs the owner's eyes**.
- Whether evolution helps in the society world (predators + queen) — not tested (REPORT §39).

## 12. v1.5.0 — a learned worker brain (Phase 4)

| Check (v1.5.0) | Result |
|-------|--------|
| Automated tests | **438 passed** with PyTorch (+81 since v1.4.0). Without the optional `rl` extra the PyTorch tests are skipped and the rest pass |
| Lint | clean |
| v1.5.0 acceptance | `uv run python scripts/acceptance_v1_5.py` → [results/acceptance-v1.5.md](results/acceptance-v1.5.md) |
| Backward compatibility | the rule-based path is unchanged: every pinned hash since v1.0.0 passes. The rules routed through the 9 options reproduce the evolved rules at full size |
| Pre-registered experiment | 5 training runs × 45 updates, selection on maps 331–350, test maps 431–460 once; verdicts in REPORT §45 |
| Reviews | M4.1 (PASS WITH NOTES), M4.2 (PASS WITH NOTES), the experiment's gate (PASS WITH NOTES: the equivalence test changed before the run), post-run (PASS WITH NOTES: every number recomputed, 7 episodes reproduced bit for bit), release review (12.3) |

### 12.1 New tests

| File | What it guards |
|------|----------------|
| `test_learning.py` (≈ 50) | every rule decision in E1 is one legal option compiled back exactly; the rules through the options match the rules at **every tick** (greedy path-finding, capacity 3); REST and DEPOSIT off the nest are refused by the engine; REST at full energy is not an option; features are egocentric, bounded, from the Observation only; scores are the same for a row in any batch; weights are frozen, finite, and refused if made for another layout; the brain is pure when greedy and reproducible by its seed when sampling; the evaluated brain samples exactly like the trained one; explaining an ant changes nothing and logs the applied decision; a brain runs with PyTorch blocked; PyTorch's mirror is the same function; `--brain` in the CLI |
| `test_rl.py` (≈ 30) | Phase 4 seeds are disjoint from all earlier use; test maps are locked in every path, even with checks off; sampling follows the probabilities and never picks an illegal option; rollouts are grouped by ant in time order, rewards sum to the food, survivors bootstrap from their own next observation; GAE against hand computations; PPO makes a rewarded option more likely and is reproducible; critic warm-up trains only the critic; temperature keeps the ranking; imitation data, DAgger with a sampling driver, and fitting raise agreement |
| `test_stats.py` (+2) | the equivalence test (TOST) against a hand computation; edge cases |
| `test_architecture.py` | new layer `learning`; `import torch` only in `learning/torch_*.py`, which nothing else in `src/` imports |

### 12.2 Problems found during the work

| Where | Problem | Caught by |
|---|---|---|
| M4.1 | `colony.rest()` and `colony.deposit()` did not check the nest (the rules never asked) | writing the option masks → the engine now refuses both |
| M4.1 | "bit for bit at every tick" was claimed but tested only at a few ticks; an ant's scores changed with the number of ants alive (BLAS) | independent review → per-tick test; `einsum` instead of `@` |
| M4.2 | committed with a failing architecture test: pytest's exit code was hidden by a pipe | the next full run → fixed; pass/fail is now read from the exit code |
| M4.2 step 1 | a greedy brain rested forever at full energy, and fell into other deterministic loops | diagnosis of runs 1–3 → REST masked at full energy; the owner chose a sampling brain |
| M4.2 | run 4 described as "six fresh runs" when two replayed run 2; the test-map lock could be bypassed with `check=False` | independent review → wording corrected; the lock now holds in every path |
| M4.3 | the imitation brain was too certain to train (no gradient) | the pilot's smoke run → temperature T = 8 by a fixed rule |
| M4.3 | per-ant reward collapsed the colony (free-riding); colony reward collapsed later | the mixed-colony test → the owner chose colony reward, then option A |
| gate | the equivalence test ignored training-seed variance (up to 26% false "equivalent") | independent gate review with a simulation → both a by-map and a by-seed TOST required |

### 12.3 Release review

An independent reviewer (fresh context) recomputed every statistic in REPORT Part VI and lesson 07 from
`runs.csv` and the pilot files: all correct. Tests pass (438), lint is clean, the `--brain` viewer and the smoke
experiment run, and every link resolves. **READY AFTER FIXES**, on wording only:

- **High:** P5's course was misstated ("96–102% for 70 updates"; it held to update 50). A general claim that runs
  "declined after their most decisive point" did not fit seed 4, P1, P2 or P4, and was narrowed to P3 and P5.
- **Medium:**
  - "Declined to 97.2%" (seed 4) mixed a test score with a training trajectory.
  - The lesson lacked the one-tick-label caveat.
  - "Exactly" and "the same food" over-claimed.
  - Free-riding was stated as fact; the update-30 brain is now cited as counter-evidence.
  - Seed 1's last-checkpoint drop was not reported.
  - "Every pass line written before running" ignored step 1's run-4 deaths criterion.
  - The report header and this section were incomplete.
- **Low:**
  - The ±1.2% statement was narrowed to P3 and P5.
  - P5's early stop is now disclosed in REPORT §43.
  - The lesson's "added nothing (shown by equivalence)" was reworded: RL vs imitation was not part of the TOST.
  - The run records carry version 1.4.0, explained.
  - `deploy.ps1` now smoke-tests `--brain` on the installed command.

All fixed; acceptance re-run at the release commit.

### 12.4 Not verified automatically

- A learned brain on a real display (`antkingdom run --brain ...`) — the viewer opened and saved a screenshot, but
  watching it is for **the owner's eyes**.
- Bit-exact reproduction on another machine or PyTorch version — not promised (ADR 0025).
