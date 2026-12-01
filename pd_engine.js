/* Primal Divinity policy engine (contract v1) - 1:1 mirror of training_sandbox/policy_engine.py */
(function (root) {
  const ACTIONS = ['eat','forage','drink','rest','flee','gather','craft','socialize','worship','explore','hunt','tame','build'];
  const TRAIT_FX = {curious:{explore:.3,craft:.25},cautious:{flee:.3,hunt:-.2},aggressive:{hunt:.3,flee:-.2},intelligent:{craft:.1,gather:.05},inventive:{craft:.3},social:{socialize:.3},devoted:{worship:.35},resilient:{rest:-.1,flee:-.05}};
  const PERS_FX = {explore:['curiosity',.2],socialize:['sociability',.2],worship:['devotion',.2],gather:['diligence',.15],hunt:['boldness',.15]};
  const OPS = {'>':(a,b)=>a>b,'<':(a,b)=>a<b,'>=':(a,b)=>a>=b,'<=':(a,b)=>a<=b};
  const SAFETY = ['flee','eat','drink','rest'];
  function features(o) {
    const n = o.needs, i = o.inv, mats = i.wood + i.stone + (i.bone || 0);
    return {u_food:1-n.food,u_water:1-n.water,u_energy:1-n.energy,u_social:1-n.social,threat:Math.max(0,1-o.threat_dist/8),threat_mem:+o.threat_mem,
      has_food:+(i.food>0),stock_gap:Math.max(0,1-(i.wood+i.stone)/6),has_mats:+(mats>=2),has_offering:+(i.food>=2),herb_near:+o.herb_near,
      humans_near:+(o.humans_near>0),need_home:+(i.wood>=4&&!o.has_home),night:+(o.tod>0.7),surplus:+(Math.min(n.food,n.water,n.energy)>0.6),belief:o.belief};
  }
  function baseUtility(f) {
    return {eat:f.u_food*f.has_food,forage:f.u_food*(1-0.7*f.has_food),drink:f.u_water,rest:f.u_energy*(0.7+0.3*f.night),flee:Math.max(f.threat,0.25*f.threat_mem),
      gather:0.5*f.stock_gap,craft:0.4*f.has_mats,socialize:f.u_social*f.humans_near,worship:f.has_offering*(0.15+0.5*f.belief),explore:0.25,
      hunt:0.9*f.u_food*f.herb_near,tame:0.3*f.herb_near*f.has_food,build:0.4*f.need_home};
  }
  function score(p, o, prev) {
    p = p || {}; const f = features(o), base = baseUtility(f), curve = p.curve||{}, mult = p.mult||{}, bias = p.bias||{}, sacts = p.surplus_actions||[], s = {};
    for (const a of ACTIONS) {
      const b = base[a];
      if (b <= 0 && a !== 'explore') { s[a] = 0; continue; }
      let v = (a in mult ? mult[a] : 1) * Math.pow(b, a in curve ? curve[a] : 1) + (bias[a]||0);
      for (const t of o.traits) v += (TRAIT_FX[t] && TRAIT_FX[t][a]) || 0;
      if (PERS_FX[a]) v += o.personality[PERS_FX[a][0]] * PERS_FX[a][1];
      if (f.surplus && sacts.includes(a)) v += p.surplus_bonus||0;
      v += (p.q_weight||0) * ((o.q && o.q[a]) || 0);
      if (a === prev) v += p.hysteresis||0;
      s[a] = v;
    }
    return {s, f};
  }
  function aggregate(scores, f, plugins, strategy, cap) {
    strategy = strategy || 'safety_first'; cap = cap == null ? 0.6 : cap;
    const base = baseUtility(f), out = Object.assign({}, scores), conflicts = [], contrib = {};
    ACTIONS.forEach(a => contrib[a] = []);
    for (const pl of plugins) if ((pl.when||[]).every(([k,op,v]) => OPS[op](f[k], v)))
      for (const a in pl.delta) if (contrib[a]) contrib[a].push([pl.weight*pl.delta[a], pl.priority||0, pl.name]);
    const threatMode = f.threat > 0.5;
    for (const a of ACTIONS) {
      let c = contrib[a]; if (!c.length) continue;
      if (c.some(x=>x[0]>0.05) && c.some(x=>x[0]<-0.05)) {
        conflicts.push({action:a,strategy,plugins:c.map(x=>x[2])});
        if (strategy === 'priority') { const top = Math.max(...c.map(x=>x[1])); c = c.filter(x=>x[1]===top); }
      }
      if (strategy === 'safety_first') {
        if (SAFETY.includes(a) && base[a] >= 0.6) c = c.filter(x=>x[0]>0);
        if (threatMode && a !== 'flee') c = c.filter(x=>x[0]<0 || base[a]<=0);
      }
      const tot = Math.max(-cap, Math.min(cap, c.reduce((t,x)=>t+x[0],0)));
      if (base[a] > 0 || a === 'explore') out[a] += tot;
    }
    return {s: out, conflicts};
  }
  function choose(s, rng, temp) {
    if (!temp || temp <= 0) { let best = ACTIONS[0]; for (const a of ACTIONS) if (s[a] > s[best]) best = a; return best; }
    const ws = ACTIONS.map(a => Math.exp(s[a]/temp)); let r = rng()*ws.reduce((a,b)=>a+b, 0);
    for (let i = 0; i < ACTIONS.length; i++) { r -= ws[i]; if (r <= 0) return ACTIONS[i]; }
    return ACTIONS[ACTIONS.length-1];
  }
  /* policy = {name, params, plugins?, strategy?, cap?} */
  function decide(pol, o, prev, rng) {
    let {s, f} = score(pol.params, o, prev), conflicts = [];
    if (pol.plugins && pol.plugins.length) ({s, conflicts} = aggregate(s, f, pol.plugins, pol.strategy, pol.cap));
    return {s, f, conflicts, act: choose(s, rng, (pol.params||{}).temperature||0)};
  }
  const api = {ACTIONS, TRAIT_FX, PERS_FX, features, baseUtility, score, aggregate, choose, decide};
  root.PD = Object.assign(root.PD || {}, api); if (typeof module !== 'undefined') module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
