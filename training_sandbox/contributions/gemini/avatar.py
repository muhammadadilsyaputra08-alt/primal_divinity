"""Gemini — Adaptive Civilization Intelligence avatar policy."""

from __future__ import annotations

import random
from typing import Any, Callable, Dict, Optional

from training_sandbox.policy_engine import ACTIONS, base_utility, choose, features, score

GEMINI_PARAMS: Dict[str, Any] = {
    "curve": {
        "eat": 0.85, "forage": 0.90, "drink": 0.85, "rest": 1.0,
        "flee": 0.75, "gather": 0.95, "craft": 1.05, "socialize": 1.0,
        "worship": 1.05, "explore": 1.0, "hunt": 1.10, "tame": 1.15, "build": 1.0,
    },
    "mult": {
        "eat": 1.20, "forage": 1.05, "drink": 1.20, "rest": 0.95,
        "flee": 1.30, "gather": 1.05, "craft": 1.15, "socialize": 0.95,
        "worship": 0.90, "explore": 1.00, "hunt": 0.95, "tame": 0.85, "build": 1.10,
    },
    "bias": {
        "eat": 0.08, "forage": 0.04, "drink": 0.08, "rest": -0.02,
        "flee": 0.10, "gather": 0.05, "craft": 0.08, "socialize": 0.04,
        "worship": 0.02, "explore": 0.03, "hunt": -0.04, "tame": -0.05, "build": 0.06,
    },
    "surplus_bonus": 0.18,
    "surplus_actions": ["craft", "build", "explore", "socialize", "worship", "tame"],
    "hysteresis": 0.07,
    "q_weight": 0.25,
    "temperature": 0.0,
}


class GeminiAdaptivePolicy:
    """Context-aware utility policy using the shared contract decision engine."""

    def __init__(self, params: Optional[Dict[str, Any]] = None) -> None:
        self.params: Dict[str, Any] = dict(GEMINI_PARAMS)
        if params:
            for key, value in params.items():
                if isinstance(value, dict) and isinstance(self.params.get(key), dict):
                    self.params[key] = {**self.params[key], **value}
                else:
                    self.params[key] = value

    def _contextual_scores(self, obs: Dict[str, Any], prev: Optional[str] = None) -> Dict[str, float]:
        scores, f = score(self.params, obs, prev=prev)
        base = base_utility(f)

        low_hp = float(obs.get("health", 100.0)) < 35.0
        high_threat = f["threat"] > 0.45 or f["threat_mem"] > 0.5
        scarcity = f["stock_gap"] > 0.5 and f["has_mats"] < 0.5

        for action in ACTIONS:
            if action != "explore" and base[action] <= 0.0:
                scores[action] = 0.0
                continue

            if high_threat and action in ("hunt", "tame", "explore", "worship"):
                scores[action] -= 0.18 if low_hp else 0.10

            if scarcity and action in ("craft", "build"):
                scores[action] -= 0.12

            if f["surplus"] > 0.5 and f["threat"] < 0.25 and action in ("craft", "build", "socialize"):
                scores[action] += 0.06

        return scores

    def decide(
        self,
        obs: Dict[str, Any],
        rng: Optional[random.Random] = None,
        prev: Optional[str] = None,
    ) -> str:
        active_rng = rng if rng is not None else random.Random(0)
        adjusted_scores = self._contextual_scores(obs, prev=prev)
        temperature = float(self.params.get("temperature", 0.0))
        return choose(adjusted_scores, active_rng, temperature=temperature)

    def __call__(
        self,
        obs: Dict[str, Any],
        params: Optional[Dict[str, Any]] = None,
        rng: Optional[random.Random] = None,
        prev: Optional[str] = None,
    ) -> str:
        if params:
            merged = dict(self.params)
            for key, value in params.items():
                if isinstance(value, dict) and isinstance(merged.get(key), dict):
                    merged[key] = {**merged[key], **value}
                else:
                    merged[key] = value
            return GeminiAdaptivePolicy(merged).decide(obs, rng=rng, prev=prev)
        return self.decide(obs, rng=rng, prev=prev)


def make_policy(params: Optional[Dict[str, Any]] = None) -> Callable[..., str]:
    """Factory entry point discovered by training_sandbox/evaluate.py."""
    return GeminiAdaptivePolicy(params=params)
