"""Read a TOML file into a validated SimulationConfig.

A config *file* is the lab record of an experiment, so it must be complete:
every field of every model has to be written out explicitly. A field that is
missing from the file is an error, never a silent fallback to a default.

Defaults still exist on the models themselves, because tests build configs in
code and should not have to spell out 20 values to check one rule. The
strictness lives here, at the boundary where human-edited files enter.
(Decision recorded in docs/Learn/StepByStep/01-config-engine.html, section 6.)
"""

from __future__ import annotations

import tomllib
from pathlib import Path
from typing import Any

from pydantic import BaseModel

from antkingdom.config.models import SimulationConfig


def _missing_fields(model: type[BaseModel], data: dict[str, Any], prefix: str = "") -> list[str]:
    """List every field of `model` (recursively) that `data` does not provide.

    Returns dotted paths such as "colony.return_energy_ratio", so the error
    names exactly which line is absent from the file.
    """
    missing: list[str] = []
    for name, field in model.model_fields.items():
        path = f"{prefix}{name}"
        if name not in data:
            missing.append(path)
            continue
        sub_model = field.annotation
        if (
            isinstance(sub_model, type)
            and issubclass(sub_model, BaseModel)
            and isinstance(data[name], dict)
        ):
            missing.extend(_missing_fields(sub_model, data[name], prefix=f"{path}."))
    return missing


def load_config(path: str | Path) -> SimulationConfig:
    """Load and validate a configuration file.

    Args:
        path: path to a TOML file, e.g. "configs/default.toml".

    Returns:
        A frozen, fully validated SimulationConfig.

    Raises:
        FileNotFoundError: the file does not exist (message has the absolute path).
        ValueError: invalid TOML, a field missing from the file, or a value
            that fails model validation.
    """
    file_path = Path(path).resolve()
    if not file_path.is_file():
        raise FileNotFoundError(f"config file not found: {file_path}")

    with file_path.open("rb") as handle:
        try:
            data = tomllib.load(handle)
        except tomllib.TOMLDecodeError as exc:
            raise ValueError(f"{file_path} is not valid TOML: {exc}") from exc

    missing = _missing_fields(SimulationConfig, data)
    if missing:
        raise ValueError(
            f"{file_path} must specify every field explicitly; missing: {', '.join(missing)}"
        )

    return SimulationConfig(**data)
