"""IMMUTABLE baseline policy: contract defaults, no overrides."""
from .policy_engine import score, choose
class BaselinePolicy:
    name = 'baseline'
    params = {}
    def __init__(self): self.conflicts = []
    def act(self, obs, prev, rng):
        s, f = score(self.params, obs, prev); self.conflicts = []
        return s, f, choose(s, rng, 0.0)
