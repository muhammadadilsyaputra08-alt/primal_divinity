"""ChatGPT Avatar — Adaptive Stepwise Problem Solver.

Implements the shared Primal Divinity contract v1.0.0.
This is a heuristic policy (not a neural model). It reuses the shared scoring
engine and changes only policy parameters; it does not modify simulation/core.
"""
from __future__ import annotations
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from training_sandbox.policy_engine import score, choose

CHATGPT_PARAMS = {
    # Smooth need response: address needs before they become critical.
    "curve": {
        "eat": 0.82,
        "drink": 0.82,
        "rest": 0.88,
        "forage": 0.90,
    },
    # Balanced priorities: survival first, then reliable resources and learning.
    "mult": {
        "flee": 1.35,
        "eat": 1.08,
        "drink": 1.10,
        "rest": 1.05,
        "forage": 1.12,
        "gather": 1.08,
        "craft": 1.18,
        "socialize": 1.10,
        "explore": 0.92,
        "hunt": 0.90,
        "tame": 0.95,
        "build": 1.08,
        "worship": 0.96,
    },
    "bias": {
        "gather": 0.025,
        "craft": 0.025,
    },
    # Invest in progress only when the basic needs are comfortably met.
    "surplus_bonus": 0.24,
    "surplus_actions": [
        "gather", "craft", "build", "socialize", "explore", "worship"
    ],
    "hysteresis": 0.06,
    "q_weight": 0.38,
    "temperature": 0.0,
}

class ChatGPTAvatar:
    name = "chatgpt"
    params = CHATGPT_PARAMS

    def __init__(self):
        self.conflicts = []

    def act(self, obs, prev, rng):
        scores, feature_values = score(self.params, obs, prev)
        self.conflicts = []
        action = choose(scores, rng, self.params["temperature"])
        return scores, feature_values, action

def make_policy():
    return ChatGPTAvatar()

if __name__ == "__main__":
    import json
    print(json.dumps({
        "avatar": "chatgpt",
        "policy_type": "heuristic",
        "params": CHATGPT_PARAMS
    }, indent=2))
