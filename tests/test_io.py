"""Sinks, snapshot files, and the command line."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from antkingdom.cli import main
from antkingdom.core.engine import Simulation
from antkingdom.eventlog import FanOutEventSink, JsonlEventSink
from antkingdom.metrics import CsvMetricSink, MemoryMetricSink
from antkingdom.persistence import load_snapshot, save_snapshot
from helpers import make_config

# ------------------------------------------------------------- metrics


def test_csv_sink_writes_header_and_rows(tmp_path: Path) -> None:
    sink = CsvMetricSink(tmp_path / "m.csv", extra_columns=("late",))
    sink.record(0, {"tick": 0.0, "a": 1.0})
    sink.record(1, {"tick": 1.0, "a": 2.0, "late": 5.0})
    sink.close()
    rows = list(csv.DictReader((tmp_path / "m.csv").open(encoding="utf-8")))
    assert rows[0] == {"tick": "0.0", "a": "1.0", "late": "0"}
    assert rows[1]["late"] == "5.0"


def test_csv_sink_rejects_unknown_late_columns(tmp_path: Path) -> None:
    sink = CsvMetricSink(tmp_path / "m.csv")
    sink.record(0, {"tick": 0.0})
    with pytest.raises(ValueError, match="surprise"):
        sink.record(1, {"tick": 1.0, "surprise": 1.0})
    sink.close()


def test_simulation_samples_at_the_configured_interval() -> None:
    sink = MemoryMetricSink()
    Simulation(make_config(metrics={"sample_interval": 25}), metrics=sink).run(100)
    assert [tick for tick, _ in sink.samples] == [0, 25, 50, 75, 100]


# -------------------------------------------------------------- events


def test_jsonl_sink_filters_by_kind_but_counts_everything(tmp_path: Path) -> None:
    sink = JsonlEventSink(tmp_path / "e.jsonl", kinds=["KEEP"])
    sink.emit(1, "KEEP", {"x": 1})
    sink.emit(2, "DROP", {"x": 2})
    sink.close()
    lines = (tmp_path / "e.jsonl").read_text(encoding="utf-8").splitlines()
    assert [json.loads(line) for line in lines] == [{"tick": 1, "kind": "KEEP", "x": 1}]
    assert sink.counts == {"KEEP": 1, "DROP": 1}


def test_fan_out_reaches_every_sink(tmp_path: Path) -> None:
    a, b = JsonlEventSink(tmp_path / "a.jsonl"), JsonlEventSink(tmp_path / "b.jsonl")
    FanOutEventSink(a, b).emit(3, "X", {})
    assert a.counts["X"] == b.counts["X"] == 1
    a.close()
    b.close()


# ------------------------------------------------------------ snapshots


def test_snapshot_file_round_trip_resumes_exactly(tmp_path: Path) -> None:
    straight = Simulation(make_config())
    straight.run(300)

    sim = Simulation(make_config())
    sim.run(150)
    path = save_snapshot(sim, tmp_path / "saves" / "s.json")
    assert not path.with_suffix(".json.tmp").exists()  # atomic write cleaned up

    resumed = load_snapshot(path)
    resumed.run(150)
    assert resumed.state_hash() == straight.state_hash()


def test_missing_snapshot_names_the_path(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match=r"nope\.json"):
        load_snapshot(tmp_path / "nope.json")


def test_corrupt_snapshot_is_a_clear_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{ not json", encoding="utf-8")
    with pytest.raises(ValueError, match="not valid JSON"):
        load_snapshot(bad)


# ------------------------------------------------------------------ CLI


def _small_config_file(tmp_path: Path) -> Path:
    """A complete TOML config (strict loader: every field) for a fast world."""
    text = Path("configs/default.toml").read_text(encoding="utf-8")
    text = (
        text.replace("width = 100", "width = 30")
        .replace("height = 100", "height = 30")
        .replace("nest_position = [50, 50]", "nest_position = [15, 15]")
        .replace("initial_workers = 200", "initial_workers = 20")
        .replace("food_per_cluster = 400", "food_per_cluster = 20")
    )
    path = tmp_path / "small.toml"
    path.write_text(text, encoding="utf-8")
    return path


def test_cli_headless_writes_all_outputs(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    cfg = _small_config_file(tmp_path)
    out = tmp_path / "run"
    code = main(
        ["headless", "--config", str(cfg), "--ticks", "200", "--out", str(out), "--explain", "3"]
    )
    assert code == 0
    for name in ("metrics.csv", "events.jsonl", "summary.json", "snapshot.json", "config.json"):
        assert (out / name).is_file(), name
    summary = json.loads((out / "summary.json").read_text(encoding="utf-8"))
    assert summary["ticks_run"] == 200
    assert summary["final_metrics"]["population"] == 21
    decisions = [
        json.loads(line)
        for line in (out / "events.jsonl").read_text(encoding="utf-8").splitlines()
        if '"DECISION"' in line
    ]
    assert len(decisions) == 200
    assert "TPS" in capsys.readouterr().out


def test_cli_headless_resume_matches_straight_run(tmp_path: Path) -> None:
    cfg = _small_config_file(tmp_path)
    main(["headless", "--config", str(cfg), "--ticks", "100", "--out", str(tmp_path / "a")])
    main(
        [
            "headless",
            "--load",
            str(tmp_path / "a" / "snapshot.json"),
            "--ticks",
            "100",
            "--out",
            str(tmp_path / "b"),
        ]
    )
    main(["headless", "--config", str(cfg), "--ticks", "200", "--out", str(tmp_path / "c")])
    resumed = json.loads((tmp_path / "b" / "summary.json").read_text(encoding="utf-8"))
    straight = json.loads((tmp_path / "c" / "summary.json").read_text(encoding="utf-8"))
    assert resumed["state_hash"] == straight["state_hash"]


def test_cli_bench_compares_modes(tmp_path: Path) -> None:
    cfg = _small_config_file(tmp_path)
    out = tmp_path / "bench.json"
    assert main(["bench", "--config", str(cfg), "--ticks", "100", "--out", str(out)]) == 0
    modes = [r["mode"] for r in json.loads(out.read_text(encoding="utf-8"))["results"]]
    assert modes == ["astar", "greedy"]


def test_cli_explain_prints_reasons(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _small_config_file(tmp_path)
    assert main(["explain", "--config", str(cfg), "--ant", "2", "--ticks", "10"]) == 0
    out = capsys.readouterr().out
    assert "tick 0 · ant 2" in out
    assert "    - " in out
    assert "(10 decisions shown)" in out


def test_cli_explain_unknown_ant(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    cfg = _small_config_file(tmp_path)
    assert main(["explain", "--config", str(cfg), "--ant", "999"]) == 2
    assert "no worker with id 999" in capsys.readouterr().out


def test_cli_show_world(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    assert main(["show-world", "--config", str(_small_config_file(tmp_path))]) == 0
    assert "NNN" in capsys.readouterr().out


def test_cli_reports_bad_config_without_traceback(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    assert main(["show-world", "--config", str(tmp_path / "missing.toml")]) == 1
    assert "error:" in capsys.readouterr().err


def test_cli_seed_override_changes_the_world(tmp_path: Path) -> None:
    cfg = _small_config_file(tmp_path)
    main(
        [
            "headless",
            "--config",
            str(cfg),
            "--ticks",
            "1",
            "--seed",
            "1",
            "--out",
            str(tmp_path / "s1"),
        ]
    )
    main(
        [
            "headless",
            "--config",
            str(cfg),
            "--ticks",
            "1",
            "--seed",
            "2",
            "--out",
            str(tmp_path / "s2"),
        ]
    )
    h1 = json.loads((tmp_path / "s1" / "summary.json").read_text(encoding="utf-8"))
    h2 = json.loads((tmp_path / "s2" / "summary.json").read_text(encoding="utf-8"))
    assert h1["seed"] == 1 and h2["seed"] == 2
    assert h1["state_hash"] != h2["state_hash"]


# ------------------------------------------- regressions from the review


def _metric_ticks(folder: Path) -> list[int]:
    with (folder / "metrics.csv").open(encoding="utf-8") as fh:
        return [int(float(row["tick"])) for row in csv.DictReader(fh)]


def test_headless_writes_no_duplicate_final_row(tmp_path: Path) -> None:
    """Review finding 1: the last row used to be written twice."""
    cfg = _small_config_file(tmp_path)
    main(["headless", "--config", str(cfg), "--ticks", "100", "--out", str(tmp_path / "even")])
    main(["headless", "--config", str(cfg), "--ticks", "120", "--out", str(tmp_path / "odd")])
    assert _metric_ticks(tmp_path / "even") == [0, 50, 100]
    assert _metric_ticks(tmp_path / "odd") == [0, 50, 100, 120]


def test_load_rejects_seed_mode_and_config(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Review finding 2: these flags used to be silently ignored with --load."""
    cfg = _small_config_file(tmp_path)
    main(["headless", "--config", str(cfg), "--ticks", "10", "--out", str(tmp_path / "a")])
    snap = str(tmp_path / "a" / "snapshot.json")
    for extra in (["--seed", "5"], ["--mode", "greedy"], ["--config", str(cfg)]):
        out = tmp_path / f"b{extra[0]}"
        assert main(["headless", "--load", snap, *extra, "--out", str(out)]) == 1
        assert "cannot be combined with --load" in capsys.readouterr().err
        assert not out.exists()


def test_incomplete_snapshot_is_a_clean_error(tmp_path: Path) -> None:
    """Review finding 3: valid JSON missing fields used to raise KeyError."""
    from antkingdom.core.engine import STATE_FORMAT

    bad = tmp_path / "partial.json"
    bad.write_text(json.dumps({"format": STATE_FORMAT}), encoding="utf-8")
    with pytest.raises(ValueError, match="malformed snapshot"):
        load_snapshot(bad)


def test_negative_seed_is_rejected_by_validation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Review finding 4: model_copy skipped validation, so --seed -1 got through."""
    cfg = _small_config_file(tmp_path)
    assert main(["show-world", "--config", str(cfg), "--seed", "-1"]) == 1
    assert "greater than or equal to 0" in capsys.readouterr().err


def test_bad_ticks_leave_no_output_folder(tmp_path: Path) -> None:
    """Review finding 5: an early failure used to leave empty files behind."""
    out = tmp_path / "never"
    assert (
        main(
            [
                "headless",
                "--config",
                str(_small_config_file(tmp_path)),
                "--ticks",
                "-5",
                "--out",
                str(out),
            ]
        )
        == 1
    )
    assert not out.exists()


def test_packaged_default_config_matches_the_repo_copy() -> None:
    """The installed program ships its own copy; it must never drift from the editable one."""
    from importlib.resources import files

    packaged = files("antkingdom").joinpath("configs", "default.toml").read_text(encoding="utf-8")
    repo = Path("configs/default.toml").read_text(encoding="utf-8")
    assert packaged.replace("\r\n", "\n") == repo.replace("\r\n", "\n")


def test_cli_without_config_uses_the_built_in_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """An installed command must work from any folder, not just the repo."""
    monkeypatch.chdir(tmp_path)
    assert main(["show-world"]) == 0
    assert "size=100x100" in capsys.readouterr().out
