"""Adapters so contributions with a different-but-compatible shape run in the sandbox WITHOUT editing their files."""
from .policy_engine import features, choose

class _CtxAdapter:
    """Wraps policies exposing _contextual_scores(obs, prev) (e.g. Gemini)."""
    def __init__(self, inner, name): self.inner, self.name, self.conflicts, self.params = inner, name, [], getattr(inner, 'params', {})
    def act(self, obs, prev, rng):
        s = self.inner._contextual_scores(obs, prev); return s, features(obs), choose(s, rng, float(self.params.get('temperature', 0.0)))

def adapt(policy, name):
    if hasattr(policy, 'act'):
        if not hasattr(policy, 'name'): policy.name = name
        if not hasattr(policy, 'conflicts'): policy.conflicts = []
        return policy
    if hasattr(policy, '_contextual_scores'): return _CtxAdapter(policy, name)
    raise TypeError(f'{name}: policy needs .act(obs, prev, rng) or ._contextual_scores(obs, prev)')
