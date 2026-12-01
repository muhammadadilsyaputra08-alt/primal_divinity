"""Hybrid synthesis: evaluates candidate ways of merging Claude/ChatGPT/Gemini/Grok behaviours, picks on TUNING seeds,
reports HELD-OUT seeds, writes hybrid_config.json only if the pick also beats Claude-only on held-out.  python training_sandbox/synthesize.py"""
import sys, os, json, glob, importlib.util, statistics as st
from concurrent.futures import ProcessPoolExecutor
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, ROOT)
from training_sandbox import integrity
from training_sandbox.sim import Sim
from hybrid_training import HybridPolicy, DEFAULT_CONFIG, blend_params
from claude_training import CLAUDE_PARAMS
TUNE, HELD = [11, 23, 37, 41, 59], [101, 103, 107, 109, 113]
SC = json.load(open(os.path.join(ROOT, 'training_sandbox', 'scenarios.json')))['scenarios']

def contrib_params():
    out = {}
    for n, attr in (('chatgpt', 'CHATGPT_PARAMS'), ('gemini', 'GEMINI_PARAMS')):
        f = os.path.join(ROOT, 'training_sandbox', 'contributions', n, 'avatar.py'); spec = importlib.util.spec_from_file_location('c_' + n, f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); out[n] = getattr(m, attr)
    return out

def candidates():
    cp = contrib_params(); blend = blend_params([CLAUDE_PARAMS, cp['chatgpt'], cp['gemini']], [2, 1, 1]); C = {}
    def cfg(**kw): d = json.loads(json.dumps(DEFAULT_CONFIG)); d.update(kw); return d
    C['claude_only'] = cfg(include_owners=['claude'])
    C['all_plugins_safety'] = cfg()
    C['all_plugins_priority'] = cfg(strategy='priority')
    C['all_plugins_weighted'] = cfg(strategy='weighted_sum')
    C['all_plugins_half'] = cfg(owner_scale={'chatgpt': .5, 'gemini': .5, 'grok': .5})
    C['claude+grok'] = cfg(include_owners=['claude', 'grok'])
    C['claude+gemini+chatgpt'] = cfg(include_owners=['claude', 'gemini', 'chatgpt'])
    C['blend_base+all'] = cfg(base_params=blend)
    C['blend_base+all_half'] = cfg(base_params=blend, owner_scale={'chatgpt': .5, 'gemini': .5, 'grok': .5})
    return C

def job(a):
    name, cfg, sc, seed = a; return name, sc['id'], seed, Sim(sc, seed, lambda: HybridPolicy(config=cfg)).run()['composite']

def score_set(C, seeds, ex):
    jobs = [(n, c, sc, sd) for n, c in C.items() for sc in SC for sd in seeds]; r = {}
    for n, sid, sd, v in ex.map(job, jobs, chunksize=4): r.setdefault(n, []).append(v)
    return {n: round(st.mean(v), 4) for n, v in r.items()}

if __name__ == '__main__':
    integrity.verify(); C = candidates()
    with ProcessPoolExecutor(max_workers=1) as ex: tune, held = score_set(C, TUNE, ex), score_set(C, HELD, ex)
    best = max(tune, key=tune.get); ok = held[best] >= held['claude_only']; chosen = best if ok else 'claude_only'
    rep = {'tuning_seeds': TUNE, 'heldout_seeds': HELD, 'tuning': tune, 'heldout': held, 'picked_on_tuning': best, 'adopted': chosen, 'adopted_reason': 'beats claude_only on held-out' if ok else 'fallback: pick did not beat claude_only on held-out'}
    json.dump(rep, open(os.path.join(ROOT, 'training_sandbox', 'reports', 'synthesis_report.json'), 'w'), indent=1)
    json.dump(C[chosen], open(os.path.join(ROOT, 'hybrid_config.json'), 'w'), indent=1)
    print(f"{'candidate':26}{'tuning':>8}{'held-out':>9}"); [print(f'{n:26}{tune[n]:8.4f}{held[n]:9.4f}') for n in sorted(tune, key=lambda k: -held[k])]; print('picked on tuning:', best, '| adopted:', chosen, '|', rep['adopted_reason'])
