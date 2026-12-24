// Кадры этапов и узлов из 3D-модели для альбома: NODE_PATH=$(npm root -g) node tools/render/steps.cjs [с] [по]
const { chromium } = require('playwright'), path = require('path'), fs = require('fs'), root = path.resolve(__dirname, '../..'), out = root + '/interiors/renders/steps';
const [a = 0, z = 99] = process.argv.slice(2).map(Number), D = JSON.parse(fs.readFileSync(root + '/tools/assets/stages.json')), jobs = [...D.etapy.map((_, i) => ['step', String(i + 1).padStart(2, '0'), i + 1]), ...Object.keys(D.uzly).map((k) => ['node', k, k])];
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] }), p = await b.newPage({ viewport: { width: 1200, height: 675 } });
  p.on('pageerror', (e) => { console.error('ОШИБКА', e.message); process.exitCode = 1; });
  await p.goto('file://' + root + '/model/dom-v-ashty-v2.html', { waitUntil: 'commit' });
  await p.waitForFunction(() => window.__interior && window.__build, null, { timeout: 60000 }); await p.evaluate(() => window.__interior.ready);
  await p.evaluate(() => document.querySelector('[data-mode="build"]').click()); await p.waitForTimeout(500);
  await p.addStyleTag({ content: '.glass,.top,.views,#summary,#buildPanel,#build{opacity:0!important}' });
  // панель шагов убираем из кадра, центр сцены — в центре снимка
  await p.evaluate(() => { const g = Element.prototype.getBoundingClientRect; Element.prototype.getBoundingClientRect = function () { const r = g.call(this); return this.contains(document.querySelector('#bnum')) ? { ...r.toJSON(), width: -24 } : r; }; });
  for (const [t, n, k] of jobs.slice(a, z)) {
    await p.setViewportSize(t === 'step' ? { width: 1200, height: 675 } : { width: 860, height: 720 });
    await p.evaluate(([t, k]) => (t === 'step' ? window.__build.go(k, true) : window.__build.openNode(k)), [t, k]); await p.waitForTimeout(t === 'step' ? 700 : 1300);
    await p.screenshot({ path: `${out}/${t}-${n}.jpg`, type: 'jpeg', quality: 80, timeout: 60000 });
  }
  await b.close(); console.log('готово', a, z);
})().catch((e) => { console.error(e.message); process.exit(1); });
