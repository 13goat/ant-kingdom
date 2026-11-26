"""Config models must reject impossible experiments at load time."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from antkingdom.config import ColonyConfig, SimulationConfig, WorldConfig, load_config


def test_default_config_file_loads() -> None:
    cfg = load_config("configs/default.toml")
    assert cfg.seed == 42
    assert cfg.world.width == 100
    assert cfg.colony.initial_workers == 200


def test_config_is_frozen() -> None:
    cfg = SimulationConfig()
    with pytest.raises(ValidationError):
        cfg.seed = 99  # type: ignore[misc]


def test_unknown_key_is_rejected() -> None:
    """A typo must fail loudly, not be silently ignored."""
    with pytest.raises(ValidationError):
        WorldConfig(obstacle_denisty=0.3)  # type: ignore[call-arg]


def test_nest_outside_world_is_rejected() -> None:
    with pytest.raises(ValidationError):
        WorldConfig(width=50, height=50, nest_position=(80, 10))


def test_negative_density_is_rejected() -> None:
    with pytest.raises(ValidationError):
        WorldConfig(obstacle_density=-0.1)


def test_density_cap_sits_below_the_percolation_threshold() -> None:
    """Decision 0003: above ~0.38 the map shatters and experiments become misleading."""
    assert WorldConfig(obstacle_density=0.35).obstacle_density == 0.35
    with pytest.raises(ValidationError):
        WorldConfig(obstacle_density=0.36)


def test_initial_workers_above_cap_is_rejected() -> None:
    with pytest.raises(ValidationError):
        ColonyConfig(initial_workers=600, max_population=500)


def _write_default_without(tmp_path: Path, line_prefix: str) -> Path:
    """Copy configs/default.toml, dropping the first line that starts with `line_prefix`."""
    lines = Path("configs/default.toml").read_text(encoding="utf-8").splitlines()
    index = next(i for i, line in enumerate(lines) if line.startswith(line_prefix))
    del lines[index]
    target = tmp_path / "partial.toml"
    target.write_text("\n".join(lines), encoding="utf-8")
    return target


def test_field_missing_from_file_is_rejected_by_name(tmp_path: Path) -> None:
    """Decision B: a config file is a lab record and must be complete.

    This is the exact bug from the M1.1 case study: return_energy_ratio
    vanished from the file and the default was used silently.
    """
    path = _write_default_without(tmp_path, "return_energy_ratio")
    with pytest.raises(ValueError, match=r"colony\.return_energy_ratio"):
        load_config(path)


def test_missing_whole_section_is_rejected(tmp_path: Path) -> None:
    lines = Path("configs/default.toml").read_text(encoding="utf-8").splitlines()
    start = lines.index("[engine]")
    target = tmp_path / "no_engine.toml"
    target.write_text("\n".join(lines[:start]), encoding="utf-8")
    with pytest.raises(ValueError, match=r"\bengine\b"):
        load_config(target)


def test_defaults_still_work_in_code() -> None:
    """Strictness applies to files, not to configs built in Python."""
    assert SimulationConfig().colony.return_energy_ratio == 0.30


def test_missing_file_names_the_path() -> None:
    with pytest.raises(FileNotFoundError) as excinfo:
        load_config("configs/does_not_exist.toml")
    assert "does_not_exist.toml" in str(excinfo.value)


def test_evolved_config_is_default_plus_the_published_evolved_genome() -> None:
    """configs/evolved.toml = default.toml with evolution search 14's final genome (ADR 0023)."""
    import json

    from antkingdom.evolution import E1_GENES, Genome

    default = load_config("configs/default.toml")
    evolved = load_config("configs/evolved.toml")
    search = Path("docs/Project/results/evolution-searches/evolution_14.json")
    genome = Genome(tuple(json.loads(search.read_text(encoding="utf-8"))["final"]))
    assert E1_GENES.apply(genome, default) == evolved
    assert E1_GENES.read(evolved) == genome
