#!/usr/bin/env node
// Выгрузка сцены модели v2 для Blender: геометрия, материалы, экземпляры, данные дома.
// node tools/render/export-scene.cjs <папка>   (нужен playwright: NODE_PATH=$(npm root -g))
const { chromium } = require('playwright');
const fs = require('fs'), path = require('path'), vm = require('vm');
const out = path.resolve(process.argv[2] || 'scene-export');
const model = path.resolve(__dirname, '../../model/dom-v-ashty-v2.html');
(async () => {
  fs.mkdirSync(out, { recursive: true });
  const b = await chromium.launch({ args: ['--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader'] });
  const p = await b.newPage({ viewport: { width: 320, height: 200 } });
  p.on('pageerror', (e) => console.error('ОШИБКА', e.message));
  await p.goto('file://' + model, { waitUntil: 'commit' });
  await p.waitForFunction(() => window.__visual, null, { timeout: 60000 });
  await p.waitForFunction(() => window.__interior, null, { timeout: 60000 }); await p.evaluate(() => window.__interior.ready);   // слой интерьера прячет старую мебель террасы
  await p.evaluate(() => document.querySelector('[data-season="summer"]').click());
  await p.waitForTimeout(800);
  const meta = await p.evaluate(() => {
    window.requestAnimationFrame = () => 0;
    const { scene, state } = window.__viewer, B = state.built;
    scene.updateMatrixWorld(true);
    const mats = new Map(), meshes = [], bufs = []; let off = 0;
    const push = (arr) => { const u = new Uint8Array(arr.buffer.slice(arr.byteOffset, arr.byteOffset + arr.byteLength)); const r = [off, arr.length, arr.constructor.name]; bufs.push(u); off += u.length; return r; };
    const tex = (t) => { try { if (!t?.image) return null; const i = t.image, c = document.createElement('canvas'); c.width = Math.min(1024, i.width); c.height = Math.min(1024, i.height); c.getContext('2d').drawImage(i, 0, 0, c.width, c.height); return { src: c.toDataURL('image/png'), rep: [t.repeat.x, t.repeat.y], off: [t.offset.x, t.offset.y] }; } catch (e) { return null; } };
    const mat = (m) => {
      if (!mats.has(m.uuid)) mats.set(m.uuid, { id: mats.size, name: m.name, type: m.type, color: m.color?.toArray(), rough: m.roughness, metal: m.metalness, opacity: m.opacity, transparent: m.transparent, transmission: m.transmission, alphaTest: m.alphaTest, vc: m.vertexColors, side: m.side, emissive: m.emissive?.toArray(), ei: m.emissiveIntensity, map: tex(m.map) });
      return mats.get(m.uuid).id;
    };
    const walk = (o, pathArr) => {
      const P = o.name ? [...pathArr, o.name] : pathArr;
      if (/^(frame|layers|eng|eng-run|interior-new|build-own|labels.*)$/.test(o.name) || o.isSprite) return;
      if (o.isMesh && o.geometry?.attributes?.position && !o.material.isShaderMaterial) {
        const g = o.geometry, e = { path: P.join('/'), vis: o.visible || !!o.userData.hid, info: o.userData.info?.title || o.parent?.userData?.info?.title || '', m: o.matrixWorld.toArray(), gtype: g.type, groups: g.groups.map((x) => [x.start, x.count, x.materialIndex]), mat: [].concat(o.material).map(mat) };
        const at = (n, f = Float32Array) => (g.attributes[n] ? push(g.attributes[n].isInterleavedBufferAttribute ? new f([]) : new f(g.attributes[n].array)) : null);
        e.pos = at('position'); e.uv = at('uv'); e.nor = at('normal'); e.col = at('color'); e.colSize = g.attributes.color?.itemSize;
        e.idx = g.index ? push(new Uint32Array(g.index.array)) : null;
        if (o.isInstancedMesh) { e.count = o.count; e.im = push(new Float32Array(o.instanceMatrix.array.slice(0, o.count * 16))); e.ic = o.instanceColor ? push(new Float32Array(o.instanceColor.array.slice(0, o.count * 3))) : null; }
        for (const a of ['aGrade', 'aStream']) if (g.attributes[a]) e[a] = at(a);
        meshes.push(e);
      }
      o.children.forEach((c) => walk(c, P));
    };
    walk(scene, []);
    const all = new Uint8Array(off); let k = 0; for (const u of bufs) { all.set(u, k); k += u.length; }
    window.__blob = all;
    const h = B.house;
    return { FFL: h.FFL, center: h.v.center, rot: h.v.rot, root: h.root.matrixWorld.toArray(), size: off, mats: [...mats.values()], meshes,
      house: JSON.parse(JSON.stringify(h.v)), bath: JSON.parse(JSON.stringify(B.bath?.v || null)), bathFFL: B.bath?.FFL };
  });
  const parts = []; const step = 6e6;
  for (let i = 0; i < meta.size; i += step) parts.push(Buffer.from(await p.evaluate(([a, n]) => { let s = ''; const u = window.__blob.subarray(a, a + n); for (let i = 0; i < u.length; i += 32768) s += String.fromCharCode.apply(null, u.subarray(i, i + 32768)); return btoa(s); }, [i, step]), 'base64'));
  fs.writeFileSync(path.join(out, 'scene.bin'), Buffer.concat(parts));
  for (const m of meta.mats) if (m.map) { const f = `tex${m.id}.png`; fs.writeFileSync(path.join(out, f), Buffer.from(m.map.src.split(',')[1], 'base64')); m.map.src = f; }
  fs.writeFileSync(path.join(out, 'scene.json'), JSON.stringify(meta));
  const by = {}; for (const m of meta.meshes) { const k = m.path.split('/').slice(0, 2).join('/'); by[k] = (by[k] || 0) + 1; }
  console.log(by, 'байт', meta.size, 'материалов', meta.mats.length);
  await b.close();
})().catch((e) => { console.error(e.message); process.exit(1); });
