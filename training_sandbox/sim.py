"""Headless Primal Divinity core for the Training Sandbox. IMMUTABLE (hash-checked). Same contract as index.html."""
import random, math
from .policy_engine import CONTRACT, ACTIONS, choose
TRAITS = CONTRACT['traits']['list']; PF = CONTRACT['personality']
RECIPES = {tuple(k.split('+')): v for k, v in CONTRACT['knowledge']['recipes'].items()}
METRICS = CONTRACT['evaluation']['metrics']; W = CONTRACT['evaluation']['composite_weights']
cheb = lambda a, b: max(abs(a[0] - b[0]), abs(a[1] - b[1]))

class Sim:
    def __init__(self, sc, seed, policy_factory, trace_n=3):
        self.sc, self.rng, self.t, self.S = sc, random.Random(seed), 0, sc.get('size', 36)
        S, r = self.S, self.rng
        self.water, self.obj, self.trace = set(), {}, []
        for _ in range(2):
            cx, cy, rad = r.randrange(6, S - 6), r.randrange(6, S - 6), 3.5 * sc.get('water', 1.0) + 0.5
            for x in range(S):
                for y in range(S):
                    if (x - cx) ** 2 + (y - cy) ** 2 <= rad ** 2: self.water.add((x, y))
        land = [(x, y) for x in range(S) for y in range(S) if (x, y) not in self.water]
        self.land = land
        self.shore = [p for p in land if any((p[0] + dx, p[1] + dy) in self.water for dx in (-1, 0, 1) for dy in (-1, 0, 1))]
        def put(kind, n):
            for _ in range(int(n)):
                p = r.choice(land)
                if p not in self.obj: self.obj[p] = [kind, 1, 0]
        put('bush', sc.get('food', 1.0) * 26); put('tree', 30); put('rock', 20)
        self.altar = r.choice([p for p in land if 10 < p[0] < S - 10 and 10 < p[1] < S - 10 and p not in self.obj])
        sp = r.choice(land)
        self.agents = [self.new_agent(i, sp) for i in range(sc['agents'])]
        self.preds = [{'p': r.choice(land), 'cd': 0} for _ in range(sc['predators'])]
        self.herbs = [r.choice(land) for _ in range(6)]
        self.ev = dict(hits=0, episodes=0, rituals=0, shares=0, discoveries=0, socials=0, interrupts=0, decisions=0, consumed=0, tamed=0, homes=0, doctrine=0)
        self.sat = []; self.trace_n = trace_n; self.policy = policy_factory()

    def new_agent(self, i, sp):
        r = self.rng; tr = r.sample(TRAITS, 2); pers = {d: PF['baseline'] + r.uniform(-PF['jitter'], PF['jitter']) for d in PF['dims']}
        for t in tr:
            for d, v in PF['from_traits'].get(t, {}).items(): pers[d] += v
        pers = {d: min(1, max(0, v)) for d, v in pers.items()}
        p = (min(self.S - 1, max(0, sp[0] + r.randint(-2, 2))), min(self.S - 1, max(0, sp[1] + r.randint(-2, 2))))
        while p in self.water: p = r.choice(self.land)
        return dict(id=i, pos=p, hp=100.0, alive=True, traits=tr, pers=pers, age=0,
                    needs=dict(food=0.8, water=0.8, energy=0.9, safety=0.8, social=0.6), inv=dict(food=1, wood=0, stone=0, bone=0),
                    know=set(), belief=0.2 + 0.4 * ('devoted' in tr), known=dict(food=set(), water=set(), wood=set(), stone=set()),
                    visited=set(), task=None, prev=None, home=False, q={}, thr_t=-999, in_thr=False, failed=set(), tools=set(), trust=0)

    # ---------- observation ----------
    def see(self, a):
        px, py = a['pos']
        for p, o in self.obj.items():
            if cheb(p, a['pos']) <= 9:
                k = {'bush': 'food', 'tree': 'wood', 'rock': 'stone'}[o[0]]
                if o[0] != 'bush' or o[1] > 0: a['known'][k].add(p)
        for p in self.shore:
            if cheb(p, a['pos']) <= 9: a['known']['water'].add(p)
    def nearest(self, a, k):
        s = a['known'][k]
        if not s: return None, 99
        p = min(s, key=lambda q: cheb(q, a['pos'])); return p, cheb(p, a['pos'])
    def nearest_pred(self, a):
        d = [cheb(p['p'], a['pos']) for p in self.preds]; return min(d) if d and min(d) <= 9 else 99
    def observe(self, a):
        self.see(a)
        return dict(needs=a['needs'], health=a['hp'], age=a['age'], tod=(self.t % 240) / 240, threat_dist=self.nearest_pred(a),
                    threat_mem=float(self.t - a['thr_t'] < 60), dist={k: self.nearest(a, k)[1] for k in a['known']}, inv=a['inv'],
                    altar_dist=cheb(self.altar, a['pos']), humans_near=sum(1 for b in self.agents if b is not a and b['alive'] and cheb(b['pos'], a['pos']) <= 5),
                    herb_near=float(any(cheb(h, a['pos']) <= 8 for h in self.herbs)), knowledge_n=len(a['know']), belief=a['belief'],
                    has_home=a['home'], traits=a['traits'], personality=a['pers'], q=a['q'])

    # ---------- movement / tasks ----------
    def step_to(self, a, tgt):
        x, y = a['pos']; dx, dy = (tgt[0] > x) - (tgt[0] < x), (tgt[1] > y) - (tgt[1] < y)
        for c in ((dx, dy), (dx, 0), (0, dy), (dy, dx), (-dy, dx), (dy, -dx)):
            n = (x + c[0], y + c[1])
            if c != (0, 0) and 0 <= n[0] < self.S and 0 <= n[1] < self.S and n not in self.water:
                a['pos'] = n; a['visited'].add(n); return True
        return False
    def make_task(self, a, act):
        r, tgt, dur = self.rng, None, 1
        if act == 'eat': dur = 2
        elif act == 'forage': tgt, _ = self.nearest(a, 'food'); dur = 2
        elif act == 'drink': tgt, _ = self.nearest(a, 'water'); dur = 2
        elif act == 'rest': dur = 8
        elif act == 'flee':
            ps = min(self.preds, key=lambda p: cheb(p['p'], a['pos']))['p']
            tgt = (min(self.S - 1, max(0, a['pos'][0] + (a['pos'][0] - ps[0]) * 3 + r.randint(-2, 2))), min(self.S - 1, max(0, a['pos'][1] + (a['pos'][1] - ps[1]) * 3 + r.randint(-2, 2))))
        elif act == 'gather': k = 'wood' if a['inv']['wood'] <= a['inv']['stone'] else 'stone'; tgt, _ = self.nearest(a, k); dur = 3
        elif act == 'craft': dur = 4
        elif act == 'socialize':
            o = [b for b in self.agents if b is not a and b['alive']]; tgt = min(o, key=lambda b: cheb(b['pos'], a['pos']))['pos'] if o else None; dur = 2
        elif act == 'worship': tgt, dur = self.altar, 5
        elif act == 'explore': tgt = self.rand_land(a, 12); dur = 1
        elif act in ('hunt', 'tame'):
            hs = [h for h in self.herbs if cheb(h, a['pos']) <= 8]; tgt = hs[0] if hs else None; dur = 3
        elif act == 'build': dur = 6
        if act in ('forage', 'drink', 'gather', 'socialize', 'hunt', 'tame') and tgt is None: act = 'explore'; tgt = self.rand_land(a, 12); dur = 1
        return dict(a=act, tgt=tgt, dur=dur, stuck=0, ttl=30, n0=sum(a['needs'].values()))

    def rand_land(self, a, rad):
        c = [p for p in self.land if 4 <= cheb(p, a['pos']) <= rad]; return self.rng.choice(c) if c else a['pos']

    def finish(self, a, tk):
        act, r, inv, n = tk['a'], self.rng, a['inv'], a['needs']; disc = 0; dmg = 0
        if act == 'eat' and inv['food'] > 0: inv['food'] -= 1; n['food'] = min(1, n['food'] + 0.5); self.ev['consumed'] += 1
        elif act == 'forage':
            o = self.obj.get(tk['tgt'])
            if o and o[0] == 'bush' and o[1] > 0: o[1] = 0; o[2] = self.t + self.sc.get('regrow', 40); inv['food'] += 2; self.ev['consumed'] += 1
            else: a['known']['food'].discard(tk['tgt'])
        elif act == 'drink' and tk['tgt'] and any((tk['tgt'][0] + dx, tk['tgt'][1] + dy) in self.water for dx in (-1, 0, 1) for dy in (-1, 0, 1)): n['water'] = min(1, n['water'] + 0.7); self.ev['consumed'] += 1
        elif act == 'rest': n['energy'] = min(1, n['energy'] + 0.5 + 0.2 * a['home'])
        elif act == 'gather': k = 'wood' if tk['tgt'] and self.obj.get(tk['tgt'], ['', 0])[0] == 'tree' else 'stone'; inv[k] += 1 + ('axe' in a['tools']); n['energy'] -= 0.03
        elif act == 'craft':
            m = [k for k in ('wood', 'stone', 'bone') for _ in range(inv[k])]
            if len(m) >= 2:
                combo = tuple(sorted(r.sample(m, 2))); rec = RECIPES.get(combo)
                if combo in a['failed'] and r.random() < 0.8: pass
                elif rec:
                    for k in combo: inv[k] -= 1
                    if rec not in a['know']: a['know'].add(rec); disc = 1; self.ev['discoveries'] += 1
                    a['tools'].add(rec)
                else:
                    a['failed'].add(combo)
                    if r.random() < 0.25: inv[combo[0]] -= 1
        elif act == 'socialize':
            o = [b for b in self.agents if b is not a and b['alive'] and cheb(b['pos'], a['pos']) <= 2]
            if o:
                b = o[0]; n['social'] = min(1, n['social'] + 0.4); b['needs']['social'] = min(1, b['needs']['social'] + 0.4); self.ev['socials'] += 1
                miss = list(a['know'] - b['know'])
                if miss and r.random() < (0.9 if 'intelligent' in a['traits'] else 0.7): b['know'].add(r.choice(miss)); self.ev['shares'] += 1
        elif act == 'worship' and inv['food'] >= 2:
            inv['food'] -= 2; self.ev['rituals'] += 1; u = r.random(); pb = self.sc.get('p_bless', 0.4)
            if u < pb: a['belief'] = min(1, a['belief'] + 0.2); a['hp'] = min(100, a['hp'] + 10); n['safety'] = min(1, n['safety'] + 0.3); self.ev['doctrine'] += r.random() < 0.5
            elif u < pb + 0.2: a['belief'] = max(0, a['belief'] - 0.05); dmg = 1
            else: a['belief'] = max(0, a['belief'] - 0.03)
        elif act == 'hunt':
            hs = [h for h in self.herbs if cheb(h, a['pos']) <= 2]
            if hs and r.random() < 0.4 + 0.3 * ('spear' in a['tools']) + 0.2 * a['pers']['boldness']: self.herbs.remove(hs[0]); inv['food'] += 3; inv['bone'] += 1; self.herbs.append(r.choice(self.land))
            n['energy'] -= 0.1
        elif act == 'tame':
            if inv['food'] > 0 and any(cheb(h, a['pos']) <= 2 for h in self.herbs):
                inv['food'] -= 1; a['trust'] += 0.34
                if a['trust'] >= 1: a['trust'] = 0; self.ev['tamed'] += 1; n['safety'] = min(1, n['safety'] + 0.3)
        elif act == 'build' and inv['wood'] >= 4: inv['wood'] -= 4; a['home'] = True; self.ev['homes'] += 1; n['safety'] = min(1, n['safety'] + 0.3)
        r_ = (sum(n.values()) - tk['n0']) / 5 + 0.5 * disc - 0.3 * dmg; q = a['q']; q[act] = q.get(act, 0) + CONTRACT['learning']['alpha'] * (r_ - q.get(act, 0))

    # ---------- tick ----------
    def tick(self):
        self.t += 1; t, r, ev = self.t, self.rng, self.ev
        if self.sc.get('shock') == 'famine' and t == self.sc['ticks'] // 2:
            for p, o in self.obj.items():
                if o[0] == 'bush' and r.random() < 0.7: o[1], o[2] = 0, 10 ** 9
        for o in self.obj.values():
            if o[0] == 'bush' and o[1] == 0 and t >= o[2]: o[1] = 1
        for h in range(len(self.herbs)):
            if r.random() < 0.5: p = self.herbs[h]; n = (p[0] + r.randint(-1, 1), p[1] + r.randint(-1, 1)); self.herbs[h] = n if 0 <= n[0] < self.S and 0 <= n[1] < self.S and n not in self.water else p
        alive = [a for a in self.agents if a['alive']]
        for pr in self.preds:
            pr['cd'] = max(0, pr['cd'] - 1)
            tg = min(alive, key=lambda a: cheb(a['pos'], pr['p']), default=None)
            if tg and cheb(tg['pos'], pr['p']) <= 6 and pr['cd'] < 3 and r.random() < 0.5:
                x, y = pr['p']; n = (x + (tg['pos'][0] > x) - (tg['pos'][0] < x), y + (tg['pos'][1] > y) - (tg['pos'][1] < y))
                if n not in self.water: pr['p'] = n
                if cheb(tg['pos'], pr['p']) <= 1 and pr['cd'] == 0: tg['hp'] -= 12; pr['cd'] = 6; ev['hits'] += 1; tg['needs']['safety'] = max(0, tg['needs']['safety'] - 0.4); tg['q']['flee'] = tg['q'].get('flee', 0) + 0.05
            elif r.random() < 0.5:
                n = (pr['p'][0] + r.randint(-1, 1), pr['p'][1] + r.randint(-1, 1))
                if 0 <= n[0] < self.S and 0 <= n[1] < self.S and n not in self.water: pr['p'] = n
        for a in alive:
            n = a['needs']; a['age'] += 1
            n['food'] -= 0.0045; n['water'] -= 0.0055; n['energy'] -= 0.0025; n['social'] -= 0.002; n['safety'] = min(1, n['safety'] + 0.004)
            for k in n: n[k] = min(1, max(0, n[k]))
            if min(n['food'], n['water']) <= 0: a['hp'] -= 1.5
            elif min(n.values()) > 0.3: a['hp'] = min(100, a['hp'] + 0.3)
            if a['hp'] <= 0: a['alive'] = False; continue
            o = self.observe(a); thr = max(0, 1 - o['threat_dist'] / 8)
            if thr > 0.4 and not a['in_thr']: ev['episodes'] += 1; a['thr_t'] = t
            a['in_thr'] = thr > 0.4
            if thr > 0.4: a['thr_t'] = t
            tk = a['task']
            if tk is None or (thr > 0.5 and tk['a'] != 'flee'):
                if tk is not None: ev['interrupts'] += 1
                s, f, act = self.policy.act(o, a['prev'], r); ev['decisions'] += 1
                if a['id'] < self.trace_n: self.trace.append(dict(tick=t, agent=a['id'], top3=sorted(((k, round(v, 3)) for k, v in s.items()), key=lambda x: -x[1])[:3], chosen=act, conflicts=getattr(self.policy, 'conflicts', [])))
                a['task'] = tk = self.make_task(a, act); a['prev'] = tk['a']
            if tk['tgt'] and cheb(a['pos'], tk['tgt']) > 1:
                if not self.step_to(a, tk['tgt']): tk['stuck'] += 1
                tk['ttl'] -= 1
                if tk['stuck'] > 3 or tk['ttl'] <= 0: a['task'] = None
                continue
            tk['dur'] -= 1
            if tk['dur'] <= 0: self.finish(a, tk); a['task'] = None
        al = [a for a in self.agents if a['alive']]
        self.sat.append(sum(sum(a['needs'].values()) / 5 for a in al) / max(1, len(al)))

    def run(self):
        for _ in range(self.sc['ticks']): self.tick()
        return self.metrics()

    def metrics(self):
        e, n, T = self.ev, len(self.agents), self.sc['ticks']; c = lambda v: round(max(0.0, min(1.0, v)), 4); h = len(self.sat) // 2
        m = dict(survival_rate=sum(a['alive'] for a in self.agents) / n,
                 resource_efficiency=sum(self.sat) / max(1, len(self.sat)),
                 crafting_discovery=len({k for a in self.agents for k in a['know']}) / len(set(RECIPES.values())),
                 exploration=len(set().union(*[a['visited'] for a in self.agents])) / (self.S ** 2 - len(self.water)),
                 threat_response=1 - min(1, e['hits'] / max(1, e['episodes'])),
                 social_cooperation=e['socials'] / (n * T / 60), ritual_frequency=e['rituals'] / (n * T / 120),
                 adaptability=(sum(self.sat[h:]) / max(1, len(self.sat) - h)) / max(1e-6, sum(self.sat[:h]) / max(1, h)),
                 knowledge_transfer=e['shares'] / max(1, n * 2), decision_consistency=1 - e['interrupts'] / max(1, e['decisions']))
        m = {k: c(v) for k, v in m.items()}; m['composite'] = round(sum(W[k] * m[k] for k in W), 4); return m
