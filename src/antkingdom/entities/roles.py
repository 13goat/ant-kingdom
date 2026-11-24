"""Dealing roles to ants — deterministically, by id, with no randomness.

Roles are spread evenly across the id range rather than handed to the first
or last N ants, so a role never correlates with an id-dependent advantage such
as winning tie-breaks (ADR 0005). See docs/decisions/0012-roles.md.
"""

from __future__ import annotations

from antkingdom.entities.ant import Ant, Role


def even_picks(count: int, total: int) -> list[int]:
    """`count` indices spread evenly over range(total): centre of each 1/count slice.

    >>> even_picks(2, 10)
    [2, 7]
    """
    if count <= 0 or total <= 0:
        return []
    count = min(count, total)
    return [int((j + 0.5) * total / count) for j in range(count)]


def deal_roles(workers: list[Ant], scout_ratio: float, soldier_ratio: float) -> None:
    """Assign SCOUT / SOLDIER / WORKER to `workers` (in id order) by the given ratios.

    Scouts are spread over all workers; soldiers are then spread over the
    remaining ones. Counts are rounded to the nearest whole ant.
    """
    n = len(workers)
    for ant in workers:
        ant.role = Role.WORKER
    scouts = even_picks(round(n * scout_ratio), n)
    for index in scouts:
        workers[index].role = Role.SCOUT
    rest = [ant for ant in workers if ant.role is Role.WORKER]
    for index in even_picks(round(n * soldier_ratio), len(rest)):
        rest[index].role = Role.SOLDIER


def rebalance_roles(
    ants: list[Ant], targets: dict[Role, int], eligible: set[int]
) -> list[tuple[int, Role, Role]]:
    """Move the colony towards target role counts, changing only eligible ants.

    Only ants whose id is in `eligible` (on the nest, empty-handed) may change.
    Surplus scouts and soldiers become workers first (highest id first), then
    deficits are filled from eligible workers (lowest id first). Deterministic.

    Returns:
        (ant id, old role, new role) for every change made.
    """
    living = [a for a in ants if a.alive]
    changes: list[tuple[int, Role, Role]] = []

    def count(role: Role) -> int:
        return sum(1 for a in living if a.role is role)

    for role in (Role.SCOUT, Role.SOLDIER):
        surplus = count(role) - targets.get(role, 0)
        for ant in sorted(living, key=lambda a: -a.id):
            if surplus <= 0:
                break
            if ant.role is role and ant.id in eligible:
                changes.append((ant.id, role, Role.WORKER))
                ant.role = Role.WORKER
                surplus -= 1

    for role in (Role.SOLDIER, Role.SCOUT):
        deficit = targets.get(role, 0) - count(role)
        for ant in living:
            if deficit <= 0:
                break
            if ant.role is Role.WORKER and ant.id in eligible:
                changes.append((ant.id, Role.WORKER, role))
                ant.role = role
                deficit -= 1
    return changes
