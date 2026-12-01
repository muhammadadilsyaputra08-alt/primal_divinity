// node tests/headless_core.js  -> core simulation checks without DOM
const fs = require('fs'), path = require('path'), R = path.join(__dirname, '..'); global.window = global;
require(path.join(R, 'pd_engine.js')); const C = require(path.join(R, 'pd_core.js')); eval(fs.readFileSync(path.join(R, 'policies.js'), 'utf8'));
const ok = (c, m) => { if (!c) { console.error('FAIL', m); process.exit(1); } console.log('ok  ', m); };
const run = (seed, pol, n) => { const G = C.create({seed, humans: 12, predators: 2}); G.policy = PD_POLICIES[pol]; G.step(n); return G; };
const a = run(7, 'claude', 2000), b = run(7, 'claude', 2000); ok(JSON.stringify(a.ev) === JSON.stringify(b.ev), 'deterministic for same seed+policy');
ok(a.humans.filter(h => h.alive).length >= 8, `population sustained: ${a.humans.filter(h => h.alive).length} alive at t=2000`);
ok(a.ev.discoveries > 0 && a.ev.shares > 0, `crafting discoveries=${a.ev.discoveries}, knowledge transfers=${a.ev.shares}`);
ok(a.ev.socials > 0 && a.humans.some(h => Object.keys(h.bonds).length), 'social bonds formed');
ok(Object.values(a.doctrine).some(v => v > 0) && a.ev.rituals > 0, `rituals=${a.ev.rituals}, doctrine=${JSON.stringify(a.doctrine)}`);
ok(a.humans.every(h => h.traits.length === 2 && h.mem.length <= 24), 'traits=2, memory capped at 24');
const seeds = [3, 7, 11, 19]; const sv = p => seeds.map(s => run(s, p, 1200).metrics().survival_rate).reduce((x, y) => x + y) / seeds.length; const sb = sv('baseline'), sc = sv('claude'); ok(sc >= sb, `claude survival ${sc.toFixed(2)} >= baseline ${sb.toFixed(2)} (4 seeds, JS world)`);
const G = C.create({seed: 5}); const h0 = G.humans[0]; const before = G.humans.length; G.place('human', G.spawn.x, G.spawn.y); G.place('rex', G.spawn.x + 1, G.spawn.y); ok(G.humans.length === before + 1, 'editor place human/dino');
G.paint(G.spawn.x, G.spawn.y, 7, 1); ok(!G.walk(G.spawn.x, G.spawn.y) && G.dirty, 'terrain paint turns land into water'); G.god('summon', G.spawn.x + 3, G.spawn.y); G.god('storm'); ok(G.weather === 'storm', 'god powers: summon/storm');
const G2 = C.create({seed: 5, humans: 4, predators: 0}); G2.askGod = true; let asked = 0; for (let i = 0; i < 4000 && G2.ev.rituals < 2; i++) { G2.tick(); if (G2.pending && G2.ritual && !G2.ritual.choice) { asked++; G2.respond('curse'); } } ok(asked > 0, `God Choice prompted (${asked}x), player response applied`);
const hy = run(7, 'hybrid', 2000); ok(hy.humans.filter(h => h.alive).length >= 6 && hy.policy.plugins.length === 18, `hybrid (18 plugins from 4 AIs) alive=${hy.humans.filter(h => h.alive).length}, conflicts logged=${hy.trace.filter(t => t.conflicts.length).length}`);
ok(!!PD_POLICIES.chatgpt, 'chatgpt avatar exported to JS');
console.log('HEADLESS OK');
