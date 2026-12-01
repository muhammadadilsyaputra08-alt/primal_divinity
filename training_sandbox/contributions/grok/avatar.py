"""
GROK — Emergent Adaptive Intelligence
Independent heuristic policy for Primal Divinity Training Sandbox.

Philosophy:
  Context-sensitive survival + dynamic resource prioritization +
  long-horizon civilization pressure. Decisions emerge from an
  urgency pyramid and state-dependent opportunity weights rather
  than static parameter tables.

This is a pure heuristic policy (no neural nets / RL / external APIs).
Compatible with training_contract.json and the shared policy_engine.
"""
from __future__ import annotations
import math
import os
import sys

# Ensure project root is importable when loaded via importlib
_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..'))
if _ROOT not in sys.path:
    sys.path.insert(0, _ROOT)

from training_sandbox.policy_engine import ACTIONS, score, choose, features, base_utility

# ---------------------------------------------------------------------------
# Core adaptive constants (heuristic, not learned)
# ---------------------------------------------------------------------------
CRITICAL_NEED = 0.75          # urgency threshold for immediate needs
THREAT_CRITICAL = 0.55        # threat level that forces preemption bias
SURPLUS_GATE = 0.55           # min need satisfaction to unlock investment
CIV_PRESSURE = 0.22           # bonus scale for long-term actions when safe
Q_ADAPT = 0.35                # how much learned Q influences
HYSTERESIS = 0.10             # mild action stickiness
TEMPERATURE = 0.0             # deterministic argmax (matches contract eval)

# Action groups for dynamic weighting
SURVIVAL = ('flee', 'eat', 'drink', 'rest')
RESOURCE = ('forage', 'gather', 'hunt')
INVESTMENT = ('craft', 'build', 'tame', 'explore', 'worship')
SOCIAL = ('socialize',)

def _urgency(obs: dict) -> dict:
    """Scalar urgency signals derived from observation (0..1+)."""
    n = obs['needs']
    inv = obs['inv']
    f = features(obs)
    u_food = 1.0 - n['food']
    u_water = 1.0 - n['water']
    u_energy = 1.0 - n['energy']
    u_social = 1.0 - n['social']
    threat = f['threat']
    threat_mem = f['threat_mem']
    night = f['night']
    # Combined survival pressure
    need_pressure = max(u_food, u_water, u_energy)
    # Resource readiness
    stock = (inv['wood'] + inv['stone']) / 6.0
    has_tool_potential = float(inv['wood'] + inv['stone'] + inv.get('bone', 0) >= 2)
    # Safety margin
    safe = 1.0 - max(threat, 0.4 * threat_mem)
    return {
        'u_food': u_food, 'u_water': u_water, 'u_energy': u_energy, 'u_social': u_social,
        'threat': threat, 'threat_mem': threat_mem, 'night': night,
        'need_pressure': need_pressure, 'stock': stock, 'has_tool': has_tool_potential,
        'safe': safe, 'surplus': f['surplus'], 'belief': f['belief'],
        'herb_near': f['herb_near'], 'humans_near': f['humans_near'],
        'need_home': f['need_home'], 'has_food': f['has_food'],
        'has_offering': f['has_offering'],
    }


def _adaptive_multipliers(u: dict) -> dict:
    """
    State-dependent multipliers applied on top of contract base_utility.
    This is the heart of Grok's emergent adaptation.
    """
    m = {a: 1.0 for a in ACTIONS}

    # --- Layer 1: Critical survival ---
    if u['threat'] > THREAT_CRITICAL:
        m['flee'] = 2.4
        m['explore'] = 0.25
        m['worship'] = 0.3
        m['socialize'] = 0.4
        m['hunt'] = 0.5
        m['tame'] = 0.3
    elif u['threat'] > 0.3 or u['threat_mem'] > 0.5:
        m['flee'] = 1.7
        m['explore'] = 0.55
        m['rest'] = 1.15 if u['night'] else 1.0

    # Extreme need overrides
    if u['u_food'] > CRITICAL_NEED:
        m['eat'] = 1.9 if u['has_food'] else 1.0
        m['forage'] = 1.65
        m['hunt'] = 1.4 if u['herb_near'] else 0.9
    if u['u_water'] > CRITICAL_NEED:
        m['drink'] = 1.85
    if u['u_energy'] > CRITICAL_NEED:
        m['rest'] = 1.7 + (0.25 if u['night'] else 0.0)

    # --- Layer 2: Resource crisis / stock building ---
    if u['stock'] < 0.35 and u['safe'] > 0.5:
        m['gather'] = 1.55
        m['forage'] = max(m['forage'], 1.2)
    if u['has_tool'] and u['safe'] > 0.6 and u['need_pressure'] < 0.55:
        m['craft'] = 1.45

    # --- Layer 3: Civilization / long-horizon pressure ---
    if u['surplus'] and u['safe'] > 0.55:
        for a in INVESTMENT:
            m[a] = m.get(a, 1.0) * (1.0 + CIV_PRESSURE)
        m['build'] = m.get('build', 1.0) * (1.35 if u['need_home'] else 1.1)
        m['worship'] = m.get('worship', 1.0) * (1.0 + 0.4 * u['belief'])
        m['tame'] = m.get('tame', 1.0) * (1.25 if u['herb_near'] and u['has_food'] else 1.0)
        m['socialize'] = m.get('socialize', 1.0) * (1.2 if u['humans_near'] else 0.9)

    # Night adaptation
    if u['night'] > 0.5 and u['threat'] < 0.25:
        m['rest'] = max(m['rest'], 1.35)
        m['explore'] *= 0.7
        m['hunt'] *= 0.75

    # Social cohesion when not desperate
    if u['u_social'] > 0.45 and u['humans_near'] and u['need_pressure'] < 0.6:
        m['socialize'] = max(m['socialize'], 1.35)

    # Ritual readiness
    if u['has_offering'] and u['belief'] > 0.35 and u['safe'] > 0.6:
        m['worship'] = max(m['worship'], 1.4)

    return m


def _adaptive_bias(u: dict) -> dict:
    """Small additive biases that emerge from context."""
    b = {a: 0.0 for a in ACTIONS}
    # Mild exploration curiosity when safe and not starving
    if u['safe'] > 0.7 and u['need_pressure'] < 0.4:
        b['explore'] = 0.08
    # Encourage home building when materials ready
    if u['need_home']:
        b['build'] = 0.12
    # Memory of threat keeps a residual flee readiness
    if u['threat_mem'] and u['threat'] < 0.2:
        b['flee'] = 0.06
    return b


def grok_score(obs: dict, prev=None):
    """
    Full Grok scoring pipeline.
    1. Contract base utility + trait/personality/Q (via shared score engine with adaptive params)
    2. Dynamic multipliers & biases from urgency pyramid
    3. Soft gating (already handled by base_utility)
    Returns (scores, features)
    """
    u = _urgency(obs)
    mult = _adaptive_multipliers(u)
    bias = _adaptive_bias(u)

    # Build a temporary params dict that the shared engine understands
    # We still let traits / personality / q / hysteresis flow through the engine
    params = {
        'curve': {  # slightly concave on critical needs → act earlier
            'eat': 0.82, 'drink': 0.82, 'rest': 0.88, 'forage': 0.88
        },
        'mult': mult,
        'bias': bias,
        'surplus_bonus': 0.28 if u['surplus'] else 0.0,
        'surplus_actions': list(INVESTMENT) + list(SOCIAL),
        'hysteresis': HYSTERESIS,
        'q_weight': Q_ADAPT,
        'temperature': TEMPERATURE,
    }
    s, f = score(params, obs, prev)

    # Final safety preemption (mirrors contract spirit, explicit for clarity)
    if u['threat'] > 0.5:
        s['flee'] = max(s['flee'], max(s.values()) + 0.15)

    return s, f


class GrokAvatar:
    name = 'grok'
    # Expose a representative static params snapshot for policies.js export
    params = {
        'curve': {'eat': 0.82, 'drink': 0.82, 'rest': 0.88, 'forage': 0.88},
        'mult': {},  # dynamic at runtime
        'bias': {},
        'surplus_bonus': 0.28,
        'surplus_actions': ['craft', 'build', 'tame', 'explore', 'worship', 'socialize'],
        'hysteresis': HYSTERESIS,
        'q_weight': Q_ADAPT,
        'temperature': TEMPERATURE,
        'note': 'Grok uses dynamic multipliers; static snapshot is approximate',
    }

    def __init__(self):
        self.conflicts = []

    def act(self, obs, prev, rng):
        s, f = grok_score(obs, prev)
        self.conflicts = []  # pure avatar, no plugin conflicts
        chosen = choose(s, rng, TEMPERATURE)
        return s, f, chosen


def make_policy():
    return GrokAvatar()


if __name__ == '__main__':
    import json
    print(json.dumps({'avatar': 'grok', 'params': GrokAvatar.params}, indent=2))
