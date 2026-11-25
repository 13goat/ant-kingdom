# 0013 — Predators: a PREDATORS phase, a safe nest, two draws per move

- **Status:** decided (M2.6)
- **Size:** medium (Claude); "mobile predators" itself was the owner's decision (ADR 0007)

## Decision

1. **New tick phase** between ACT and WORLD: spawn → move → kill. Ants decide from where predators
   stood at SENSE; predators react to where ants ended ACT.
2. **Spawn:** every `spawn_interval` ticks from `first_spawn`, if fewer than `max_predators` live, at a
   random walkable edge cell (one draw from the shared RNG).
3. **Move:** chase the nearest ant within `chase_radius` (Chebyshev; ties by Manhattan distance then
   id) with a greedy step; otherwise a correlated random walk. **Exactly two random numbers per move,
   chasing or not**, so the stream's position never depends on where ants happen to be.
4. **The nest is safe:** predators never step onto nest tiles; ants on the nest cannot be caught.
   Consequently the queen is never attacked directly; PROTECT_QUEEN means "a predator is near the nest".
5. **Kill:** after moving, a predator catches the lowest-id ant on its cell — one per predator per tick.
   Cause `predation`; carried food drops on the cell (conservation holds).
6. **Combat:** a soldier's ATTACK hits a predator on or adjacent to its cell for `soldier_damage`;
   at zero health the predator dies (`PREDATOR_KILLED`).
7. **Fleeing:** an ant (not on the nest) that sees a predator runs home and raises DANGER at the
   predator's cell, at most once per `alarm_cooldown` ticks. Ants hearing DANGER within `avoid_radius`
   of that cell also go home. Soldiers go *towards* it.

## Rationale

- A safe nest keeps runs from ending on a single unlucky predator walk into the queen, which would make
  outcomes dominated by chance rather than colony behaviour.
- Greedy chase (not A\*) keeps predators simple and lets walls offer real cover.

## Consequences

- Predators, alarm cooldowns and counters are in the snapshot, and in the hash when danger is on.
- Metrics: `deaths_predation`, `predators_alive`, `predators_killed`, `alarms_sent`.

## Revision 1 — calls persist until done (independent review, v1.2.0)

**Problem.** Messages live one tick, and nothing remembered a heeded DANGER / NEED_HELP /
PROTECT_QUEEN / RETURN_HOME. A soldier "answering" a call took one step towards it; a warned or
recalled worker took one step home, then went back to what it was doing. The reviewer measured
182 of 208 call responses lasting a single tick. That did not match the pre-registered design
("soldiers go to the spot", "ants go home") and would have weakened what H5 and H7 test.

**Change.** A heeded call becomes the ant's errand (`Ant.call_kind`, `Ant.call_target`), passed to the
policy in the Observation until it is done: workers and scouts are done on reaching the nest
(RETURN_HOME: once resting or at full energy), soldiers on reaching the spot (within one cell).
A tired soldier abandons its errand. Errands are in the snapshot, and in the hash when danger or the
queen is on.

**Effect on the experiment.** The first full E1–E3 run was in progress when the review arrived. It was
stopped **before any result was written or read** (the script writes only at the end), so the fix
was decided without knowledge of the outcome. The pre-registered design, parameters and decision rule
are unchanged; this change makes the implementation match them.

## Revision 2 — predators give up and leave (pilot for the re-run, 2026-11-25)

**Problem: a permanent siege.** The pilot (seeds 101–105, `scripts/pilot_society.py`, round 1) found that
in every predator setting the colony froze by tick ~2,000. A predator settles beside the 3×3 nest; an ant
stepping one cell out sees it (≤ `perception_radius`), runs back, and steps out again. The ants act before
predators (ACT, then PREDATORS), so they always make it home: no kills. The predator always has prey within
`chase_radius`, so it never wanders off. Deaths and foraging then stay flat for the remaining ~8,000 ticks.
This is why one predator killed about as many ants as three, and why "survival" and "ants alive at the end"
meant "how many were inside when the siege began". Changing `max_predators` or `chase_radius` cannot fix it:
the cause is the combination of rule 4 (safe nest), rule 7 (flee on sight) and rule 3 (chase the nearest).

**Owner's decision (2026-11-25):** predators give up and leave (chosen over "predators ignore ants near the
nest" and "keep the siege and measure time-to-siege").

**Change.**
1. New `danger.give_up_ticks`. Each predator counts ticks since its last kill (or its spawn); a kill resets
   the count. When it reaches `give_up_ticks`, the predator leaves the map at the end of the PREDATORS phase
   (`alive = False`, `left = True`), emits `PREDATOR_LEFT`, and adds to `predators_left`. Its place is
   free for the next spawn on the usual schedule.
2. No random numbers are used, so the draw discipline of rule 3 is unchanged.
3. **`give_up_ticks = 0` means "never" and is exactly v1.2.0**: no departures, and neither the new field
   nor the idle counters enter the state hash. The four published v1.2.0 run hashes checked still match,
   and `test_give_up_off_reproduces_the_v121_hash` pins a short all-on run. (Adding the field first changed
   the hash through the hashed config JSON, which this check caught.)
4. Idle counters and `left_total` are in snapshots; v1.2.0 snapshots load with zero defaults.

**Ecological reading.** A predator that keeps hunting a patch with no success eventually leaves it —
the "giving-up time" of optimal-foraging theory. Predator pressure becomes waves (spawn → hunt → leave →
respawn) whose strength is set by `max_predators`, `spawn_interval` and `give_up_ticks`.

**Effect on v1.2.0 results.** The v1.2.0 experiment ran with the siege possible. Its verdicts stand as
recorded, but REPORT Part III must say that predation counts there partly measure "when the siege began".

**Note on counting (independent review, F2).** The tick a predator spawns or kills counts as idle tick 1,
so it leaves on the `give_up_ticks`-th PREDATORS phase after it, having had `give_up_ticks − 1` complete
kill-free ticks (e.g. spawned at 500 → left at 599). Kept as is and documented, not changed.

## Revision 3 — fleeing ants keep clear of the predator (review of R2, 2026-11-25)

**Problem: the entrance massacre.** The independent review of the R2 setup found the mirror image of the
siege. Rule 7 sends an ant that sees a predator *home* by its usual route — even when the predator stands
between it and the nest. A predator waiting at the door then catches an ant every few ticks and, killing
steadily, never reaches its give-up limit. Confirmed on pilot seeds 121–125: in colonies without soldiers
78–94% of predation deaths were within one cell of the nest, and one predator made 94–110 of them.
A second leak appeared once that was fixed: ants **on** the nest skip the flee rule (they are safe there),
so they explored straight out into the predator at the door.

**Owner's decision (2026-11-25):** fix the flee rule, set R2 aside unread, pilot and pre-register again (R3).

**Change.**
1. New `danger.flee_avoid` (bool). The policy names the threat in `Decision.avoid`: the predator in sight
   (D1), the warned-of spot (D2, D2b), and — for workers and scouts — the predator in sight on **any** move
   (explore, go to food, follow a trail), including stepping off the nest. Soldiers never avoid.
2. With `flee_avoid` on, the engine first computes the ordinary step (same random draws as before), then
   keeps it only if it is *safe*: on the nest, or at Chebyshev distance ≥ 2 from the threat (a predator moves
   one 4-way step after ACT and kills only on its own cell, so it cannot reach such an ant this tick).
   Otherwise the ant takes the safe option — staying put included — nearest its goal, or with no goal
   (exploring) farthest from the threat; with no safe option, the option farthest from the threat.
   Ties go to a fixed order. No random numbers are drawn.
3. **`flee_avoid = false` is exactly R2 / v1.2.0**: the policy's new field is ignored and the config field
   stays out of the state hash. Checked: R2 configurations hash identically to commit `8e55497` (seeds 101,
   202; 3,000 ticks), and `test_keep_clear_off_changes_nothing` pins a short run.

**Effect (pilot seeds 121–125, R2 predator settings):** deaths within one cell of the nest fell from
55–94% to 0 in all 20 runs — and total predation fell to 0–18 per run (a floor), because an ant that sees its
predator can now always get away. Predator pressure therefore has to be recalibrated (pilot round 4).

## Revision 4 — faster predators with satiety (pilot round 4, 2026-11-25)

**Problem: no tunable threat.** Once fleeing worked (rev 3), predators as fast as ants could almost never catch
a worker that had seen them: without soldiers only 3–5 of 200 died in 10,000 ticks (pilot round 4). Most of the
dead were soldiers walking *towards* predators. 2, 3 and 5 predators gave identical results, because give-up
(100) is shorter than the spawn interval (300), so at most one predator is ever present.

**Owner's decisions (2026-11-25):** predators are faster than ants; and (the owner's own addition) predators
have **satiety**, so a predator does not hunt until the nest is empty.

**Change.**
1. `danger.sprint_interval` (0 = never): on every tick divisible by it, each predator takes a second step —
   speed 1 + 1/N. Each step draws exactly two random numbers, and which ticks sprint depends on the tick alone,
   so the random stream still never depends on where ants are. Fleeing ants still assume one step (rev 3), so
   a sprinting predator can catch an ant that kept only two cells away — escape is now likely, not certain.
2. `danger.satiety_kills` (0 = never): a predator that has caught this many ants is full and leaves after the
   kill phase (`PREDATOR_LEFT` with `reason: "full"`; metric `predators_full`; `left_total` counts both
   reasons). Damage per visit is therefore at most `satiety_kills`; visits are set by `spawn_interval`.
3. Both default to 0 and stay out of the state hash when 0: v1.2.0, R2 and rev 3 runs reproduce (pinned hashes
   pass). While adding (2), a misplaced line once moved the give-up counters out of the hash — the pinned R2
   hash test failed at once, and the fingerprint was corrected.

## Revision 5 — three corrections from the independent review of R3 (2026-11-25)

Found by the review while R3's results were still unread; R3 was sealed (ADR 0016, Outcome). Owner's decision:
fix all, re-check the calibration (pilot round 7), pre-register R4.

1. **Sprint overshoot (high).** Kills are checked after both steps; a first step that landed on an ant was
   followed by a second step that walked off it (the "nearest prey" at distance 0 has no closer neighbour, so
   the predator wandered). An adjacent ant was caught 200/200 on ordinary ticks and **0/200** on sprint ticks.
   **Fix:** a predator standing on catchable prey holds its ground for the rest of the tick (still drawing two
   numbers per step).
2. **Single-file deaths of stacked ants (high).** A predator kills one ant per tick; the others on its cell had no
   safe option and all took the same "farthest" neighbour (fixed tie order), where the predator followed — about
   28% of predation in colonies without soldiers. **Fix:** ties in `_keep_clear` go in an order rotated by ant id,
   so stacked ants scatter.
3. **D2b avoided the ant's own home (medium/low).** A heeded DANGER stored the *goal* (home) as the call target,
   so rule D2b "kept clear" of the nest. **Fix:** a warned worker or scout stores the danger spot; its goal is
   always home and nothing else reads that target.

All three apply only with the rev 3–5 model on (`flee_avoid` or sprints), so v1.2.0 and R2 reproduce (pinned
hashes pass). Each has an engine- or pack-level regression test that **fails on the code before the fix**
(checked by stashing `src/`). Docstrings corrected: ants do not know the sprint schedule, so a "safe" cell at
Manhattan distance 2 can be reached on a sprint tick (escape likely, not certain); within a tick the draws never
depend on ant positions, but the number of predators alive does.

**Note added in rev 6 (review of R4, finding 6).** The rev 5 "hold on prey" rule is switched on by `flee_avoid`
*or* sprints, so runs with `flee_avoid` on and no sprints also changed — rev 4's "rev 3 runs reproduce" holds only
up to rev 5. No rev 3 hash was pinned or published.

## Revision 6 — simpler fixes, and an audit before any run (review of R4, 2026-11-25)

R4 was sealed unread (ADR 0017, Outcome). Its review found **a bug introduced by rev 5(c)**: a warned ant kept
clear of a stale danger spot lying on its way home and stood still — up to 9,005 ticks, 5–19 ants per run
(confirmed: 400 ticks frozen at full energy with no predator on the map). It also found that rev 5(b) was
incomplete: stacked survivors scattered, but every neighbour was still in reach, so they were eaten on the
following ticks (19–36% of kills). And 3–4% of kills happened on the tick a predator appeared.

**Owner's decision (2026-11-25):** fix, and make the model pass an audit on seeds 101+ **before** the next
pre-registration (until now each run was reviewed only after it ran; three were sealed in a row).

**Change — chosen to be as simple as possible:**
1. **Rule D2b no longer avoids anything**, and rev 5(c) is reverted (a warned ant's call target is its goal again).
   Only a predator the ant can actually see makes it keep clear. Regression test: a warned ant whose way home passes
   the old spot reaches the nest (fails on the R4 code).
2. **Handling time** (`danger.handling_ticks`, 0 = off): after a kill a predator eats for that many ticks — no
   moving, no catching (Holling's handling time). Stacked survivors get a head start.
3. With handling on, a **new predator spends its spawn tick entering** the map (no move, no catch).
4. A busy predator still draws two numbers per step. Busy counters are in snapshots, and in the hash only when
   handling is on. `handling_ticks = 0` keeps every earlier run (pinned hashes pass).

**Audit gate.** `scripts/audit_predation.py` classifies every predation death on seeds 101+ — near the nest,
stacked, chain, spawn tick, sprint tick, unseen, soldier — and measures frozen ants. A configuration is
pre-registered only after this audit, and an independent reviewer's own audit, find no artifact carrying a
meaningful share of deaths.

**Correction to rev 6 item 4 (gate review).** "`handling_ticks = 0` keeps every earlier run" is true of handling
alone, but rev 6 *as a whole* changes R4-type runs: the D2b revert changes any `flee_avoid` run that has warned
ants. Checked by the gate reviewer: a c64bc0b worktree with only the D2b revert applied hashes identically to
6dcdfd8. Runs without `flee_avoid` (v1.2.0, R2) are unchanged.

## Revision 7 — soldiers hold their ground (audit gate before R5, 2026-11-25)

**The gate worked as intended:** an independent reviewer audited the candidate model on seeds 111–130 *before*
any pre-registration and returned **FAIL** on one finding — with no experiment run to seal.

**Problem: a soldier that closes the last gap dies without a blow.** A soldier may ATTACK only a predator already
next to it when it looks (SENSE). A soldier two steps away therefore stepped next to the predator in ACT; in the
PREDATORS phase that predator — whose nearest prey was now the soldier — stepped onto it and killed it. 658 of
687 such deaths began at Manhattan distance exactly 2; they were 13–18% of all deaths in every condition with
soldiers, and whether a soldier got to fight was decided by the parity of the distance, not by anything modelled.
It bears directly on H5.

**Owner's decision (2026-11-25):** soldiers hold their ground and let the predator come.

**Change.** `danger.soldier_hold` (false = before): a soldier with a predator at Manhattan distance exactly 2 holds
(an ATTACK that strikes nothing this tick) instead of stepping in. The predator, closing in, ends next to it; the
soldier strikes first on the next tick. One soldier still cannot kill a predator alone (6 blows at 5 damage);
what changes is that it lands a blow at all. Off = earlier runs unchanged (config field outside the hash when
false). Tests: the policy rule, and an engine test in which a soldier two steps from a predator lands a blow only
with the rule on.

**Disclosed design properties (from the gate review; not bugs):**
1. The flee goal is always home: when the predator is between the ant and the nest, the chase is far more often
   fatal (30% vs 5% of chase episodes spanning a sprint), and keep-clear keeps the ant at the minimum distance 2.
2. Predation is essentially "a chase lasting through a sprint tick": 99% of non-soldier deaths fall on sprint
   ticks; chases spanning no sprint almost never end in death (2 of 3,510).
3. 66–73% of deaths come after tick ~4,000, when the food is gone and ants explore an empty map.
4. With handling on, soldiers striking an eating predator are caught on its first active tick — 10–15% of deaths
   in soldier conditions.
5. Predators spawn on edges, so 8–13% of deaths are within one cell of the map edge; 5 of ~7,000 edge spawn cells
   are sealed (a predator there gives up after 50 ticks; harmless, not fixed to keep spawn draws unchanged).
