# 0009 — Messages: queued, delivered next tick, never re-broadcast

- **Status:** decided (M2.3)
- **Size:** medium (Claude)

## Decision

1. **Delivery is delayed one tick.** Messages sent during ACT of tick t are queued and delivered at
   the start of SENSE in tick t+1, into `Observation.inbox`.
2. **Receivers are chosen at delivery**, from one consistent snapshot of positions: every living
   worker other than the sender within `radius` (Chebyshev) of where the sender stood when it spoke.
3. **Only first-hand discoveries are announced.** `announce=True` only when the ant knew of no food
   and found some itself. Ants that learned of food from a message never re-announce it.
4. **A receiver adopts a tip only if it knows nothing better:** visible food and its own memory win.
   Among several tips, the nearest wins; ties by (y, x), then sender id.
5. **Every signal is logged:** `SIGNAL_SENT` (sender, kind, payload, origin, sent tick, receivers)
   and `SIGNAL_ACTED` (receiver, sender, kind, action, goal). `communication_success` =
   acted ÷ delivered.

## Rationale

- (1) and (2) keep the double-buffering rule: whether ant 7 hears ant 3 must not depend on which
  of them is processed first. The policy stays a pure function of its Observation.
- (3) prevents a single discovery echoing around the colony indefinitely.

## Evidence that shaped (3)

The first version announced whenever an ant's remembered cell changed — including stepping to the
next cell of a cluster it already knew. On seed 42 that produced 2,463 messages in 2,000 ticks with
0.5% acted upon. Restricting announcements to genuine discoveries gave 180 messages, 7.7% acted upon.

## Consequences

- Vocabulary defined now: FOOD_FOUND, DANGER, NEED_HELP, RETURN_HOME, PROTECT_QUEEN. v1.1.0 uses
  FOOD_FOUND; the others arrive with roles and predators in v1.2.0.
- The queue is part of the snapshot and of the state hash (when signals are on).

## Known limitation (independent review, v1.1.0)

"Ants that learned of food from a message never re-announce it" holds per memory, not per ant. A tip
follower that reaches the tipped cell and finds it empty forgets it (rule 8); if it then sees the rest
of the same cluster with an empty memory, it announces (rule 7). Measured on 100×100, 200 ants,
perception 2, 2,000 ticks: 5 of 152 and 2 of 171 messages came from such ants. There is no cascade.
Accepted as is; a per-ant "heard" flag would remove it if it ever matters.

Also fixed after review: adopting a tip used to emit a `FOOD_FOUND` event as well as `SIGNAL_ACTED`,
over-counting discoveries in `events.jsonl`. `FOOD_FOUND` now means first-hand only.