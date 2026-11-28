# Ant Kingdom AI Sandbox — Technical Report

**Releases covered:** v1.0.0 (Phase 1, sections 1–7) · v1.1.0 (communication, Part II) · v1.2.0 (society, Part III) · v1.3.0 (calibrated predators, society re-run R5, Part IV) · v1.4.0 (colony-level evolution, the first machine learning, Part V) · v1.5.0 (a learned worker brain, reinforcement learning, Part VI) · **Status:** see [WIP.md](WIP.md)

> Written for: the project owner, and anyone continuing the work. It explains what was built,
> how and why, how it was verified, what the first experiment found, and what is known to be limited.

---

## Abstract

We built a deterministic, agent-based 2D simulation of an ant colony intended as a test bed for
AI/ML experiments. 200 rule-based worker ants forage on a 100×100 grid, navigate with A*, remember
food locations, spend and recover energy, and can starve. Every run is bit-for-bit reproducible
from its seed, can be paused, saved and resumed with an identical future, and explains individual
ants' decisions in plain language. A five-seed baseline comparing A* against a greedy navigation
baseline shows A* halves the time to collect half the food (960 vs 1,810 ticks) and eliminates
starvation (0 vs 108 deaths per run on average), with large map-to-map variance for greedy that a
single-seed test would have hidden.

Later parts add communication and a colony society (Parts II–IV, rule-based, each with a pre-registered
experiment). Part V adds the first machine learning: a colony-level evolution strategy that searches five
behaviour parameters. In a pre-registered test on 30 unseen maps, the five evolved genomes collected 88 more
food per 1,200-tick episode than the hand-set parameters (about +6%), and 57 more than random search with the
same budget. Both results passed a by-search and a by-map test. Overfitting to the training maps was visible
but not significant.

Part VI replaces the rules with a neural network trained by reinforcement learning (PPO), shared by all 200
workers. A network can imitate the rules almost exactly (99.99% of its choices). In a pre-registered test on 30
unseen maps, five PPO-trained brains, started from that imitation, were equivalent to the evolved rules within ±3%
(−0.2%; two one-sided tests, by map and by training seed). Training added nothing measurable over its starting
point, and training runs could degrade (one of five was detectably worse; selecting checkpoints on validation maps
hid declines in others). In the pilot, rewarding each ant for its own deliveries collapsed the colony, while those
ants out-delivered rule ants in a mixed colony: a tragedy of the commons, with free-riding the likely habit.

---

## 1. Objectives

From the frozen [Phase 1 specification](../Learn/Spec/PHASE1.md):

1. A minimal but complete foraging colony: spawn, search, avoid walls, pick up, return, deposit,
   spend energy, rest, die.
2. Rule-based behaviour only — a measurable baseline for later learning methods.
3. Reproducibility (seed → identical run), save/load, headless and graphical modes.
4. Explainability: for chosen ants, record perception, remembered target, action and reason.
5. Performance: ≥ 200 ants on 100×100, 10,000 headless ticks in < 60 s.

## 2. Method — how the work was run

### 2.1 Process

Each milestone followed **Plan → Implement → Test → Fix → Record** ([PLAN.md](PLAN.md) §3):

| Step | Practice |
|------|----------|
| Plan | Design choices with real alternatives were written as ADRs ([docs/decisions/](../decisions/)) |
| Implement | Code and tests written together; tests define behaviour, not the reverse |
| Test | `uv run pytest` + `uv run ruff check .` before every commit |
| Fix | Failures diagnosed to root cause; notable ones logged in [WORKLOG.md](WORKLOG.md) |
| Record | WIP, WORKLOG and commit after each milestone |

After the last milestone: **independent review** by a separate agent with no prior context,
**acceptance** against the 11 specification criteria with recorded evidence, then **deployment**.

### 2.2 Tooling

| Purpose | Tool |
|---------|------|
| Python / environment / lockfile | Python 3.12, `uv` (`uv.lock` pins every dependency version) |
| Configuration | Pydantic v2 models, TOML files (strict: every field must be present) |
| Numerics | NumPy (grid layers, vectorised rendering) |
| Graphics | pygame-ce |
| Tests / lint | pytest, ruff |
| Packaging / install | `uv build` (wheel), `uv tool install` |

## 3. Architecture

### 3.1 Layers

```
            cli.py  ─────────────────────────────── wires everything
               │
   render/  persistence/  metrics/  eventlog/       adapters (outside world)
               │
             core/   engine · rng · protocols        the clock and the ports
               │
   behavior/  perception · policy · navigator        what ants see, decide, and how they move
               │
   entities/  Ant · Colony                           ant state; the only place it is mutated
   pathfinding/  A* · PathCache                      routes; knows the world, not ants
               │
             world/  grid (2 layers) · generator     terrain and food; knows nothing of ants
               │
            config/  Pydantic models · loader        knows nothing of the project
```

Arrows point one way. The rule is executable: `tests/test_architecture.py` parses every import and
fails if a layer imports one it is not allowed to (e.g. `world/` importing `entities/`), if pygame
appears outside `render/`, if randomness is used outside `core/rng.py`, or if simulation logic
reads the wall clock.

### 3.2 The tick

```
SENSE    every living worker builds an Observation from the unchanged world   (read-only)
DECIDE   the Policy maps Observation -> Decision                              (pure function)
ACT      decisions applied in ant-id order: move / collect / deposit / rest   (only mutation point)
WORLD    ageing, starvation, deaths; colony collapse ends the run
COLLECT  metrics sample every `sample_interval` ticks
tick += 1
```

Separating SENSE/DECIDE from ACT (double buffering) means no ant benefits from being processed
first when choosing. Remaining contention — two ants reaching for the last unit on a cell — is
resolved by id order in ACT ([ADR 0005](../decisions/0005-policy-purity-and-conflicts.md)).

### 3.3 The decision interface

The policy is a **pure function**: no randomness, no mutation, no I/O. It returns intent — an
action, the next task, an optional goal, and a memory operation — plus human-readable reasons when
asked. All randomness lives in `Navigator` (exploration steps) and all mutation in `Colony`.

This is the seam Phase 4 will use: a neural-network policy only has to implement
`decide(Observation) -> Decision`. Nothing else changes.

The rule-based worker policy evaluates ten rules in priority order (deposit, keep resting,
low-energy return, full-load return, collect, partial-load return, go to visible food, forget an
empty remembered spot, go to remembered food, explore). The "forget an empty remembered spot" rule
exists specifically to prevent the classic deadlock where an ant waits forever at depleted food.

### 3.4 Determinism

Reproducibility is treated as an architectural constraint, not a feature:

| Threat | Defence |
|--------|---------|
| Multiple / global RNGs | One `RandomSource` (PCG64) owned by the engine; a test bans `random` / `np.random` elsewhere |
| RNG draws that depend on data | `explore_step` always draws exactly two numbers, whichever branch runs |
| Iteration order | Ants processed in id order; A* breaks ties on (f, h, y, x) with a fixed neighbour order |
| Hidden state | `state_hash()` covers tick, seed, RNG state, both world layers, every ant field and the colony counters |
| Save/load drift | Snapshots carry the RNG state, every ant's path and index, and the visited mask; resume is tested to reproduce the uninterrupted run's hash |

### 3.5 World generation

Five ordered steps: random walls at the configured density; a cleared radius around the nest; a 3×3
nest; a flood fill from the nest; food clusters placed **only on reachable cells**
([ADR 0002](../decisions/0002-food-only-on-reachable-cells.md)). Wall density is capped at 0.35,
below the measured percolation threshold (~0.41), above which the map shatters and food collapses
onto the nest ([ADR 0003](../decisions/0003-obstacle-density-cap.md)).

### 3.6 Key decisions

| ADR | Decision |
|-----|----------|
| [0001](../decisions/0001-grid-indexing.md) | Arrays indexed `[y, x]`; public methods take `(x, y)` |
| [0002](../decisions/0002-food-only-on-reachable-cells.md) | Food only on cells reachable from the nest |
| [0003](../decisions/0003-obstacle-density-cap.md) | Wall density ≤ 0.35 (percolation threshold) — owner's decision |
| [0004](../decisions/0004-four-way-movement.md) | 4-way movement |
| [0005](../decisions/0005-policy-purity-and-conflicts.md) | Pure policy, engine-owned effects, id-order conflicts |
| [0006](../decisions/0006-baseline-food-supply.md) | 2,000 food units in the baseline config |
| (M1.1 lesson §6) | Config files must state every field — owner's decision |

## ## 4. Verification

Full detail and re-run commands: [TEST_REPORT.md](TEST_REPORT.md).

| Layer | Result |
|-------|--------|
| Unit and integration tests | 172 passed (oracle tests for A\* and flood fill; per-tick hash comparison; invariants asserted every tick) |
| Specification acceptance | 11 / 11 criteria passed with recorded evidence ([results/acceptance.md](results/acceptance.md)) |
| Independent review | No serious bugs. Save/resume survived 96 configurations × 3 cut points. Six smaller issues fixed, each with a regression test |
| Deployment | Installed wheel pinned to `uv.lock`; production result bit-identical to development |

Two findings from verification are worth stating plainly, because they changed the work:

1. **The reviewer found an error in our own reasoning.** Metric rows were labelled one tick early.
   The original test passed because it encoded the same wrong definition. Only a reviewer who did
   not share the author's reasoning saw it. Lesson: define what a label *means*, and test against an
   independent reference rather than against your own expectation.
2. **Deployment nearly shipped untested dependency versions.** `uv tool install` ignores the
   lockfile; the first install resolved newer numpy/pydantic/pygame-ce. Results matched by luck.
   The deploy script now pins versions and refuses to finish unless production reproduces the
   development hash.

## 5. Experiment: does A* matter?

**Question.** How much does real pathfinding (A\*) improve foraging over a naive greedy step
("move to whichever neighbour is closer; if stuck, wander 8 steps")?

**Design.** Default configuration (200 ants, 100×100, 8% walls, 2,000 food in 5 clusters),
seeds 1–5, 10,000 ticks, both modes on identical maps. Commit `62d88af`.
Data: [results/baseline-runs.csv](results/baseline-runs.csv).

**Results** (mean ± sample standard deviation over 5 seeds):

| Metric | A\* | Greedy |
|--------|----:|-------:|
| Food collected (of 2,000) | 2,000 ± 0 | 1,900 ± 223 |
| Ticks to collect half the food | **960 ± 254** | 1,810 ± 1,058 |
| Ticks to collect all food | 2,320 ± 418 | 4,100 ± 1,948 (4 of 5 runs) |
| Average ticks per delivery | 122.8 ± 19.6 | 214.3 ± 73.5 |
| Deaths (starvation) | **0 ± 0** | 108 ± 75 |
| Average energy at end | 70.4 ± 3.9 | 56.5 ± 4.8 |
| Simulation speed (TPS) | 414 ± 17 | 679 ± 258 |

**Findings.**

1. A\* roughly **halves the time to collect half the food** (960 vs 1,810 ticks) and trips are
   ~43% shorter.
2. A\* **eliminates starvation**. Greedy ants with low energy head home, get trapped behind
   concave walls, and starve: 108 deaths per run on average, of 200 workers.
3. **Greedy's outcome depends heavily on the map.** Per seed, greedy deaths ranged from 6 to 181
   and one map left 498 food uncollected. A\* was near-constant across maps. During development
   only seed 42 was used, and it happens to be one of the worst maps for greedy — a single-seed
   comparison would have overstated the gap. This is why every comparison in later phases must
   report several seeds with their spread.
4. A\* costs speed: ~40% lower TPS, entirely due to path computation. Still 2.5× faster than the
   performance target.

**Threats to validity.**
- Five seeds is a small sample; the greedy standard deviations are wide.
- Food runs out around tick 2,300 under A\*, so end-of-run totals saturate. Time-to-half is the
  more informative metric for this configuration ([ADR 0006](../decisions/0006-baseline-food-supply.md)).
- Greedy's detour length (8 steps) is one arbitrary choice; a different detour rule would move its numbers.

**What this baseline is for.** Phase 2 adds pheromone trails. Its claim to improve foraging will be
judged against the A\* column above, on the same seeds.

## 6. Limitations

| Limitation | Why it is acceptable now | When it changes |
|------------|--------------------------|-----------------|
| Food never regrows, and ants do not eat from the store | Keeps Phase 1 to a single foraging loop | Phase 6 (resource management) |
| Perception sees through walls | No behaviour depends on line of sight yet | When scouting / danger arrive (Phase 2) |
| Many ants may share a cell | Crowding has no experimental role yet | Phase 5 or 8, if congestion matters |
| Conflicts resolved by ant id | Deterministic, and its bias is measurable | Phase 3: if survival correlates with id, switch to a seeded random order (ADR 0005) |
| Ants stored as Python objects | 200 ants run 2.5× faster than required (414 vs 167 TPS) | Thousands of ants or batched RL → NumPy arrays; `Colony` is the only file that changes |
| The queen gives no orders | The spec defers colony priorities to Phase 2 | Phase 2 |
| Only Windows 11 was tested | The owner's platform | WSL2 / Linux before Phase 4 GPU work |

## 7. Reproducing this report

```powershell
git checkout v1.0.0
uv sync
uv run pytest                                   # 172 tests
uv run python scripts/acceptance.py             # 11 criteria -> runs/acceptance.md
uv run python scripts/baseline.py               # section 5 table -> runs/baseline/summary.md
uv run antkingdom bench --ticks 10000 --seed 42 # single-map A* vs greedy
```

Same seed + same commit + same `uv.lock` ⇒ identical numbers. TPS figures depend on the machine
(Intel i5-12400F here).
---

# Part II — v1.1.0: Communication (Phase 2, first release)

## 8. Question and design

**Question.** Phase 1 showed discovery, not hauling, is the bottleneck. If ants can share where food
is, how much faster is the colony, and at what cost?

**Two channels** ([spec](../Learn/Spec/PHASE2.md) §4):

| | Pheromone (stigmergy) — [ADR 0008](../decisions/0008-pheromone-model.md) | Messages — [ADR 0009](../decisions/0009-messages.md) |
|---|---|---|
| Sent by | ants carrying food, every step home | an ant that has just found food itself, once |
| Content | a gradient rising towards food | the exact food location |
| Reach | wherever the trail lies; fades (half-life ≈ 34 ticks) | ants within 6 cells, delivered next tick |
| Used by | ants with no food in sight, no memory, no tip | ants with no food in sight and no memory |

**Control.** The "none" condition must be Phase 1 exactly. Disabled features draw no random numbers
and their state is hashed only when enabled ([ADR 0010](../decisions/0010-phase1-parity.md)).
Verified three ways: pinned v1.0.0 hashes in `tests/test_phase1_parity.py`; acceptance criterion 2
(all five baseline seeds identical over 10,000 ticks, including final hash); and the reviewer's
tick-by-tick comparison against extracted v1.0.0 source at perception radii 2 and 5.

**Experiment.** 4 conditions (none, pheromone, signal, both) × perception radius {2, 5} × seeds 1–5
× 10,000 ticks = 40 runs, `configs/phase1_baseline.toml` as base. Data:
[results/comm-runs.csv](results/comm-runs.csv), summary: [results/comm-summary.md](results/comm-summary.md).

## 9. Results

**Change in ticks to collect half the food, versus "none" on the same map** (mean ± sd over 5 maps,
paired t, maps faster):

| condition | radius 2 | radius 5 |
|---|---|---|
| pheromone | **−306 ± 135** (−28%), t = −5.07, 5/5 | **−164 ± 117** (−17%), t = −3.14, 5/5 |
| signal | −68 ± 43 (−6%), t = −3.52, 5/5 | −14 ± 90 (−1%), t = −0.35, 3/5 |
| both | −312 ± 142 (−29%), t = −4.90, 5/5 | −174 ± 98 (−18%), t = −3.98, 5/5 |

Critical |t| for 5 maps (df 4, two-sided, α = 0.05) is 2.776.

**Hypotheses** (both verdicts shown — see 10.1):

| | pre-registered rule (§4.4) | paired t-test (ADR 0011) |
|---|---|---|
| H1 sharing speeds the first half | not supported — every ±sd range overlaps | **supported** for pheromone (both radii) and signals (r2); not for signals at r5 |
| H2 larger benefit with short sight | — | **supported** for every condition (pheromone 306 vs 164 ticks) |
| H3 pheromone lowers coverage at tick 1,000 | — | supported at r2 (−0.069, t = −6.05); **not significant** at r5 (−0.052, t = −2.69) |
| H4 signals close to pheromone | — | **not supported** at r2 (gap t = +3.55); **inconclusive** at r5 (t = +1.74) |

Unchanged across conditions: average trip duration (~120–123 ticks), deaths (0), and the tick at
which each source is first found.

## 10. Discussion

**Communication speeds recruitment, not discovery.** First-find times did not improve (a trail can
only exist after food is found) and trips are no shorter. The gain comes from getting more ants to
known sources sooner. "Both" ≈ "pheromone alone": messages add almost nothing on top of trails.

**Why messages are weak here — a hypothesis, not a result.** Messages reach 6 cells; ants see 5.
Most listeners are already close enough to see the food. With sight 2 the message reaches well beyond
what listeners can see, and signals did help on every map. Testable by widening the message radius,
pre-registered as a new experiment rather than tuned until it looks good.

**Cost.** Pheromone narrows exploration early (clearly at r2). Harmless when food never regrows; it
may matter once new food appears (Phase 6).

### 10.1 A pre-registered criterion that failed, and what we did about it

The spec, written before data, accepted H1 only if ±1 sd ranges did not overlap. By that rule H1 is
not supported anywhere, although pheromone was faster on every map. The ±sd measures differences
*between maps*, which are large; it is the wrong instrument for an effect *within* a map. We switched
to a paired t-test after seeing the data — a change a reader must know about — so every hypothesis is
reported under both rules, and [ADR 0011](../decisions/0011-paired-analysis.md) records why. The first
analysis script also implemented neither rule correctly; the independent reviewer caught it.

### 10.2 Two design errors found by looking, not by testing

1. **Accumulating trail destroyed the gradient.** Adding deposits up to a cap made every cell of a
   busy path equal, so followers stopped mid-path believing they had reached a stale peak. Found by
   reading one ant's decision log (`trail here 9.8  uphill None`). Fixed by refresh-to-max semantics
   (ADR 0008 revision 1).
2. **Over-announcing.** Announcing whenever the remembered cell changed produced 2,463 messages in
   2,000 ticks with 0.5% acted upon; announcing only genuine first-hand discoveries gave 180 messages,
   7.7% acted upon (ADR 0009).

Neither was a crash or a failed test. Both were visible only by inspecting behaviour — the reason the
project insists on explainable decisions.

## 11. Limitations of v1.1.0

| Limitation | Note |
|---|---|
| Five maps per cell | Low power: several effects are "not significant", not "absent" |
| Trail gradient occasionally reverses | A fresh deposit behind a follower can outrank older cells ahead: 4% of trail steps stepped back (reviewer, seed 2) |
| Overlapping food sources | Two cluster centres can share a site; discovery is then split between them. Same for every condition, so no bias |
| Rare re-announcement | 2–5 of ~150 messages came from ants that earlier heeded a tip (ADR 0009) |
| `communication_success` denominator | Counts receivers who could not act (carrying, resting, already knew) |
| Message radius not varied | The main open question from section 10 |

## 12. Reproducing Part II

```powershell
git checkout v1.1.0
uv sync
uv run pytest                                            # 214 tests
uv run python scripts/acceptance_v1_1.py                 # 9 criteria
uv run python scripts/experiment_comm.py                 # 40 runs, ~5 min on 5 cores
uv run python scripts/experiment_comm.py --from-csv      # re-analyse without re-running
```
---

# Part III — v1.2.0: Society (Phase 2, second release)

## 13. Design

Three additions, each off by default and each reproducing v1.1.0 bit for bit when off
(pinned in `tests/test_phase1_parity.py`, and checked by the reviewer tick by tick against extracted
v1.1.0 source over 32 variants):

| Addition | Decision record | In one line |
|---|---|---|
| Roles: scout, soldier | [ADR 0012](../decisions/0012-roles.md) | dealt evenly by id, no random draws; scouts announce food far, soldiers guard and fight |
| Predators | [ADR 0013](../decisions/0013-predators.md) | spawn at the edge, chase or wander (two draws per move), cannot enter the nest, catch one ant per tick |
| Queen | [ADR 0014](../decisions/0014-queen.md) | DEFEND / CONSERVE / EXPLORE / GATHER; changes role targets, energy threshold and colony-wide messages — never individual moves |

## 14. Method: pre-registration

Learning from v1.1.0 (section 10.1), the experiments were written into the spec — design, five
hypotheses, every parameter value, ten seeds, and the decision rule (paired t-test by seed, two-sided,
α = 0.05, |t| > 2.262) — and **committed at `c887962` before any v1.2.0 code existed**.

| Experiment | Varies | Fixed |
|---|---|---|
| E1 soldiers | soldier ratio 0 / 0.1 / 0.2 | predators on, queen off, no scouts |
| E2 queen | queen off / on | predators on, scouts 0.05, soldiers 0.1 |
| E3 scouts | scout ratio 0 / 0.1 | no predators, no queen, no soldiers |

**One deviation from the plan, disclosed.** The independent review found that answered calls lasted
one tick: a soldier "answering" NEED_HELP took a single step, then wandered off. That did not match
the pre-registered design. A first full run was in progress; it was stopped **before any result was
written or read** (the script writes only at the end), the mechanism was fixed to match the design
(ADR 0013 rev 1), and the experiment was run once, at `838fe2c`. Parameters and rule are unchanged.

## 15. Pre-registered results

Data: [results/society-runs.csv](results/society-runs.csv) · summary: [results/society-summary.md](results/society-summary.md)

| Hypothesis | Comparison | Metric | Mean change | t | Seeds in expected direction | **Verdict** |
|---|---|---|---:|---:|---|---|
| H5 soldiers reduce predation | soldiers 0.1 vs 0 | deaths by predation | +9.6 | +0.45 | 4/10 lower | **inconclusive** |
| H6 soldiers slow foraging | soldiers 0.2 vs 0 | ticks to half food | +103 | +5.45 | 7/7 higher (3 dropped) | **supported** |
| H7 the queen reduces predation | queen on vs off | deaths by predation | +23.3 | +2.27 | 5/10 lower | **contradicted** |
| H8 the queen changes foraging speed | queen on vs off | ticks to half food | +112 | +7.01 | 10/10 slower | **supported** |
| H9 scouts speed up foraging | scouts 0.1 vs 0 | ticks to half food | +12 | +0.90 | 3/10 lower | **inconclusive** |

These are the official verdicts of the release.

## 16. Why the verdicts must be read carefully

**The predator settings were far too lethal.** In every condition with predators, 160–196 of 200 ants
died by tick 10,000 and 5–7 of 10 colonies collapsed entirely (without the queen). "Deaths by
predation at tick 10,000" therefore **hit a ceiling**: almost everyone dies whatever the colony does.
It also **counts exposure time**: a colony that survives longer has longer to be eaten.

**H6's three dropped seeds are not neutral.** They are the maps where the colony *without* soldiers
never collected half its food before dying. Dropping them compares only the maps where both survived —
a survivorship bias that hides soldiers' main benefit (below).

**H8 is partly mechanical.** At tick 0 no ant knows any food, so a queen that is on starts in EXPLORE
and immediately turns 25% of the colony into scouts (ADR 0014 rev 1) — fewer foragers early.

## 17. Exploratory analysis (chosen after seeing the data — hypotheses, not findings)

Source: [results/society-exploratory.md](results/society-exploratory.md) (`scripts/explore_society.py`).

| Comparison | Food collected | Ticks survived | Ants alive at end |
|---|---|---|---|
| soldiers 0.1 vs 0 | **+386** (t = +3.97) | +500 (n.s.) | −10 (n.s.) |
| soldiers 0.2 vs 0 | **+716** (t = +7.94) | +671 (n.s.) | −23 (n.s.) |
| queen on vs off | **+340** (t = +3.47) — 2,000/2,000 on every map | **+3,402** (t = +3.38): 9,951 vs 6,548 | **−23** (t = −2.27): 5 vs 28 |

Read together: soldiers and the queen both help the colony **get the food in** before predators wear
it down; the queen in particular keeps a colony alive to the end, but as a skeleton crew of 2–21 ants.
Without her (E2, queen off), outcomes split: six colonies collapse, the other four keep 58–77 ants. "More predation deaths
with the queen" (H7) is consistent with "the queen's colonies live long enough to be eaten more".

None of this overturns a verdict. It suggests what the next pre-registered experiment should measure:
food collected, survival time, and deaths *per tick alive* — with predator settings first calibrated
in a pilot on separate seeds.

## 18. Lessons for the method

1. **Pilot before pre-registering.** Parameters chosen on paper produced a ceiling. A short pilot on
   seeds not used in the experiment would have shown it, without peeking at the real data.
2. **Pre-register the outcome measure as carefully as the hypothesis.** A count that accumulates over
   time confounds "worse" with "lasted longer".
3. **Report dropped observations, and ask why they were dropped.** H6's dropped maps were exactly the
   failures the treatment prevented.
4. **Pre-registration worked as intended.** It did not make the results look good; it made it
   impossible to quietly change the question after seeing them.

## 19. Limitations of v1.2.0

| Limitation | Note |
|---|---|
| Predator lethality not calibrated | The main limitation; see 16 and 18 |
| All ants start with full energy | They tire and go home in waves; predators may meet empty fields or crowds by chance of timing |
| DEFEND recruits only ants at home | Soldier counts lag behind the queen's target |
| Scouts never revisit announced food | Their memories go stale; the queen ignores them (ADR 0014 rev 1) |
| Safe nest | Predators never threaten the queen; PROTECT_QUEEN means "near the nest" |

## 20. Reproducing Part III

```powershell
git checkout v1.2.0
uv run pytest                                        # 266 tests
uv run python scripts/acceptance_v1_2.py             # 9 criteria
uv run python scripts/experiment_society.py          # 70 runs, ~10 min on 5 cores
uv run python scripts/explore_society.py             # exploratory tables
antkingdom run --config configs/society.toml         # watch it
```
---

# Part IV — v1.3.0: Calibrated predators and the society re-run (R5)

## 21. Why a re-run

Part III's predation verdicts could not be read with confidence (section 16). A pilot on separate seeds
then found something worse than poor calibration: a **nest siege** (ADR 0013 rev 2). A predator could stand
at the nest edge; ants stepped out, saw it, stepped back, and nothing happened for the rest of the run.
In v1.2.0 seeds 1–2 without soldiers, foraging and predation stopped near tick 1,000 and stayed stopped for
~9,000 ticks. The v1.2.0 verdicts stand as recorded; the re-run is a separate experiment reported beside them.

Two things changed in the measures, both pre-registered in ADR 0015 and kept through R5:

- **`predation_rate`** = predation deaths ÷ ant-ticks × 100,000 replaces cumulative deaths, so that
  "lived longer" can no longer look like "was eaten more" (section 18, lesson 2).
- **Missing values get two verdicts.** Verdict A drops the seed; verdict B sets the missing value to the
  run length. Section 16 showed why: the dropped seeds were the failures a treatment prevented.

## 22. Four attempts, three sealed unread

| Attempt | Pre-registered | What the review found | Fix | Results |
|---|---|---|---|---|
| R2 | ADR 0015 | **Entrance massacre**: fleeing ants ran home past a predator standing at the door | rev 3 `flee_avoid` | sealed unread |
| R3 | ADR 0016 | **Sprint overshoot** (a fast predator stepped past the ant it had reached) and **single-file deaths** (stacked ants fled the same way) | rev 5 | sealed unread |
| R4 | ADR 0017 | **Frozen warned ants** (a bug in my own rev 5 fix: ants avoided an old danger spot on their way home, up to 9,005 ticks) and **chain kills** | rev 6 | sealed unread |
| **R5** | ADR 0018 | post-run review: **PASS** on every check | — | reported below |

Each review ran while the experiment was running, without anyone reading the results. When it found a
mechanism artifact large enough to bear on a hypothesis, the owner decided the fix before any result was
read, the output files were moved to `runs/society_r{2,3,4}_UNREAD/`, and their SHA-256 were written into the ADR.
This kept every fix independent of the outcome it would change. Section 30 opens them, as ADR 0018 required,
*after* this part was written.

Between the attempts, pilots on seeds 101+ chose the settings (pilot rounds 1–8,
[results/](results/) `pilot*-summary.md`). Two of them changed the model, not only its numbers:

- **Pilot 4:** with fleeing fixed, a predator moving at the ants' speed could not catch an alert worker.
  Nothing could be tuned. The owner chose faster predators, and proposed **satiety**: a predator that
  has eaten its fill leaves (rev 4).
- **Pilot 5:** faster predators always ate their fill, so deaths were set by the arrival schedule, not by
  anything the colony did — a hidden ceiling. Pilot 6 found the middle ground (speed 1.0625: one extra step
  every 16 ticks; give up after 50 idle ticks).

## 23. The final predator model

All switches are off by default and outside the state hash when off, so v1.0.0, v1.1.0, v1.2.0/v1.2.1 and
R2 reproduce bit for bit (pinned hashes in the tests).

| Rev | Switch (R5 value) | What it does |
|---|---|---|
| 2 | `give_up_ticks 50` | a predator that catches nothing for 50 ticks leaves — ends the siege |
| 3 | `flee_avoid true` | a fleeing ant never steps next to a predator (outside the nest) |
| 4 | `sprint_interval 16`, `satiety_kills 10` | one extra step every 16 ticks; leaves after 10 kills |
| 6 | `handling_ticks 2` | after a kill the predator eats for 2 ticks: no moving, no catching |
| 7 | `soldier_hold true` | a soldier two steps away holds and lets the predator come, so it strikes first |

Rev 5 is not in the table: its three parts were a stand-still fix for a predator on its prey (kept), a tie-break
rotated by ant id (kept), and "warned ants remember the danger spot" (reverted in rev 6 — it was the R4 bug).

**Properties of the model, disclosed before R5 ran (ADR 0018), not bugs:**

1. **Predation is "a chase lasting through a sprint tick."** About 99% of non-soldier deaths fall on sprint
   ticks; a chase that spans none almost never ends in a death (2 of 3,510 in the gate audit).
2. **The flee goal is always home.** A predator on the homeward side makes a chase about 6× as often fatal.
3. **Most deaths are late:** 66–73% come after tick ~4,000, when the food is gone and ants explore an empty map.
4. **Soldiers striking an eating predator** can be caught on its first active tick: 4–6% of deaths with soldiers
   by my audit; 10–15% by the gate reviewer's broader classifier (ADR 0013 rev 7).
5. **A soldier caught on a sprint tick can still die before striking:** 1.5–2.4%.
6. **Map edges:** 8–11% of deaths are within one cell of the edge (8–13% by the gate reviewer), because predators spawn there.
7. **Soldiers die fighting:** 26–33% of the dead in soldier conditions (pilot and audit figure; in R5 itself, up to 36% with the queen on).

## 24. Method: an audit gate before pre-registration

R2–R4 shared one weakness: the mechanism was examined *after* the run. For R5 the order changed.

```
pilot (seeds 101+) → my audit (seeds 101–110) → independent gate audit (seeds 111–130, reviewer's own classifier)
                   → pre-register (commit) → run once → post-run review → read the results
```

- **The audit** (`scripts/audit_predation.py`, refuses seeds 1–10) classifies every predation death: near the
  nest, stacked, chain, after a meal, closing in, spawn tick, sprint tick, unseen, soldier. It also measures the
  longest time an ant stood still.
- **Pass threshold:** no implementation artifact carries ≥ 5% of predation deaths in any condition, or shifts
  ≥ 5 percentage points between compared conditions.
- **The gate worked.** Its first pass was **FAIL**: soldiers stepping in from distance 2 died before striking —
  13–18% of deaths, decided by the parity of the distance. That became rev 7; the re-audit
  ([results/audit-R5-candidate.md](results/audit-R5-candidate.md)) dropped it to 0%, and the re-gate passed.
  No experiment had to be sealed.

The design was R4's, unchanged: seeds 1–10, 10,000 ticks, E1 soldiers 0 / 0.1 / 0.2 (queen off, no scouts),
E2 queen off / on (scouts 0.05, soldiers 0.1), paired t-test by seed, two-sided, α = 0.05, |t| > 2.262.
E3 (scouts, no predators) was not re-run: it would reproduce v1.2.0 bit for bit, and H9 stands.

The pre-registration was committed at `8a40dfb` (21:27:33); the results were written at 21:31:20. The post-run
review re-ran 3 runs (every column matched, including the state hash) and recomputed every number with numpy/scipy.

## 25. Pre-registered results (R5)

Data: [results/society-r5-runs.csv](results/society-r5-runs.csv) · summary: [results/society-r5-summary.md](results/society-r5-summary.md)

| Hypothesis | Comparison | Metric | Mean change | t | Seeds in expected direction | **Verdict** |
|---|---|---|---:|---:|---|---|
| H5-R5 soldiers reduce predation | soldiers 0.1 vs 0 | predation_rate | −0.93 | −1.63 | 7/10 lower | **inconclusive** |
| H6-R5 soldiers slow foraging | soldiers 0.2 vs 0 | ticks_to_half_food | +105 | +6.83 | 10/10 higher | **supported** |
| H7-R5 the queen reduces predation | queen on vs off | predation_rate | −0.37 | −1.31 | 6/10 lower | **inconclusive** |
| H8-R5 the queen changes foraging speed | queen on vs off | ticks_to_half_food | +101 | +8.44 | 10/10 slower | **supported** |

No seed was dropped, so verdicts A and B are identical. The calibration held: every colony was alive at
tick 10,000, every colony collected all 2,000 food, and without soldiers 74.5 ± 19.0 of 200 ants were eaten —
neither floor nor ceiling.

## 26. R5 beside v1.2.0

| Hypothesis | v1.2.0 (cumulative deaths, uncalibrated) | R5 (rate, calibrated) |
|---|---|---|
| H5 soldiers reduce predation | inconclusive (+9.6 deaths, t +0.45) | inconclusive (−0.93, t −1.63) |
| H6 soldiers slow foraging | supported (+103 ticks, 3 seeds dropped) | supported (+105 ticks, none dropped) |
| H7 the queen reduces predation | **contradicted** (+23.3 deaths, t +2.27) | inconclusive (−0.37, t −1.31) |
| H8 the queen changes foraging speed | supported (+112 ticks, slower) | supported (+101 ticks, slower) |

- **The foraging results replicate.** Soldiers and the queen each cost about 100 ticks to half the food, under two
  different predator models, with every seed in the same direction (for v1.2.0 H6, after its 3 dropped seeds: 7/7). These are the most robust findings of Phase 2.
  *(Added after unsealing: see section 30, note 4 — the measure barely depends on the predator model.)*
- **The contradiction in H7 did not survive.** With a rate measure and colonies that all survive, "the queen's
  colonies are eaten more" disappears. This fits the explanation offered in section 17 (the queen's colonies
  lived longer and so had longer to be eaten), but R5 does not prove it: R5 changed the model and the measure at once.
- **Neither predation hypothesis is supported.** The point estimates lean the expected way (7/10 and 6/10 seeds),
  but the seed-to-seed spread is as large as the effect. Inconclusive is not "no effect".

## 27. Who dies (secondary — reported, not judged)

| Condition | Predation deaths | of which soldiers | non-soldiers | ants alive at end |
|---|---:|---:|---:|---:|
| soldiers 0 | 74.5 ± 19.0 | 0.0 | 74.5 ± 19.0 | 126 ± 19 |
| soldiers 0.1 | 61.4 ± 23.4 | 15.3 ± 5.3 | 46.1 ± 19.2 | 140 ± 23 |
| soldiers 0.2 | 45.9 ± 12.4 | 13.2 ± 5.8 | 32.7 ± 10.4 | 155 ± 12 |
| queen off | 47.8 ± 13.8 | 13.6 ± 5.3 | 34.2 ± 9.3 | 153 ± 14 |
| queen on | 42.0 ± 11.0 | 15.3 ± 7.5 | 26.7 ± 7.2 | 159 ± 11 |

**Exploratory (chosen after seeing the data — a hypothesis for the next experiment, not a finding):**
soldiers may shift part of the deaths onto themselves. With soldiers 0.1, non-soldier deaths fall by 28.4 per run
(paired t = −3.61, 8/10 seeds lower), while total deaths fall less because about 15 soldiers die. Part of that fall
is mechanical: soldiers 0.1 has 180 non-soldiers instead of 200, worth about 7.5 deaths at the same per-ant rate.
As a share of the starting non-soldiers the fall is 37.3% → 25.6% (paired t = −2.80, 8/10 lower), so an effect
remains beyond the smaller pool. With the queen on, non-soldier deaths fall by 7.5 (t = −2.16, 6/10 — not
significant), and the queen also adds soldiers, which shrinks the worker pool in the same way.
H5 counted all deaths, so any protection and the soldiers' own losses partly cancel. A future
pre-registration could ask the sharper question: *do soldiers protect the workers?*

The queen spent 39% of ticks in EXPLORE, 38% in DEFEND, 22% in GATHER and 1% in CONSERVE.

## 28. Lessons for the method

1. **Audit the mechanism before pre-registering, with an independent second audit.** Three runs were sealed
   because problems surfaced after the run; the gate found the fourth problem before anything ran.
2. **Classify every outcome event, not just the total.** Each artifact (siege, massacre, overshoot, stacking,
   freezing, closing in) was invisible in averages and obvious in a per-death table.
3. **A fix is new code and needs the same scrutiny.** The R4 bug was introduced by my own rev 5 fix; its test
   checked the wrong thing. Regression tests are now checked to *fail* on the pre-fix code.
4. **Sealing results unread is cheap and keeps fixes honest.** Every fix was chosen without knowing how it would
   move a verdict.
5. **"Nothing tunable" is a finding.** Pilots 4 and 5 showed that the model, not the numbers, was wrong.

## 29. Limitations of R5

| Limitation | Note |
|---|---|
| Predation is tied to sprint ticks | Property 1: chases are decided by the speed schedule; a different chase model could change H5/H7 |
| Food reaches the ceiling | Every colony collects all 2,000 food; R5 cannot tell whether predators change *how much* a colony gathers |
| Most deaths happen on an empty map | Property 3: after tick ~4,000 the colony has nothing left to forage |
| Model and measure changed together | Differences between R5 and v1.2.0 cannot be attributed to one change |
| Ten seeds | The predation effects are smaller than the seed-to-seed spread; more seeds might resolve H5 and H7 |
| v1.2.0 limitations still apply | Full energy at start, DEFEND recruits only at home, safe nest (section 19) |

## 30. Side notes: R2, R3 and R4 unsealed

Opened after sections 21–29 were committed (`c5796ba`), as ADR 0018 step 5 required. Before opening, all nine
files were checked against the SHA-256 recorded in ADR 0015–0017: **9/9 matched**, so the files are the ones
sealed on 2026-11-25. These runs are **not evidence for any hypothesis**: each was run on a model with a known
artifact. They are reported because hiding them would be worse, and because they show what the artifacts did.
The files are copied to [results/](results/) as `society-r{2,3,4}-runs.csv` and `society-r{2,3,4}-summary.md`.

| Hypothesis | v1.2.0 | R2 (massacre) | R3 (overshoot, stacking) | R4 (frozen ants, chains) | **R5** |
|---|---|---|---|---|---|
| H5 soldiers reduce predation | inconclusive | **supported** (−10.89, t −4.78, 10/10) | inconclusive (t −1.60) | inconclusive (t −0.63) | **inconclusive** (t −1.63) |
| H6 soldiers slow foraging | supported | supported (+103) | supported (+105) | supported (+105) | **supported** (+105) |
| H7 the queen reduces predation | contradicted | **supported** (−10.30, t −6.58, 10/10) | inconclusive (t −1.31) | **supported** (−1.62, t −2.98) | **inconclusive** (t −1.31) |
| H8 the queen changes foraging speed | supported | supported (+107) | supported (+97) | supported (+100) | **supported** (+101) |

**1. R2 would have reported the two strongest effects in the project — and both were artifacts.**
In R2, a colony without soldiers lost 175 of 200 ants. The entrance massacre was concentrated at the door (78–94% of
deaths within one cell of the nest in my check on seeds 121–125), which is where soldiers patrol and where the
queen's DEFEND gathers them. Soldiers cut the mean death rate by about half and the queen by about three quarters,
lower on 10 of 10 seeds.
Once fleeing ants stopped running past the predator (R3 onward), the effect shrank to the seed-to-seed noise.
Had R2 been read and accepted, this report would claim "soldiers and the queen strongly protect the colony".
This is the clearest case in the project for reviewing the mechanism before reading the results.

**2. R4's supported H7 did not survive the fix.** With the queen off, R4 lost 91.5 ants per run, more than any
other condition in R3–R5. Its soldiers were almost wiped out: all 20 died on 9 of 10 seeds (19 on the tenth), and with
soldiers 0.1 in E1 all 20 died on every seed.
R4 carried the frozen-ant bug and chain kills; R5, with both fixed, does not support H7. The data cannot say which
artifact produced the effect, only that it disappeared with them.

**3. R3 and R5 agree.** Same four verdicts, similar effects (H5 −0.89 vs −0.93; H7 −0.59 vs −0.37). R3's two bugs
(overshoot, stacking) did not change the verdicts.

**4. The foraging results are robust partly because the measure barely sees the predators** — this qualifies
section 26's first bullet. `ticks_to_half_food` is identical, seed for seed, in R3, R4 and R5 for 45 of 50 runs, and
across all four re-runs for 31 of 50. Colonies reach half their food at ticks 490–1,270, around the time the first
predator can arrive (tick 500), so the predator model rarely changes it. Most directly: in R5 without soldiers,
`ticks_to_half_food` equals v1.2.0's no-predator condition (E3, scouts 0) on 8 of 10 seeds. H6 and H8 therefore measure mainly the
cost of taking ants off foraging — soldiers do not forage, and the queen starts in EXPLORE and turns 25% of the
colony into scouts (section 16) — rather than an interaction with predators.

None of these runs changes a verdict. The reported experiment is R5 (section 25).

## 31. Reproducing Part IV

```powershell
uv run pytest                                        # full suite
uv run python scripts/audit_predation.py             # mechanism audit (refuses seeds 1-10)
uv run python scripts/experiment_society_r5.py       # 50 runs
uv run antkingdom run --config configs/society.toml  # watch it (society.toml = R5 settings)
```

---

# Part V — v1.4.0: Colony-level evolution (Phase 3, the first machine learning)

## 32. Question and approach

Until v1.3.0 every number in the ants' rules was set by hand, and nothing showed those numbers were good.
Phase 3 asks: **can a learning algorithm find better settings than mine, measured on maps it has never seen?**
(ADR 0019; spec `docs/Learn/Spec/PHASE3.md`.)

The approach is *black-box optimisation*. Nothing in the simulation changed:

| Piece | What it is | Record |
|---|---|---|
| **Genome** | 5 numbers that decide behaviour: when to go home (`return_energy_ratio`), how straight to walk (`explore_persistence`), how strong a trail must be to follow (`follow_threshold`), how long to ignore trails after a dead end (`cooldown`), the share of scouts (`scout_ratio`) | ADR 0020 |
| **Fitness** | mean food collected after 1,200 ticks, averaged over 10 training maps | ADR 0021 |
| **Algorithm** | a (μ + λ) evolution strategy: 20 random genomes; keep the best 5; make 20 mutated children; repeat for 12 generations (2,600 simulations) | ADR 0022 |
| **Control** | random search: draw genomes blindly with the same 2,600 simulations, keep the best | ADR 0022 |

A genome may only touch *decisions*. A test forbids genes that change the world's physics (energy costs,
eyesight, food supply), because evolution would otherwise "win" by making the world easier.

## 33. Method: three disjoint sets of maps

The core rule of machine learning is that a model is judged on data it did not learn from.

| Set | Seeds | Used for |
|---|---|---|
| Training | 201–210 | scoring genomes inside both searches |
| Validation | 301–310 | watching for overfitting during development; choosing the genome for the long look |
| Test | 401–430 | the pre-registered experiment, **run once** |

The evaluator refuses a test seed unless the experiment's test stage unlocks it. Before the run:

1. **Pilot** (training seeds, 420 runs) fixed the episode length at 1,200 ticks. Shorter episodes rewarded
   "never go home to rest" (the colony starves *after* the episode). Longer episodes hit the ceiling of 2,000 food,
   where every reasonable genome ties.
2. **Development run** (search seed 1, training and validation only): evolution led the hand-set genome by +113 on
   the training maps but only +26 on validation. That one search looked like pure overfitting.
3. **Owner's choice (D1):** five independent searches per method, because one search cannot separate the method
   from the luck of its seed.
4. **Independent gate review → FAIL.** My first decision rule paired the five searches only. All five share the
   same maps, so luck in the map draw counts as an "effect". In the reviewer's simulation with no real effect,
   ~29% of draws came out "significant" instead of 5%. The rule was rewritten before anything ran. H10 and H11 must
   now pass **both** a test by search (n = 5) and a test by map (n = 30). H12 is a two-sample (Welch) test on
   per-map leads. The re-gate measured false-positive rates of 2.9–3.4% (H10) and 5.0–5.9% (H12).
5. **Pre-registration** committed (`4957252`) before any search with seeds 11–15 and before any test seed was run.

The run took 4 h 54 min. The PC went to sleep for about 50 minutes (19:57–20:47, Windows event log) during the second search. The process was suspended,
not restarted, and the post-run review confirmed nothing was lost.

## 34. Pre-registered results

Data: [results/evolution-runs.csv](results/evolution-runs.csv) · summary:
[results/evolution-summary.md](results/evolution-summary.md) · searches:
[results/evolution-searches/](results/evolution-searches/)

Mean food collected per 1,200-tick episode on the 30 test maps (world supply 2,000):

| | Test score | Lead over hand-set |
|---|---:|---:|
| hand-set (v1.3.0) | 1,414 | — |
| evolution, 5 searches | 1,479 – 1,525 (mean 1,502) | **+88** (+66 to +111) |
| random search, 5 searches | 1,403 – 1,473 (mean 1,445) | +31 (−11 to +60) |

| Hypothesis | By search (n = 5, \|t\| > 2.776) | By map (n = 30, \|t\| > 2.060) | **Verdict** |
|---|---|---|---|
| H10 evolved genomes beat the hand-set genome on test maps | +87.9, t = 9.60, 5/5 higher | +87.9, t = 5.58, 26/30 maps higher | **supported** |
| H11 evolution beats random search at equal budget | +56.9, t = 2.83, 5/5 higher | +56.9, t = 3.93, 22/30 maps higher | **supported** |
| H12 overfitting: the lead is larger on training than on test maps | — | Welch: +129.6 (training) vs +87.9 (test), difference +41.6, t = 1.57, df 19.7 | **inconclusive** |

The post-run review recomputed every number independently from the raw runs. It reproduced 7 runs exactly
(including state hashes) and one whole generation of a search.

## 35. How to read the verdicts

- **H10 is the project's first learned result.** Every one of the five searches found settings that beat mine on
  maps none of them had seen. The gain is about **+6%** of food in the same time (1,414 → 1,502).
  It is consistent: 26 of 30 test maps.
- **H11 is supported, but only just on one of its two tests.** By search, t = 2.83 against a critical value of 2.776
  (p ≈ 0.047). Leave out any one search and the other four are not significant (t 2.07–3.16 against 3.182).
  The by-map test is clearly stronger (t = 3.93). Both were required, and both passed, so the verdict stands.
  The honest description is "evolution beat random search by about 57 food, with a narrow margin across searches".
- **Random search also beat my values** (+31, t = 3.16 by map; secondary, no verdict). The pilot found my genome
  better than 40 of 40 *single* random genomes. In four of five searches the best of 260 random draws beat mine on the test maps
  (search 11's did not: −11). My values were good, not optimal.
- **H12 "inconclusive" is not "no overfitting".** The evolved lead does shrink from +130 on the training maps to +88 on
  test maps. Ten training maps give the Welch test little power. Two more cautions, from the reviews:
  - Some positive gap is expected from any best-of-N choice, so even "supported" would only have meant "detectable".
  - The comparison that tells more is random search, which shows **no** such gap (+19 on training, +31 on test).
    This suggests that the gap, if real, comes from evolution's stronger selection on the training maps.
    The two methods' gaps were not compared formally, so this is an inference, not a finding.
- **The development run was not representative.** Its validation lead (+26) is the second-lowest of the six
  searches (validation leads +23 to +90). One search alone could have led to the wrong conclusion, which is the
  argument for D1.
- **Verdicts are conditional** on one training set (seeds 201–210) and on this world (no predators, no queen).

## 36. What evolution learned (secondary)

| Gene | Hand-set | Evolution (5 finals) | Random search (5 finals) | Reading (interpretation, not tested) |
|---|---:|---|---|---|
| `scout_ratio` | 0.0 | **0 in all five** | 0.01 – 0.17 | Scouts never carry food. In this world they cost more than they find. Random search cannot hit exactly 0. Evolution reaches it by pushing against the edge of the range. |
| `explore_persistence` | 0.85 | **0.95 – 1.0** (four at 1.0) | 0.82 – 0.98 | Keep walking straight until blocked. Possibly because turning at random wastes steps on a map with few walls. |
| `return_energy_ratio` | 0.30 | 0.14 – 0.40 (four of five lower than 0.30) | 0.04 – 0.19 | Leans towards heading home later, but scatters. Plausibly safe here because resting is quick and nothing hunts. |
| `follow_threshold` | 0.05 | 0.02 – 0.10 | 0.002 – 0.27 | Evolution stays near my value. The score is fairly flat around it. |
| `cooldown` | 20 | 16 – 200 | 39 – 183 | No agreement. The score is probably flat in this gene, in this world. |

Read *across* the searches, this table is the interpretability result. Agreement between independent searches
suggests a gene matters; scatter suggests the score is flat in it, or that genes trade off against each other.
No ablation was run, so these readings are hypotheses.

## 37. Did it cheat? (the long look and the deaths)

The fitness counts food only, so a genome could in principle score at tick 1,200 by working its ants to death later.
Three checks:

- **No ant died** in any of the 570 runs. The minimum is 200 of 200 workers alive in every row.
- **The long look** (pre-registered): the evolved genome with the best validation score (`evolution_14`) and the
  hand-set genome, 10,000 ticks on test seeds 401–410. Both collected all 2,000 food and kept every worker. The evolved
  genome reached half the food at tick 748, against 773.
- `evolution_14` has the **lowest** `return_energy_ratio` of all five (0.14), so it is the genome most exposed to
  starvation. It did not starve.

Disclosed: `evolution_14` was chosen over `evolution_11` by 0.1 food of validation score, essentially a coin flip.
And the long look is one genome on ten maps, which makes it a check, not a test.

## 38. Lessons for the method

1. **Review the statistics before the run, not only the code.** The gate's null simulation caught a decision rule
   that would have reported map luck as an effect about 29% of the time. Fixing it cost an evening and no test seeds.
2. **One search is an anecdote.** The development run suggested "no gain on unseen maps". Five searches showed a
   consistent +88.
3. **A strong baseline is the point.** Random search with an equal budget is what makes H11 meaningful. Without it,
   any improvement could be credited to "trying many things" rather than to selection.
4. **The fitness is the objective, and it can be gamed.** The pilot found the hole ("never rest" is free in short
   episodes) before the search could, and the episode length closed it.
5. **Long runs need a machine that stays awake.** The search stage was resumable and the test stage was
   guarded against a silent second attempt. The OS sleep was survived, not prevented. Keep the PC awake next time.

## 39. Limitations of v1.4.0

| Limitation | Note |
|---|---|
| One world | No predators, no queen. The genome has 5 genes. Whether evolution helps in the society world (≈15 genes, noisier) is untested |
| One training set | All searches trained on maps 201–210. A different training set could give different finals |
| Five searches | Enough for H10; H11's by-search margin is narrow (section 35) |
| Gain measured at 1,200 ticks | Over 10,000 ticks both colonies collect everything. The gain is in *speed*, not in the total |
| No crossover, fixed settings | The algorithm's own settings (population, σ) were chosen once from the budget, not tuned |
| Colony-level only | One genome for the whole colony. No individual differences, no evolution inside the world (Phase 3b) |

## 40. Reproducing Part V

```powershell
uv run pytest                                              # full suite (357 tests)
uv run python scripts/pilot_evolution.py                   # episode-length pilot (~12 min)
uv run python scripts/evolve.py --seed 1                   # one development search + chart (~1 h)
uv run python scripts/experiment_evolution.py --smoke      # the experiment end to end on a tiny world
uv run python scripts/experiment_evolution.py              # the experiment (~4 h awake; test stage runs once)
```

The published runs reproduce bit for bit: the acceptance check `scripts/acceptance_v1_4.py` re-runs a 1,200-tick and
a 10,000-tick test episode from `results/evolution-runs.csv` and compares state hashes.

---

# Part VI — v1.5.0: A learned worker brain (Phase 4, reinforcement learning)

## 41. Question and approach

Phase 3 tuned five numbers inside the hand-written rules. Phase 4 replaces the rules themselves: **a neural network
that all 200 workers share chooses each ant's action every tick, and it learns from reward (PPO)**. The question:
in world E1, does such a brain collect more or less food than the evolved rules (`configs/evolved.toml`) on maps
nobody has used before? (ADR 0024; spec `docs/Learn/Spec/PHASE4.md`.)

| Piece | What it is | Record |
|---|---|---|
| **Options** | 9 high-level choices (explore, go to food in sight, go to remembered food, go to announced food, follow trail, collect, go home, deposit, rest), each compiled into exactly the decision the rules would build. Walking stays A\* | ADR 0025 |
| **Features** | 28 numbers from what the ant already knows, relative to the ant, in [-1, 1], without a clock | ADR 0025 |
| **Network** | 28 → 64 → 64 → 9. Runs in NumPy, so watching a brain needs no PyTorch; PyTorch is used to train it | ADR 0025 |
| **Algorithm** | PPO written out in one file (`learning/torch_ppo.py`), γ = 0.995 | ADR 0026 |
| **The brain acts** | by *sampling* its options from its own seeded stream (the owner's decision after step 1) | ADR 0025 rev 2 |

## 42. The verification ladder (M4.1–M4.2): do the tools work?

Before any real training, three checks, each with a pass line written down before it ran. (One exception, disclosed
in ADR 0026: the "0 deaths" part of step 1's run-4 criterion was written after run 2 had already shown deaths at
γ 0.99.)

1. **The options lose nothing.** Routing the rules through the 9 options gives the same decisions and the same
   physical state at every tick of a full-size 1,200-tick run. The only difference is a one-tick task *label* after
   a low-energy deposit (the first review caught my claim of "bit for bit at every tick"). So a learned brain that
   loses has lost on its choices, not on its vocabulary.
2. **PPO works: one ant, a 20 × 20 world.**
   - **Run 1 failed.** A greedy brain could REST with a full tank. That is a no-op, so the next observation was
     identical and it rested for the whole episode. REST at full energy is now illegal; the rules never do it.
   - **Runs 2–3 failed narrowly.** The remaining failures were deterministic loops, for example commuting between
     the nest and an emptied food spot. The *sampling* policy that PPO trains scored about 95%; its greedy rendering
     scored 83–90%.
   - **The owner chose a sampling brain**, reproducible from its seed.
   - **Run 4 passes at γ = 0.995:** 93–95% of the rules, no deaths, on 3 training seeds. One of the three replayed
     run 2 exactly, so only two are fresh evidence (review).
3. **The features suffice.** A network trained to imitate `evolved.toml` (cloning plus 3 DAgger rounds) chooses as
   the rules do in 99.99% of the states it reaches, and collects 100.1% of their food.

## 43. The pilot (M4.3): learning in the full world

Training maps 211–300; judged on validation maps 311–330. Full record: ADR 0027.

- **The imitation brain could not be trained as it was.** Cloned to near-certainty, it gave PPO no gradient. Its
  scores are divided by a temperature T = 8, a value fixed by a rule (match the entropy PPO reached by itself) and
  not tuned. It then starts at 96.3% of the rules, which is the cost of exploring.
- **Per-ant reward (+1 per unit an ant delivers) collapses the colony.** Both per-ant runs collapsed:
  - with the first settings, it went from 96% to about 100% at update 15, then down to 9.5%;
  - with a lower learning rate and no entropy bonus, it reached 102.5% at update 30, then fell to 56.7%.

  A mixed colony shows why:

  | Brain at update 45 among rule ants | Food per network ant | Food per rule ant | Colony of only this brain |
  |---|---:|---:|---:|
  | 10% network ants | **8.43** | 7.63 | — |
  | 100% network ants | 5.29 | — | **68% of the rules** |

  It pays the ant that does it and ruins the colony when all do it: **a tragedy of the commons**. The learned habit
  looks like free-riding, following other ants' trails and turning back early instead of exploring (from the change
  in its choices; the mechanism was not isolated). A caution: the update-30 brain also out-delivers rule ants in a
  mixed colony (8.34 against 7.71), yet a colony of only that brain scored 102.5%. A per-ant advantage alone
  therefore does not predict a collapse; it is the advantage growing as the colony suffers that does. I had told the
  owner this risk was low, because announcing food and laying trail are automatic. That was wrong.
- **Colony reward** (each tick's deliveries shared by all living ants) was the owner's next choice. It held at about
  97–102% up to update 50 without any clear gain, then declined (93% at update 60, about 91% at updates 65–80) and
  collapsed (68% at update 85, 18% at update 90). The run was stopped there, at 52 minutes of the 3 hours approved
  (a disclosed deviation). So free-riding is not the whole story. In the two runs that collapsed after a long climb
  (per-ant P3 and colony P5), the decline began after entropy reached its lowest point; whether that is the cause was
  not tested.
- **Starting from scratch learns nothing.** In 2.4 million decisions, random choices completed 8 deliveries. The owner
  dropped this arm, and this paragraph is its result.
- **Judged on 20 validation maps, the best checkpoints of P3 and P5 were within ±1.2% of the imitation brain**
  (the other pilot runs were not re-judged on 20 maps).
  Part of every climb from 96% back to about 100% is only the brain becoming decisive again.

## 44. The pre-registered experiment (M4.4)

ADR 0028, committed (`cba0426`) after a gate review and before any of its seeds or maps were used:

| | |
|---|---|
| Training | 5 independent runs (training seeds 1–5), 45 PPO updates each: imitation start at T = 8, colony reward, lr 1e-4, entropy 0, critic warm-up 5 |
| Selection | per run, the best of 8 checkpoints (updates 10–45) on **validation maps 331–350** |
| Test | **maps 431–460**, run once: the 5 selected brains, the evolved rules, the hand-set rules, the imitation brain |
| H13 | RL vs evolved rules, **two-sided**. A difference only if a by-seed (n = 5) and a by-map (n = 30) paired test are both significant in the same direction |
| Equivalence | the same two views as two one-sided tests (TOST): "equivalent within ±3%" only if **both** 90% intervals lie inside ±3% |
| H14 | RL beats the hand-set rules (both tests) |
| H15 | overfitting: is the lead larger on training maps (211–240) than on test maps? (Welch) |

- **The gate review** simulated the rules before anything ran. The first draft's equivalence test (by map only)
  ignored the scatter between training runs, and would have called a true 3% difference "equivalent" up to 26% of the
  time. It was changed to require both tests (≤ 7.3%). H13's false-positive rate is 4.0–7.7%.
- **Disclosed:** the settings were tuned in the pilot. None of the pilot's seeds or maps is reused, so nothing leaks,
  but the result is about *this* setup.
- **The run:** about 3 hours, once, with no deviation: no sleep, no crash, one commit throughout. (Its records
  carry version "1.4.0": the run predates the version bump to 1.5.0.)

## 45. Pre-registered results

Data: [results/rl-experiment/](results/rl-experiment/) (`runs.csv`, `summary.md`, `selection.json`, the five selected
brains).

| Brain | Test food (maps 431–460) | % of evolved rules |
|---|---:|---:|
| evolved rules (`evolved.toml`) | 1,588.0 | 100.0% |
| hand-set rules (`default.toml`) | 1,473.1 | 92.8% |
| imitation brain (start, T = 1) | 1,590.6 | 100.2% |
| RL, seed 1 (update 35) | 1,587.8 | 100.0% |
| RL, seed 2 (update 40) | 1,599.7 | 100.7% |
| RL, seed 3 (update 45) | 1,601.3 | 100.8% |
| RL, seed 4 (update 15) | 1,544.1 | 97.2% |
| RL, seed 5 (update 45) | 1,591.6 | 100.2% |

No ant died in any test episode.

| | By training seed (n = 5) | By map (n = 30) | **Verdict** |
|---|---|---|---|
| **H13** RL vs evolved rules | −3.1, t = −0.30 | −3.1, t = −0.31 (13 maps higher, 17 lower) | **no detectable difference** |
| **Equivalence** (±3% = ±47.6 food) | 90% CI [−25.5, +19.3] | 90% CI [−20.5, +14.2] | **equivalent within ±3%** |
| **H14** RL beats hand-set rules | +111.8, t = 10.64 | +111.8, t = 9.06 (28 of 30 maps) | **supported** |
| **H15** lead larger on training maps | — | training −20.3 vs test −3.1; Welch t = −1.21 | **inconclusive** |

The post-run review recomputed every number from `runs.csv` and reproduced 7 episodes exactly (food and state hash).

## 46. How to read the verdicts

- **"Equivalent within ±3%" is the main result, and it is bounded.** It holds for these five PPO runs of this
  pilot-tuned setup: imitation start, colony reward, 45 updates, best checkpoint on validation maps. It holds in world
  E1, over 1,200-tick episodes, on maps 431–460. It is not a claim about PPO in general, other worlds or longer
  training. "No detectable difference" (H13) alone would not have said it; only the equivalence test does.
- **H14 is not an RL achievement.** Compared with its own starting point, the imitation brain, RL is −5.75 food
  (by map t = −0.52, by seed t = −0.55): training added nothing measurable. The imitation brain alone beats the
  hand-set rules by +117.5 (t = 6.94), as do the evolved rules (+114.9). H14 is supported because RL *started* from
  the evolved rules and did not lose them, not because it learned to beat the hand-set rules.
- **Training is not stable, even here.**
  - Seed 4 peaked at update 15 (96.5% on the selection maps), then fell to about 92%.
  - On its own it is detectably below the rules on the test maps (exploratory, not pre-registered: −43.9 by map,
    t = −3.86, 24 of 30 maps lower).
  - Selection on validation maps only partly rescued it. Without it, the other four runs are within 100–100.8%.
  - Seed 1 also fell at its last checkpoint (update 45: 98.9% → 94.4% on the selection maps); selection chose its
    update-35 checkpoint, which hid the drop.
  - So "equivalent" describes the method with its failures included, not every run.
- **H15 "inconclusive" is not "no overfitting".** The point estimate even goes the other way (−20.3 on training maps
  against −3.1 on test maps). Each training map was seen only about 5 times, so little overfitting was expected.
- **The long look shows nothing.** Over 10,000 ticks on 10 test maps, the RL brain (seed 2) and the rules both
  collected all 2,000 food and kept every worker, reaching half the food at tick 708 against 705. Every episode hit
  the ceiling, so no difference could show.

## 47. What Phase 4 found

1. **A network can carry the rules almost exactly** (99.99% agreement, 100% food). The interface was not the limit.
2. **Reinforcement learning did not improve on them.** With the reward the owner chose, the best that training did
   was not to lose what imitation gave it: equivalent within ±3%.
3. **The reward decides what is learned, sometimes against the goal.** Per-ant reward taught a habit that pays each
   ant and starves the colony, most likely free-riding: a tragedy of the commons that I had predicted would not
   happen.
4. **PPO in a shared world is fragile.** Both rewards collapsed in the pilot (P1, P3, P5). In the experiment, seed 4
   declined from update 15 and seed 1 dropped at its last checkpoint (98.9% → 94.4% on the selection maps);
   choosing checkpoints on validation maps hid the second and only partly rescued the first.
5. **Starting from nothing is hopeless at this reward density.** A random brain almost never completes a trip, so
   there is nothing to learn from.

## 48. Lessons for the method

1. **Check what a greedy policy does with a stochastic training signal.** A policy trained by sampling can hide
   loops that only show when it acts greedily. Sampling with a fixed seed kept the runs reproducible.
2. **Measure an "improvement" against the right baseline.** A softened brain that recovers its own confidence looks
   like learning. The fair baseline was the imitation brain at the same entropy.
3. **Test the mechanism, not only the score.** The mixed-colony test showed that the collapsing brain pays each ant
   while ruining the colony — a tragedy of the commons — and that my earlier risk assessment was wrong. It did not
   isolate the habit itself, and the update-30 brain shows that a per-ant advantage alone is not a warning sign.
4. **A null result needs an equivalence test.** Without the pre-registered TOST, this experiment could only have
   said "inconclusive". The gate review made that test honest by adding the by-seed view.
5. **Several training seeds are not optional.** One run in five was detectably worse than the rules, and another
   declined at its last checkpoint. A single run could have shown either "RL matches the rules" or "RL is worse".

## 49. Limitations of v1.5.0

| Limitation | Note |
|---|---|
| One tuned setup | Colony reward, lr, entropy, warm-up, T = 8 and 45 updates were chosen in the pilot. Other settings, longer training or other algorithms are untested |
| Imitation start | The result says RL kept the rules' level, not that RL can reach it alone. The scratch arm learned nothing |
| One world | E1 (no predators, no queen). The society world is untested |
| The cause of the collapse | The free-riding mechanism is shown for per-ant reward. Why colony reward also collapses is not tested |
| Reproducibility | NumPy evaluation and PyTorch training are bit-exact on one machine and one PyTorch version, not across machines |
| Sampled brain | A brain's score depends on its sampling seed. Each test map was run once, with a fixed seed per map |

## 50. Reproducing Part VI

```powershell
uv sync --extra rl                                             # PyTorch for training (CPU)
uv run pytest                                                  # full suite (438 tests)
uv run python scripts/bench_brain.py                           # episode cost per brain
uv run python scripts/rl_step1.py --gamma 0.995 --seed 1       # one ant, ~1.5 min
uv run python scripts/rl_step2.py                              # imitation, ~7 min
uv run python scripts/rl_train.py --arm imitation --reward colony --entropy 0 --lr 1e-4 --warmup 5 --minutes 30
uv run python scripts/rl_mixed_colony.py                       # the tragedy-of-the-commons test
uv run python scripts/experiment_rl.py --smoke                 # the experiment end to end, tiny world
uv run python scripts/experiment_rl.py                         # the experiment (~3 h; test stage runs once)
antkingdom run --config configs/evolved.toml --brain docs/Project/results/rl-experiment/brain-seed2-u040.npz
```
