# Ant Kingdom AI Sandbox

A deterministic 2D ant-colony simulation built as a test bed for learning AI/ML and system design.
200 rule-based ants forage on a grid with A\* navigation, memory, energy and starvation. Every run is
reproducible from its seed, can be saved and resumed exactly, and explains individual ants' decisions.

**Release:** v1.0.0 — Phase 1 of a 10-phase roadmap (pheromones, genetics, reinforcement learning,
multi-agent communication, and colony economics come next).

![viewer](docs/Project/img/viewer.png)

## Quick start

```powershell
powershell -ExecutionPolicy Bypass -File scripts/deploy.ps1   # test, build and install `antkingdom`
antkingdom run --explain 5                                    # watch; ant 5's reasoning in the panel
antkingdom headless --ticks 10000 --out runs/exp1             # results to CSV / JSONL / JSON
antkingdom bench --ticks 10000                                # A* vs greedy on the same map
```

Without installing: prefix any command with `uv run` inside this folder.

## Documentation

| Read this | For |
|-----------|-----|
| [docs/Project/USER_GUIDE.md](docs/Project/USER_GUIDE.md) | Installing and using every command |
| [docs/Project/REPORT.md](docs/Project/REPORT.md) | Research-style report: method, architecture, experiment, limitations |
| [docs/Project/TEST_REPORT.md](docs/Project/TEST_REPORT.md) | How the release was verified, with evidence |
| [docs/Project/WIP.md](docs/Project/WIP.md) | Where the project stands right now |
| [docs/Project/WORKLOG.md](docs/Project/WORKLOG.md) | What was done, in order, with commands and problems found |
| [docs/Project/PLAN.md](docs/Project/PLAN.md) | The plan the work followed |
| [docs/decisions/](docs/decisions/) | Architecture decision records |
| [docs/Learn/StepByStep/index.html](docs/Learn/StepByStep/index.html) | Bilingual (TH/EN) course: M1.0–M1.2 lessons and reference chapters |

## Development

```powershell
uv sync
uv run pytest                         # 172 tests
uv run ruff check .
uv run python scripts/acceptance.py   # Phase 1 acceptance criteria, 11/11
uv run python scripts/baseline.py     # 5-seed A* vs greedy baseline
```
