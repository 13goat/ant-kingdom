# 0007 — Phase 2 scope: two releases, mobile predators, unchanged baseline

- **Status:** decided (2026-11-24)
- **Size:** big — all three decided by the project owner ("A A A")

## Decisions

| # | Question | Decision |
|---|----------|----------|
| 1 | One release or two? | **Two.** v1.1.0 adds communication only; v1.2.0 adds roles, predators and the queen |
| 2 | What is "danger"? | **Mobile predators** that spawn at the map edge, chase nearby ants, and can be fought by soldiers |
| 3 | Baseline for the communication experiment? | **Phase 1 unchanged** (A\* + perfect individual memory) |

## Rationale

1. Change one variable at a time. v1.1.0 runs on the Phase 1 world and population, so any change
   in foraging is attributable to information sharing alone.
2. Mobile predators give soldiers and the DANGER / NEED_HELP / PROTECT_QUEEN messages real work,
   and make the queen's DEFEND priority meaningful.
3. Comparing against a deliberately weakened colony would manufacture a win. Phase 1 is the honest
   reference; a secondary variable (perception radius 2 vs 5) tests whether communication matters
   more when information is scarce.

## Consequences

- If communication does not beat the Phase 1 baseline, that is reported as the finding.
- Every Phase 2 feature, switched off, must reproduce Phase 1 bit for bit (ADR 0010).
