"""Phase 4, M4.2: the training machinery (ADR 0026).

Rollouts (NumPy), PPO and imitation (PyTorch), and the evaluator. The learning
tests check *direction* and *determinism*, not reaching a score: that is what
the step-1 and step-2 scripts are for.
"""

from __future__ import annotations

import numpy as np
import pytest

from antkingdom.core.engine import Simulation
from antkingdom.evolution.fitness import TEST_SEEDS as P3_TEST
from antkingdom.evolution.fitness import TRAIN_SEEDS as P3_TRAIN
from antkingdom.evolution.fitness import VALIDATION_SEEDS as P3_VALID
from antkingdom.evolution.fitness import run_episode
from antkingdom.learning import N_FEATURES, N_OPTIONS, Option, init_weights
from antkingdom.learning.evaluate import Pool
from antkingdom.learning.imitation import Labelled, collect
from antkingdom.learning.network import Weights, best_options, masked, scores
from antkingdom.learning.rollout import Rollout, SamplingPolicy, run_rollout, softmax_rows
from antkingdom.learning.seeds import (
    RL_TEST_SEEDS,
    RL_TRAIN_SEEDS,
    RL_VALIDATION_SEEDS,
    check_seeds,
    refuse_test_seeds,
    rl_seed_set,
)
from helpers import make_config

E1 = {"pheromone": {"enabled": True}, "signals": {"enabled": True}}


def _small(seed: int = 42, **sections: dict) -> object:
    return make_config(seed=seed, **{**E1, **sections})


# ================================================================ seeds


def test_phase4_seeds_are_disjoint_and_avoid_everything_used_before() -> None:
    sets = [set(RL_TRAIN_SEEDS), set(RL_VALIDATION_SEEDS), set(RL_TEST_SEEDS)]
    assert not (sets[0] & sets[1]) and not (sets[0] & sets[2]) and not (sets[1] & sets[2])
    used_before = set(range(1, 11)) | set(range(101, 132))
    # Phase 3 used the first 10 / 10 / 30 maps of its own sets (ADR 0021, 0023).
    used_before |= set(P3_TRAIN[:10]) | set(P3_VALID[:10]) | set(P3_TEST[:30])
    assert not (used_before & (sets[0] | sets[1] | sets[2]))


def test_test_seeds_are_locked_and_other_seeds_refused() -> None:
    with pytest.raises(PermissionError):
        check_seeds([211, 431])
    check_seeds([431], unlock_test=True)
    with pytest.raises(ValueError):
        rl_seed_set(205)  # a Phase 3 training seed
    with pytest.raises(PermissionError), Pool(1) as pool:
        pool.episodes(_small(), None, [432], 10)


def test_the_test_lock_holds_even_with_checks_off_and_in_training_paths() -> None:
    """Review M2: `check=False` (the toy world) must not open the test maps."""
    with pytest.raises(PermissionError), Pool(1, check=False) as pool:
        pool.episodes(_small(), None, [433], 10)
    with pytest.raises(PermissionError), Pool(1, check=False) as pool:
        pool.rollouts(_small(), init_weights(seed=0), [433], [1], 10)
    with pytest.raises(PermissionError):
        run_rollout(_small(seed=450), init_weights(seed=0), 10, sample_seed=1)
    with pytest.raises(PermissionError):
        collect(_small(seed=450), 10)
    refuse_test_seeds([1001, 2001, 211])  # toy and training seeds pass


# ============================================================== sampling


def test_softmax_gives_masked_options_exactly_zero() -> None:
    logits = np.array([[0.0, 1.0, 2.0], [5.0, 5.0, 5.0]])
    legal = np.array([[True, False, True], [False, False, True]])
    p = softmax_rows(masked(logits, legal))
    assert p[0, 1] == 0.0 and p[1, 0] == p[1, 1] == 0.0 and p[1, 2] == 1.0
    assert np.allclose(p.sum(axis=1), 1.0)


def _observations(cfg: object, ticks: int) -> list:
    from antkingdom.behavior.policy import RuleBasedPolicy

    seen: list = []

    class Rec:
        def __init__(self) -> None:
            self.rules = RuleBasedPolicy(cfg.colony, cfg.pheromone, cfg.roles, cfg.danger)  # type: ignore[attr-defined]

        def decide(self, obs, explain=False):
            seen.append(obs)
            return self.rules.decide(obs, explain)

    Simulation(cfg, policy=Rec()).run(ticks)  # type: ignore[arg-type]
    return seen


def test_sampling_follows_the_network_probabilities_and_never_picks_illegal() -> None:
    cfg = _small()
    obs = _observations(cfg, 30)
    w = init_weights(seed=1)
    loud = Weights((*w.matrices[:-1], w.matrices[-1] * 300.0), w.biases)  # sharpen
    policy = SamplingPolicy(cfg, loud, seed=3)
    one = obs[5]
    counts = np.zeros(N_OPTIONS)
    for _ in range(4000):
        policy.decide_batch([one])
        counts[policy.records[-1][3][0]] += 1
    legal = policy.options.legal(one)
    expected = softmax_rows(masked(scores(loud, policy.encoder.encode(one)[None]), legal[None]))[0]
    assert counts[~legal].sum() == 0
    assert np.abs(counts / 4000 - expected).max() < 0.03


def test_sampling_is_reproducible_by_its_own_seed() -> None:
    cfg = _small()
    w = init_weights(seed=2)
    a = run_rollout(cfg, w, 200, sample_seed=7)
    b = run_rollout(cfg, w, 200, sample_seed=7)
    c = run_rollout(cfg, w, 200, sample_seed=8)
    assert np.array_equal(a.option, b.option) and np.array_equal(a.features, b.features)
    assert not np.array_equal(a.option, c.option)


# =============================================================== rollouts


def test_rollout_is_grouped_by_ant_in_time_order() -> None:
    cfg = _small()
    r = run_rollout(cfg, init_weights(seed=3), 300, sample_seed=1)
    assert len(r) == 300 * cfg.colony.initial_workers  # nobody dies in 300 ticks
    assert (np.diff(r.ant) >= 0).all()
    same = r.ant[1:] == r.ant[:-1]
    assert (np.diff(r.tick)[same] == 1).all()
    assert r.end.sum() == cfg.colony.initial_workers
    assert (r.boot_index[r.end] >= 0).all() and not r.dead.any()
    assert r.boot_features.shape == (cfg.colony.initial_workers, N_FEATURES)


@pytest.mark.parametrize("reward", ["ant", "colony"])
def test_rewards_add_up_to_the_food_collected(reward: str) -> None:
    cfg = _small()
    r = run_rollout(cfg, init_weights(seed=4), 600, sample_seed=2, reward=reward)
    assert r.food_collected > 0
    assert r.reward.sum() == pytest.approx(r.food_collected)
    if reward == "ant":
        assert set(np.unique(r.reward)) <= {0.0, 1.0}
        assert (r.option[r.reward > 0] == Option.DEPOSIT).all()


def test_ants_that_die_end_as_terminal() -> None:
    # A tiny tank: an ant that never rests dies within the episode.
    cfg = _small(colony={"energy_max": 10.0, "energy_per_move": 1.0, "starvation_damage": 50.0})
    r = run_rollout(cfg, init_weights(seed=5), 200, sample_seed=3)
    assert r.dead.any() and r.alive < cfg.colony.initial_workers
    assert (r.boot_index[r.dead] == -1).all()
    assert r.dead.sum() + r.alive == cfg.colony.initial_workers


# =================================================================== PPO

torch = pytest.importorskip("torch")
from antkingdom.learning.torch_imitation import (  # noqa: E402
    ImitationSettings,
    agreement,
    fit,
)
from antkingdom.learning.torch_ppo import (  # noqa: E402
    PPOSettings,
    PPOTrainer,
    gae,
    masked_log_probs,
)


def test_gae_matches_a_hand_computation() -> None:
    r = np.array([1.0, 0.0, 2.0, 0.5])
    v = np.array([0.5, 0.4, 0.3, 0.2])
    end = np.array([False, True, False, True])
    end_value = np.array([0.0, 0.0, 0.0, 1.0])  # first trajectory died, second was cut off
    g, lam = 0.9, 0.5
    d1 = 0.0 + g * 0.0 - 0.4
    d0 = 1.0 + g * 0.4 - 0.5
    d3 = 0.5 + g * 1.0 - 0.2
    d2 = 2.0 + g * 0.2 - 0.3
    expected = [d0 + g * lam * d1, d1, d2 + g * lam * d3, d3]
    assert np.allclose(gae(r, v, end, end_value, g, lam), expected)


def test_gae_with_lambda_one_is_return_minus_value() -> None:
    r = np.array([1.0, 2.0, 3.0])
    v = np.array([0.1, 0.2, 0.3])
    end = np.array([False, False, True])
    adv = gae(r, v, end, np.zeros(3), 0.5, 1.0)
    returns = np.array([1 + 0.5 * 2 + 0.25 * 3, 2 + 0.5 * 3, 3.0])
    assert np.allclose(adv, returns - v)


def test_masked_log_probs_are_zero_probability_and_finite_entropy() -> None:
    logits = torch.zeros((2, N_OPTIONS), dtype=torch.float64)
    legal = torch.zeros((2, N_OPTIONS), dtype=torch.bool)
    legal[:, 0] = True
    legal[1, 3] = True
    lp = masked_log_probs(logits, legal)
    p = lp.exp()
    assert float(p[0, 0]) == 1.0 and float(p[0, 1:].sum()) == 0.0
    entropy = -(p * lp).sum(dim=1)
    assert torch.isfinite(entropy).all() and float(entropy[1]) == pytest.approx(np.log(2))


def _bandit(n: int, gen: np.random.Generator, weights: Weights) -> Rollout:
    """One-step episodes: reward 1 for COLLECT, 0 otherwise.

    Options are sampled from the *current* policy with their true log-probabilities,
    as a real rollout does. (Claiming a stale behaviour policy makes PPO's clip stop
    the update once the policy has moved: the first version of this test did that.)
    """
    features = gen.uniform(-1, 1, (n, N_FEATURES))
    legal = np.ones((n, N_OPTIONS), bool)
    probs = softmax_rows(masked(scores(weights, features), legal))
    cumulative = np.cumsum(probs, axis=1)
    option = (cumulative > gen.random(n)[:, None] * cumulative[:, -1:]).argmax(axis=1)
    return Rollout(
        seed=0,
        sample_seed=0,
        ant=np.arange(n),
        tick=np.zeros(n, np.int64),
        features=features,
        legal=legal,
        option=option,
        logp=np.log(probs[np.arange(n), option]),
        reward=(option == Option.COLLECT).astype(float),
        end=np.ones(n, bool),
        dead=np.ones(n, bool),
        boot_index=np.full(n, -1),
        boot_features=np.zeros((0, N_FEATURES)),
        food_collected=0,
        alive=0,
    )


def test_ppo_makes_the_rewarded_option_more_likely() -> None:
    gen = np.random.default_rng(0)
    trainer = PPOTrainer(init_weights(seed=6), PPOSettings(epochs=4, minibatch=512))
    probe = gen.uniform(-1, 1, (200, N_FEATURES))
    legal = np.ones((200, N_OPTIONS), bool)
    before = softmax_rows(masked(scores(trainer.weights(), probe), legal))[:, Option.COLLECT]
    for _ in range(15):
        stats = trainer.update([_bandit(2000, gen, trainer.weights())])
    after = softmax_rows(masked(scores(trainer.weights(), probe), legal))[:, Option.COLLECT]
    assert before.mean() == pytest.approx(1 / N_OPTIONS, abs=0.01)  # starts near uniform
    assert after.mean() > 0.4
    assert np.isfinite(list(stats.values())).all()


def test_ppo_updates_are_reproducible() -> None:
    def run() -> str:
        gen = np.random.default_rng(1)
        t = PPOTrainer(init_weights(seed=7), PPOSettings(seed=3, minibatch=256))
        for _ in range(2):
            t.update([_bandit(600, gen, t.weights())])
        return t.weights().digest()

    assert run() == run()


def test_ppo_learns_from_a_real_rollout_without_errors() -> None:
    cfg = _small()
    trainer = PPOTrainer(init_weights(seed=8), PPOSettings(minibatch=1024, epochs=1))
    r = run_rollout(cfg, trainer.weights(), 300, sample_seed=4)
    stats = trainer.update([r])
    assert stats["transitions"] == len(r)
    assert trainer.weights().digest() != init_weights(seed=8).digest()


# ============================================================= imitation


def test_cloning_data_labels_are_legal_and_match_the_rules() -> None:
    cfg = _small()
    data = collect(cfg, 200, every=5)
    assert len(data) == 40 * cfg.colony.initial_workers
    assert data.legal[np.arange(len(data)), data.label].all()
    assert np.array_equal(data.label, data.driver_choice)  # the rules drove


def test_dagger_data_records_what_the_network_did() -> None:
    cfg = _small()
    w = init_weights(seed=9)
    data = collect(cfg, 100, driver=w, every=10)
    assert np.array_equal(data.driver_choice, best_options(w, data.features, data.legal))


def test_fitting_raises_agreement_with_the_rules() -> None:
    cfg = _small()
    data = collect(cfg, 400, every=2)
    w0 = init_weights(seed=10)
    w1 = fit(w0, data, ImitationSettings(epochs=5, minibatch=512))
    assert agreement(w1, data) > agreement(w0, data) + 0.2
    assert agreement(w1, data) > 0.8


def test_labelled_concat_keeps_everything() -> None:
    cfg = _small()
    a, b = collect(cfg, 20, every=10), collect(_small(seed=3), 20, every=10)
    both = Labelled.concat([a, b])
    assert len(both) == len(a) + len(b)


# ============================================================= evaluator


def test_pool_scores_a_brain_by_sampling_with_a_fixed_seed_per_map() -> None:
    from antkingdom.learning.evaluate import eval_sample_seed
    from antkingdom.learning.policy import NetworkPolicy

    base = _small()
    w = init_weights(seed=12)
    with Pool(1) as pool:
        sampled = pool.episodes(base, w, [213], 150)[0]
        greedy = pool.episodes(base, w, [213], 150, greedy=True)[0]
        again = pool.episodes(base, w, [213], 150, repeat=1)[0]
    cfg = base.model_copy(update={"seed": 213})
    direct = run_episode(cfg, 150, policy=NetworkPolicy(cfg, w, eval_sample_seed(213)))
    assert sampled.state_hash == direct.state_hash
    assert sampled.state_hash != greedy.state_hash
    assert again.state_hash != sampled.state_hash  # another repeat, another stream


def test_pool_scores_the_rules_like_run_episode_and_parallel_equals_serial() -> None:
    base = _small()
    seeds = [211, 212]
    expected = [run_episode(base.model_copy(update={"seed": s}), 200) for s in seeds]
    with Pool(1) as pool:
        serial = pool.episodes(base, None, seeds, 200)
    w = init_weights(seed=11)
    with Pool(2) as pool:
        parallel = pool.episodes(base, w, seeds, 200)
    with Pool(1) as pool:
        again = pool.episodes(base, w, seeds, 200)

    def key(episodes: list) -> list:  # NaN != NaN, so compare what matters
        return [(e.seed, e.food_collected, e.alive, e.state_hash) for e in episodes]

    assert key(serial) == key(expected)
    assert key(parallel) == key(again)


# ================================================================ M4.3


def test_temperature_keeps_the_ranking_and_softens_the_probabilities() -> None:
    from antkingdom.learning.network import probabilities, with_temperature

    w = init_weights(seed=40)
    loud = Weights((*w.matrices[:-1], w.matrices[-1] * 500.0), w.biases)
    soft = with_temperature(loud, 8.0)
    x = np.random.default_rng(2).uniform(-1, 1, (300, N_FEATURES))
    legal = np.ones((300, N_OPTIONS), bool)
    assert np.array_equal(best_options(loud, x, legal), best_options(soft, x, legal))
    assert (
        probabilities(soft, x, legal).max(axis=1).mean()
        < probabilities(loud, x, legal).max(axis=1).mean()
    )
    with pytest.raises(ValueError):
        with_temperature(w, 0.0)


def test_warmup_trains_only_the_critic() -> None:
    gen = np.random.default_rng(3)
    w = init_weights(seed=41)
    trainer = PPOTrainer(w, PPOSettings(warmup_updates=2, minibatch=512))
    critic_before = [p.detach().clone() for p in trainer.critic.parameters()]
    trainer.update([_bandit(1000, gen, trainer.weights())])
    trainer.update([_bandit(1000, gen, trainer.weights())])
    assert trainer.weights().digest() == w.digest()  # policy untouched during warm-up
    assert any(
        not torch.equal(a, b)
        for a, b in zip(critic_before, trainer.critic.parameters(), strict=True)
    )
    trainer.update([_bandit(1000, gen, trainer.weights())])
    assert trainer.weights().digest() != w.digest()  # and learns afterwards
