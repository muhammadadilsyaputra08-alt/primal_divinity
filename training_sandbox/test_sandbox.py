"""python training_sandbox/test_sandbox.py  -> unit + integration tests (also checks Python<->JS policy parity if node exists)."""
import sys, os, json, random, shutil, subprocess, unittest
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..'); sys.path.insert(0, ROOT)
from training_sandbox import integrity
from training_sandbox.policy_engine import CONTRACT, ACTIONS, score, aggregate, features, TRAIT_FX
from training_sandbox.sim import Sim, W
from training_sandbox.baseline import BaselinePolicy
from claude_training import make_policy as claude, CLAUDE_PARAMS
from hybrid_training import HybridPolicy, validate_plugin
SC = json.load(open(os.path.join(ROOT, 'training_sandbox', 'scenarios.json')))['scenarios'][0]

def rand_obs(r):
    return dict(needs={k: r.random() for k in ('food', 'water', 'energy', 'safety', 'social')}, health=80, age=10, tod=r.random(), threat_dist=r.choice([99, 1, 3, 5, 8]), threat_mem=r.randint(0, 1),
                dist={}, inv=dict(food=r.randint(0, 4), wood=r.randint(0, 5), stone=r.randint(0, 3), bone=r.randint(0, 2)), altar_dist=5, humans_near=r.randint(0, 3), herb_near=r.randint(0, 1), knowledge_n=0,
                belief=r.random(), has_home=bool(r.randint(0, 1)), traits=r.sample(CONTRACT['traits']['list'], 2), personality={d: r.random() for d in CONTRACT['personality']['dims']}, q={a: r.uniform(-.2, .3) for a in r.sample(ACTIONS, 4)})

class T(unittest.TestCase):
    def test_contract(self):
        self.assertEqual(CONTRACT['actions'], ACTIONS); self.assertAlmostEqual(sum(W.values()), 1.0, 6)
        self.assertEqual(set(W), set(CONTRACT['evaluation']['metrics']) )
    def test_integrity(self): self.assertTrue(integrity.verify())
    def test_tamper_detected(self):
        p = os.path.join(ROOT, 'training_sandbox', 'baseline.sha256'); bak = open(p).read()
        try:
            open(p, 'w').write(bak.replace('0', '1', 1)); self.assertRaises(RuntimeError, integrity.verify)
        finally: open(p, 'w').write(bak)
    def test_determinism(self):
        a, b = Sim(SC, 5, claude).run(), Sim(SC, 5, claude).run(); self.assertEqual(a, b)
    def test_same_seed_same_world(self):
        a, b = Sim(SC, 9, BaselinePolicy), Sim(SC, 9, claude); self.assertEqual((a.water, a.altar, sorted(a.obj)), (b.water, b.altar, sorted(b.obj)))
    def test_contribution_leaves_core_untouched(self):
        h = HybridPolicy(extra_plugins=[{'name': 'x', 'owner': 't', 'weight': 1, 'when': [], 'delta': {'explore': .3}}]); Sim(SC, 3, lambda: h).run(); self.assertTrue(integrity.verify())
    def test_validate_rejects(self):
        for bad in ({'name': 'a', 'owner': 'o', 'weight': 1, 'when': [], 'delta': {'fly': 1}}, {'name': 'a', 'owner': 'o', 'weight': 1, 'when': [['threat', '~', 1]], 'delta': {}}, {'name': 'a'}):
            with self.assertRaises(ValueError): validate_plugin(bad)
    def test_conflict_resolution(self):
        o = rand_obs(random.Random(1)); o['needs']['food'] = .05; o['inv']['food'] = 2; o['threat_dist'] = 99
        s, f = score({}, o); pl = [{'name': 'p1', 'weight': 1, 'priority': 1, 'when': [], 'delta': {'eat': -.5}}, {'name': 'p2', 'weight': 1, 'priority': 9, 'when': [], 'delta': {'eat': .2}}]
        r1, c1 = aggregate(s, f, pl, 'safety_first'); self.assertTrue(c1); self.assertAlmostEqual(r1['eat'], s['eat'] + .2, 6)        # emergency: veto of negative on eat
        r2, _ = aggregate(s, f, pl, 'priority'); self.assertAlmostEqual(r2['eat'], s['eat'] + .2, 6)
        r3, _ = aggregate(s, f, pl, 'weighted_sum'); self.assertAlmostEqual(r3['eat'], s['eat'] - .3, 6)
    def test_conditional_activation(self):
        o = rand_obs(random.Random(2)); s, f = score({}, o); pl = [{'name': 'c', 'weight': 1, 'when': [['threat', '>', 2]], 'delta': {'explore': .5}}]
        r, _ = aggregate(s, f, pl); self.assertEqual(r['explore'], s['explore'])
    def test_faulty_plugin_cannot_crash(self):
        h = HybridPolicy(extra_plugins=[{'name': 'bad', 'owner': 't', 'weight': 1, 'when': [], 'delta': {}, 'fn': lambda o, f: 1 / 0}]); Sim(SC, 3, lambda: h).run()
    def test_plugin_changes_behaviour(self):
        base = Sim(SC, 3, lambda: HybridPolicy(include_contributions=False)).run()
        mod = Sim(SC, 3, lambda: HybridPolicy(include_contributions=False, extra_plugins=[{'name': 'w', 'owner': 't', 'weight': 1, 'when': [], 'delta': {'worship': .6}}])).run(); self.assertNotEqual(base, mod)
    def test_claude_beats_baseline_on_average(self):
        b = sum(Sim(SC, s, BaselinePolicy).run()['composite'] for s in (11, 23, 37)); c = sum(Sim(SC, s, claude).run()['composite'] for s in (11, 23, 37)); self.assertGreater(c, b)
    @unittest.skipUnless(shutil.which('node'), 'node missing')
    def test_js_python_parity(self):
        r = random.Random(42); cases = []
        pols = [{'params': {}}, {'params': CLAUDE_PARAMS}, {'params': CLAUDE_PARAMS, 'plugins': HybridPolicy(include_contributions=False).plugins_portable(), 'strategy': 'safety_first', 'cap': .6}]
        hy = HybridPolicy(include_contributions=False)
        for i in range(300):
            o = rand_obs(r); k = i % 3; pol = pols[k]; prev = r.choice(ACTIONS + [None]); s, f = score(pol['params'], o, prev)
            if k == 2: s, _ = aggregate(s, f, pol['plugins'], 'safety_first', .6)
            cases.append({'o': o, 'pol': pol, 'prev': prev, 's': s})
        js = "const E=require('%s/pd_engine.js');const c=JSON.parse(require('fs').readFileSync(0,'utf8'));let m=0;for(const k of c){let {s,f}=E.score(k.pol.params,k.o,k.prev);if(k.pol.plugins)({s}=E.aggregate(s,f,k.pol.plugins,k.pol.strategy,k.pol.cap));for(const a of E.ACTIONS)m=Math.max(m,Math.abs(s[a]-k.s[a]));}console.log(m)" % ROOT
        out = subprocess.run(['node', '-e', js], input=json.dumps(cases), capture_output=True, text=True); self.assertEqual(out.returncode, 0, out.stderr); self.assertLess(float(out.stdout), 1e-9)
class Integration(unittest.TestCase):
    def test_all_contributions_present_and_valid(self):
        h = HybridPolicy(); owners = {p['owner'] for p in h.plugins}; self.assertEqual(owners, {'claude', 'chatgpt', 'gemini', 'grok'}); self.assertEqual(len(h.plugins), 18)
    def test_avatars_discovered_and_run(self):
        from training_sandbox.evaluate import avatars
        av = avatars(); self.assertTrue({'baseline', 'claude', 'hybrid', 'chatgpt', 'gemini', 'grok'} <= set(av))
        for n, f in av.items():
            m = Sim(dict(SC, ticks=150), 5, f).run(); self.assertTrue(0 <= m['composite'] <= 1, n)
    def test_synthesis_adopted_config_is_valid(self):
        cfg = json.load(open(os.path.join(ROOT, 'hybrid_config.json'))); h = HybridPolicy(config=cfg); self.assertIn('base_params', cfg); self.assertIn(cfg['strategy'], ('safety_first', 'priority', 'weighted_sum'))
        rep = json.load(open(os.path.join(ROOT, 'training_sandbox', 'reports', 'synthesis_report.json'))); self.assertGreaterEqual(rep['heldout'][rep['adopted']], rep['heldout']['claude_only'])
    def test_contributions_do_not_touch_locked_files(self): self.assertTrue(integrity.verify())
    @unittest.skipUnless(shutil.which('node'), 'node missing')
    def test_js_python_parity_full_hybrid(self):
        h = HybridPolicy(); r = random.Random(7); cases = []
        for _ in range(300):
            o = rand_obs(r); prev = r.choice(ACTIONS + [None]); s, f = score(h.params, o, prev); s, _ = aggregate(s, f, h.plugins_portable(), h.cfg['strategy'], h.cfg.get('cap', .6)); cases.append({'o': o, 'prev': prev, 's': s})
        pol = {'params': h.params, 'plugins': h.plugins_portable(), 'strategy': h.cfg['strategy'], 'cap': h.cfg.get('cap', .6)}
        js = "const E=require('%s/pd_engine.js');const d=JSON.parse(require('fs').readFileSync(0,'utf8'));let m=0;for(const k of d.c){const p=d.pol;let {s,f}=E.score(p.params,k.o,k.prev);({s}=E.aggregate(s,f,p.plugins,p.strategy,p.cap));for(const a of E.ACTIONS)m=Math.max(m,Math.abs(s[a]-k.s[a]));}console.log(m)" % ROOT
        out = subprocess.run(['node', '-e', js], input=json.dumps({'c': cases, 'pol': pol}), capture_output=True, text=True); self.assertEqual(out.returncode, 0, out.stderr); self.assertLess(float(out.stdout), 1e-9)
if __name__ == '__main__': unittest.main(verbosity=2)
