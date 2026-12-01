/* Primal Divinity core simulation (no DOM). Used by index.html and by the node headless tests. */
(function (root) {
  const E = root.PD || (typeof require !== 'undefined' ? require('./pd_engine.js') : null);
  const TERR = {grass:0,dirt:1,sand:2,mud:3,stone:4,ash:5,shallow:6,deep:7,lava:8};
  const TRAITS = ['curious','cautious','aggressive','intelligent','inventive','social','devoted','resilient'];
  const DIMS = ['boldness','sociability','curiosity','devotion','diligence'];
  const FROM = {curious:{curiosity:.25},inventive:{curiosity:.1},aggressive:{boldness:.2},cautious:{boldness:-.25},resilient:{boldness:.1,diligence:.1},social:{sociability:.3},devoted:{devotion:.3},intelligent:{diligence:.05}};
  const RECIPES = {'stone+wood':'axe','stone+stone':'knife','wood+wood':'torch','bone+wood':'spear'};
  const SPR_M = ['man_a','man_b','man_c','man_d','hunter','guard'], SPR_F = ['woman_a','woman_b','woman_c','woman_d','crafter'];
  const SYL = ['ka','ru','mo','ta','ne','bo','li','sa','du','vo','ra','gi'];
  const cheb = (a, b) => Math.max(Math.abs(a.x-b.x), Math.abs(a.y-b.y));
  function mulberry(s) { return function () { s |= 0; s = s + 0x6D2B79F5 | 0; let t = Math.imul(s ^ s >>> 15, 1 | s); t = t + Math.imul(t ^ t >>> 7, 61 | t) ^ t; return ((t ^ t >>> 14) >>> 0) / 4294967296; }; }
  function vnoise(seed, W, H, sc) {
    const r = mulberry(seed), gw = Math.ceil(W/sc)+2, gh = Math.ceil(H/sc)+2, g = Array.from({length:gw*gh}, r), o = new Float32Array(W*H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const fx = x/sc, fy = y/sc, ix = fx|0, iy = fy|0, tx = fx-ix, ty = fy-iy, sx = tx*tx*(3-2*tx), sy = ty*ty*(3-2*ty), q = (a, b) => g[(iy+b)*gw+ix+a];
      o[y*W+x] = (q(0,0)*(1-sx)+q(1,0)*sx)*(1-sy) + (q(0,1)*(1-sx)+q(1,1)*sx)*sy;
    }
    return o;
  }

  function create(opt) {
    opt = Object.assign({seed:7, W:64, H:44, humans:12, predators:2, herbs:6, p_bless:0.4, food:1, regrow:40, ritual_ticks:25}, opt || {});
    const G = {opt, W:opt.W, H:opt.H, t:0, rng:mulberry(opt.seed), terr:null, objs:new Map(), shrines:[], huts:[], humans:[], dinos:[], fx:[], log:[], trace:[], stats:{actions:{}}, nid:0,
      weather:'clear', ritual:null, askGod:false, policy:{name:'baseline', params:{}}, doctrine:{lightning_is_approval:0, offering_brings_luck:0, pond_is_pure:0, beast_is_guardian:0},
      ev:{hits:0,episodes:0,rituals:0,shares:0,discoveries:0,socials:0,interrupts:0,decisions:0,tamed:0,homes:0,births:0,deaths:0}, sat:[], dirty:true, shore:[]};
    const {W, H} = G, r = G.rng, idx = (x, y) => y*W+x;
    G.k = idx; G.inb = (x, y) => x >= 0 && y >= 0 && x < W && y < H;
    // ---- terrain ----
    const n1 = vnoise(opt.seed, W, H, 11), n2 = vnoise(opt.seed+1, W, H, 5), n3 = vnoise(opt.seed+2, W, H, 2.5), m = vnoise(opt.seed+3, W, H, 8);
    G.terr = new Uint8Array(W*H);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const d = Math.hypot((x-W/2)/(W/2), (y-H/2)/(H/2)), h = 0.6*n1[idx(x,y)]+0.3*n2[idx(x,y)]+0.1*n3[idx(x,y)] + 0.22 - 0.5*d*d, mm = m[idx(x,y)];
      G.terr[idx(x,y)] = h < 0.26 ? 7 : h < 0.34 ? 6 : h < 0.38 ? 2 : h > 0.68 ? 4 : (mm > 0.6 && h < 0.5) ? 3 : mm < 0.3 ? 1 : 0;
    }
    const vx = Math.floor(W*0.78), vy = Math.floor(H*0.28);
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) { const d = Math.hypot(x-vx, y-vy), t = G.terr[idx(x,y)]; if (t < 6 && d < 6) G.terr[idx(x,y)] = d < 1.6 ? 8 : 5; }
    G.walk = (x, y) => G.inb(x, y) && G.terr[idx(x,y)] < 6;
    G.isWater = (x, y) => G.inb(x, y) && (G.terr[idx(x,y)] === 6 || G.terr[idx(x,y)] === 7);
    const land = () => { const a = []; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (G.walk(x,y) && G.terr[idx(x,y)] !== 5) a.push({x,y}); return a; };
    G.land = land;
    let sp = {x:W>>1, y:H>>1}, best = 1e9; for (const p of G.land()) { const d = Math.hypot(p.x-W/2, p.y-H/2); if (d < best && G.terr[idx(p.x,p.y)] === 0) { best = d; sp = p; } }
    G.spawn = sp;
    // ---- vegetation / resources ----
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const t = G.terr[idx(x,y)], q = r(); if (Math.abs(x-sp.x) < 2 && Math.abs(y-sp.y) < 2) continue;
      let k = null;
      if ((t === 0) && n3[idx(x,y)] > 0.55 && q < 0.35 * (opt.food > 0 ? 1 : 0)) k = 'tree'; else if (t === 0 && q < 0.06*opt.food) k = 'bush';
      else if ((t === 4 || t === 1) && q < 0.07) k = 'rock'; else if ((t === 3 || t === 0) && q > 0.985) k = 'mush'; else if (t === 3 && q < 0.08) k = 'tree';
      if (k) G.objs.set(idx(x,y), {k, x, y, v:(r()*3)|0, fruit:1, regrow:0});
    }
    // ---- shrines ----
    const al = {x:Math.min(W-3, sp.x+6), y:sp.y}; let ap = G.land().filter(p => G.terr[idx(p.x,p.y)] === 0).sort((a, b) => cheb(a, al) - cheb(b, al))[0] || sp;
    G.objs.delete(idx(ap.x, ap.y)); G.shrines.push({k:'altar', x:ap.x, y:ap.y});
    const lk = (() => { for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (G.terr[idx(x,y)] === 0 && G.isWater(x+1,y)) return {x,y}; })(); if (lk) G.shrines.push({k:'pond', x:lk.x, y:lk.y});
    // ---- methods ----
    G.randLand = (c, rad) => { const a = G.land().filter(p => cheb(p, c) >= 4 && cheb(p, c) <= rad); return a.length ? a[(r()*a.length)|0] : {x:c.x, y:c.y}; };
    G.recalcShore = () => { G.shore = []; for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) if (G.walk(x,y) && [-1,0,1].some(dx => [-1,0,1].some(dy => G.isWater(x+dx,y+dy)))) G.shore.push({x,y}); G.dirty = false; };
    G.log_ = (txt) => { G.log.unshift({t:G.t, txt}); if (G.log.length > 60) G.log.pop(); };
    G.mem = (a, txt) => { a.mem.unshift({t:G.t, txt}); if (a.mem.length > 24) a.mem.pop(); };
    G.addHuman = (x, y, o) => {
      o = o || {}; const tr = o.traits || (() => { const p = TRAITS.slice(); const a = p.splice((r()*p.length)|0, 1)[0]; return [a, p[(r()*p.length)|0]]; })();
      const pers = {}; DIMS.forEach(d => pers[d] = 0.5 + (r()-0.5)*0.3); tr.forEach(t => Object.entries(FROM[t]||{}).forEach(([d, v]) => pers[d] += v)); DIMS.forEach(d => pers[d] = Math.max(0, Math.min(1, pers[d])));
      const female = r() < 0.5, a = {id:G.nid++, name:SYL[(r()*12)|0]+SYL[(r()*12)|0], female, spr:o.child ? (r()<.5?'child_a':'child_b') : (female?SYL_F():SYL_M()), child:!!o.child, x, y, px:x, py:y, dir:0, hp:100, alive:true, removed:false, age:0, traits:tr, pers,
        needs:{food:.8,water:.8,energy:.9,safety:.8,social:.6}, inv:{food:1,wood:0,stone:0,bone:0}, know:new Set(), belief:o.belief != null ? o.belief : 0.2+0.4*(tr.includes('devoted')?1:0),
        known:{food:new Set(),water:new Set(),wood:new Set(),stone:new Set()}, visited:new Set(), task:null, prev:null, home:false, q:{}, thr_t:-999, in_thr:false, thr_n:0, bless_n:0, failed:new Set(), tools:new Set(), trust:0, bonds:{}, mem:[], act:'idle', skill:{gather:0,craft:0,hunt:0}};
      G.humans.push(a); return a;
    };
    const SYL_M = () => SPR_M[(r()*SPR_M.length)|0], SYL_F = () => SPR_F[(r()*SPR_F.length)|0];
    G.addDino = (k, x, y, owner) => { const d = {id:G.nid++, k, x, y, px:x, py:y, dir:0, cd:0, owner:owner == null ? null : owner, anim:'idle'}; G.dinos.push(d); return d; };
    for (let i = 0; i < opt.humans; i++) { const p = G.randLand(sp, 3); G.addHuman(Math.min(W-1, Math.max(0, p.x)), p.y); }
    for (let i = 0; i < opt.predators; i++) { const p = G.randLand(sp, 22); G.addDino('rex', p.x, p.y); }
    for (let i = 0; i < opt.herbs; i++) { const p = G.randLand(sp, 16); G.addDino('trike', p.x, p.y); }
    G.recalcShore();

    // ---- observation ----
    const see = a => { for (const o of G.objs.values()) if (cheb(o, a) <= 9) { const k = {bush:'food',mush:'food',tree:'wood',rock:'stone'}[o.k]; if ((o.k !== 'bush' && o.k !== 'mush') || o.fruit > 0) a.known[k].add(idx(o.x,o.y)); }
      if (G.dirty) G.recalcShore(); for (const p of G.shore) if (cheb(p, a) <= 9) a.known.water.add(idx(p.x,p.y)); };
    const nearest = (a, k) => { let b = null, bd = 99; for (const key of a.known[k]) { const p = {x:key%W, y:(key/W)|0}, d = cheb(p, a); if (d < bd) { bd = d; b = p; } } return [b, bd]; };
    const predDist = a => { let m = 99; for (const d of G.dinos) if (d.k === 'rex') m = Math.min(m, cheb(d, a)); return m <= 9 ? m : 99; };
    const nearShrine = a => G.shrines.reduce((b, s) => (!b || cheb(s, a) < cheb(b, a)) ? s : b, null);
    G.observe = a => { see(a); const wild = G.dinos.some(d => d.k === 'trike' && cheb(d, a) <= 8), sh = nearShrine(a);
      return {needs:a.needs, health:a.hp, age:a.age, tod:(G.t%240)/240, threat_dist:predDist(a), threat_mem:+(G.t-a.thr_t<60), inv:a.inv, altar_dist:sh?cheb(sh,a):99,
        humans_near:G.humans.filter(b => b !== a && b.alive && cheb(b, a) <= 5).length, herb_near:+wild, knowledge_n:a.know.size, belief:a.belief, has_home:a.home, traits:a.traits, personality:a.pers, q:a.q}; };

    // ---- tasks ----
    const D8 = [[1,0],[-1,0],[0,1],[0,-1],[1,1],[-1,1],[1,-1],[-1,-1]];
    const bfs = (a, t) => { const s0 = idx(a.x, a.y), prev = new Map([[s0, -1]]), q = [s0]; let goal = -1;
      for (let h = 0; h < q.length && h < 4000; h++) { const c = q[h], cx = c % W, cy = (c / W) | 0; if (Math.max(Math.abs(cx-t.x), Math.abs(cy-t.y)) <= 1) { goal = c; break; }
        for (const [dx, dy] of D8) { const nx = cx+dx, ny = cy+dy; if (!G.walk(nx, ny)) continue; const n = idx(nx, ny); if (prev.has(n)) continue; const o = G.objs.get(n); if (o && (o.k === 'tree' || o.k === 'rock')) continue; prev.set(n, c); q.push(n); } }
      if (goal < 0) return null; const p = []; for (let c = goal; c !== s0; c = prev.get(c)) p.push({x:c%W, y:(c/W)|0}); return p.reverse(); };
    const stepTo = (a, t, tk) => { if (!tk.path) { tk.path = bfs(a, t); if (!tk.path) { tk.nopath = true; return false; } } const nx = tk.path[0]; if (!nx) return true;
      if (!G.walk(nx.x, nx.y) || cheb(nx, a) > 1) { tk.path = null; return false; } const dx = nx.x-a.x, dy = nx.y-a.y; a.px = a.x; a.py = a.y; a.x = nx.x; a.y = nx.y; tk.path.shift();
      a.dir = Math.abs(dx) > Math.abs(dy) ? (dx < 0 ? 2 : 3) : (dy < 0 ? 1 : 0); a.visited.add(idx(a.x, a.y)); return true; };
    const mk = (a, act) => { let tgt = null, dur = 1;
      switch (act) {
        case 'eat': dur = 2; break; case 'rest': dur = 8; break; case 'craft': dur = 4; break; case 'build': dur = 6; break;
        case 'forage': tgt = nearest(a, 'food')[0]; dur = 2; break; case 'drink': tgt = nearest(a, 'water')[0]; dur = 2; break;
        case 'gather': tgt = nearest(a, a.inv.wood <= a.inv.stone ? 'wood' : 'stone')[0]; dur = 3; break;
        case 'flee': { const p = G.dinos.filter(d => d.k === 'rex').sort((u, v) => cheb(u, a) - cheb(v, a))[0]; if (p) tgt = {x:Math.min(W-1, Math.max(0, a.x+(a.x-p.x)*3+((r()*5)|0)-2)), y:Math.min(H-1, Math.max(0, a.y+(a.y-p.y)*3+((r()*5)|0)-2))}; break; }
        case 'socialize': { const o = G.humans.filter(b => b !== a && b.alive).sort((u, v) => cheb(u, a) - cheb(v, a))[0]; if (o) tgt = {x:o.x, y:o.y}; dur = 2; break; }
        case 'worship': tgt = nearShrine(a); dur = 25; break; case 'explore': tgt = G.randLand(a, 12); break;
        case 'hunt': case 'tame': { const h = G.dinos.filter(d => d.k === 'trike' && cheb(d, a) <= 8)[0]; if (h) tgt = {x:h.x, y:h.y}; dur = 3; break; } }
      if (['forage','drink','gather','socialize','hunt','tame','worship'].includes(act) && !tgt) { act = 'explore'; tgt = G.randLand(a, 12); dur = 1; }
      return {a:act, tgt, dur, stuck:0, ttl:90, n0:Object.values(a.needs).reduce((s, v) => s+v, 0), waited:0}; };

    const finish = (a, tk) => { const act = tk.a, n = a.needs, inv = a.inv; let disc = 0, dmg = 0;
      if (act === 'eat' && inv.food > 0) { inv.food--; n.food = Math.min(1, n.food+.5); }
      else if (act === 'forage') { const o = G.objs.get(idx(tk.tgt.x, tk.tgt.y)); if (o && (o.k === 'bush' || o.k === 'mush') && o.fruit > 0) { o.fruit = 0; o.regrow = G.t + G.opt.regrow; inv.food += 2; a.skill.gather++; G.mem(a, 'food at ' + o.x + ',' + o.y); } else a.known.food.delete(idx(tk.tgt.x, tk.tgt.y)); }
      else if (act === 'drink') { if ([-1,0,1].some(dx => [-1,0,1].some(dy => G.isWater(tk.tgt.x+dx, tk.tgt.y+dy)))) n.water = Math.min(1, n.water+.7); }
      else if (act === 'rest') n.energy = Math.min(1, n.energy+.5+.2*a.home);
      else if (act === 'gather') { const o = G.objs.get(idx(tk.tgt.x, tk.tgt.y)); if (o) { inv[o.k === 'tree' ? 'wood' : 'stone'] += 1 + (a.tools.has('axe')?1:0); n.energy -= .03; a.skill.gather++; } }
      else if (act === 'craft') { const m = []; for (const k of ['wood','stone','bone']) for (let i = 0; i < inv[k]; i++) m.push(k);
        if (m.length >= 2) { const i1 = (r()*m.length)|0; let i2 = (r()*(m.length-1))|0; if (i2 >= i1) i2++; const c = [m[i1], m[i2]].sort(), key = c.join('+'), rec = RECIPES[key];
          if (a.failed.has(key) && r() < .8) {} else if (rec) { c.forEach(k => inv[k]--); a.tools.add(rec); a.skill.craft++; if (!a.know.has(rec)) { a.know.add(rec); disc = 1; G.ev.discoveries++; G.mem(a, 'discovered ' + rec); G.log_(a.name + ' discovered ' + rec); } }
          else { a.failed.add(key); G.mem(a, 'failed ' + key); if (r() < .25) inv[c[0]]--; } } }
      else if (act === 'socialize') { const o = G.humans.filter(b => b !== a && b.alive && cheb(b, a) <= 2)[0];
        if (o) { n.social = Math.min(1, n.social+.4); o.needs.social = Math.min(1, o.needs.social+.4); a.bonds[o.id] = (a.bonds[o.id]||0)+.1; o.bonds[a.id] = (o.bonds[a.id]||0)+.1; G.ev.socials++; o.belief += (a.belief-o.belief)*.1;
          const miss = [...a.know].filter(k => !o.know.has(k)); if (miss.length && r() < (a.traits.includes('intelligent') ? .9 : .7)) { const k = miss[(r()*miss.length)|0]; o.know.add(k); o.tools.add(k); G.ev.shares++; G.mem(o, 'learned ' + k + ' from ' + a.name); } } }
      else if (act === 'hunt') { const h = G.dinos.filter(d => d.k === 'trike' && cheb(d, a) <= 2)[0];
        if (h && r() < .4+.3*a.tools.has('spear')+.2*a.pers.boldness) { G.dinos.splice(G.dinos.indexOf(h), 1); inv.food += 3; inv.bone++; a.skill.hunt++; const p = G.randLand(a, 20); G.addDino('trike', p.x, p.y); G.mem(a, 'hunted trike'); } n.energy -= .1; }
      else if (act === 'tame') { const h = G.dinos.filter(d => d.k === 'trike' && cheb(d, a) <= 2)[0]; if (h && inv.food > 0) { inv.food--; a.trust += .34; if (a.trust >= 1) { a.trust = 0; h.k = 'tamed'; h.owner = a.id; G.ev.tamed++; n.safety = Math.min(1, n.safety+.3); G.log_(a.name + ' tamed a trike'); G.mem(a, 'tamed trike'); } } }
      else if (act === 'build' && inv.wood >= 4) { inv.wood -= 4; a.home = true; G.ev.homes++; G.huts.push({x:a.x, y:a.y, owner:a.id, k:['hut','house_wood','house_thatch'][(r()*3)|0]}); n.safety = Math.min(1, n.safety+.3); G.log_(a.name + ' built a home'); }
      const rr = (Object.values(n).reduce((s, v) => s+v, 0)-tk.n0)/5+.5*disc-.3*dmg; a.q[act] = (a.q[act]||0)+.15*(rr-(a.q[act]||0)); };

    // ---- ritual (5 s timer ~ 25 ticks) ----
    const resolveRitual = (R) => { const a = R.agent; let ch = R.choice; const pb = G.opt.p_bless;
      if (!ch) { const u = r(); ch = u < pb ? 'bless' : u < pb+.2 ? 'curse' : 'ignore'; }
      G.ev.rituals++; G.fx.push({k:'lightning', x:R.shrine.x, y:R.shrine.y, t:G.t}); let txt;
      if (ch === 'bless') { a.belief = Math.min(1, a.belief+.2); a.hp = Math.min(100, a.hp+10); a.needs.safety = Math.min(1, a.needs.safety+.3); a.bless_n++; G.fx.push({k:'bless', x:a.x, y:a.y, t:G.t});
        G.doctrine.lightning_is_approval = Math.min(1, G.doctrine.lightning_is_approval+.05); G.doctrine.offering_brings_luck = Math.min(1, G.doctrine.offering_brings_luck+.05);
        if (R.shrine.k === 'pond') G.doctrine.pond_is_pure = Math.min(1, G.doctrine.pond_is_pure+.08); if (G.dinos.some(d => d.k === 'tamed' && cheb(d, R.shrine) <= 6)) G.doctrine.beast_is_guardian = Math.min(1, G.doctrine.beast_is_guardian+.08); txt = 'blessed'; }
      else if (ch === 'curse') { a.belief = Math.max(0, a.belief-.05); a.hp -= 8; G.fx.push({k:'curse', x:a.x, y:a.y, t:G.t}); txt = 'cursed'; }
      else { a.belief = Math.max(0, a.belief-.03); txt = 'ignored'; }
      G.mem(a, 'ritual ' + txt); G.log_('Ritual by ' + a.name + ': ' + txt);
      if (ch === 'bless' && a.belief > .9 && a.traits.includes('devoted') && r() < .15) { a.hp = 0; G.fx.push({k:'sacrifice', x:a.x, y:a.y, t:G.t}); G.humans.forEach(h => h.belief = Math.min(1, h.belief+.1)); G.log_(a.name + ' sacrificed themself'); }
      G.ritual = null; G.pending = null; };
    G.respond = ch => { if (G.ritual) G.ritual.choice = ch; G.pending = null; };

    // ---- god powers / editor ----
    const nearH = (x, y, d) => G.humans.filter(h => h.alive && cheb(h, {x,y}) <= d).sort((u, v) => cheb(u, {x,y}) - cheb(v, {x,y}))[0];
    G.god = (tool, x, y) => { const h = nearH(x, y, 2);
      if (tool === 'bless' && h) { h.hp = Math.min(100, h.hp+30); h.belief = Math.min(1, h.belief+.15); h.needs.safety = 1; G.fx.push({k:'bless', x:h.x, y:h.y, t:G.t}); G.mem(h, 'blessed by god'); return true; }
      if (tool === 'curse' && h) { h.hp -= 25; h.belief = Math.max(0, h.belief-.1); G.fx.push({k:'curse', x:h.x, y:h.y, t:G.t}); G.mem(h, 'cursed by god'); return true; }
      if (tool === 'gift' && h) { h.inv.food += 3; h.inv.wood += 2; h.inv.stone += 1; G.mem(h, 'received a gift'); G.fx.push({k:'bless', x:h.x, y:h.y, t:G.t}); return true; }
      if (tool === 'summon' && G.walk(x, y)) { G.addDino('tamed', x, y, h ? h.id : null); G.fx.push({k:'bless', x, y, t:G.t}); return true; }
      if (tool === 'lightning') { G.fx.push({k:'lightning', x, y, t:G.t}); G.humans.forEach(q => { if (q.alive && cheb(q, {x,y}) <= 1) q.hp -= 60; }); G.dinos = G.dinos.filter(d => !(d.k === 'rex' && cheb(d, {x,y}) <= 1 && r() < .6)); return true; }
      if (tool === 'eruption') { for (let dy = -3; dy <= 3; dy++) for (let dx = -3; dx <= 3; dx++) { const px = x+dx, py = y+dy; if (G.inb(px,py) && Math.hypot(dx,dy) <= 3 && G.terr[idx(px,py)] < 6) { G.terr[idx(px,py)] = Math.hypot(dx,dy) < 1.5 ? 8 : 5; G.objs.delete(idx(px,py)); } } G.fx.push({k:'eruption', x, y, t:G.t}); G.dirty = true; return true; }
      if (tool === 'rain') { G.weather = G.weather === 'rain' ? 'clear' : 'rain'; return true; } if (tool === 'storm') { G.weather = G.weather === 'storm' ? 'clear' : 'storm'; return true; }
      return false; };
    G.paint = (x, y, t, rad) => { for (let dy = -rad; dy <= rad; dy++) for (let dx = -rad; dx <= rad; dx++) if (Math.hypot(dx, dy) <= rad+.3 && G.inb(x+dx, y+dy)) { G.terr[idx(x+dx,y+dy)] = t; if (t >= 6) G.objs.delete(idx(x+dx,y+dy)); } G.dirty = true; };
    G.shift = (x, y, up) => { const c = idx(x, y), o = [7,6,2,0,4], i = o.indexOf(G.terr[c]); if (i >= 0) { G.terr[c] = o[Math.max(0, Math.min(4, i+(up?1:-1)))]; G.dirty = true; if (G.terr[c] >= 6) G.objs.delete(c); } };
    G.place = (kind, x, y) => { const c = idx(x, y); if (!G.inb(x, y)) return false;
      if (['tree','bush','rock','mush'].includes(kind) && G.walk(x, y)) { G.objs.set(c, {k:kind, x, y, v:(r()*3)|0, fruit:1, regrow:0}); return true; }
      if (['altar','pond','sacred_tree','crater'].includes(kind) && G.walk(x, y)) { G.shrines.push({k:kind, x, y}); return true; }
      if (kind === 'hut' && G.walk(x, y)) { G.huts.push({x, y, owner:-1, k:'hut'}); return true; }
      if (kind === 'human' && G.walk(x, y)) { G.addHuman(x, y); return true; } if (kind === 'child' && G.walk(x, y)) { G.addHuman(x, y, {child:true}); return true; }
      if ((kind === 'rex' || kind === 'trike') && G.walk(x, y)) { G.addDino(kind, x, y); return true; } return false; };
    G.erase = (x, y) => { const c = idx(x, y); let d = G.objs.delete(c); const n = G.shrines.length; G.shrines = G.shrines.filter((s, i) => !(s.x === x && s.y === y && G.shrines.length > 1)); if (G.shrines.length < n) d = true;
      G.huts = G.huts.filter(h => !(h.x === x && h.y === y)); G.dinos = G.dinos.filter(q => !(q.x === x && q.y === y)); G.humans.forEach(h => { if (h.x === x && h.y === y && h.alive) h.hp = 0; }); return d; };
    G.exportScenario = () => ({id:'editor_scenario', agents:G.humans.filter(h => h.alive).length, ticks:700, predators:G.dinos.filter(d => d.k === 'rex').length, food:+(Math.max(.2, [...G.objs.values()].filter(o => o.k === 'bush').length/26)).toFixed(2), water:1.0, p_bless:G.opt.p_bless, size:36, seed:G.opt.seed});

    // ---- tick ----
    G.tick = () => { G.t++; const t = G.t, ev = G.ev, pol = G.policy;
      for (const o of G.objs.values()) if ((o.k === 'bush' || o.k === 'mush') && o.fruit === 0 && t >= o.regrow - (G.weather === 'rain' ? 20 : 0)) o.fruit = 1;
      if (G.weather === 'storm' && r() < .02) { const p = G.randLand(G.spawn, 25); G.fx.push({k:'lightning', x:p.x, y:p.y, t}); if (G.shrines.some(s => cheb(s, p) <= 3)) G.doctrine.lightning_is_approval = Math.min(1, G.doctrine.lightning_is_approval+.02); }
      for (const d of G.dinos) { d.px = d.x; d.py = d.y; d.cd = Math.max(0, d.cd-1); d.anim = 'idle';
        if (d.k === 'trike') { if (r() < .5) { const nx = d.x+((r()*3)|0)-1, ny = d.y+((r()*3)|0)-1; if (G.walk(nx, ny)) { d.dir = nx < d.x ? 2 : nx > d.x ? 3 : ny < d.y ? 1 : 0; d.x = nx; d.y = ny; d.anim = 'walk'; } } }
        else if (d.k === 'tamed') { const o = G.humans.find(h => h.id === d.owner && h.alive); if (o && cheb(o, d) > 2 && r() < .8) { const dx = Math.sign(o.x-d.x), dy = Math.sign(o.y-d.y); if (G.walk(d.x+dx, d.y+dy)) { d.dir = dx < 0 ? 2 : dx > 0 ? 3 : dy < 0 ? 1 : 0; d.x += dx; d.y += dy; d.anim = 'follow'; } }
          if (o && t % 200 === 0) { o.inv.food++; } }
        else if (d.k === 'rex') { const tg = G.humans.filter(h => h.alive).sort((u, v) => cheb(u, d) - cheb(v, d))[0];
          if (tg && cheb(tg, d) <= 6 && d.cd < 3 && r() < .5) { const dx = Math.sign(tg.x-d.x), dy = Math.sign(tg.y-d.y); if (G.walk(d.x+dx, d.y+dy)) { d.x += dx; d.y += dy; d.anim = 'run'; d.dir = dx < 0 ? 2 : dx > 0 ? 3 : dy < 0 ? 1 : 0; }
            if (cheb(tg, d) <= 1 && d.cd === 0) { tg.hp -= 10; d.cd = 16; ev.hits++; tg.needs.safety = Math.max(0, tg.needs.safety-.4); tg.q.flee = (tg.q.flee||0)+.05; d.anim = 'attack'; G.mem(tg, 'bitten by rex'); } }
          else if (r() < .5) { const nx = d.x+((r()*3)|0)-1, ny = d.y+((r()*3)|0)-1; if (G.walk(nx, ny)) { d.x = nx; d.y = ny; d.anim = 'walk'; } } } }
      for (const a of G.humans) { if (!a.alive) { if (!a.removed && t - a.diedAt > 150) a.removed = true; continue; }
        a.px = a.x; a.py = a.y; const n = a.needs; a.age++;
        n.food -= .0045; n.water -= .0055; n.energy -= .0025; n.social -= .002; n.safety = Math.min(1, n.safety+.004+(a.tools.has('torch')?.002:0)); if (G.weather === 'rain') n.water += .003;
        for (const k in n) n[k] = Math.min(1, Math.max(0, n[k]));
        if (G.terr[idx(a.x,a.y)] === 8) a.hp -= 5; if (Math.min(n.food, n.water) <= 0) a.hp -= 1.5; else if (Math.min(...Object.values(n)) > .3) a.hp = Math.min(100, a.hp+.3);
        if (a.hp <= 0) { a.alive = false; a.diedAt = t; ev.deaths++; G.log_(a.name + ' died'); if (G.ritual && G.ritual.agent === a) G.ritual = null; continue; }
        if (a.child && a.age > 400) a.child = false, a.spr = a.female ? 'woman_a' : 'man_a';
        const o = G.observe(a), thr = Math.max(0, 1-o.threat_dist/8); if (thr > .4 && !a.in_thr) { ev.episodes++; a.thr_n++; G.mem(a, 'threat nearby'); } a.in_thr = thr > .4; if (thr > .4) a.thr_t = t;
        if (a.thr_n >= 3 && !a.traits.includes('cautious')) { a.traits[0] = 'cautious'; a.thr_n = 0; G.log_(a.name + ' became cautious'); }
        if (a.bless_n >= 3 && !a.traits.includes('devoted')) { a.traits[1] = 'devoted'; a.bless_n = 0; G.log_(a.name + ' became devoted'); }
        let tk = a.task;
        if (!tk || (thr > .5 && tk.a !== 'flee')) { if (tk) ev.interrupts++; if (tk && tk.a === 'worship' && G.ritual && G.ritual.agent === a) { G.ritual = null; }
          const d = E.decide(pol, o, a.prev, r); ev.decisions++; G.stats.actions[d.act] = (G.stats.actions[d.act]||0)+1;
          G.trace.push({tick:t, agent:a.name, top3:Object.entries(d.s).sort((u, v) => v[1]-u[1]).slice(0, 3).map(([k, v]) => [k, +v.toFixed(2)]), chosen:d.act, conflicts:d.conflicts}); if (G.trace.length > 300) G.trace.shift();
          a.task = tk = mk(a, d.act); a.prev = tk.a; }
        a.act = tk.a;
        if (tk.tgt && cheb(a, tk.tgt) > 1) { if (!stepTo(a, tk.tgt, tk)) { tk.stuck++; if (tk.nopath) { for (const k in a.known) a.known[k].delete(idx(tk.tgt.x, tk.tgt.y)); a.task = null; continue; } } tk.ttl--; if (tk.stuck > 3 || tk.ttl <= 0) a.task = null; continue; }
        if (tk.a === 'worship') { if (!G.ritual) { if (a.inv.food < 2) { a.task = null; continue; } a.inv.food -= 2; G.ritual = {agent:a, shrine:tk.tgt, start:t, end:t+G.opt.ritual_ticks, choice:null}; if (G.askGod) G.pending = G.ritual; G.fx.push({k:'circle', x:tk.tgt.x, y:tk.tgt.y, t}); }
          if (G.ritual && G.ritual.agent === a) { if (t >= G.ritual.end) { resolveRitual(G.ritual); a.task = null; } } else if (++tk.waited > 40) a.task = null; continue; }
        if (--tk.dur <= 0) { finish(a, tk); a.task = null; } }
      if (t % 300 === 0 && G.humans.filter(h => h.alive).length < 30) { const ad = G.humans.filter(h => h.alive && !h.child);
        for (const a of ad) { const p = ad.find(b => b !== a && (a.bonds[b.id]||0) >= .3 && cheb(a, b) <= 3 && a.inv.food+b.inv.food >= 2); if (p) { let tr = [a.traits[(r()*2)|0], p.traits[(r()*2)|0]]; if (tr[0] === tr[1]) tr[1] = TRAITS[(r()*8)|0]; tr = tr.map(x => r() < .05 ? TRAITS[(r()*8)|0] : x);
            if (tr[0] === tr[1]) tr[1] = TRAITS.find(x => x !== tr[0]); a.inv.food--; p.inv.food--; const c = G.addHuman(a.x, a.y, {traits:tr, child:true, belief:(a.belief+p.belief)/2*.8}); ev.births++; G.log_('Born: ' + c.name + ' [' + tr.join(',') + ']'); break; } } }
      const al = G.humans.filter(h => h.alive); G.sat.push(al.reduce((s, h) => s+Object.values(h.needs).reduce((x, y) => x+y, 0)/5, 0)/Math.max(1, al.length)); if (G.sat.length > 5000) G.sat.shift(); G.fx = G.fx.filter(f => t-f.t < 40); };
    G.step = n => { for (let i = 0; i < n; i++) G.tick(); };
    G.metrics = () => { const e = G.ev, h = G.humans, T = Math.max(1, G.t), n = Math.max(1, h.length), c = v => +Math.max(0, Math.min(1, v)).toFixed(3), hf = G.sat.length >> 1, mean = (a) => a.reduce((s, v) => s+v, 0)/Math.max(1, a.length), kn = new Set(); h.forEach(x => x.know.forEach(k => kn.add(k)));
      return {survival_rate:c(h.filter(x => x.alive).length/n), resource_efficiency:c(mean(G.sat)), crafting_discovery:c(kn.size/4), exploration:c(new Set([].concat(...h.map(x => [...x.visited]))).size/(W*H*.5)), threat_response:c(1-Math.min(1, e.hits/Math.max(1, e.episodes))),
        social_cooperation:c(e.socials/(n*T/60)), ritual_frequency:c(e.rituals/(n*T/120)), adaptability:c(mean(G.sat.slice(hf))/Math.max(1e-6, mean(G.sat.slice(0, hf)))), knowledge_transfer:c(e.shares/(n*2)), decision_consistency:c(1-e.interrupts/Math.max(1, e.decisions))}; };
    return G;
  }
  const api = {create, TERR, TRAITS, DIMS, cheb}; root.PDCore = api; if (typeof module !== 'undefined') module.exports = api;
})(typeof window !== 'undefined' ? window : globalThis);
