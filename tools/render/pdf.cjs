// Печатный альбом: NODE_PATH=$(npm root -g) node tools/render/pdf.cjs → interiors/dizayn-proekt.pdf (сначала album.py)
const { chromium } = require('playwright'), path = require('path'), d = path.resolve(__dirname, '../../interiors');
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1240, height: 860 } });
  p.on('pageerror', e => { console.error('ОШИБКА', e.message); process.exitCode = 1; });
  await p.goto('file://' + d + '/index.html', { waitUntil: 'load' });
  await p.evaluate(() => {
    const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)], N = { A: 'А', B: 'Б', C: 'В' }, out = [];
    const fig = f => `<figure><img src="${f.querySelector('img').getAttribute('src')}"><figcaption>${f.querySelector('figcaption').innerHTML}</figcaption></figure>`;
    const page = (h, body, c = '') => out.push(`<section class="pg ${c}">${h ? `<h2>${h}</h2>` : ''}${body}</section>`);
    const lead = id => $(`#${id}>p`)?.outerHTML || '', figs = s => $$(s + ' figure').map(fig);
    page('', `<img src="renders/A-out-evening.jpg"><div><h1>${$('h1').innerHTML}</h1>${$('header p').outerHTML}</div>`, 'cover');
    page('Чем отличаются варианты', `<div class="c3 var">${$('#v').innerHTML}</div>` + $$('#varianty>p').map(x => x.outerHTML).join(''));
    for (const r of $$('#r .room')) {
      const t = r.querySelector('h3').textContent, f = [...r.querySelectorAll('figure')].map(fig), tall = /Душевая|Туалет/.test(t);
      page(t, tall ? `<div class="c3 tall">${f.join('')}</div>` : `<div class="c2">${f.join('')}</div>`);
    }
    page('Фасад', `<div class="c2">${figs('#f').join('')}<div>${lead('fasad')}</div></div>`);
    page('Терраса, вид от реки, парковка', `<div class="c2">${figs('#f2').join('')}${figs('#c').join('')}</div>`);
    page('Баня', lead('banya') + `<div class="c2 low">${figs('#b').join('')}</div>`);
    for (const f of figs('#p')) page('', f, 'plan');
    page($('#genplan h2').textContent, `<div class="gen">${fig($('#genplan figure'))}<ul>${$('#g').innerHTML}</ul></div>`);
    page($('#svarka h2').textContent, lead('svarka') + `<div class="c2 weld">${$('#d').innerHTML}</div>` + $('#svarka>ul').outerHTML);
    // общий список: строки трёх вкладок альбома сводятся в одну таблицу
    const rows = new Map(), order = [];
    for (const v of 'ABC') {
      $('#k' + v).click(); let room = '';
      for (const tr of $$('#t tr')) {
        if (tr.cells.length == 1) { room = tr.textContent; if (!order.includes(room)) order.push(room); continue; }
        const k = room + '|' + tr.innerHTML;
        rows.has(k) ? rows.get(k).v += N[v] : rows.set(k, { room, v: N[v], h: tr.innerHTML });
      }
    }
    page('Мебель и материалы', lead('mebel') + `<table><thead><tr><th>Вариант</th><th>Что</th><th>Товар</th><th>Размер, м</th><th>Цена, ₽</th></tr></thead>` + order.map(o => `<tbody><tr><td colspan="5" class="rm">${o}</td></tr>` + [...rows.values()].filter(x => x.room == o).map(x => `<tr><td>${x.v == 'АБВ' ? 'все' : [...x.v].join(', ')}</td>${x.h}</tr>`).join('') + '</tbody>').join('') + '</table>', 'flow');
    page($('#reshit h2').textContent, `<ul class="big-list">${$('#q').innerHTML}</ul>`);
    document.body.innerHTML = out.join('');
    const st = document.createElement('style'); st.textContent = `
@page{size:A4 landscape;margin:11mm 12mm 13mm}@page cover{margin:0}
:root{color-scheme:light!important}body{font-size:11.5pt;line-height:1.45;overflow:visible;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.pg{padding:0;break-after:page}.pg:last-child{break-after:auto}.pg>*{max-width:none}h2{font-size:21pt;margin-bottom:5mm}p{max-width:none;margin:0 0 4mm}
figure{break-inside:avoid}figcaption{font-size:10.5pt;padding-top:1.5mm}ul{margin:0}
.cover{page:cover;height:209mm;background:var(--deep);color:#f4f1ea;overflow:hidden}.cover img{height:150mm;object-fit:cover}.cover div{display:grid;grid-template-columns:1fr 1fr;gap:12mm;padding:12mm 16mm;align-items:start}.cover h1{font-size:27pt}.cover p{font-size:13pt;margin:0}
.c2{display:grid;grid-template-columns:1fr 1fr;gap:4mm 6mm}.c2 img{height:71mm;object-fit:cover}.low img{height:65mm!important}.low figure:nth-child(3) img{object-fit:contain;object-position:left}
.c3{display:grid;grid-template-columns:repeat(3,1fr);gap:7mm}.var{margin-bottom:8mm}.var h3{font-size:15pt}.var .big{font-size:17pt}.sw{height:13mm}
.plan img{height:172mm;object-fit:contain}.gen{display:grid;grid-template-columns:160mm 1fr;gap:9mm}.gen img{height:158mm;object-fit:contain;object-position:left}
.weld h3{font-size:14pt;margin:0 0 1mm}.weld p{margin:0}.weld .big{font-size:16pt}.weld{margin-bottom:7mm}.big-list{font-size:14pt}.big-list li,.gen li{margin:0 0 3.5mm;max-width:none}
table{font-size:9.5pt}td,th{padding:1.5mm 3mm 1.5mm 0}tr{break-inside:avoid}.rm{font-weight:600;font-size:11pt;padding-top:4mm;break-after:avoid}td:first-child,td:nth-child(n+4){white-space:nowrap}`;
    document.head.append(st);
  });
  await p.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map(i => (i.loading = 'eager', i.decode()))]));
  await p.pdf({ path: d + '/dizayn-proekt.pdf', preferCSSPageSize: true, printBackground: true, displayHeaderFooter: true, headerTemplate: '<i></i>', footerTemplate: '<div style="font:8px Arial;color:#777;width:100%;text-align:right;padding-right:12mm"><span class="pageNumber"></span></div>' });
  await b.close();
})();
