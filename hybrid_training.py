"""Hybrid AI: plugin host. Base = Claude avatar (Base Hybrid); other AIs add plugins/modifiers without touching core or baseline.
Pipeline: base scores -> conditional activation (plugin.when) -> weighted modifiers -> conflict resolution -> choose."""
import json, os, sys, glob, importlib.util
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
from training_sandbox.policy_engine import score, aggregate, choose, ACTIONS, OPS, features
from claude_training import CLAUDE_PARAMS

CONFIG_PATH = os.path.join(HERE, 'hybrid_config.json')
DEFAULT_CONFIG = {
    'version': '0.1.0', 'strategy': 'safety_first', 'cap': 0.6, 'base_avatar': 'claude',
    'plugins': [   # Claude's own plugins; ChatGPT/Gemini/Grok plugins are merged from training_sandbox/contributions/*/plugins.json
        {'name': 'claude_panic_guard', 'owner': 'claude', 'weight': 1.0, 'priority': 9, 'when': [['threat', '>', 0.35]], 'delta': {'flee': 0.25, 'explore': -0.2, 'worship': -0.2}},
        {'name': 'claude_night_rest', 'owner': 'claude', 'weight': 1.0, 'priority': 3, 'when': [['night', '>', 0.5], ['threat', '<', 0.2]], 'delta': {'rest': 0.15}}]}

def validate_plugin(p):
    for k in ('name', 'owner', 'weight', 'when', 'delta'):
        if k not in p: raise ValueError(f"plugin missing '{k}'")
    for f, op, v in p['when']:
        if op not in OPS: raise ValueError(f'bad op {op}')
    bad = [a for a in p['delta'] if a not in ACTIONS]
    if bad: raise ValueError(f'unknown actions {bad}')
    return p

def load_contributions(root=os.path.join(HERE, 'training_sandbox', 'contributions')):
    """Loads portable plugin specs: contributions/<ai>/plugins.json  (list) or plugins.py exposing PLUGINS (may include 'fn')."""
    out = []
    for f in sorted(glob.glob(os.path.join(root, '*', 'plugins.json'))): out += json.load(open(f))
    for f in sorted(glob.glob(os.path.join(root, '*', 'plugins.py'))):
        spec = importlib.util.spec_from_file_location('c_' + os.path.basename(os.path.dirname(f)), f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); out += m.PLUGINS
    return out

class HybridPolicy:
    name = 'hybrid'
    def __init__(self, config=None, extra_plugins=None, include_contributions=True):
        self.cfg = dict(config or (json.load(open(CONFIG_PATH)) if os.path.exists(CONFIG_PATH) else DEFAULT_CONFIG))
        self.params = self.cfg.get('base_params', CLAUDE_PARAMS)
        scale, owners = self.cfg.get('owner_scale', {}), self.cfg.get('include_owners')
        raw = self.cfg['plugins'] + (extra_plugins or []) + (load_contributions() if include_contributions else [])
        self.plugins = []
        for p in raw:
            p = validate_plugin(dict(p))
            if owners is not None and p['owner'] not in owners: continue
            p['weight'] = p['weight'] * scale.get(p['owner'], 1.0); self.plugins.append(p)
        self.conflicts = []
    def plugins_portable(self):
        """JSON-safe plugins (python-callable 'fn' plugins stay sandbox-only)."""
        return [{k: v for k, v in p.items() if k != 'fn'} for p in self.plugins if 'fn' not in p]
    def act(self, obs, prev, rng):
        s, f = score(self.params, obs, prev)
        mat = []
        for p in self.plugins:
            q = dict(p)
            if 'fn' in p:
                try: q['delta'] = {a: v for a, v in p['fn'](obs, f).items() if a in ACTIONS}
                except Exception: q['delta'] = {}      # a faulty plugin can never crash the sandbox
            mat.append(q)
        s, self.conflicts = aggregate(s, f, mat, self.cfg['strategy'], self.cfg.get('cap', 0.6))
        return s, f, choose(s, rng, self.params['temperature'])

def blend_params(param_list, weights=None):
    """Weighted average of parametric policies (contract policy_schema)."""
    from training_sandbox.policy_engine import ACTIONS
    w = weights or [1.0] * len(param_list); tw = sum(w); dflt = {'curve': 1.0, 'mult': 1.0, 'bias': 0.0}; out = {}
    for k, d in dflt.items():
        out[k] = {a: round(sum(wi * p.get(k, {}).get(a, d) for wi, p in zip(w, param_list)) / tw, 4) for a in ACTIONS}
    for k in ('surplus_bonus', 'hysteresis', 'q_weight'): out[k] = round(sum(wi * p.get(k, 0) for wi, p in zip(w, param_list)) / tw, 4)
    out['surplus_actions'] = sorted({a for p in param_list for a in p.get('surplus_actions', [])}); out['temperature'] = 0.0; return out

def make_policy(): return HybridPolicy()

if __name__ == '__main__':
    json.dump(DEFAULT_CONFIG, open(CONFIG_PATH, 'w'), indent=1); print('hybrid_config.json written')
