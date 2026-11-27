"""Proximal Policy Optimisation, written out in one file (ADR 0026). Needs PyTorch.

The loop, in plain words:

1. Play episodes with the current network, sampling options (`rollout.py`).
2. For every transition, estimate how much better than expected it turned out:
   the *advantage*. A second network, the critic, predicts the expected future
   reward of a state; GAE (generalised advantage estimation) blends one-step and
   long-run surprises with the factor `lam`.
3. Nudge the policy so that options with positive advantage become more likely,
   but never move a probability by more than a factor (1 +- clip) in one update:
   that "proximal" limit is what keeps the training stable.
4. Repeat.

Loss per minibatch (to minimise):

    ratio   = p_new(a|s) / p_old(a|s)
    policy  = -mean( min(ratio * A, clip(ratio, 1-c, 1+c) * A) )
    value   = mean( (V(s) - return)^2 )
    entropy = mean( -sum p log p )                     (rewarded: keeps exploring)
    loss    = policy + value_coef * value - entropy_coef * entropy

Masked options get a score of -1e9 (not -inf, which would turn 0 * -inf into NaN
inside the entropy), so their probability is exactly 0.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import asdict, dataclass

import numpy as np
import torch

from antkingdom.core.rng import RandomSource
from antkingdom.learning.features import N_FEATURES
from antkingdom.learning.network import Weights
from antkingdom.learning.rollout import Rollout
from antkingdom.learning.torch_net import TorchMLP, from_weights, to_weights

MASKED = -1e9


@dataclass(frozen=True)
class PPOSettings:
    """Every hyperparameter, recorded with each run."""

    lr: float = 3e-4
    gamma: float = 0.99  # discount per tick
    lam: float = 0.95  # GAE blend
    clip: float = 0.2
    epochs: int = 4  # passes over each batch of rollouts
    minibatch: int = 4096
    entropy_coef: float = 0.01
    value_coef: float = 0.5
    max_grad_norm: float = 0.5
    critic_hidden: tuple[int, ...] = (64, 64)
    seed: int = 0
    # Linear decay of the learning rate and the entropy bonus to 0 over training, so
    # the policy ends near-deterministic: the greedy brain is then the one trained.
    anneal: bool = False
    # For the first `warmup_updates` updates only the critic learns; the policy is left
    # alone until its advantage estimates mean something (useful when the policy
    # starts out good, e.g. from imitation, and a fresh critic would push it around).
    warmup_updates: int = 0

    def to_dict(self) -> dict[str, object]:
        """Plain data, for logs."""
        d = asdict(self)
        d["critic_hidden"] = list(self.critic_hidden)
        return d


def gae(
    reward: np.ndarray,
    value: np.ndarray,
    end: np.ndarray,
    end_value: np.ndarray,
    gamma: float,
    lam: float,
) -> np.ndarray:
    """Generalised advantage estimates for concatenated trajectories.

    Args:
        reward, value: per transition.
        end: True at the last transition of each trajectory.
        end_value: value of the state after each end (0 where the ant died); ignored elsewhere.
        gamma, lam: discount and blend.

    Returns:
        advantage per transition.
    """
    n = reward.size
    adv = np.zeros(n)
    running = 0.0
    for i in range(n - 1, -1, -1):
        if end[i]:
            next_value, running = end_value[i], 0.0
        else:
            next_value = value[i + 1]
        delta = reward[i] + gamma * next_value - value[i]
        running = delta + gamma * lam * running
        adv[i] = running
    return adv


def masked_log_probs(logits: torch.Tensor, legal: torch.Tensor) -> torch.Tensor:
    """log softmax over legal options only."""
    return torch.log_softmax(logits.masked_fill(~legal, MASKED), dim=1)


class PPOTrainer:
    """Holds the policy (actor), the critic and the optimiser between updates."""

    def __init__(self, weights: Weights, settings: PPOSettings | None = None) -> None:
        """Start from given policy weights (random or imitated) and a fresh critic."""
        self.settings = settings or PPOSettings()
        torch.manual_seed(self.settings.seed)
        self.actor = from_weights(weights)
        self.critic = TorchMLP((N_FEATURES, *self.settings.critic_hidden, 1))
        self.optimizer = torch.optim.Adam(
            [*self.actor.parameters(), *self.critic.parameters()], lr=self.settings.lr, eps=1e-5
        )
        self._gen = RandomSource(self.settings.seed).gen
        self.updates = 0

    def weights(self) -> Weights:
        """The current policy as NumPy weights (what rollouts and evaluation use)."""
        return to_weights(self.actor)

    def _values(self, features: np.ndarray) -> np.ndarray:
        with torch.no_grad():
            return self.critic(torch.from_numpy(features)).squeeze(1).numpy()

    def update(self, rollouts: Sequence[Rollout], progress: float = 0.0) -> dict[str, float]:
        """One PPO update from a batch of rollouts. Returns diagnostics.

        Args:
            rollouts: transitions to learn from (sampled with the current weights).
            progress: share of the training budget already spent, 0..1 (for annealing).
        """
        s = self.settings
        keep = max(0.0, 1.0 - progress) if s.anneal else 1.0
        for group in self.optimizer.param_groups:
            group["lr"] = s.lr * keep
        entropy_coef = s.entropy_coef * keep
        feats, legal, option, logp, adv, ret = [], [], [], [], [], []
        for r in rollouts:
            if len(r) == 0:
                continue
            value = self._values(r.features)
            boot = self._values(r.boot_features) if r.boot_features.size else np.zeros(0)
            end_value = (
                np.where(
                    r.end & ~r.dead & (r.boot_index >= 0), boot[np.maximum(r.boot_index, 0)], 0.0
                )
                if boot.size
                else np.zeros(len(r))
            )
            a = gae(r.reward, value, r.end, end_value, s.gamma, s.lam)
            feats.append(r.features)
            legal.append(r.legal)
            option.append(r.option)
            logp.append(r.logp)
            adv.append(a)
            ret.append(a + value)
        x = torch.from_numpy(np.concatenate(feats))
        m = torch.from_numpy(np.concatenate(legal))
        o = torch.from_numpy(np.concatenate(option))
        old = torch.from_numpy(np.concatenate(logp))
        advantage = np.concatenate(adv)
        returns = torch.from_numpy(np.concatenate(ret))
        a_t = torch.from_numpy((advantage - advantage.mean()) / (advantage.std() + 1e-8))

        n = x.shape[0]
        stats = {"policy": 0.0, "value": 0.0, "entropy": 0.0, "kl": 0.0, "clipped": 0.0}
        steps = 0
        for _ in range(s.epochs):
            order = torch.from_numpy(self._gen.permutation(n))
            for start in range(0, n, s.minibatch):
                idx = order[start : start + s.minibatch]
                logits = self.actor(x[idx])
                logps = masked_log_probs(logits, m[idx])
                new = logps.gather(1, o[idx, None]).squeeze(1)
                ratio = torch.exp(new - old[idx])
                adv_b = a_t[idx]
                policy_loss = -torch.min(
                    ratio * adv_b, torch.clamp(ratio, 1 - s.clip, 1 + s.clip) * adv_b
                ).mean()
                value_loss = ((self.critic(x[idx]).squeeze(1) - returns[idx]) ** 2).mean()
                entropy = -(logps.exp() * logps).sum(dim=1).mean()
                if self.updates < s.warmup_updates:
                    loss = s.value_coef * value_loss  # critic only
                else:
                    loss = policy_loss + s.value_coef * value_loss - entropy_coef * entropy
                self.optimizer.zero_grad()
                loss.backward()
                torch.nn.utils.clip_grad_norm_(
                    [*self.actor.parameters(), *self.critic.parameters()], s.max_grad_norm
                )
                self.optimizer.step()
                with torch.no_grad():
                    stats["policy"] += float(policy_loss)
                    stats["value"] += float(value_loss)
                    stats["entropy"] += float(entropy)
                    stats["kl"] += float((old[idx] - new).mean())
                    stats["clipped"] += float(((ratio - 1).abs() > s.clip).double().mean())
                steps += 1
        self.updates += 1
        out = {k: v / max(steps, 1) for k, v in stats.items()}
        out["transitions"] = float(n)
        out["mean_return"] = float(returns.mean())
        return out
