"""Phase 4, M4.1: the learned brain's interface (ADR 0025).

What must hold before anything is trained:

- the option set can express the rule-based baseline exactly (parity);
- it cannot do anything the rules could not (masks, and the engine's nest guard);
- features carry only what the Observation carries, egocentric and bounded;
- a network policy is pure, batch = single, reproducible, and runs without PyTorch;
- PyTorch's mirror of the network is the same function.
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from antkingdom.behavior.decision import Action, Decision, Observation
from antkingdom.behavior.policy import RuleBasedPolicy
from antkingdom.config import load_config
from antkingdom.core.engine import Simulation
from antkingdom.entities.ant import Task
from antkingdom.learning import (
    FEATURE_NAMES,
    N_FEATURES,
    N_OPTIONS,
    FeatureEncoder,
    NetworkPolicy,
    Option,
    OptionSet,
    RulesThroughOptions,
    Weights,
    best_options,
    init_weights,
    load_weights,
    save_weights,
    scores,
)
from antkingdom.learning.network import _metadata
from helpers import make_config

E1_SMALL = {"pheromone": {"enabled": True}, "signals": {"enabled": True}}


def _small(seed: int = 42, **sections: dict) -> object:
    return make_config(seed=seed, **{**E1_SMALL, **sections})


class Recorder:
    """Wraps a policy and keeps every observation it was asked about."""

    def __init__(self, inner: object) -> None:
        self.inner = inner
        self.seen: list[Observation] = []

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        self.seen.append(obs)
        return self.inner.decide(obs, explain)  # type: ignore[attr-defined]


def _observations(cfg: object, ticks: int = 300) -> list[Observation]:
    rec = Recorder(RuleBasedPolicy(cfg.colony, cfg.pheromone, cfg.roles, cfg.danger))  # type: ignore[attr-defined]
    Simulation(cfg, policy=rec).run(ticks)  # type: ignore[arg-type]
    return rec.seen


# ============================================================== options


def _same(a: Decision, b: Decision) -> bool:
    return replace(a, reasons=()) == replace(b, reasons=())


@pytest.mark.parametrize("seed", [42, 3, 7])
@pytest.mark.parametrize("talk", [True, False])
def test_every_rule_decision_is_one_legal_option_compiled_back_exactly(
    seed: int, talk: bool
) -> None:
    cfg = make_config(seed=seed, pheromone={"enabled": talk}, signals={"enabled": talk})
    options = OptionSet(cfg)
    rules = RuleBasedPolicy(cfg.colony, cfg.pheromone, cfg.roles, cfg.danger)
    seen = _observations(cfg, 400)
    used: set[Option] = set()
    for obs in seen:
        decision = rules.decide(obs)
        option = options.label(obs, decision)
        used.add(option)
        assert options.legal(obs)[option], (option, obs)
        rebuilt = options.compile(obs, option)
        if option is Option.DEPOSIT:  # the rules' RESTING plan is the next tick's choice
            assert decision.task in (Task.RESTING, Task.EXPLORING)
            decision = replace(decision, task=Task.EXPLORING)
        assert _same(rebuilt, decision), (obs, decision, rebuilt)
    assert {Option.EXPLORE, Option.TO_FOOD, Option.COLLECT, Option.GO_HOME} <= used
    assert Option.DEPOSIT in used


@pytest.mark.parametrize("seed", [42, 3, 11])
def test_rules_through_options_reproduce_the_rule_run_small(seed: int) -> None:
    cfg = _small(seed)
    plain, routed = Simulation(cfg), Simulation(cfg, policy=RulesThroughOptions(cfg))
    for _ in range(4):
        plain.run(150)
        routed.run(150)
        assert routed.state_hash() == plain.state_hash()


@pytest.mark.parametrize("path", ["configs/evolved.toml", "configs/default.toml"])
def test_rules_through_options_reproduce_the_baseline_at_full_size(path: str) -> None:
    """The actual comparison setting: world E1, 200 ants, 1,200 ticks."""
    cfg = load_config(path)
    plain, routed = Simulation(cfg), Simulation(cfg, policy=RulesThroughOptions(cfg))
    plain.run(1200)
    routed.run(1200)
    assert routed.state_hash() == plain.state_hash()
    assert routed.colony.collected_total == plain.colony.collected_total > 0


def _physical_state(sim: Simulation) -> tuple:
    """Everything that decides the future except each ant's task label."""
    ants = tuple(
        (a.id, a.x, a.y, a.energy, a.health, a.carrying, a.memory, a.alive, a.trail_cooldown)
        for a in sim.colony.workers
    )
    world = sim.world
    return (
        ants,
        sim.colony.collected_total,
        world.food.tobytes(),
        world.trail.tobytes(),
        sim.rng.get_state()["state"]["state"],
    )


@pytest.mark.parametrize(
    ("path", "overrides"),
    [
        ("configs/evolved.toml", {}),
        ("configs/default.toml", {"colony": {"pathfinding": "greedy"}}),
        ("configs/evolved.toml", {"colony": {"carry_capacity": 3}}),
    ],
)
def test_rules_through_options_match_the_rules_at_every_tick(path: str, overrides: dict) -> None:
    """Review M1: the final hash is not enough. Every tick, the physical state is
    identical; the only difference allowed is the task label of an ant that just
    deposited with low energy (RESTING under the rules, EXPLORING via options),
    and it heals on the next tick."""
    cfg = load_config(path)
    data = cfg.model_dump()
    for section, values in overrides.items():
        data[section].update(values)
    cfg = type(cfg).model_validate(data)
    cfg = cfg.model_copy(update={"seed": 7})
    plain, routed = Simulation(cfg), Simulation(cfg, policy=RulesThroughOptions(cfg))
    labels_differ = 0
    for _ in range(1200):
        plain.step()
        routed.step()
        assert _physical_state(routed) == _physical_state(plain), plain.tick
        for a, b in zip(plain.colony.workers, routed.colony.workers, strict=True):
            if a.task is not b.task:
                labels_differ += 1
                assert (a.task, b.task) == (Task.RESTING, Task.EXPLORING), plain.tick
    assert routed.state_hash() == plain.state_hash()
    assert labels_differ > 0  # the known difference really is exercised


def test_label_uses_the_task_when_memory_equals_home() -> None:
    """Review L1: rule 9 towards a memory on the home cell is TO_MEMORY, not GO_HOME."""
    cfg = _small()
    obs = next(o for o in _observations(cfg) if not o.at_nest and o.carrying == 0)
    obs = replace(obs, memory=obs.home, visible_food=None, inbox=())
    rule = Decision(Action.MOVE_TO, Task.GOING_TO_FOOD, goal=obs.home)
    assert OptionSet.label(obs, rule) is Option.TO_MEMORY
    home = Decision(Action.MOVE_TO, Task.RETURNING, goal=obs.home)
    assert OptionSet.label(obs, home) is Option.GO_HOME


def test_tip_mask_follows_the_heeded_tip_and_collect_respects_capacity() -> None:
    cfg = _small(colony={"carry_capacity": 3})
    options = OptionSet(cfg)
    seen = _observations(cfg, 600)
    assert any(o.inbox for o in seen)
    for obs in seen:
        legal = options.legal(obs)
        assert legal[Option.TO_TIP] == (options.tip(obs) is not None)
        assert legal[Option.COLLECT] == (obs.food_here > 0 and obs.carrying < 3)
    assert any(options.legal(o)[Option.TO_TIP] for o in seen)


def test_explore_and_rest_are_the_only_options_at_rest_on_the_nest() -> None:
    cfg = _small()
    options = OptionSet(cfg)
    obs = next(o for o in _observations(cfg) if o.at_nest and o.carrying == 0)
    tired = replace(obs, energy_ratio=0.5)
    legal = options.legal(tired)
    assert legal[Option.EXPLORE] and legal[Option.REST]
    assert not legal[Option.GO_HOME] and not legal[Option.DEPOSIT]


def test_resting_with_a_full_tank_is_not_an_option() -> None:
    """ADR 0025 rev 1: a no-op that a greedy brain would repeat forever."""
    cfg = _small()
    options = OptionSet(cfg)
    obs = next(o for o in _observations(cfg) if o.at_nest and o.carrying == 0)
    full = replace(obs, energy_ratio=1.0)
    assert not options.legal(full)[Option.REST]
    assert options.legal(replace(full, energy_ratio=0.999))[Option.REST]


def test_masks_forbid_resting_and_depositing_in_the_field() -> None:
    cfg = _small()
    options = OptionSet(cfg)
    field = [o for o in _observations(cfg) if not o.at_nest]
    assert field
    for obs in field:
        legal = options.legal(obs)
        assert legal[Option.EXPLORE]
        assert not legal[Option.REST] and not legal[Option.DEPOSIT]
        assert legal[Option.GO_HOME]
    carrying = next(o for o in field if o.carrying > 0)
    with pytest.raises(ValueError, match="not legal"):
        options.compile(carrying, Option.DEPOSIT)


def test_masks_match_what_the_observation_offers() -> None:
    cfg = _small()
    options = OptionSet(cfg)
    for obs in _observations(cfg):
        legal = options.legal(obs)
        here = (obs.x, obs.y)
        assert legal[Option.TO_FOOD] == (obs.visible_food not in (None, here))
        assert legal[Option.TO_MEMORY] == (obs.memory not in (None, here))
        assert legal[Option.FOLLOW_TRAIL] == (obs.trail_step is not None)
        assert legal[Option.COLLECT] == (obs.food_here > 0 and obs.carrying < 1)


@pytest.mark.parametrize(
    "sections",
    [
        {"danger": {"enabled": True}},
        {"queen": {"enabled": True}},
        {"roles": {"scout_ratio": 0.1}},
        {"roles": {"soldier_ratio": 0.1}},
    ],
)
def test_option_set_refuses_worlds_beyond_e1(sections: dict) -> None:
    with pytest.raises(ValueError, match="world E1"):
        OptionSet(_small(**sections))


# ============================================================ the engine


class _Always:
    def __init__(self, action: Action) -> None:
        self.action = action

    def decide(self, obs: Observation, explain: bool = False) -> Decision:
        if obs.at_nest:
            return Decision(Action.MOVE_TO, Task.EXPLORING, goal=(obs.x + 3, obs.y))
        return Decision(self.action, Task.EXPLORING)


@pytest.mark.parametrize("action", [Action.REST, Action.DEPOSIT])
def test_engine_refuses_rest_and_deposit_off_the_nest(action: Action) -> None:
    sim = Simulation(_small(), policy=_Always(action))
    with pytest.raises(ValueError, match="off the nest"):
        sim.run(20)


# ============================================================== features


def test_feature_names_are_unique_and_match_the_vector() -> None:
    assert len(set(FEATURE_NAMES)) == len(FEATURE_NAMES) == N_FEATURES
    cfg = _small()
    vector = FeatureEncoder(cfg).encode(_observations(cfg, 5)[0])
    assert vector.shape == (N_FEATURES,) and vector.dtype == np.float64


def test_features_are_finite_and_bounded_along_a_run() -> None:
    cfg = _small()
    seen = _observations(cfg, 900)  # long enough for ants to tire and rest
    x = FeatureEncoder(cfg).encode_batch(seen)
    assert np.isfinite(x).all()
    assert x.min() >= -1.0 and x.max() <= 1.0
    # every feature is used at least once (none stuck at zero over a whole run)
    assert (np.abs(x).max(axis=0) > 0).all(), [
        n for n, v in zip(FEATURE_NAMES, np.abs(x).max(axis=0), strict=True) if v == 0
    ]


def test_features_are_egocentric() -> None:
    """Moving the ant and everything it knows by the same offset changes nothing."""
    cfg = _small()
    enc = FeatureEncoder(cfg)

    def shift(cell: tuple[int, int] | None) -> tuple[int, int] | None:
        return None if cell is None else (cell[0] + 2, cell[1] - 1)

    for obs in _observations(cfg)[::37]:
        moved = replace(
            obs,
            x=obs.x + 2,
            y=obs.y - 1,
            home=shift(obs.home),
            memory=shift(obs.memory),
            visible_food=shift(obs.visible_food),
            trail_step=shift(obs.trail_step),
            inbox=tuple(replace(m, payload=shift(m.payload)) for m in obs.inbox),
        )
        assert np.array_equal(enc.encode(moved), enc.encode(obs))


def test_batch_encoding_equals_one_by_one() -> None:
    cfg = _small()
    enc = FeatureEncoder(cfg)
    seen = _observations(cfg, 50)
    assert np.array_equal(enc.encode_batch(seen), np.stack([enc.encode(o) for o in seen]))


# =============================================================== network


def test_init_is_reproducible_and_starts_near_uniform() -> None:
    a, b, c = init_weights(seed=1), init_weights(seed=1), init_weights(seed=2)
    assert a.digest() == b.digest() != c.digest()
    assert a.sizes == (N_FEATURES, 64, 64, N_OPTIONS)
    x = FeatureEncoder(_small()).encode_batch(_observations(_small(), 30))
    assert np.abs(scores(a, x)).max() < 0.1  # every option scored about the same


def test_greedy_choice_never_picks_an_illegal_option() -> None:
    w = init_weights(seed=3)
    gen = np.random.default_rng(0)
    x = gen.uniform(-1, 1, (500, N_FEATURES))
    legal = gen.random((500, N_OPTIONS)) < 0.3
    legal[:, Option.EXPLORE] = True
    chosen = best_options(w, x, legal)
    assert legal[np.arange(500), chosen].all()


def test_a_row_scores_the_same_in_any_batch() -> None:
    """Review M2: an ant's scores must not depend on how many ants are alive."""
    w = init_weights(seed=13)
    x = np.random.default_rng(1).uniform(-1, 1, (200, N_FEATURES))
    full = scores(w, x)
    assert np.array_equal(full, np.concatenate([scores(w, x[i : i + 1]) for i in range(200)]))
    assert np.array_equal(full, np.concatenate([scores(w, x[:37]), scores(w, x[37:])]))


def test_weights_are_frozen_copies_and_must_be_finite() -> None:
    w = init_weights(hidden=(8,), seed=14)
    source = np.array(w.matrices[0])
    built = Weights((source, w.matrices[1]), w.biases)
    source[0, 0] = 99.0
    assert built.matrices[0][0, 0] != 99.0
    with pytest.raises(ValueError, match="read-only"):
        built.matrices[0][0, 0] = 1.0
    bad = np.array(w.matrices[0])
    bad[0, 0] = np.nan
    with pytest.raises(ValueError, match="finite"):
        Weights((bad, w.matrices[1]), w.biases)


def test_loading_a_file_that_is_not_a_brain_is_a_value_error(tmp_path: Path) -> None:
    np.savez(tmp_path / "x.npz", a=np.zeros(3))
    with pytest.raises(ValueError, match="not a brain"):
        load_weights(tmp_path / "x.npz")


def test_weights_round_trip_through_a_file_exactly(tmp_path: Path) -> None:
    w = init_weights(hidden=(16,), seed=4)
    digest = save_weights(w, tmp_path / "brain.npz")
    back = load_weights(tmp_path / "brain.npz")
    assert back.digest() == digest == w.digest()
    for m, n in zip(w.matrices, back.matrices, strict=True):
        assert np.array_equal(m, n)


def test_digest_changes_when_one_weight_changes() -> None:
    w = init_weights(seed=5)
    nudged = w.matrices[0].copy()
    nudged[0, 0] += 1e-12
    assert Weights((nudged, *w.matrices[1:]), w.biases).digest() != w.digest()


def test_loading_refuses_a_different_feature_list(tmp_path: Path) -> None:
    w = init_weights(hidden=(8,), seed=6)
    meta = _metadata(w.sizes).replace('"feature_version": 1', '"feature_version": 0')
    np.savez(
        tmp_path / "old.npz",
        W0=w.matrices[0],
        W1=w.matrices[1],
        b0=w.biases[0],
        b1=w.biases[1],
        metadata=np.array(meta),
    )
    with pytest.raises(ValueError, match="feature_version"):
        load_weights(tmp_path / "old.npz")


def test_weights_must_map_features_to_options() -> None:
    with pytest.raises(ValueError, match="features"):
        Weights((np.zeros((3, N_OPTIONS)),), (np.zeros(N_OPTIONS),))
    with pytest.raises(ValueError, match="does not fit"):
        Weights((np.zeros((N_FEATURES, N_OPTIONS)),), (np.zeros(2),))


# ======================================================== network policy


def test_network_policy_is_pure_and_batch_equals_single() -> None:
    cfg = _small()
    policy = NetworkPolicy(cfg, init_weights(seed=7))
    seen = _observations(cfg, 60)
    batch = policy.decide_batch(seen)
    assert batch == [policy.decide(o) for o in seen] == policy.decide_batch(seen)


def test_random_network_runs_an_episode_with_invariants_on() -> None:
    cfg = _small()
    assert cfg.engine.check_invariants
    sim = Simulation(cfg, policy=NetworkPolicy(cfg, init_weights(seed=8)))
    assert sim.run(400) == 400


def test_network_runs_are_reproducible_and_explaining_changes_nothing() -> None:
    from antkingdom.core.protocols import ListEventSink

    cfg = _small()
    w = init_weights(seed=9)
    a = Simulation(cfg, policy=NetworkPolicy(cfg, w))
    events = ListEventSink()
    b = Simulation(cfg, policy=NetworkPolicy(cfg, w), events=events, explain_ants=[0, 5])
    a.run(300)
    b.run(300)
    assert a.state_hash() == b.state_hash()
    explained = [e for e in events.events if e[1] == "DECISION"]
    assert explained and explained[0][2]["reasons"][0].startswith("greedy: chose")


def test_sampling_brain_is_reproducible_by_its_seed_and_never_illegal() -> None:
    cfg = _small()
    w = init_weights(seed=21)
    runs = [Simulation(cfg, policy=NetworkPolicy(cfg, w, sample_seed=s)) for s in (5, 5, 6)]
    for sim in runs:
        sim.run(300)  # invariants are on; compile() refuses illegal options
    assert runs[0].state_hash() == runs[1].state_hash() != runs[2].state_hash()
    assert NetworkPolicy(cfg, w, sample_seed=5).sampling
    assert not NetworkPolicy(cfg, w).sampling


def test_the_evaluated_brain_samples_exactly_like_the_trained_one() -> None:
    """Same weights, seed and map: the training sampler and the brain make the same run."""
    from antkingdom.learning.rollout import SamplingPolicy

    cfg = _small()
    w = init_weights(seed=22)
    trained = Simulation(cfg, policy=SamplingPolicy(cfg, w, seed=9))
    brain = Simulation(cfg, policy=NetworkPolicy(cfg, w, sample_seed=9))
    trained.run(250)
    brain.run(250)
    assert trained.state_hash() == brain.state_hash()


def test_explaining_a_sampling_brain_changes_nothing_and_logs_the_applied_choice() -> None:
    from antkingdom.core.protocols import ListEventSink

    cfg = _small()
    w = init_weights(seed=23)
    plain = Simulation(cfg, policy=NetworkPolicy(cfg, w, sample_seed=4))
    events = ListEventSink()
    watched = Simulation(
        cfg, policy=NetworkPolicy(cfg, w, sample_seed=4), events=events, explain_ants=[0, 3, 7]
    )
    plain.run(200)
    watched.run(200)
    assert plain.state_hash() == watched.state_hash()
    logged = [e[2] for e in events.events if e[1] == "DECISION"]
    ants = {entry["ant"] for entry in logged}
    assert ants and ants <= {0, 3, 7} and len(logged) == 200 * len(ants)
    assert all(entry["reasons"][0].startswith("sampled: chose") for entry in logged)
    # the option named in the log is the one applied: its action matches (review L5)
    action_of = {
        "EXPLORE": "EXPLORE",
        "TO_FOOD": "MOVE_TO",
        "TO_MEMORY": "MOVE_TO",
        "TO_TIP": "MOVE_TO",
        "FOLLOW_TRAIL": "FOLLOW_TRAIL",
        "COLLECT": "COLLECT",
        "GO_HOME": "MOVE_TO",
        "DEPOSIT": "DEPOSIT",
        "REST": "REST",
    }
    for entry in logged:
        named = entry["reasons"][0].split("chose ")[1].split(";")[0]
        assert action_of[named] == entry["action"]


def test_the_logged_decision_is_the_applied_one() -> None:
    """The explained ant's log entry comes from a separate one-row pass; it must name
    exactly the decision the batch applied (review M2a)."""
    cfg = _small()
    policy = NetworkPolicy(cfg, init_weights(seed=15))
    seen = _observations(cfg, 300)
    batch = policy.decide_batch(seen)
    for obs, applied in zip(seen, batch, strict=True):
        logged = policy.decide(obs, explain=True)
        assert replace(logged, reasons=()) == applied


def test_different_weights_behave_differently() -> None:
    """The brain is really in charge: other weights, another run."""
    cfg = _small()
    runs = [Simulation(cfg, policy=NetworkPolicy(cfg, init_weights(seed=s))) for s in (1, 2)]
    for sim in runs:
        sim.run(200)
    assert runs[0].state_hash() != runs[1].state_hash()


def test_greedy_choice_ignores_the_scale_of_the_scores() -> None:
    """Only the order of the scores matters when acting greedily."""
    cfg = _small()
    w = init_weights(seed=1)
    loud = Weights((*w.matrices[:-1], w.matrices[-1] * 1000.0), w.biases)
    runs = [Simulation(cfg, policy=NetworkPolicy(cfg, x)) for x in (w, loud)]
    for sim in runs:
        sim.run(200)
    assert runs[0].state_hash() == runs[1].state_hash()


def test_a_trained_brain_runs_without_pytorch(tmp_path: Path) -> None:
    """Evaluation and the viewer must not need the optional `rl` extra."""
    save_weights(init_weights(hidden=(8,), seed=10), tmp_path / "b.npz")
    code = (
        "import sys; sys.modules['torch'] = None\n"
        "sys.path.insert(0, 'tests')\n"
        "from helpers import make_config\n"
        "from antkingdom.core.engine import Simulation\n"
        "from antkingdom.learning import NetworkPolicy, load_weights\n"
        "cfg = make_config(pheromone={'enabled': True}, signals={'enabled': True})\n"
        f"w = load_weights(r'{tmp_path / 'b.npz'}')\n"
        "print(Simulation(cfg, policy=NetworkPolicy(cfg, w)).run(50))\n"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=False)
    assert out.returncode == 0, out.stderr
    assert out.stdout.strip() == "50"


# ================================================================= torch


def test_torch_mirror_is_the_same_function() -> None:
    pytest.importorskip("torch")
    import torch

    from antkingdom.learning.torch_net import from_weights, make_deterministic, to_weights

    make_deterministic(0)
    w = init_weights(seed=11)
    model = from_weights(w)
    x = FeatureEncoder(_small()).encode_batch(_observations(_small(), 40))
    with torch.no_grad():
        theirs = model(torch.from_numpy(x)).numpy()
    assert np.allclose(theirs, scores(w, x), rtol=0, atol=1e-12)
    back = to_weights(model)
    assert back.digest() == w.digest()


def test_torch_gradients_flow_and_change_the_numpy_weights() -> None:
    pytest.importorskip("torch")
    import torch

    from antkingdom.learning.torch_net import from_weights, make_deterministic, to_weights

    make_deterministic(0)
    w = init_weights(hidden=(16,), seed=12)
    model = from_weights(w)
    x = torch.from_numpy(np.ones((4, N_FEATURES)))
    loss = model(x)[:, Option.COLLECT].sum()
    loss.backward()
    with torch.no_grad():
        for p in model.parameters():
            p += 0.1 * p.grad  # one step uphill on COLLECT's score
    after = to_weights(model)
    assert after.digest() != w.digest()
    one = np.ones((1, N_FEATURES))
    assert scores(after, one)[0, Option.COLLECT] > scores(w, one)[0, Option.COLLECT]


# ================================================================== CLI


def test_headless_runs_a_brain_and_records_it(tmp_path: Path) -> None:
    """`antkingdom headless --brain` uses the learned brain, reproducibly by its seed."""
    from antkingdom.cli import main

    save_weights(init_weights(seed=50), tmp_path / "b.npz")
    runs = []
    for name, extra in (("a", []), ("b", []), ("c", ["--brain-seed", "9"]), ("rules", None)):
        brain = [] if extra is None else ["--brain", str(tmp_path / "b.npz"), *extra]
        out = tmp_path / name
        args = ["headless", "--config", "configs/evolved.toml", "--ticks", "60", "--out", str(out)]
        assert main([*args, *brain]) == 0
        runs.append(json.loads((out / "summary.json").read_text(encoding="utf-8")))
    a, b, c, rules = runs
    assert a["state_hash"] == b["state_hash"] != c["state_hash"]
    assert a["brain_seed"] == 1_000_042 and c["brain_seed"] == 9  # evolved.toml has seed 42
    assert rules["brain"] is None and rules["state_hash"] != a["state_hash"]


def test_a_brain_cannot_resume_from_a_snapshot(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    from antkingdom.cli import main

    save_weights(init_weights(seed=51), tmp_path / "b.npz")
    for command in ("headless", "run"):
        assert main([command, "--load", "x.json", "--brain", str(tmp_path / "b.npz")]) == 1
        assert "--brain cannot be combined with --load" in capsys.readouterr().err
