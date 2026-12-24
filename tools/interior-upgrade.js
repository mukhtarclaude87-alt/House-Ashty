/* Интерьер «Тёплый аул» внутри 3D-модели + режим «Внутри» (ходить по дому и бане).
 * Мебель, отделка и запечённый свет — tools/assets/interior-house.json и interior-bath.json (их строит tools/render/bake.py).
 * Встраивается скриптом tools/build-model.py после visual-upgrade.js. */
(() => {
  'use strict';
  const V = window.__viewer;
  if (!V) return;
  const DATA = { house: __INTERIOR_HOUSE__, bath: __INTERIOR_BATH__ };
  const { scene, renderer, camera, controls, state } = V;
  const $ = (s) => document.querySelector(s);
  const B = state.built;
  if (!window.DecompressionStream) { console.warn('Интерьер: браузер не умеет распаковку, остаётся простая мебель'); return; }

  // ───── классы three.js из сцены ─────
  const core = scene.getObjectByName('terrain-core');
  const base = (c, stop) => { while (Object.getPrototypeOf(c) !== Function.prototype && (!stop || !stop(Object.getPrototypeOf(c)))) { const p = Object.getPrototypeOf(c); if (!p.name && !p.prototype) break; c = p; } return c; };
  const Geometry = core.geometry.constructor, Mesh = core.constructor, Std = core.material.constructor, Tex = core.material.map.constructor, Vec3 = core.position.constructor;
  let Attr = core.geometry.attributes.position.constructor; while (Object.getPrototypeOf(Attr) !== Function.prototype) Attr = Object.getPrototypeOf(Attr);
  const Group = scene.getObjectByName('house-one').constructor;
  const sunLight = scene.children.find((o) => o.isDirectionalLight);

  // ───── процедурные рисунки ─────
  const rng = (s) => () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  const field = (w, h, fx, fy, oct, seed) => {   // бесшовный шум
    const out = new Float32Array(w * h); let amp = 1, tot = 0;
    for (let o = 0; o < oct; o++, fx *= 2, fy *= 2, amp *= 0.55) {
      const X = Math.min(fx, w), Y = Math.min(fy, h), r = rng(seed + o * 77), g = Float32Array.from({ length: X * Y }, r); tot += amp;
      for (let y = 0; y < h; y++) {
        const v = (y / h) * Y, j = v | 0; let t = v - j; t = t * t * (3 - 2 * t); const a = j * X, b = ((j + 1) % Y) * X;
        for (let x = 0; x < w; x++) { const u = (x / w) * X, i = u | 0; let s = u - i; s = s * s * (3 - 2 * s); const k = (i + 1) % X; out[y * w + x] += amp * ((g[a + i] * (1 - s) + g[a + k] * s) * (1 - t) + (g[b + i] * (1 - s) + g[b + k] * s) * t); }
      }
    }
    for (let i = 0; i < out.length; i++) out[i] /= tot;
    return out;
  };
  const rgb = (h) => [1, 3, 5].map((i) => parseInt(h.substr(i, 2), 16));
  const lerp = (a, b, t) => a + (b - a) * t, clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const canvas = (w, h, px) => {
    const c = document.createElement('canvas'); c.width = w; c.height = h; const g = c.getContext('2d'), im = g.createImageData(w, h), d = im.data;
    for (let y = 0, k = 0; y < h; y++) for (let x = 0; x < w; x++, k += 4) { const p = px(x, y); d[k] = p[0]; d[k + 1] = p[1]; d[k + 2] = p[2]; d[k + 3] = 255; }
    g.putImageData(im, 0, 0); return c;
  };
  const tex = (src, srgb = true, repeat = true) => { const t = new Tex(src); t.colorSpace = srgb ? 'srgb' : ''; if (repeat) t.wrapS = t.wrapT = 1000; t.anisotropy = 8; t.flipY = false; t.needsUpdate = true; return t; };
  let grain, blot; const N = 512;
  const noise = () => { grain ||= field(N, N, 3, 60, 4, 5); blot ||= field(N, N, 4, 4, 6, 9); };
  const ramp = (T, t) => { t = clamp(t) * 2; const i = t < 1 ? 0 : 1; t -= i; return [0, 1, 2].map((k) => lerp(T[i][k], T[i + 1][k], t)); };
  const DRAW = {
    wood(m) { noise(); const T = m.c.map(rgb); return [canvas(N, N, (x, y) => { const i = y * N + x, g = grain[i], b = blot[i]; const c = ramp(T, (g * 0.6 + b * 0.4 - 0.3) * 1.9), d = 1 - 0.16 * clamp((grain[(y * 3 % N) * N + x] - 0.56) * 6); return c.map((v) => v * d); }), 1.1, 0.42]; },
    planks(m) {
      noise(); const T = m.c.map(rgb), R = m.x === undefined ? 8 : 10, W = 1024, H = 512, rows = Array.from({ length: R }, (_, i) => i), r = rng(m.w * 1e4 | 0), off = rows.map(() => r()), tone = rows.map(() => [r(), r()]), sh = rows.map(() => [r() * N | 0, r() * N | 0]);
      const L = m.l * 2, D = m.w * R, gx = 1.6 * W / L / 1000, gy = Math.max(0.7, 1.6 * H / D / 1000);
      return [canvas(W, H, (x, y) => {
        const v = y / H * R, j = v | 0, fy = (v - j) * H / R, u = (x / W * 2 + off[j]) % 2, k = u | 0, fx = (u - k) * W / 2, e = Math.min(fy, H / R - fy) < gy || Math.min(fx, W / 2 - fx) < Math.max(gx, 0.6);
        const q = ((y * 2 + sh[j][k]) % N) * N + ((x + sh[j][1 - k]) % N), g = grain[q], c = ramp(T, tone[j][k]), d = (1 - 0.26 * clamp((g - 0.5) * 3)) * (0.94 + 0.12 * blot[q]) * (e ? 0.42 : 1); return c.map((z) => z * d);
      }), L, D];
    },
    tiles(m) {
      noise(); const nx = m.w > 0.4 ? 2 : m.w > 0.2 ? 4 : 6, ny = Math.max(2, Math.round(nx * m.w / m.h / 2) * 2), W = 1024, H = ny * m.h * W / (nx * m.w) > 700 ? 1024 : 512, C = rgb(m.c), G = rgb(m.g), r = rng(m.w * 9e4 | 0), tone = Array.from({ length: nx * ny }, () => 1 + (r() * 2 - 1) * m.v), sh = tone.map(() => r() * N | 0), pw = W / nx, ph = H / ny, gx = Math.max(m.gap / 2 / m.w * pw, 0.8), gy = Math.max(m.gap / 2 / m.h * ph, 0.8);
      return [canvas(W, H, (x, y) => {
        const j = (y / ph) | 0, u = (x / pw + (j % 2) * m.st) % nx, i = u | 0, fx = (u - i) * pw, fy = y - j * ph, k = j * nx + i, d = Math.min(Math.min(fx, pw - fx) / gx, Math.min(fy, ph - fy) / gy), t = clamp((d - 1) * 1.2), b = blot[((y + sh[k]) % N) * N + ((x + 3 * sh[k]) % N)];
        const s = tone[k] * (1 - m.stone * clamp((b - 0.42) * 2.6)) * (0.97 + 0.06 * b); return C.map((c, q) => lerp(G[q] * (0.92 + 0.16 * b), c * s, t));
      }), nx * m.w, ny * m.h];
    },
    plaster(m) { noise(); const p = (m.patch || 0.02) * 0.45, s = field(N, N, 24, 40, 3, 21); return [canvas(N, N, (x, y) => { const i = y * N + x, v = 235 * (1 - p * 1.3 * (clamp((blot[i] - 0.3) * 2.4) - 0.5)) * (0.985 + 0.05 * (s[i] - 0.5)); return [v, v, v]; }), 1.7, 1.7]; },
    fabric(m) { const n = field(256, 256, 60, 60, 2, 3), q = m.coarse ? 24 : 48; return [canvas(256, 256, (x, y) => { const a = Math.sin(x / 256 * q * 6.2832), b = Math.sin(y / 256 * q * 6.2832), v = 205 + 22 * (((x / 256 * q * 2 | 0) + (y / 256 * q * 2 | 0)) % 2 ? a : b) + 60 * (n[y * 256 + x] - 0.5); return [v, v, v]; }), m.coarse ? 0.09 : 0.11, m.coarse ? 0.09 : 0.11]; },
  };
  const TINTED = { plaster: 1.09, fabric: 1.22 };
  const texCache = new Map();
  const drawn = (m) => { const key = m.k in TINTED ? m.k + (m.k === 'fabric' ? !!m.coarse : m.patch) : JSON.stringify(m); if (!texCache.has(key)) { const [c, w, h] = DRAW[m.k](m); texCache.set(key, [tex(c), w, h]); } return texCache.get(key); };

  // ───── материал: рисунок по осям дома + запечённый свет ─────
  const uni = { uDay: { value: 1 }, uLamp: { value: 0 } };
  const glowMats = [];
  const material = (name, m, ga, D, planes, lm) => {
    const tint = Array.isArray(m.c) || m.k === 'tiles' ? '#ffffff' : m.c;   // цвет уже в рисунке
    const mat = new Std({ color: tint, roughness: m.r ?? 0.6, metalness: Math.min(m.m || 0, 0.92) });
    mat.name = 'int-' + name; mat.clippingPlanes = planes; mat.clipShadows = true; mat.dithering = true;
    if (m.k === 'glass') { mat.transparent = true; mat.opacity = /душ/.test(name) ? 0.14 : 0.24; mat.roughness = 0.03; mat.metalness = 0; mat.depthWrite = false; mat.side = 2; mat.color.set('#dfeeee'); }
    if (m.k === 'glow') { mat.color.set('#fff4e4'); mat.emissive.set(m.c); mat.userData.fire = m.fire || /угли/.test(name); glowMats.push(mat); return mat; }
    if (m.thin) mat.side = 2;
    const has = m.k in DRAW, img = m.k === 'image', T = has ? drawn(m) : null;
    if (m.k in TINTED) mat.color.multiplyScalar(TINTED[m.k]);
    if (/зеркало/.test(name)) { mat.metalness = 0; mat.roughness = 0.08; mat.color.set('#cfd6d6'); }
    const bump = { wood: 0.0004, planks: 0.0012, tiles: 0.0022, plaster: 0.006, fabric: m.coarse ? 0.0022 : 0.0009 }[m.k] || 0;
    const ax = { wood: ga, planks: m.a }[m.k]; const glass = m.k === 'glass';
    mat.onBeforeCompile = (s) => {
      Object.assign(s.uniforms, uni, { uR: { value: D.range }, uT: { value: T ? T[0] : img ? D.img[m.img] : null }, uS: { value: T ? [1 / T[1], 1 / T[2]] : [1, 1] }, uLd: { value: D.lmDay }, uLl: { value: D.lmLamp } });
      s.vertexShader = s.vertexShader.replace('#include <common>', `#include <common>
        varying vec3 vP; varying vec3 vNl; ${lm ? 'attribute vec2 aLm; varying vec2 vLm;' : 'attribute vec3 aDay; attribute vec3 aLamp; varying vec3 vDay; varying vec3 vLam;'} ${img ? 'attribute vec2 aUv; varying vec2 vUv2;' : ''}`)
        .replace('#include <begin_vertex>', `#include <begin_vertex>
        vP = vec3(position.x, -position.z, position.y); vNl = vec3(normal.x, -normal.z, normal.y); ${lm ? 'vLm = aLm;' : 'vDay = aDay * aDay; vLam = aLamp * aLamp;'} ${img ? 'vUv2 = aUv;' : ''}`);
      let f = s.fragmentShader.replace('#include <common>', `#include <common>
        varying vec3 vP; varying vec3 vNl; uniform float uDay; uniform float uLamp; uniform vec2 uR; uniform sampler2D uT; uniform vec2 uS;
        ${lm ? 'varying vec2 vLm; uniform sampler2D uLd; uniform sampler2D uLl;' : 'varying vec3 vDay; varying vec3 vLam;'} ${img ? 'varying vec2 vUv2;' : ''}
        vec3 bakedLight() { ${lm ? 'vec3 d = texture2D(uLd, vLm).rgb, l = texture2D(uLl, vLm).rgb; d *= d; l *= l;' : 'vec3 d = vDay, l = vLam;'} return d * vec3(1.05, .98, 1.) * uR.x * uDay + l * uR.y * uLamp; }
        vec2 pick(vec3 p) { vec3 a = abs(vNl); int n = a.z > .7 ? 2 : a.x > a.y ? 0 : 1; if (a.x < .71 && a.y < .71 && a.z > .5) n = 2;
          ${ax === undefined || ax === '' ? 'return n == 2 ? p.xy : n == 0 ? p.yz : p.xz;'
    : ['return n == 0 ? p.yz : n == 1 ? p.xz : p.xy;', 'return n == 1 ? p.xz : n == 0 ? p.yz : p.yx;', 'return n == 2 ? p.xy : n == 0 ? p.zy : p.zx;'][ax]} }
        float lumi(vec3 c) { return dot(c, vec3(.3, .6, .1)); }`);
      if (has) f = f.replace('#include <map_fragment>', `
        vec2 q0 = pick(vP) * uS, qx = pick(dFdx(vP)) * uS, qy = pick(dFdy(vP)) * uS; vec3 tc = textureGrad(uT, q0, qx, qy).rgb; diffuseColor.rgb *= tc;`)
        .replace('#include <normal_fragment_maps>', `{ float h0 = lumi(tc), hx = lumi(textureGrad(uT, q0 + qx, qx, qy).rgb) - h0, hy = lumi(textureGrad(uT, q0 + qy, qx, qy).rgb) - h0;
          vec3 px = dFdx(-vViewPosition), py = dFdy(-vViewPosition), r1 = cross(py, normal), r2 = cross(normal, px); float det = dot(px, r1) * faceDirection; float k = ${bump.toFixed(5)} * smoothstep(9., 2., vViewPosition.z);
          vec3 gr = sign(det) * (hx * k * r1 + hy * k * r2); normal = normalize(abs(det) * normal - gr); }`);
      if (img) f = f.replace('#include <map_fragment>', 'diffuseColor.rgb *= texture2D(uT, vUv2).rgb;');
      f = f.replace('#include <lights_fragment_end>', `#include <lights_fragment_end>
        { vec3 bk = ${glass ? 'vec3(.35 * uDay + .3 * uLamp)' : 'bakedLight()'}; float oc = clamp(lumi(bk) * 1.1, 0., 1.);
          reflectedLight.indirectDiffuse = material.diffuseColor * bk;
          reflectedLight.indirectSpecular = reflectedLight.indirectSpecular * oc * .55 + material.specularColor * bk * ${(m.m || 0) > 0.5 ? '.75' : '.35 * (1. - material.roughness)'}; }`);
      s.fragmentShader = f;
    };
    mat.customProgramCacheKey = () => ['int', m.k, ax, lm, bump, (m.m || 0) > 0.5, img].join();
    return mat;
  };

  // ───── распаковка ─────
  const inPoly = (x, y, P) => { let k = false; for (let i = 0, j = P.length - 1; i < P.length; j = i++) if ((P[i][1] > y) !== (P[j][1] > y) && x < (P[j][0] - P[i][0]) * (y - P[i][1]) / (P[j][1] - P[i][1]) + P[i][0]) k = !k; return k; };
  const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  const image = (b) => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = 'data:image/jpeg;base64,' + b; });
  const INFO = __ITEM_INFO__;
  const build = async (part, rootName, FFL) => {
    const D = DATA[part]; if (!D) return null;
    const buf = new Uint8Array(await new Response(new Blob([bytes(D.bin)]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer());
    const get = ([o, n], w, T) => { const u = new Uint8Array(n * w); for (let b = 0; b < w; b++) for (let i = 0, s = o + b * n; i < n; i++) u[i * w + b] = buf[s + i]; return new T(u.buffer); };
    const cum = (a) => { let s = 0; for (let i = 0; i < a.length; i++) { s = (s + a[i]) & 65535; a[i] = s; } return new Uint16Array(a.buffer); };
    const R = { range: D.range, img: {} };
    const lmTex = async (b) => { const t = tex(await image(b), false, false); t.generateMipmaps = false; t.minFilter = 1006; return t; };
    [R.lmDay, R.lmLamp] = await Promise.all([lmTex(D.lm.day), lmTex(D.lm.lamp)]);
    for (const k in D.images) { R.img[k] = tex(await image(D.images[k])); R.img[k].flipY = true; }
    const root = scene.getObjectByName(rootName), storey = root.getObjectByName('storey0');
    let planes = null; storey.traverse((o) => { if (!planes && o.isMesh && !o.userData.isLabel) planes = [].concat(o.material)[0].clippingPlanes; });
    // прежняя условная мебель и отделка
    for (const o of storey.children) {
      if (/^labels/.test(o.name)) continue; const c = o.isMesh && !o.userData.info && [].concat(o.material)[0].color, wall = c && c.r > 0.3 && !(Math.abs(c.r - 0.89) < 0.012 && Math.abs(c.b - 0.83) < 0.012);
      if (!wall) { if (o.visible) o.userData.hid = 1; o.visible = false; }   // только верхний уровень: режим «Стройка» показывает печь и сантехнику на своих шагах
    }
    const lum = D.lum;   // свет на стенах комнат: день, лампы (из bake.py)
    if (part === 'house') root.getObjectByName('terrace').traverse((o) => { if (o.isMesh && /^(Уличный стол|Стеллаж для дров|Кашпо)/.test(o.userData.info?.title || '')) { o.visible = false; o.userData.info = null; } });
    const G = new Group(); G.name = 'interior-new'; G.position.y = FFL;
    for (const g of D.meshes) {
      const n = g.v, P = new Float32Array(n * 3), NN = new Float32Array(n * 3), p = g.p.map((r) => cum(get(r, 2, Int16Array))), nn = g.n.map((r) => get(r, 1, Int8Array));
      for (let i = 0; i < n; i++) { P[3 * i] = p[0][i] * D.step + D.lo[0]; P[3 * i + 1] = p[2][i] * D.step + D.lo[2]; P[3 * i + 2] = -(p[1][i] * D.step + D.lo[1]); NN[3 * i] = nn[0][i] / 127; NN[3 * i + 1] = nn[2][i] / 127; NN[3 * i + 2] = -nn[1][i] / 127; }
      const geo = new Geometry(); geo.setAttribute('position', new Attr(P, 3)); geo.setAttribute('normal', new Attr(NN, 3));
      const mix = (rs, d, T) => { const a = rs.map((r) => get(r, T.BYTES_PER_ELEMENT, T)), o = new T(n * d); for (let i = 0; i < n; i++) for (let k = 0; k < d; k++) o[i * d + k] = a[k][i]; return new Attr(o, d, true); };
      if (g.lm) geo.setAttribute('aLm', mix(g.lm, 2, Uint16Array));
      if (g.l) { geo.setAttribute('aDay', mix(g.l[0], 3, Uint8Array)); geo.setAttribute('aLamp', mix(g.l[1], 3, Uint8Array)); }
      if (g.uv) geo.setAttribute('aUv', mix(g.uv, 2, Uint16Array));
      const ix = get(g.i, 4, Int32Array); let s = 0; const I = n < 65536 ? new Uint16Array(ix.length) : new Uint32Array(ix.length); for (let i = 0; i < ix.length; i++) I[i] = s += ix[i];
      geo.setIndex(new Attr(I, 1));
      const m = D.mats[g.m], e = new Mesh(geo, material(g.m, m, g.a, R, planes, !!g.lm)); e.name = 'int-' + g.m; e.castShadow = !g.lm && !['glass', 'glow'].includes(m.k); e.receiveShadow = true; e.userData.vuSnow = 1;
      if (g.lm) { const t = INFO.surface[Object.keys(INFO.surface).find((k) => g.m.startsWith(k))]; if (t) e.userData.info = { title: t[0], text: t[1] }; } else e.raycast = () => {};
      G.add(e);
    }
    // невидимые габариты: подпись по клику и препятствия для прогулки
    const solid = []; let Box = null; storey.traverse((o) => { if (o.isMesh && o.geometry.type === 'BoxGeometry') Box ||= o.geometry.constructor; });
    const ghost = new Std({}); ghost.visible = false;
    for (const [name, b] of D.info) {
      const t = INFO.items[name]; const w = b[3] - b[0], d = b[4] - b[1], h = b[5] - b[2];
      if (t && Box) { const e = new Mesh(new Box(Math.max(w, 0.02), Math.max(h, 0.02), Math.max(d, 0.02)), ghost); e.position.set((b[0] + b[3]) / 2, (b[2] + b[5]) / 2, -(b[1] + b[4]) / 2); e.userData.info = { title: t[0], text: t[1] }; e.userData.vuSnow = 1; G.add(e); }
      if (b[2] < 1.1 && b[5] > 0.3 && w * d < (part === 'bath' ? 2 : 6) && !/дверь|подоконник|плинтус|полотенце|картина|крючок|зеркало|кнопка|штор|вс |вешалка|куртка|рейка|мелочи|детское|лампа|розетка|на |зад|прав|лев|душ|ов|л$|п\d|м\d|портал/.test(name) && Math.min(w, d) > 0.03) solid.push([b[0], b[1], b[3], b[4]]);
    }
    if (part === 'house') solid.push([1.35, 1.85, 2.25, 2.75]); else solid.push([-1.97, -1.73, -0.55, -0.98], [1.0, -1.73, 1.76, -1.35], [-6.4, -2, -4.1, -0.1]);   // столы бани, чан со ступенью
    storey.add(G);
    // улица у входа: терраса дома и настил бани; входная дверь распахивается, когда вы внутри
    const out = part === 'house' ? { box: [-9.9, -2.75, -6.62, 2.75], dz: -0.17 } : { box: [-6.3, -1.9, -3.02, 1.9], dz: -0.03 };
    const E = part === 'house' ? { x: -6.5, lo: 0.77, hi: 1.63, hinge: 0.7 } : { x: -2.9, lo: -1.03, hi: -0.37, hinge: -1.1 };
    D.doors.push(['x', E.x, E.lo, E.hi, 2.05, 1, 1, 1]);
    const leaf = new Group(), bits = []; leaf.position.set(E.x, 0, -E.hinge); root.add(leaf); leaf.updateMatrixWorld(true);
    root.traverse((o) => { if (o.isMesh && o.userData.info?.title === 'Входная дверь') bits.push(o); });
    for (const o of bits) { o.geometry.computeBoundingBox(); const b = o.geometry.boundingBox.clone().applyMatrix4(o.matrixWorld).applyMatrix4(root.matrixWorld.clone().invert()), y0 = -b.max.z, y1 = -b.min.z; if (y0 > E.lo - 0.075 && y1 < E.hi + 0.075 && y1 - y0 < E.hi - E.lo + 0.16) leaf.attach(o); }
    return { D, root, G, solid, FFL, lum, out, leaf };
  };

  // ───── свет по времени суток ─────
  let lamps = null, inside = false, cur = null, pos = [0, 0];
  const parts = {};
  const onDeck = (p, x, y) => { const b = p.out.box; return x > b[0] && x < b[2] + 0.1 && y > b[1] && y < b[3]; };
  const outdoor = () => !!cur && onDeck(parts[cur.part], pos[0], pos[1]);
  const roomLight = () => { if (!cur || outdoor()) return null; const p = parts[cur.part], i = p.D.rooms.findIndex((r) => inPoly(pos[0], pos[1], r)); if (i >= 0) cur.lum = p.lum[i]; return cur.lum; };
  const expose = (k = 1) => {   // глаз привыкает к яркости комнаты
    if (!inside || !cur) return; const q = roomLight(); if (!q) { window.__visual?.refresh(); if (outdoor() && uni.uLamp.value) renderer.toneMappingExposure *= 2.4; return; }   // вечером на террасе глаз привыкает к темноте
    const L = q[0] * uni.uDay.value + q[1] * uni.uLamp.value, e = clamp(Math.pow(KEY_LIGHT / Math.max(L, 1e-4), 0.75), 0.55, 7); renderer.toneMappingExposure = lerp(renderer.toneMappingExposure, e, k);
  };
  const KEY_LIGHT = 0.8;
  const relight = () => {
    const s = clamp((sunLight.intensity - 0.15) / 2.6), q = inside ? roomLight() : null, dim = q && q[0] * s < 0.02, on = lamps ?? (s < 0.55 || dim || (!inside && ['plan', 'layers', 'eng'].includes(state.mode)));
    uni.uDay.value = 3.1 * (0.02 + 0.98 * s); uni.uLamp.value = on ? 0.95 : 0;
    for (const m of glowMats) m.emissiveIntensity = on ? (m.userData.fire ? 2.6 : 1.5) : 0.02;
    expose(); $('#insLamp')?.setAttribute('aria-pressed', String(on)); V.render();
  };

  // ───── режим «Внутри» ─────
  const SPOTS = [
    ['Гостиная', 'house', 1.9, 0.5, -5, -2.4], ['Печь', 'house', -3.3, 0.05, 1.9, -1.9], ['Кухня', 'house', -2.7, -0.6, -2.35, 2.7], ['Стол', 'house', -2.9, -0.2, -5.3, -1.9], ['Тамбур', 'house', -4.78, 1.22, -6.2, 1.85],
    ['Спальня', 'house', 2.8, -0.75, 5.0, -1.75], ['Детская', 'house', 2.75, 0.8, 6.1, 1.6], ['Душ', 'house', 1.8, 1.08, 1.25, 2.7, -0.3], ['Туалет', 'house', 0.12, 0.86, 0, 2.7, -0.38], ['Терраса', 'house', -9.45, 1.35, -7.4, -1.2, -0.16],
    ['Баня', 'bath', -1.25, 1.35, -0.55, -1.7, -0.14], ['Парная', 'bath', 0.55, 0.0, 2.6, 1.1], ['Моечная', 'bath', 0.55, -0.8, 2.6, -1.25, -0.25],
  ];
  const css = document.createElement('style'); css.textContent = `
    #ins{position:absolute;left:0;right:0;bottom:calc(14px + env(safe-area-inset-bottom,0px));display:none;flex-direction:column;align-items:center;gap:8px;pointer-events:none;z-index:5}
    .ins #ins{display:flex} #ins>*{pointer-events:auto;max-width:calc(100vw - 24px)} #insRooms{display:flex;overflow-x:auto;scrollbar-width:none} #insRooms button{white-space:nowrap}
    #insLamp::before{content:'☀';margin-right:5px}#insHint{font-size:12.5px;padding:5px 12px;border-radius:8px;transition:opacity .5s;text-align:center} .ins #ins #insHint{pointer-events:none;user-select:none} #insFade{position:absolute;inset:0;background:#14100c;opacity:0;pointer-events:none;transition:opacity .28s;z-index:4;display:grid;place-items:center;color:#e9dcc6;font-size:15px}
    #insFade.on{opacity:1} .insMark{position:absolute;width:44px;height:20px;margin:-10px 0 0 -22px;border:3px solid #fff;border-radius:50%;pointer-events:none;z-index:4;animation:insMark .6s ease-out forwards;box-shadow:0 0 6px #0006} @keyframes insMark{from{transform:scale(.3)}to{transform:scale(1.2);opacity:0}} #insPad{position:absolute;left:22px;bottom:138px;width:104px;height:104px;border-radius:50%;display:none;z-index:6;touch-action:none;opacity:.85} #insPad i{position:absolute;left:32px;top:32px;width:40px;height:40px;border-radius:50%;background:var(--accent)}
    @media (pointer:coarse){.ins #insPad{display:block}} .ins .top .show,.ins #summary{display:none} .ins #labels{display:none}
    @media (max-width:1240px) and (min-width:721px){.brand p{display:none}} @media (max-width:1010px) and (min-width:721px){.ins .top,.bld .top{display:none}.brand{margin-top:52px}}
    @media (max-width:720px){.ins .modes{bottom:calc(118px + env(safe-area-inset-bottom,0px))} .ins #ins{bottom:calc(10px + env(safe-area-inset-bottom,0px))} .ins #viewSeg{display:none} #insPad{bottom:190px} .ins #card{top:62px;bottom:auto}}`;
  document.head.append(css);
  const app = $('#app'), el = document.createElement('div'); el.id = 'ins';
  const touch = matchMedia('(pointer:coarse)').matches;
  el.innerHTML = `<div id="insHint" class="glass">${touch ? 'Коснитесь пола — идти туда · ведите пальцем — осмотреться' : 'Клик по полу — идти туда. Зажать мышь и вести — осмотреться. W A S D — шаги'}</div>
    <div class="seg glass" id="insRooms" role="group" aria-label="Помещения"><button type="button" id="insLamp" aria-pressed="false">Свет</button>${SPOTS.map((s, i) => `<button type="button" data-i="${i}" aria-pressed="false">${s[0]}</button>`).join('')}</div>`;
  const fade = document.createElement('div'); fade.id = 'insFade'; const pad = document.createElement('div'); pad.id = 'insPad'; pad.className = 'glass'; pad.innerHTML = '<i></i>';
  app.append(fade, el, pad);
  const modeBtn = document.createElement('button'); modeBtn.type = 'button'; modeBtn.dataset.mode = 'inside'; modeBtn.setAttribute('aria-pressed', 'false'); modeBtn.textContent = 'Внутри';
  $('#modeSeg').insertBefore(modeBtn, $('#modeSeg').children[1]);

  const upd = controls.update, orig = { fov: camera.fov, near: camera.near };
  const eye = new Vec3();
  let yaw = 0, pitch = 0, keys = {}, joy = [0, 0], tok = 0, drop = 0, route = null;
  const ground = () => (outdoor() ? parts[cur.part].out.dz : 0);
  const cam = () => {
    const p = parts[cur.part], r = p.root, H = p.FFL + 1.6 + drop, e = new Vec3(pos[0], H, -pos[1]).applyMatrix4(r.matrixWorld);
    const c = Math.cos(pitch), t = new Vec3(pos[0] + Math.cos(yaw) * c, H + Math.sin(pitch), -(pos[1] + Math.sin(yaw) * c)).applyMatrix4(r.matrixWorld);
    eye.copy(e); camera.position.copy(e); camera.up.set(0, 1, 0); camera.lookAt(t); controls.target.copy(t); V.render();
  };
  const free = (x, y) => {
    const p = parts[cur.part], R = 0.13, S = 0.09, hit = p.solid.some((b) => x > b[0] - S && x < b[2] + S && y > b[1] - S && y < b[3] + S);
    for (const [a, c, lo, hi] of p.D.doors) { const u = a === 'x' ? y : x, v = a === 'x' ? x : y; if (Math.abs(v - c) < 0.36 && u > lo + 0.07 && u < hi - 0.07) return true; }
    if (hit) return false; if (onDeck(p, x, y) && x < p.out.box[2]) return true;
    return p.D.rooms.some((P) => [[0, 0], [R, 0], [-R, 0], [0, R], [0, -R]].every(([a, b]) => inPoly(x + a, y + b, P)));
  };
  // шаг: упёрлись — обходим угол, а не стоим
  const go = (dx, dy) => {
    const L = Math.hypot(dx, dy); if (!L) return; const n = Math.max(1, Math.ceil(L / 0.04)), a = Math.atan2(dy, dx), d = L / n;
    for (let i = 0; i < n; i++) {
      if (!free(pos[0], pos[1])) { pos[0] += d * Math.cos(a); pos[1] += d * Math.sin(a); continue; }
      for (const t of [0, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05, 1.35, -1.35]) { const k = d * Math.max(0.35, Math.cos(t)), x = pos[0] + k * Math.cos(a + t), y = pos[1] + k * Math.sin(a + t); if (free(x, y)) { pos = [x, y]; break; } }
    }
  };
  // дорога к точке по сетке 10 см: «клик по полу — идти туда»
  const plan = (tx, ty) => {
    const h = 0.1, K = (i, j) => i * 1000 + j, at = (v) => Math.round(v / h) + 300, X = (i) => (i - 300) * h, ok = new Map(), F = (i, j) => { const k = K(i, j); if (!ok.has(k)) ok.set(k, free(X(i), X(j))); return ok.get(k); };
    const near = (x, y) => { let best = null, bd = 9; for (let i = at(x) - 9; i <= at(x) + 9; i++) for (let j = at(y) - 9; j <= at(y) + 9; j++) { const q = Math.hypot(X(i) - x, X(j) - y); if (q < bd && F(i, j)) { bd = q; best = [i, j]; } } return best; };
    const A = near(pos[0], pos[1]), Z = near(tx, ty); if (!A || !Z) return null;
    const from = new Map([[K(...A), null]]), cost = new Map([[K(...A), 0]]), open = [[0, A]]; let found = false;
    while (open.length && from.size < 9000) {
      let m = 0; for (let i = 1; i < open.length; i++) if (open[i][0] < open[m][0]) m = i; const [, c] = open.splice(m, 1)[0], ck = K(...c); if (c[0] === Z[0] && c[1] === Z[1]) { found = true; break; }
      for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1], [1, 1], [1, -1], [-1, 1], [-1, -1]]) {
        const i = c[0] + a, j = c[1] + b; if (!F(i, j) || (a && b && (!F(c[0] + a, c[1]) || !F(c[0], c[1] + b)))) continue;
        const g = cost.get(ck) + (a && b ? 1.414 : 1), k = K(i, j); if (g < (cost.get(k) ?? 1e9)) { cost.set(k, g); from.set(k, c); open.push([g + Math.hypot(i - Z[0], j - Z[1]), [i, j]]); }
      }
    }
    if (!found) return null; const way = []; for (let c = Z; c; c = from.get(K(...c))) way.unshift([X(c[0]), X(c[1])]);
    const clear = (a, b) => { const n = Math.ceil(Math.hypot(b[0] - a[0], b[1] - a[1]) / 0.05); for (let i = 1; i < n; i++) if (!free(lerp(a[0], b[0], i / n), lerp(a[1], b[1], i / n))) return false; return true; };
    const out = []; let a = pos.slice(); for (let i = 0; i < way.length;) { let j = way.length - 1; while (j > i && !clear(a, way[j])) j--; out.push(way[j]); a = way[j]; i = j + 1; } return out;
  };
  const swing = (on) => { for (const k in parts) { const l = parts[k]?.leaf; if (l) l.rotation.y = on ? (k === 'house' ? -1.62 : -1.62) : 0; } };   // распашная входная дверь
  // какая комната сейчас под ногами — подсветить кнопку
  const NAMES = { house: ['Гостиная', 'Тамбур', 'Туалет', 'Душ', 'Спальня', 'Детская'], bath: ['Баня', null, 'Парная', 'Моечная'] };
  const where = () => {
    const p = parts[cur.part], i = p.D.rooms.findIndex((r) => inPoly(pos[0], pos[1], r)), n = outdoor() ? (cur.part === 'house' ? 'Терраса' : 'Баня') : NAMES[cur.part][i]; if (!n || n === cur.room || (n === 'Гостиная' && ['Печь', 'Кухня', 'Стол'].includes(cur.room))) return;
    cur.room = n; document.querySelectorAll('#insRooms [data-i]').forEach((b) => b.setAttribute('aria-pressed', String(SPOTS[+b.dataset.i][0] === n)));
  };
  const calm = (on) => { renderer.shadowMap.autoUpdate = !on; renderer.shadowMap.needsUpdate = true; };
  let sharp = 0, slow = 0;   // слабый компьютер: на ходу снижаем чёткость, а не скорость
  const pace = (ms) => { slow = lerp(slow || ms, ms, 0.15); const q = renderer.getPixelRatio(); if (slow > 48 && q > 0.8) { sharp ||= q; slow = 30; renderer.setPixelRatio(Math.max(0.75, q * 0.75)); } };
  const enter = async (i) => {
    const my = ++tok, s = SPOTS[i], first = !inside, swap = first || cur?.part !== s[1]; inside = true; document.body.classList.add('ins'); app.classList.add('ins');
    fade.textContent = parts[s[1]] ? '' : 'Собираю интерьер…'; fade.classList.add('on'); controls.enabled = false;
    if (swap) V.setView(s[1] === 'bath' ? 'bath' : 'house');
    await Promise.all([ready, new Promise((r) => setTimeout(r, swap ? 960 : 300))]); if (my !== tok || !inside || !parts[s[1]]) { fade.classList.remove('on'); return; }
    controls.update = () => false; cur = { part: s[1], room: s[0] }; route = null; swing(true); calm(true); { const p = parts[s[1]], i = p.D.rooms.findIndex((r) => inPoly(s[2] * 0.5 + s[4] * 0.5, s[3] * 0.5 + s[5] * 0.5, r)); cur.lum = p.lum[i]; } pos = [s[2], s[3]]; yaw = Math.atan2(s[5] - s[3], s[4] - s[2]); pitch = s[6] ?? -0.1; drop = ground();
    camera.fov = camera.aspect < 0.8 ? 78 : camera.aspect < 1.3 ? 70 : 60; camera.near = 0.04; camera.updateProjectionMatrix(); lamps = null; relight(); cam();
    if (swap) { const until = performance.now() + 6000, hold = () => { if (my !== tok || !inside) return; if (camera.position.distanceToSquared(eye) > 1e-6) cam(); if (performance.now() < until) requestAnimationFrame(hold); }; hold(); }   // на слабом телефоне облёт фасада ещё идёт
    document.querySelectorAll('#insRooms [data-i]').forEach((b) => b.setAttribute('aria-pressed', String(+b.dataset.i === i))); $(`#insRooms [data-i="${i}"]`).scrollIntoView({ block: 'nearest', inline: 'center' });
    $('#card').hidden = true; requestAnimationFrame(() => fade.classList.remove('on'));
  };
  const leave = () => {
    if (!inside) return; inside = false; tok++; $('#card').hidden = true; app.classList.remove('ins'); document.body.classList.remove('ins'); fade.classList.remove('on'); controls.update = upd; controls.enabled = true; camera.fov = orig.fov; camera.near = orig.near; camera.updateProjectionMatrix(); keys = {}; cur = null; route = null; swing(false); calm(false); if (sharp) { renderer.setPixelRatio(sharp); sharp = 0; }
    window.__visual?.refresh(); relight();
  };
  $('#modeSeg').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; if (b.dataset.mode === 'inside') { if (!cur) enter(0); } else { const was = inside; leave(); if (was && state.mode === 'facade') V.setView('house'); relight(); } });
  $('#viewSeg').addEventListener('click', (e) => { if (inside && e.target.closest('button')) { const v = state.view; leave(); V.setMode('facade'); V.setView(v); } });
  $('#insRooms').addEventListener('click', (e) => { const b = e.target.closest('button'); if (!b) return; if (b.id === 'insLamp') { lamps = b.getAttribute('aria-pressed') !== 'true'; relight(); } else enter(+b.dataset.i); });
  $('#sunRange').addEventListener('input', () => { lamps = null; renderer.shadowMap.needsUpdate = true; relight(); }); $('#seasonSeg').addEventListener('click', () => { renderer.shadowMap.needsUpdate = true; relight(); });

  const cv = $('#scene'); let drag = null, tap = null;
  cv.addEventListener('pointerdown', (e) => { if (inside) { drag = [e.pointerId, e.clientX, e.clientY]; tap = [e.clientX, e.clientY, performance.now()]; cv.setPointerCapture(e.pointerId); } });
  cv.addEventListener('pointermove', (e) => { if (!inside || !cur || !drag || drag[0] !== e.pointerId) return; const k = 0.004 * camera.fov / 60; yaw -= (e.clientX - drag[1]) * k; pitch = clamp(pitch - (e.clientY - drag[2]) * k, -1.3, 1.3); drag = [e.pointerId, e.clientX, e.clientY]; cam(); });
  const up = () => { drag = null; }; cv.addEventListener('pointerup', (e) => {
    const t = tap; up(); tap = null; if (!inside || !cur || !t || Math.hypot(e.clientX - t[0], e.clientY - t[1]) > 5 || performance.now() - t[2] > 600) return;
    const card = $('#card'); if (!card.hidden && !/^(Пол|Терраса|Керамогранит|Ламинат|Плитка на полу)/.test($('#cardTitle').textContent)) return;   // клик по предмету — его карточка
    const r = cv.getBoundingClientRect(), f = Math.tan(camera.fov * Math.PI / 360), a = ((e.clientX - r.left) / r.width * 2 - 1) * f * camera.aspect, b = (1 - (e.clientY - r.top) / r.height * 2) * f;
    const h = Math.cos(pitch) - b * Math.sin(pitch), dz = Math.sin(pitch) + b * Math.cos(pitch); if (dz > -0.05) return; const q = Math.min((1.6 + drop - ground()) / -dz, 12);
    const w = plan(pos[0] + q * (Math.cos(yaw) * h + Math.sin(yaw) * a), pos[1] + q * (Math.sin(yaw) * h - Math.cos(yaw) * a)); card.hidden = true; if (!w) return;
    route = w; const m = document.createElement('i'); m.className = 'insMark'; m.style.left = e.clientX - r.left + 'px'; m.style.top = e.clientY - r.top + 'px'; app.append(m); setTimeout(() => m.remove(), 600); walk();
  }); cv.addEventListener('pointercancel', up);
  cv.addEventListener('wheel', (e) => { if (!inside || !cur) return; e.preventDefault(); const d = -Math.sign(e.deltaY) * 0.22; go(Math.cos(yaw) * d, Math.sin(yaw) * d); cam(); }, { passive: false });
  const KEY = { KeyW: 'f', ArrowUp: 'f', KeyS: 'b', ArrowDown: 'b', KeyA: 'l', KeyD: 'r', ArrowLeft: 'tl', ArrowRight: 'tr', KeyQ: 'tl', KeyE: 'tr', ShiftLeft: 'fast', ShiftRight: 'fast' };
  addEventListener('keydown', (e) => { if (!inside) return; if (e.code === 'Escape') { $('[data-mode="facade"]').click(); return; } if (KEY[e.code] && !/INPUT|TEXTAREA/.test(document.activeElement?.tagName)) { keys[KEY[e.code]] = 1; e.preventDefault(); walk(); } });
  addEventListener('keyup', (e) => { delete keys[KEY[e.code]]; }); addEventListener('blur', () => { keys = {}; });
  const knob = pad.firstChild; const setJoy = (e) => { const r = pad.getBoundingClientRect(); let x = (e.clientX - r.left - 52) / 42, y = (e.clientY - r.top - 52) / 42; const l = Math.max(1, Math.hypot(x, y)); joy = [x / l, y / l]; knob.style.transform = `translate(${joy[0] * 30}px,${joy[1] * 30}px)`; walk(); };
  pad.addEventListener('pointerdown', (e) => { pad.setPointerCapture(e.pointerId); setJoy(e); }); pad.addEventListener('pointermove', (e) => { if (pad.hasPointerCapture(e.pointerId)) setJoy(e); });
  const offJoy = () => { joy = [0, 0]; knob.style.transform = ''; }; pad.addEventListener('pointerup', offJoy); pad.addEventListener('pointercancel', offJoy);
  let last = 0, running = false;
  const walk = () => {
    if (running) return; running = true; last = performance.now(); $('#insHint').style.opacity = 0;
    const step = (t) => {
      const ms = t - last, dt = Math.min(0.08, ms / 1000); last = t; if (ms > 4) pace(Math.min(ms, 200)); const f = (keys.f ? 1 : 0) - (keys.b ? 1 : 0) - joy[1], r = (keys.r ? 1 : 0) - (keys.l ? 1 : 0) + joy[0], w = (keys.tl ? 1 : 0) - (keys.tr ? 1 : 0);
      if (f || r) route = null;
      if (!inside || !cur || (!f && !r && !w && !route && Math.abs(drop - ground()) < 0.004)) { running = false; return; }
      if (route) { let left = 2.6 * dt; while (left > 0 && route?.length) { const [x, y] = route[0], q = Math.hypot(x - pos[0], y - pos[1]); if (q <= left) { pos = [x, y]; left -= q; route.shift(); } else { pos = [pos[0] + (x - pos[0]) / q * left, pos[1] + (y - pos[1]) / q * left]; left = 0; } } if (!route.length) route = null; }
      drop += (ground() - drop) * Math.min(1, dt * 9); where();
      yaw += w * 1.7 * dt; const v = (keys.fast ? 3.4 : 2) * dt; go((Math.cos(yaw) * f + Math.sin(yaw) * r) * v, (Math.sin(yaw) * f - Math.cos(yaw) * r) * v); cam(); if (lamps === null) { const was = uni.uLamp.value; const e0 = renderer.toneMappingExposure; relight(); const e1 = renderer.toneMappingExposure; renderer.toneMappingExposure = lerp(e0, e1, 0.08); if (was !== uni.uLamp.value) V.render(); } else expose(0.08); requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };

  const t0 = performance.now();
  const ready = (async () => {
    await new Promise((r) => setTimeout(r, 60));
    parts.house = await build('house', 'house-one', B.house.FFL); if (B.bath) parts.bath = await build('bath', 'house-bath', B.bath.FFL);
    relight(); console.info(`Интерьер: ${Math.round(performance.now() - t0)} мс`);
  })().catch((e) => { console.error('Интерьер не собрался', e); });
  window.__interior = { ready, enter: (n) => enter(SPOTS.findIndex((s) => s[0] === n)), leave, uni, parts, relight, look: (x, y, a, p = 0) => { if (!cur) return; pos = [x, y]; yaw = a; pitch = p; cam(); }, free: (x, y) => free(x, y), plan: (x, y) => plan(x, y), at: () => [pos[0], pos[1], yaw, pitch, cur?.room], SPOTS };
})();
