"""Shared decision engine (contract v1). Pure functions; mirrored 1:1 in index.html."""
import json, math, os
CONTRACT = json.load(open(os.path.join(os.path.dirname(__file__), '..', 'training_contract.json')))
ACTIONS = CONTRACT['actions']
TRAIT_FX = CONTRACT['decision']['trait_fx']
PERS_FX = CONTRACT['decision']['pers_fx']
OPS = {'>': lambda a, b: a > b, '<': lambda a, b: a < b, '>=': lambda a, b: a >= b, '<=': lambda a, b: a <= b}
SAFETY = ('flee', 'eat', 'drink', 'rest')

def features(o):
    n, inv = o['needs'], o['inv']
    mats = inv['wood'] + inv['stone'] + inv.get('bone', 0)
    return {
        'u_food': 1 - n['food'], 'u_water': 1 - n['water'], 'u_energy': 1 - n['energy'], 'u_social': 1 - n['social'],
        'threat': max(0.0, 1 - o['threat_dist'] / 8), 'threat_mem': float(o['threat_mem']),
        'has_food': float(inv['food'] > 0), 'stock_gap': max(0.0, 1 - (inv['wood'] + inv['stone']) / 6),
        'has_mats': float(mats >= 2), 'has_offering': float(inv['food'] >= 2), 'herb_near': float(o['herb_near']),
        'humans_near': float(o['humans_near'] > 0), 'need_home': float(inv['wood'] >= 4 and not o['has_home']),
        'night': float(o['tod'] > 0.7), 'surplus': float(min(n['food'], n['water'], n['energy']) > 0.6), 'belief': o['belief']}

def base_utility(f):
    return {'eat': f['u_food'] * f['has_food'], 'forage': f['u_food'] * (1 - 0.7 * f['has_food']), 'drink': f['u_water'],
            'rest': f['u_energy'] * (0.7 + 0.3 * f['night']), 'flee': max(f['threat'], 0.25 * f['threat_mem']),
            'gather': 0.5 * f['stock_gap'], 'craft': 0.4 * f['has_mats'], 'socialize': f['u_social'] * f['humans_near'],
            'worship': f['has_offering'] * (0.15 + 0.5 * f['belief']), 'explore': 0.25,
            'hunt': 0.9 * f['u_food'] * f['herb_near'], 'tame': 0.3 * f['herb_near'] * f['has_food'], 'build': 0.4 * f['need_home']}

def score(params, o, prev=None):
    """Parametric policy -> (scores, features). params follows contract policy_schema."""
    f = features(o); base = base_utility(f); p = params or {}
    curve, mult, bias = p.get('curve', {}), p.get('mult', {}), p.get('bias', {})
    sb, sacts, hys, qw = p.get('surplus_bonus', 0), p.get('surplus_actions', []), p.get('hysteresis', 0), p.get('q_weight', 0)
    s = {}
    for a in ACTIONS:
        b = base[a]
        if b <= 0 and a != 'explore':
            s[a] = 0.0; continue
        v = mult.get(a, 1) * (b ** curve.get(a, 1)) + bias.get(a, 0)
        v += sum(TRAIT_FX.get(t, {}).get(a, 0) for t in o['traits'])
        if a in PERS_FX: v += o['personality'][PERS_FX[a][0]] * PERS_FX[a][1]
        if f['surplus'] and a in sacts: v += sb
        v += qw * o['q'].get(a, 0)
        if a == prev: v += hys
        s[a] = v
    return s, f

def aggregate(scores, f, plugins, strategy='safety_first', cap=0.6):
    """Hybrid score aggregation + conflict resolution. Returns (scores, conflicts)."""
    base = base_utility(f); out = dict(scores); conflicts = []
    contrib = {a: [] for a in ACTIONS}
    for pl in plugins:
        if all(OPS[op](f[k], v) for k, op, v in pl.get('when', [])):
            for a, d in pl['delta'].items():
                if a in contrib: contrib[a].append((pl['weight'] * d, pl.get('priority', 0), pl['name']))
    threat_mode = f['threat'] > 0.5
    for a, c in contrib.items():
        if not c: continue
        if any(x[0] > 0.05 for x in c) and any(x[0] < -0.05 for x in c):
            conflicts.append({'action': a, 'strategy': strategy, 'plugins': [x[2] for x in c]})
            if strategy == 'priority':
                top = max(x[1] for x in c); c = [x for x in c if x[1] == top]
        if strategy == 'safety_first':
            if a in SAFETY and base[a] >= 0.6: c = [x for x in c if x[0] > 0]
            if threat_mode and a not in ('flee',): c = [x for x in c if x[0] < 0 or base[a] <= 0]
        tot = max(-cap, min(cap, sum(x[0] for x in c)))
        if base[a] > 0 or a == 'explore': out[a] += tot
    return out, conflicts

def choose(scores, rng, temperature=0.0):
    if temperature <= 0: return max(ACTIONS, key=lambda a: (scores[a], -ACTIONS.index(a)))
    ws = [math.exp(scores[a] / temperature) for a in ACTIONS]; r = rng.random() * sum(ws)
    for a, w in zip(ACTIONS, ws):
        r -= w
        if r <= 0: return a
    return ACTIONS[-1]
