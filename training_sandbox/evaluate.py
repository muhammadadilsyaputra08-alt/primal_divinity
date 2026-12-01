"""Run all avatars on identical scenarios+seeds -> reports/. Usage: python training_sandbox/evaluate.py [--quick]"""
import sys, os, json, glob, importlib.util, time, statistics as st
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, ROOT)
from training_sandbox import integrity
from training_sandbox.sim import Sim, METRICS
from training_sandbox.baseline import BaselinePolicy
from training_sandbox.adapters import adapt
from claude_training import make_policy as claude_make
from hybrid_training import make_policy as hybrid_make

def avatars():
    av = {'baseline': BaselinePolicy, 'claude': claude_make, 'hybrid': hybrid_make}
    for f in sorted(glob.glob(os.path.join(ROOT, 'training_sandbox', 'contributions', '*', 'avatar.py'))):   # optional avatars of other AIs
        n = os.path.basename(os.path.dirname(f)); spec = importlib.util.spec_from_file_location('av_' + n, f); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); av[n] = (lambda mk, nm: (lambda: adapt(mk(), nm)))(m.make_policy, n)
    return av

def main(quick=False):
    integrity.verify()
    cfg = json.load(open(os.path.join(ROOT, 'training_sandbox', 'scenarios.json'))); seeds = cfg['seeds'][:2] if quick else cfg['seeds']
    av, res, t0 = avatars(), {}, time.time(); os.makedirs(os.path.join(ROOT, 'training_sandbox', 'traces'), exist_ok=True)
    for name, fac in av.items():
        for sc in cfg['scenarios']:
            runs = []
            for sd in seeds:
                sim = Sim(sc, sd, fac); runs.append(sim.run())
                if sd == seeds[0]:
                    with open(os.path.join(ROOT, 'training_sandbox', 'traces', f'{name}__{sc["id"]}__seed{sd}.jsonl'), 'w') as fh:
                        for r in sim.trace[:400]: fh.write(json.dumps(r) + '\n')
            res.setdefault(name, {})[sc['id']] = {k: round(st.mean(r[k] for r in runs), 4) for k in METRICS + ['composite']}
    summary = {n: {k: round(st.mean(res[n][s][k] for s in res[n]), 4) for k in METRICS + ['composite']} for n in res}
    rep = {'seeds': seeds, 'scenarios': [s['id'] for s in cfg['scenarios']], 'summary': summary, 'per_scenario': res, 'runtime_s': round(time.time() - t0, 1), 'hashes': integrity.digest()}
    out = os.path.join(ROOT, 'training_sandbox', 'reports'); os.makedirs(out, exist_ok=True)
    json.dump(rep, open(os.path.join(out, 'evaluation_report.json'), 'w'), indent=1)
    names = list(summary); md = ['# Evaluation Report', f'Seeds: {seeds} (identical for every avatar) | scenarios: {", ".join(rep["scenarios"])}', '', '| metric | ' + ' | '.join(names) + ' |', '|---|' + '---|' * len(names)]
    for k in METRICS + ['composite']: md.append(f'| {k} | ' + ' | '.join(f'{summary[n][k]:.3f}' for n in names) + ' |')
    md += ['', '## Composite per scenario', '| scenario | ' + ' | '.join(names) + ' |', '|---|' + '---|' * len(names)]
    for s in rep['scenarios']: md.append(f'| {s} | ' + ' | '.join(f'{res[n][s]["composite"]:.3f}' for n in names) + ' |')
    open(os.path.join(out, 'evaluation_report.md'), 'w').write('\n'.join(md) + '\n'); print('\n'.join(md)); print('runtime', rep['runtime_s'], 's'); export_js(rep)

def export_js(rep):
    """policies.js -> loaded by index.html (file:// safe). Contains avatar params + latest report summary."""
    from claude_training import CLAUDE_PARAMS
    from hybrid_training import HybridPolicy
    h = HybridPolicy()
    pols = {'baseline': {'name': 'baseline', 'params': {}}, 'claude': {'name': 'claude', 'params': CLAUDE_PARAMS},
            'hybrid': {'name': 'hybrid', 'params': h.params, 'plugins': h.plugins_portable(), 'strategy': h.cfg['strategy'], 'cap': h.cfg.get('cap', 0.6)}}
    from training_sandbox.adapters import adapt
    cg = [f for f in glob.glob(os.path.join(ROOT, 'training_sandbox', 'contributions', 'chatgpt', 'avatar.py'))]
    if cg:   # ChatGPT avatar is purely parametric -> exact in JS. Gemini (contextual rules) and Grok (dynamic multipliers) reach JS via their plugins inside 'hybrid'.
        spec = importlib.util.spec_from_file_location('av_cg', cg[0]); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); pols['chatgpt'] = {'name': 'chatgpt', 'params': m.CHATGPT_PARAMS}
    open(os.path.join(ROOT, 'policies.js'), 'w').write('window.PD_POLICIES=' + json.dumps(pols) + ';\nwindow.PD_REPORT=' + json.dumps({'summary': rep['summary'], 'per_scenario': rep['per_scenario'], 'seeds': rep['seeds']}) + ';\n')

if __name__ == '__main__': main('--quick' in sys.argv)
