// Headless smoke test of index.html (stubbed DOM/canvas): node tests/smoke_ui.js
const fs = require('fs'), vm = require('vm'), path = require('path'), R = path.join(__dirname, '..');
const calls = {draw: 0}; const noop = () => {};
const ctx = new Proxy({}, {get: (t, k) => k in t ? t[k] : (k === 'createPattern' ? noop : (...a) => { if (k === 'drawImage') calls.draw++; }), set: (t, k, v) => (t[k] = v, true)});
const el = () => ({classList: {toggle: noop, add: noop, remove: noop}, style: {}, dataset: {}, value: '7', querySelector: () => el(), querySelectorAll: () => [], setPointerCapture: noop, addEventListener(t, f) { (this.h = this.h || {})[t] = f; }, getContext: () => ctx, click: noop});
const cv = el(); cv.width = 800; cv.height = 450;
global.window = global; global.innerWidth = 800; global.innerHeight = 450; global.devicePixelRatio = 1;
global.document = {querySelector: s => s === '#c' ? cv : el(), querySelectorAll: () => [], createElement: el};
global.Image = class { constructor() { this.complete = true; this.naturalWidth = 1; } }; global.addEventListener = noop; global.setInterval = noop;
let raf = null; global.requestAnimationFrame = f => { raf = f; };
for (const f of ['policies.js', 'pd_engine.js', 'pd_core.js']) vm.runInThisContext(fs.readFileSync(path.join(R, f), 'utf8'), {filename: f});
const html = fs.readFileSync(path.join(R, 'index.html'), 'utf8'); vm.runInThisContext(html.match(/<script>([\s\S]*?)<\/script>/)[1], {filename: 'index.html'});
const assert = (c, m) => { if (!c) { console.error('FAIL', m); process.exit(1); } console.log('ok  ', m); };
const G = () => PDGame.G; let ts = 0; const frames = n => { for (let i = 0; i < n; i++) { ts += 33; raf(ts); } };
const ev = (t, x, y) => cv.h[t]({pointerId: 1, clientX: x, clientY: y, preventDefault: noop, deltaY: -1});
frames(700); assert(G().t > 100 && calls.draw > 1000, `render+tick loop (t=${G().t}, draws=${calls.draw})`);
assert(Object.keys(window.PD_POLICIES).join() === 'baseline,claude,hybrid,chatgpt', 'policies.js loaded');
const h = G().humans.find(x => x.alive), sx = ((h.x + .5) * 16 - PDGame.cam.x) * PDGame.cam.z, sy = ((h.y + .5) * 16 - PDGame.cam.y) * PDGame.cam.z;
ev('pointerdown', sx, sy); ev('pointerup', sx, sy); info(); aiPanel(); stat(); assert(true, 'select human + info/ai panels render');
for (const t of ['bless', 'curse', 'gift', 'summon', 'lightning', 'eruption', 'rain', 'storm', 'raise', 'lower', 'river', 'lake', 'swamp', 'arid', 'grow']) { setTool(t); ev('pointerdown', sx, sy); ev('pointerup', sx, sy); frames(3); }
assert(G().weather !== undefined && G().dinos.some(d => d.k === 'tamed'), 'all 15 god tools run (summon created tamed dino)');
setMode('editor'); const scr = (tx, ty) => [((tx + .5) * 16 - PDGame.cam.x) * PDGame.cam.z, ((ty + .5) * 16 - PDGame.cam.y) * PDGame.cam.z]; const before = {sh: G().shrines.length, hu: G().humans.length, di: G().dinos.length, ob: G().objs.size};
const tools = ['t:0', 't:6', 't:8', 'o:tree', 'o:bush', 'o:rock', 'o:altar', 'o:pond', 'o:sacred_tree', 'o:crater', 'o:hut', 'o:human', 'o:child', 'o:rex', 'o:trike']; tools.forEach((t, i) => { setTool(t); const [x, y] = scr(G().spawn.x - 6 + i, G().spawn.y + 3 + (i % 2)); ev('pointerdown', x, y); ev('pointerup', x, y); frames(2); });
assert(G().shrines.length >= before.sh + 3 && G().humans.length >= before.hu + 2 && G().dinos.length >= before.di + 2 && G().huts.length >= 1, `editor palette places shrines/hut/humans/dinos (${before.sh}->${G().shrines.length} shrines)`);
setTool('o:erase'); { const [x, y] = scr(G().spawn.x - 6 + 6, G().spawn.y + 3); const n = G().shrines.length; ev('pointerdown', x, y); ev('pointerup', x, y); assert(G().shrines.length < n, 'eraser removes placed altar'); }
const sc = G().exportScenario(); assert(sc.agents > 0, 'scenario export ' + JSON.stringify(sc));
setMode('view'); setTool('select'); PDGame.newWorld({seed: 3, humans: 8, predators: 1}); G().policy = window.PD_POLICIES.hybrid; G().askGod = true;
let asked = 0, ans = 0; for (let i = 0; i < 700; i++) { G().step(4); frames(1); if (G().pending && G().ritual && !G().ritual.choice) { asked++; if (asked % 2) { G().respond('bless'); ans++; } } }
assert(G().ev.rituals > 0 && asked > 0, `God Interaction: rituals=${G().ev.rituals}, choice prompts=${asked}, answered=${ans}`);
console.log('events', JSON.stringify(G().ev), 'doctrine', JSON.stringify(G().doctrine)); console.log('SMOKE OK');
