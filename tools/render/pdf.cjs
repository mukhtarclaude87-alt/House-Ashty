// Печатный альбом: NODE_PATH=$(npm root -g) node tools/render/pdf.cjs → interiors/dizayn-proekt.pdf (сначала album.py)
const { chromium } = require('playwright'), path = require('path'), d = path.resolve(__dirname, '../../interiors');
(async () => {
  const b = await chromium.launch(), p = await b.newPage({ viewport: { width: 1240, height: 860 } });
  p.on('pageerror', e => { console.error('ОШИБКА', e.message); process.exitCode = 1; });
  await p.goto('file://' + d + '/index.html', { waitUntil: 'load' });
  await p.evaluate(() => {
    const $ = (s) => document.querySelector(s), $$ = (s) => [...document.querySelectorAll(s)], out = [];
    const fig = (f) => `<figure><img src="${f.querySelector('img').getAttribute('src')}"><figcaption>${f.querySelector('figcaption').innerHTML}</figcaption>${f.nextElementSibling?.matches('ol.leg') ? f.nextElementSibling.outerHTML : ''}</figure>`;
    const page = (h, body, c = '') => out.push(`<section class="pg ${c}">${h ? `<h2>${h}</h2>` : ''}${body}</section>`);
    const lead = (id) => $$(`#${id}>p`).map((x) => x.outerHTML).join(''), figs = (s) => $$(s + ' figure').map(fig);
    const four = (h, a) => { for (let i = 0; i < a.length; i += 4) page(i ? '' : h, `<div class="c2${i ? ' tall2' : ''}">${a.slice(i, i + 4).join('')}</div>`); };
    page('', `<img src="renders/C-out-evening.jpg"><div><h1>${$('h1').innerHTML}</h1>${$('header p').outerHTML}</div>`, 'cover');
    const wet = figs('#rt'), rooms = figs('#r'); four('Комнаты', rooms); page('', `<div class="wet">${wet.join('')}</div>`);
    page($('#svoimi h2').textContent, lead('svoimi') + `<ol class="toc">${$$('#q .step summary').map((x) => `<li><b>${x.querySelector('b').textContent}</b> · ${x.querySelector('small').textContent}</li>`).join('')}</ol>`);
    for (const s of $$('#q .step')) page(s.querySelector('b').textContent + ' · ' + s.querySelector('small').textContent, `<div class="st"><div>${[...s.querySelectorAll('figure')].map(fig).join('')}</div><div class="tx">${s.querySelectorAll('.sb>div')[1].innerHTML}</div></div>`, 'stp diy');
    four('Фасад и терраса', figs('#f')); four('Баня', figs('#b')); four('Участок', figs('#c'));
    page('', figs('#g')[0], 'plan');
    // оглавление стройки, затем лист на каждый шаг
    page($('#etapy h2').textContent, lead('etapy') + `<ol class="toc">${$$('#s .step summary').map((x) => `<li><b>${x.querySelector('b').textContent}</b> · ${x.querySelector('small').textContent}</li>`).join('')}</ol>`);
    for (const s of $$('#s .step')) {
      const [l, r] = s.querySelectorAll('.sb>div'), f = [...l.querySelectorAll('figure')].map(fig);
      page(s.querySelector('i').textContent + '. ' + s.querySelector('b').textContent, `<div class="st"><div class="n${f.length}">${f.join('')}</div><div class="tx">${r.innerHTML}</div></div>`, 'stp');
    }
    const z = $('#zima').cloneNode(true), ls = z.querySelectorAll('.lists'), two = ls[1].outerHTML, h = z.querySelector('h2').textContent;
    ls[1].remove(); z.querySelector('h2').remove(); page(h, z.innerHTML, 'zim'); page('Уезжаете и приезжаете зимой', two, 'zim');
    for (const f of figs('#p')) page('', f, 'plan');
    page('Мебель и материалы', lead('mebel') + $('#mebel table').outerHTML, 'flow');
    page($('#svarka h2').textContent, lead('svarka') + `<div class="c2 weld">${$('#d').innerHTML}</div>` + $('#svarka>ul').outerHTML);
    page($('#reshit h2').textContent, `<ul class="big-list">${$('#reshit ul').innerHTML}</ul><h2>Кто должен подтвердить</h2>` + $('#reshit table').outerHTML, 'dec');
    document.body.innerHTML = out.join('');
    const st = document.createElement('style'); st.textContent = `
@page{size:A4 landscape;margin:11mm 12mm 13mm}@page cover{margin:0}
:root{color-scheme:light!important}body{font-size:11.5pt;line-height:1.45;overflow:visible;-webkit-print-color-adjust:exact;print-color-adjust:exact}
.pg{padding:0;break-after:page}.pg:last-child{break-after:auto}.pg>*{max-width:none}h2{font-size:21pt;margin-bottom:5mm}p{max-width:none;margin:0 0 3mm}
figure{break-inside:avoid}figcaption{font-size:10.5pt;padding-top:1.5mm}ul{margin:0}li{max-width:none}
.cover{page:cover;height:209mm;background:var(--deep);color:#f4f1ea;overflow:hidden}.cover img{height:150mm;object-fit:cover}.cover div{display:grid;grid-template-columns:1fr 1fr;gap:12mm;padding:12mm 16mm;align-items:start}.cover h1{font-size:27pt}.cover p{font-size:13pt;margin:0}
.c2{display:grid;grid-template-columns:1fr 1fr;gap:4mm 6mm}.c2 img{height:71mm;object-fit:cover}.tall2 img{height:78mm}.c2 img[src*="wash"]{object-fit:contain;object-position:left}
.wet{display:flex;gap:10mm}.wet img{height:165mm;width:auto}
.diy img[src*="-wc"]{height:146mm;width:auto}.diy .st{font-size:12pt;line-height:1.4;grid-template-columns:140mm 1fr}
.plan img{height:172mm;object-fit:contain}.toc{padding-left:2.2em;columns:2;column-gap:14mm;font-size:13pt;margin-top:6mm}.toc li{margin:0 0 3.2mm;break-inside:avoid}
.stp h2{font-size:18pt;margin-bottom:3.5mm}.st{display:grid;grid-template-columns:118mm 1fr;gap:8mm;font-size:9.5pt;line-height:1.31}.st figcaption{font-size:9pt}
.st figure+figure{margin-top:2.5mm;display:grid;grid-template-columns:62mm 1fr;grid-template-rows:auto 1fr;gap:0 4mm;break-inside:avoid}.st figure+figure img{grid-row:1/3}.st figure+figure figcaption{padding:0}.st .leg{color:inherit;padding-left:1.5em;font-size:8.6pt;margin:0;line-height:1.3}
.tx h4{margin:2.6mm 0 .6mm;font-size:10.4pt}.tx .lead{font-size:11pt;margin:0}.tx li{margin:.3mm 0}.tx .no{margin:2.8mm 0 0!important;padding:1.8mm 3mm}.tx dl{display:grid;grid-template-columns:auto 1fr;margin:2.6mm 0 0;font-size:9.4pt;gap:.4mm 3mm}.tx dd,.tx ol,.tx ul{margin:0}.tx dt{color:var(--mut)}.tx .no{border:.5mm solid var(--larch);border-radius:1.5mm}.tx ul,.tx ol{padding-left:1.3em}
.zim .lists{display:grid;grid-template-columns:1fr 1fr;gap:4mm 12mm;margin:0 0 4mm}.zim ol{padding-left:2em}.zim li{margin:0 0 2mm}
.weld h3{font-size:14pt;margin:0 0 1mm}.weld p{margin:0}.weld .big{font-size:16pt}.weld{margin-bottom:7mm}.big-list{font-size:12pt}.big-list li{margin:0 0 3mm}.dec ul+h2{margin-top:8mm}
table{font-size:9.5pt}.dec table{font-size:11pt}td,th{padding:1.5mm 3mm 1.5mm 0}tr{break-inside:avoid}td:nth-child(n+3){white-space:nowrap}`;
    document.head.append(st);
  });
  await p.evaluate(() => Promise.all([document.fonts.ready, ...[...document.images].map(i => (i.loading = 'eager', i.decode()))]));
  // лист, который чуть не помещается, уменьшаем, а не рвём на два
  await p.emulateMedia({ media: 'print' }); await p.setViewportSize({ width: 1032, height: 700 }); await p.evaluate(() => Promise.all([...document.images].map((i) => i.decode().catch(() => 0))));
  await p.evaluate(() => { for (const e of document.querySelectorAll('.stp,.zim')) for (let z = 1; z > .8 && e.getBoundingClientRect().height > 690; ) { z -= .02; e.style.zoom = z; } });
  await p.pdf({ path: d + '/dizayn-proekt.pdf', preferCSSPageSize: true, printBackground: true, displayHeaderFooter: true, headerTemplate: '<i></i>', footerTemplate: '<div style="font:8px Arial;color:#777;width:100%;text-align:right;padding-right:12mm"><span class="pageNumber"></span></div>' });
  await b.close();
})();
