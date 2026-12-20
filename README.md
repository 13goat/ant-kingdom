# Ant Kingdom AI Sandbox

A deterministic 2D ant-colony simulation built as a test bed for learning AI/ML and system design.
200 rule-based ants forage on a grid with A\* navigation, memory, energy and starvation. Every run is
reproducible from its seed, can be saved and resumed exactly, and explains individual ants' decisions.

**Release:** v1.5.0 — Phase 1 (foraging baseline), Phase 2 (communication and a colony society),
Phase 3 (a colony-level evolution strategy: about 6% more food than the hand-set settings on unseen
maps) and Phase 4: a worker brain learned with reinforcement learning (PPO). A neural network can
imitate the rules almost exactly. Trained further with PPO, it stayed equivalent to the evolved rules
within ±3% on 30 unseen maps; it did not improve on them. In the pilot, rewarding each ant for its own
deliveries taught a habit that paid each ant and collapsed the colony (a tragedy of the commons). Every experiment is pre-registered, and its verdicts are
reported as they came out ([REPORT.md](docs/Project/REPORT.md), Parts I–VI).

![viewer](docs/Project/img/viewer-society.png)

**New: a game.** The project is becoming a web game: you evolve a robot from the parts of the ants you beat, and the ants learn how you play.
The first playable version is in [game/](game/README.md): `cd game`, `npm install`, `npm start`.

## Quick start

```powershell
powershell -ExecutionPolicy Bypass -File scripts/deploy.ps1   # test, build and install `antkingdom`
antkingdom run --explain 5                                    # watch; ant 5's reasoning in the panel, P = trail overlay
antkingdom headless --ticks 10000 --out runs/exp1             # results to CSV / JSONL / JSON
antkingdom bench --ticks 10000                                # A* vs greedy on the same map
antkingdom run --config configs/society.toml                  # everything on: roles, predators, queen
antkingdom run --config configs/evolved.toml                  # the colony whose behaviour evolution found
antkingdom run --config configs/evolved.toml --explain 5 --brain docs/Project/results/rl-experiment/brain-seed2-u040.npz
                                                              # the same colony driven by a learned brain
uv run python scripts/evolve.py --seed 7                      # run an evolution search yourself (~1 h)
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
| [docs/Learn/StepByStep/index.html](docs/Learn/StepByStep/index.html) | Bilingual (TH/EN) course: Phase 1 lessons, Phase 2 (communication, society, the re-run), Phase 3 (evolution), Phase 4 (reinforcement learning), reference chapters |

## Development

```powershell
uv sync
uv run pytest                         # 266 tests
uv run ruff check .
uv run python scripts/acceptance.py   # Phase 1 acceptance criteria, 11/11
uv run python scripts/baseline.py     # 5-seed A* vs greedy baseline
uv run python scripts/experiment_comm.py      # 40-run communication experiment
uv run python scripts/acceptance_v1_1.py      # v1.1.0 criteria, 9/9
uv run python scripts/experiment_society.py   # 70-run pre-registered experiment (v1.2.0)
uv run python scripts/acceptance_v1_2.py      # v1.2.0 criteria, 9/9
```
