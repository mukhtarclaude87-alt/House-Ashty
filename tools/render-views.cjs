#!/usr/bin/env node
// Рендеры из 3D-модели: ракурсы × сезоны × время суток, без интерфейса.
//
//   node tools/render-views.cjs                      # все ракурсы, лето, 11:30
//   node tools/render-views.cjs --views house,road --seasons summer,winter --times 9:00,17:30
//   node tools/render-views.cjs --mode frame --views house
//
// Ракурсы: house site road stream bath parking bbq top
// Сезоны:  winter spring summer
// Режимы:  facade plan layers frame eng   (по умолчанию facade)
// Требует Playwright с Chromium (npm i -D playwright && npx playwright install chromium).

const path = require('path');
const fs = require('fs');
const { chromium } = require('playwright');

const arg = (name, def) => {
  const i = process.argv.indexOf('--' + name);
  return i > 0 ? process.argv[i + 1] : def;
};
const list = (s) => s.split(',').map((x) => x.trim()).filter(Boolean);

const root = path.resolve(__dirname, '..');
const model = path.resolve(arg('model', path.join(root, 'model/dom-v-ashty-v2.html')));
const out = path.resolve(arg('out', path.join(root, 'renders')));
const views = list(arg('views', 'house,site,road,stream,bath,parking,bbq,top'));
const seasons = list(arg('seasons', 'summer'));
const times = list(arg('times', '11:30'));
const mode = arg('mode', 'facade');
const width = +arg('width', 1920);
const height = +arg('height', 1080);
const scale = +arg('scale', 2);
const small = { width: Math.round(width / 4), height: Math.round(height / 4) };
const greenery = arg('greenery', 'on') !== 'off';

const toMinutes = (t) => {
  const [h, m = '0'] = t.split(':');
  return +h * 60 + +m;
};

(async () => {
  fs.mkdirSync(out, { recursive: true });
  const browser = await chromium.launch({
    args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist'],
  });
  const page = await browser.newPage({ viewport: { width, height }, deviceScaleFactor: scale });
  // Без видеокарты полный кадр рисуется секунды. Поэтому камера летит в маленьком окне,
  // затем окно растёт до нужного размера, цикл отрисовки замирает и снимается один кадр.
  await page.addInitScript(() => {
    const raf = window.requestAnimationFrame.bind(window);
    let held = [];
    window.__frames = 0;
    window.requestAnimationFrame = (f) => (window.__hold ? held.push(f) : raf((t) => { window.__frames++; f(t); }));
    window.__release = () => { window.__hold = false; const h = held; held = []; h.forEach((f) => window.requestAnimationFrame(f)); };
  });
  await page.setViewportSize(small);
  const errors = [];
  page.on('pageerror', (e) => errors.push(String(e)));
  await page.goto('file://' + model);
  await page.waitForFunction(() => window.__viewer, null, { timeout: 60000 });
  await page.waitForTimeout(1000);

  const click = async (sel) => {
    const ok = await page.$eval(sel, (el) => (el.click(), true)).catch(() => false);
    if (!ok) throw new Error('Нет элемента ' + sel);
  };

  await click(`[data-mode="${mode}"]`);
  if (!greenery) await click('#greenBtn'); // по умолчанию зелень включена

  // Прячем всё, кроме сцены.
  const hideUi = () =>
    page.evaluate(() => {
      const canvases = [...document.querySelectorAll('canvas')];
      const keep = new Set();
      for (const c of canvases) for (let n = c; n; n = n.parentElement) keep.add(n);
      for (const el of document.body.querySelectorAll('*')) {
        if (!keep.has(el) && !canvases.some((c) => el.contains(c))) el.style.visibility = 'hidden';
      }
    });

  const made = [];
  for (const season of seasons) {
    await click(`[data-season="${season}"]`);
    for (const time of times) {
      await page.$eval('#sunRange', (el, v) => {
        el.value = v;
        el.dispatchEvent(new Event('input', { bubbles: true }));
        el.dispatchEvent(new Event('change', { bubbles: true }));
      }, String(toMinutes(time)));
      for (const view of views) {
        await click(`[data-view="${view}"]`);
        await page.waitForTimeout(2500); // камера долетает, тени обновляются
        await hideUi();
        const n = await page.evaluate(() => window.__frames);
        await page.setViewportSize({ width, height });
        await page.waitForFunction((k) => window.__frames >= k + 2, n, { timeout: 90000 });
        await page.evaluate(() => { window.__hold = true; });
        const file = path.join(out, `${mode}-${view}-${season}-${time.replace(':', '')}.png`);
        await page.screenshot({ path: file, timeout: 90000 });
        await page.setViewportSize(small);
        await page.evaluate(() => window.__release());
        made.push(path.relative(root, file));
        console.log('✓', path.relative(root, file));
      }
    }
  }
  await browser.close();
  if (errors.length) console.error('Ошибки на странице:', errors.slice(0, 5));
  console.log(`Готово: ${made.length} кадров в ${path.relative(root, out) || '.'}`);
})().catch((e) => {
  console.error(e.message);
  process.exit(1);
});
