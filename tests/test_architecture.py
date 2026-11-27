"""Architectural rules are only real if a test fails when they are broken.

See docs/Learn/Reference/architecture.html for the reasoning behind each rule.
"""

from __future__ import annotations

from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src" / "antkingdom"

# core/rng.py is the single, deliberate owner of randomness.
RNG_EXEMPT = {"core/rng.py"}

BANNED_RANDOM = ("import random", "from random import", "np.random.", "numpy.random.")


def _python_files() -> list[Path]:
    return sorted(SRC.rglob("*.py"))


def test_source_tree_exists() -> None:
    assert _python_files(), f"no python files found under {SRC}"


def test_no_global_randomness_outside_rng_module() -> None:
    """One RNG, owned by the engine. Everything else receives it explicitly."""
    offenders: list[str] = []
    for path in _python_files():
        rel = path.relative_to(SRC).as_posix()
        if rel in RNG_EXEMPT:
            continue
        text = path.read_text(encoding="utf-8")
        for needle in BANNED_RANDOM:
            if needle in text:
                offenders.append(f"{rel}: {needle}")
    assert not offenders, "global randomness destroys reproducibility: " + str(offenders)


def test_no_pygame_outside_render_package() -> None:
    """Simulation logic must stay runnable headless."""
    offenders = [
        path.relative_to(SRC).as_posix()
        for path in _python_files()
        if not path.relative_to(SRC).as_posix().startswith("render/")
        and "pygame" in path.read_text(encoding="utf-8")
    ]
    assert not offenders, f"pygame leaked outside render/: {offenders}"


def test_world_does_not_know_about_ants_or_the_engine() -> None:
    """world/ may import config and numpy only — never entities, behavior, core or render.

    This is what lets several colonies share one world in Phase 8.
    """
    forbidden = (
        "antkingdom.entities",
        "antkingdom.behavior",
        "antkingdom.core",
        "antkingdom.render",
    )
    offenders: list[str] = []
    for path in _python_files():
        rel = path.relative_to(SRC).as_posix()
        if not rel.startswith("world/"):
            continue
        text = path.read_text(encoding="utf-8")
        offenders.extend(f"{rel}: {name}" for name in forbidden if name in text)
    assert not offenders, f"world/ must stay independent: {offenders}"


# Which internal packages each layer may import. Anything not listed is forbidden.
# This is docs/Learn/Reference/architecture.html section 7, made executable.
ALLOWED_IMPORTS: dict[str, set[str]] = {
    "config": {"config"},
    "world": {"config", "world"},
    "pathfinding": {"world", "pathfinding"},
    "entities": {"config", "world", "entities"},
    "communication": {"config", "entities", "communication"},
    "danger": {"config", "world", "pathfinding", "entities", "danger"},
    "behavior": {"config", "world", "pathfinding", "entities", "communication", "behavior"},
    "core": {
        "config",
        "world",
        "pathfinding",
        "entities",
        "communication",
        "behavior",
        "danger",
        "core",
    },
    "metrics": {"metrics"},
    "eventlog": {"eventlog"},
    "persistence": {"core", "persistence"},
    "render": {"config", "world", "entities", "core", "eventlog", "persistence", "render"},
    # Phase 3: evolution drives the simulation from outside; nothing imports it back.
    "evolution": {"config", "behavior", "core", "metrics", "evolution"},
    # Phase 4: the learned brain plugs into the engine as a policy. Nothing imports it
    # back except the top-level wiring (cli.py).
    "learning": {
        "config",
        "entities",
        "communication",
        "behavior",
        "core",
        "evolution",
        "learning",
    },
}


def _internal_imports(text: str) -> set[str]:
    """Top-level antkingdom sub-packages a file imports."""
    import re

    found = re.findall(r"^\s*(?:from|import)\s+antkingdom\.(\w+)", text, flags=re.MULTILINE)
    return set(found)


def test_every_layer_imports_only_what_it_is_allowed_to() -> None:
    offenders: list[str] = []
    for path in _python_files():
        rel = path.relative_to(SRC)
        if len(rel.parts) < 2:
            continue  # top-level modules (cli.py, __init__.py) may wire anything
        layer = rel.parts[0]
        allowed = ALLOWED_IMPORTS.get(layer)
        if allowed is None:
            offenders.append(f"{rel.as_posix()}: layer '{layer}' has no import rule")
            continue
        illegal = _internal_imports(path.read_text(encoding="utf-8")) - allowed
        offenders.extend(f"{rel.as_posix()} imports {name}" for name in sorted(illegal))
    assert not offenders, "layering violated:\n" + "\n".join(offenders)


# The only modules allowed to import PyTorch (the optional `rl` extra, ADR 0024).
TORCH_ALLOWED_PREFIX = "learning/torch_"


def test_torch_only_in_learning_torch_modules() -> None:
    """Running a trained brain, the viewer and every earlier result must not need PyTorch."""
    import re

    offenders = [
        path.relative_to(SRC).as_posix()
        for path in _python_files()
        if not path.relative_to(SRC).as_posix().startswith(TORCH_ALLOWED_PREFIX)
        and re.search(r"^\s*(?:from|import)\s+torch\b", path.read_text(encoding="utf-8"), re.M)
    ]
    assert not offenders, f"torch imported outside {TORCH_ALLOWED_PREFIX}*: {offenders}"


def test_nothing_imports_the_torch_modules() -> None:
    """learning/torch_*.py form a closed group: only each other, scripts and tests import them."""
    offenders = [
        path.relative_to(SRC).as_posix()
        for path in _python_files()
        if not path.relative_to(SRC).as_posix().startswith(TORCH_ALLOWED_PREFIX)
        and "antkingdom.learning.torch_" in path.read_text(encoding="utf-8")
    ]
    assert not offenders, f"these import a torch module: {offenders}"


def test_no_wall_clock_in_simulation_logic() -> None:
    """The only unit of time inside the simulation is the tick."""
    watched = ("core/", "world/", "entities/", "behavior/")
    offenders: list[str] = []
    for path in _python_files():
        rel = path.relative_to(SRC).as_posix()
        if not rel.startswith(watched):
            continue
        text = path.read_text(encoding="utf-8")
        if "time.time(" in text or "datetime.now(" in text:
            offenders.append(rel)
    assert not offenders, f"simulation logic must not read a clock: {offenders}"
