"""Claude Avatar: 'Risk-aware planner'. Own strategy, expressed in the shared contract policy_schema (so index.html can import it).
Idea: act on needs slightly early (concave urgency), over-weight escape, and invest surplus (gather/craft/build/worship) when comfortable."""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from training_sandbox.policy_engine import score, choose

CLAUDE_PARAMS = {
    'curve': {'eat': 0.8, 'drink': 0.8, 'rest': 0.85, 'forage': 0.85},
    'mult': {'flee': 1.6, 'forage': 1.15, 'drink': 1.1, 'hunt': 0.8, 'socialize': 1.2},
    'bias': {'gather': 0.03},
    'surplus_bonus': 0.35, 'surplus_actions': ['gather', 'craft', 'build', 'worship', 'socialize', 'explore'],
    'hysteresis': 0.08, 'q_weight': 0.3, 'temperature': 0.0,
}

class ClaudeAvatar:
    name = 'claude'
    params = CLAUDE_PARAMS
    def __init__(self): self.conflicts = []
    def act(self, obs, prev, rng):
        s, f = score(self.params, obs, prev); self.conflicts = []
        return s, f, choose(s, rng, self.params['temperature'])

def make_policy(): return ClaudeAvatar()

if __name__ == '__main__':
    print(json.dumps({'avatar': 'claude', 'params': CLAUDE_PARAMS}, indent=1))
