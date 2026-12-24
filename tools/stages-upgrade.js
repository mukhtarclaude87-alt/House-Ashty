/* Режим «Стройка»: 22 этапа от разметки до первой зимы.
 * Данные шагов и узлов — tools/assets/stages.json (вставляет tools/build-model.py).
 * Геометрию проекта не меняет: показывает и прячет готовые части модели, подсвечивает новое,
 * недостающее (плёнки, вата, пирог пола, каркас перегородок) достраивает своей группой build-new. */
(() => {
  'use strict';
  const V = window.__viewer;
  if (!V || !V.state.built || !V.state.built.house) return;
  const D = __STAGES_JSON__;
  const S = D.etapy, N = S.length;
  const { scene, camera, controls, renderer, state } = V;
  const $ = (s) => document.querySelector(s);
  const B = () => state.built;
  const no = (id) => S.findIndex((s) => s.id === id) + 1;

  // ---------- классы three.js — из самой сцены ----------
  const H0 = B().house;
  const beam = H0.groups.frame0.children[0], pileMesh = H0.groups.piles.children.find((c) => c.geometry.type === 'CylinderGeometry');
  const T = {
    Mesh: beam.constructor, Box: beam.geometry.constructor, Cyl: pileMesh.geometry.constructor,
    Std: beam.material.constructor, Group: H0.groups.frame0.constructor, Vec3: H0.root.position.constructor,
    Color: beam.material.color.constructor, Quat: H0.root.quaternion.constructor,
  };
  const ACC = new T.Color('#ff8420');

  // ---------- подсветка ----------
  const hlCache = new Map(), swapped = new Map();
  const tint = (m, k) => {
    const key = m.uuid + k;
    if (!hlCache.has(key)) {
      const c = m.clone();
      if (c.color) c.color.lerp(ACC, k);
      if (c.emissive) { c.emissive.copy(ACC); c.emissiveIntensity = k * 0.28; }
      if (m.clippingPlanes) c.clippingPlanes = m.clippingPlanes;
      hlCache.set(key, c);
    }
    return hlCache.get(key);
  };
  const highlight = (o, k = 0.62) => o.traverse((x) => {
    if (!x.isMesh || !x.material || x.userData.isLabel) return;
    if (!swapped.has(x)) swapped.set(x, x.material);
    const m = swapped.get(x);
    x.material = Array.isArray(m) ? m.map((y) => tint(y, k)) : tint(m, k);
  });
  const unhighlight = () => { swapped.forEach((m, x) => { x.material = m; }); swapped.clear(); };

  // ---------- видимость с запоминанием ----------
  const snap = new Map();
  const show = (o, v) => { if (!o) return; if (!snap.has(o)) snap.set(o, o.visible); o.visible = !!v; };
  const wasOn = (o) => (snap.has(o) ? snap.get(o) : o.visible);
  const titleOf = (o) => { let t = ''; o.traverse((x) => { if (!t && x.userData.info) t = x.userData.info.title || ''; }); return t; };

  // ---------- своя геометрия (локальные оси дома: x вдоль, y поперёк к горе, z вверх) ----------
  let own = null, planes = null, ownFor = null;
  const makeOwn = () => {
    const h = B().house;
    if (own && ownFor === h) return;
    ownFor = h;
    own = new T.Group(); own.name = 'build-new'; h.root.add(own); own.visible = false;
    planes = (h.groups.shell.children[0].material.clippingPlanes || []).slice(0, 1);
    const L = h.v.L / 2, W = h.v.W / 2, F = h.FFL, I = h.beamBot, top = h.wallTop;
    const mat = (color, opt = {}) => { const m = new T.Std({ color, roughness: 0.85, metalness: 0, ...opt }); m.clippingPlanes = planes; return m; };
    const M = {
      wool: mat('#dcc873'), wind: mat('#dfe3e2', { roughness: 0.5 }), vapor: mat('#5fa0dc', { transparent: true, opacity: 0.62, side: 2 }),
      wood: mat('#c79a62'), osb: mat('#c8a165'), osb2: mat('#b98f55'), tin: mat('#3b4754', { metalness: 0.3, roughness: 0.5 }), steel: mat('#8b959c', { metalness: 0.4, roughness: 0.5 }), cord: mat('#e8452c'),
      sheet: mat('#9aa0a6', { metalness: 0.4, roughness: 0.5 }), ps: mat('#b9c1c6', { metalness: 0.5, roughness: 0.45 }), pipe: mat('#e4572e'),
      pad: mat('#ff8420', { transparent: true, opacity: 0.42, depthWrite: false }), gvl: mat('#c3c7c4'),
    };
    const add = (mesh, from, to, name, hl = from) => {
      mesh.userData.b = [from, to, hl]; if (name) mesh.userData.info = { title: name, text: '' };
      mesh.castShadow = mesh.receiveShadow = mesh.material !== M.pad && mesh.material !== M.vapor; own.add(mesh); return mesh;
    };
    const box = (m, x0, x1, y0, y1, z0, z1, ...r) => {
      const b = new T.Mesh(new T.Box(x1 - x0, z1 - z0, y1 - y0), m); b.position.set((x0 + x1) / 2, (z0 + z1) / 2, -(y0 + y1) / 2); return add(b, ...r);
    };
    const ground = (x, y) => { try { const [e, n] = h.toWorld(x, y); const g = B().terrain.height(e, n); return Number.isFinite(g) ? g : I - 0.55; } catch { return I - 0.55; } };

    // 1. разметка: обноска, шнуры, колышки под сваи
    const s1 = no('razmetka'), s4 = no('truby'), cz = I + 0.05, X = L - 0.12, Y = W - 0.12;
    for (const sx of [-1, 1]) for (const sy of [-1, 1]) {
      const cx = sx * (X + 1.2), cy = sy * (Y + 1.2), g = Math.min(ground(cx, cy), cz - 0.5);
      for (const [ax, ay] of [[0, 0], [-sx * 1.4, 0], [0, -sy * 1.4]]) box(M.wood, cx + ax - 0.03, cx + ax + 0.03, cy + ay - 0.03, cy + ay + 0.03, g - 0.2, cz + 0.05, s1, s4, 'Обноска: кол');
      box(M.wood, Math.min(cx, cx - sx * 1.4), Math.max(cx, cx - sx * 1.4), cy - 0.015, cy + 0.015, cz - 0.1, cz, s1, s4, 'Обноска: доска по уровню');
      box(M.wood, cx - 0.015, cx + 0.015, Math.min(cy, cy - sy * 1.4), Math.max(cy, cy - sy * 1.4), cz - 0.1, cz, s1, s4, 'Обноска: доска по уровню');
    }
    for (const y of [-Y, -Y / 3, Y / 3, Y]) box(M.cord, -X - 1.25, X + 1.25, y - 0.012, y + 0.012, cz, cz + 0.024, s1, s4, 'Шнур по оси свай');
    for (const x of [-X, X]) box(M.cord, x - 0.012, x + 0.012, -Y - 1.25, Y + 1.25, cz, cz + 0.024, s1, s4, 'Шнур по оси свай');
    h.groups.piles.children.forEach((p) => {
      if (p.geometry.type !== 'CylinderGeometry') return;
      const g = ground(p.position.x, -p.position.z);
      box(M.wood, p.position.x - 0.03, p.position.x + 0.03, -p.position.z - 0.03, -p.position.z + 0.03, g - 0.1, g + 0.28, s1, s4, 'Колышек: центр сваи');
    });
    // 2. площадка
    const s2 = no('voda-s-gory');
    box(M.pad, -L - 0.4, L + 0.4, -W - 0.2, W + 0.6, I - 0.53, I - 0.5, s2, s2, 'Площадка под дом: отметка 23,50');
    const dl = h.v.ditch && h.v.ditch.line;
    if (dl) {
      const c0 = h.toWorld(0, 0), ux = h.toWorld(1, 0), ex = [ux[0] - c0[0], ux[1] - c0[1]];
      const loc = (e, n) => [(e - c0[0]) * ex[0] + (n - c0[1]) * ex[1], -(e - c0[0]) * ex[1] + (n - c0[1]) * ex[0]];
      for (let i = 0; i + 1 < dl.length; i++) {
        const [e0, n0] = dl[i], [e1, n1] = dl[i + 1], len = Math.hypot(e1 - e0, n1 - n0), k = Math.ceil(len / 0.8);
        for (let j = 0; j < k; j++) {
          const f = (j + 0.5) / k, e = e0 + (e1 - e0) * f, n = n0 + (n1 - n0) * f, g = B().terrain.height(e, n);
          const [lx, ly] = loc(e, n), [ax, ay] = loc(e0, n0), [bx, by] = loc(e1, n1);
          const b = new T.Mesh(new T.Box(len / k, 0.12, 0.55), M.cord); b.position.set(lx, g + 0.07, -ly); b.rotation.y = Math.atan2(by - ay, bx - ax);
          add(b, s2, s2, 'Нагорная канава: уводит воду с горы');
        }
      }
    }

    // 6. подшивка и мембрана — часть открыта, чтобы были видны слои
    const s6 = no('obvyazka'), s13 = no('pol');
    box(M.sheet, -L + 0.1, L - 0.1, -W + 0.1, W - 0.1, I + 0.004, I + 0.012, s6, 99, 'Подшивка: профлист С8 и сетка от мышей');
    box(M.wind, -L + 0.1, L * 0.45, -W + 0.1, W - 0.1, I + 0.1, I + 0.104, s6, s6, 'Ветрозащитная мембрана — поверх обвязки, под лагами');
    box(M.wind, -L + 0.1, L - 0.1, -W + 0.1, W - 0.1, I + 0.1, I + 0.104, s6 + 1, 99, 'Ветрозащитная мембрана');

    // 10. скат к реке открыт ступенями: лист → обрешётка → мембрана
    const s10 = no('krovlya'), slope = h.groups.roof && h.groups.roof.children.find((m) => m.geometry.type === 'BoxGeometry' && m.geometry.parameters.width > 15 && m.geometry.parameters.depth > 3 && m.position.z > 0);
    if (slope) {
      const { width: rw, depth: rd } = slope.geometry.parameters;
      const lay = (m, x0, x1, off, th, n) => { const b = new T.Mesh(new T.Box(x1 - x0, th, rd), m); b.position.set((x0 + x1) / 2, off, 0).applyQuaternion(slope.quaternion).add(slope.position); b.quaternion.copy(slope.quaternion); return add(b, s10, s10, n); };
      lay(M.wind, -rw / 2, rw / 2 - 1.6, -0.062, 0.004, 'Мембрана по стропилам');
      lay(M.tin, -rw / 2, -rw * 0.1, 0.05, 0.025, 'Профлист С21');
      own.userData.slope = slope;
    }

    // 13. пирог пола ступенями: слева готовый, справа открытый
    const z0 = F - 0.35, in0 = -L + 0.13, in1 = L - 0.13, iy = W - 0.13;
    const lag = []; for (let i = 0, n = Math.round((2 * L - 0.44) / 0.4); i <= n; i++) lag.push(-L + 0.22 + (2 * L - 0.44) * i / n);
    for (let i = 0; i < lag.length - 1; i++) box(M.wool, lag[i] + 0.027, lag[i + 1] - 0.027, -iy, iy, z0 + 0.105, z0 + 0.245, s13, s13, 'Вата 150 мм между лагами');
    box(M.vapor, in0, 3.6, -iy, iy, z0 + 0.25, z0 + 0.254, s13, s13, 'Пароизоляция поверх лаг');
    for (let y = -iy + 0.05; y < iy; y += 0.3) box(M.wood, in0, 1.2, y - 0.025, y + 0.025, z0 + 0.254, z0 + 0.282, s13, s13, 'Брусок 30×50 через 0,3 м');
    for (let x = in0, i = 0; x < -1.4; x += 1.253, i++) for (let y = -iy + (i % 2 ? -1.25 : 0); y < iy - 0.05; y += 2.503) {
      const a = Math.max(-iy, y), b = Math.min(iy, y + 2.5); if (b - a > 0.05) box((i + Math.round((y + 9) / 2.5)) % 2 ? M.osb : M.osb2, x, x + 1.25, a, b, z0 + 0.282, z0 + 0.304, s13, s13, 'OSB 22 мм, листы вразбежку');
    }
    box(M.osb, in0, in1, -iy, iy, z0 + 0.282, z0 + 0.304, s13 + 1, 99, 'Чёрный пол OSB 22 мм');

    // 11, 16. вата и плёнки стен: берём готовые контуры стен с вырезами под окна
    const s11 = no('vata-naruzhu'), s16 = no('uteplenie'), s18 = no('obshivka');
    const sh = h.groups.shell.children.filter((m) => m.geometry.type === 'ExtrudeGeometry');
    for (let i = 0; i + 2 < sh.length; i += 3) {
      const core = sh[i + 1]; core.geometry.computeBoundingBox();
      const t = core.geometry.boundingBox.max.z, outer = sh[i].position, inner = sh[i + 2].position;
      const dir = inner.clone().sub(core.position).normalize();
      const slab = (m, off, th, ...r) => { const s = new T.Mesh(core.geometry, m); s.position.copy(core.position).addScaledVector(dir, off); s.quaternion.copy(core.quaternion); s.scale.set(1, 1, th / t); return add(s, ...r); };
      void outer;
      slab(M.wool, 0.004, 0.05, s11, 99, 'Фасадная вата 50 мм — сплошь поверх стали');
      slab(M.wind, -0.004, 0.006, s11 + 1, no('fasad') - 1, 'Ветрозащитная мембрана');
      if (Math.abs(core.position.x) < 1) {
        // мембрана на ⅔ длины: у бани вата ещё открыта
        const g = slab(M.wind.clone(), -0.004, 0.006, s11, s11, 'Ветрозащитная мембрана'); g.material.clippingPlanes = planes; g.userData.part23 = true;
      }
      slab(M.wool, 0.056, 0.125, s16, 99, 'Вата 80 + 50 мм между стойками и брусками');
      slab(M.vapor, 0.183, 0.004, s16, s18 - 1, 'Пароизоляция: нахлёст 15 см, швы на ленте');
    }
    // рейки по пароизоляции
    const wins = [...h.v.storeys[0].windows, ...h.v.storeys[0].doors.filter((d) => typeof d.wall === 'string')];
    const free = (w, at) => !wins.some((o) => o.wall === w && Math.abs(o.at - at) < o.w / 2 + 0.08);
    for (let x = in0 + 0.3; x < in1; x += 0.6) for (const [w, s] of [['ny', -1], ['py', 1]]) if (free(w, x)) box(M.wood, x - 0.02, x + 0.02, Math.min(s * (W - 0.24), s * (W - 0.21)), Math.max(s * (W - 0.24), s * (W - 0.21)), F, top - 0.25, s16, s18 - 1, 'Рейка 20×40 — здесь пойдут кабели');
    for (let y = -iy + 0.3; y < iy; y += 0.6) for (const [w, s] of [['nx', -1], ['px', 1]]) if (free(w, y)) box(M.wood, Math.min(s * (L - 0.24), s * (L - 0.21)), Math.max(s * (L - 0.24), s * (L - 0.21)), y - 0.02, y + 0.02, F, top - 0.25, s16, s18 - 1, 'Рейка 20×40 — здесь пойдут кабели');
    // потолок показан только над детской и спальней
    box(M.vapor, 2.35, in1, -iy, iy, F + 2.62, F + 2.625, s16, s16, 'Пароизоляция потолка');
    box(M.wool, 3.2, in1, -iy, iy, F + 2.63, F + 2.86, s16, s16, 'Вата потолка 200 + 50 мм');

    // 17. каркас перегородок
    const s17 = no('seti'), st = h.v.storeys[0];
    st.partitions.forEach(([x1, y1, x2, y2], wi) => {
      const alongX = Math.abs(y1 - y2) < 1e-6, a0 = alongX ? Math.min(x1, x2) : Math.min(y1, y2), a1 = alongX ? Math.max(x1, x2) : Math.max(y1, y2), c = alongX ? y1 : x1;
      const doors = st.doors.filter((d) => d.wall === wi).map((d) => [d.at - d.w / 2 - 0.03, d.at + d.w / 2 + 0.03]);
      const put = (p0, p1, zA, zB, n) => (alongX ? box(M.ps, p0, p1, c - 0.0375, c + 0.0375, zA, zB, s17, s17, n) : box(M.ps, c - 0.0375, c + 0.0375, p0, p1, zA, zB, s17, s17, n));
      const inDoor = (p) => doors.some(([d0, d1]) => p > d0 && p < d1);
      put(a0, a1, F + 2.56, F + 2.6, 'Направляющая ПН-75');
      const pts = [a0 + 0.025, a1 - 0.025]; for (let p = a0 + 0.6; p < a1 - 0.2; p += 0.6) pts.push(p);
      for (const [d0, d1] of doors) { pts.push(d0 - 0.025, d1 + 0.025); put(d0, d1, F + 2.08, F + 2.12, 'Перемычка двери'); }
      for (const p of pts) if (!inDoor(p) && p > a0 && p < a1) put(p - 0.025, p + 0.025, F, F + 2.58, 'Стойка ПС-75 через 0,6 м');
    });

    // 19. раскладка трубы пола: спальня открыта, в остальных комнатах плитка
    const s19 = no('plitka'), r = st.rooms.find((q) => /родител/i.test(q.name));
    if (r) {
      const xs = r.poly.map((p) => p[0]), ys = r.poly.map((p) => p[1]);
      const rx0 = Math.min(...xs), rx1 = Math.max(...xs), ry0 = Math.min(...ys), ry1 = Math.max(...ys);
      box(M.osb, rx0, rx1, ry0, ry1, F - 0.02, F - 0.004, s19, s19, 'Жёсткие плиты с пазами');
      box(M.gvl, rx0, rx0 + 1.3, ry0, ry1, F - 0.004, F + 0.012, s19, s19, 'ГВЛ 10 мм — основание под ламинат');
      let k = 0; for (let y = ry0 + 0.15; y < ry1 - 0.1; y += 0.15, k++) {
        box(M.pipe, rx0 + 0.15, rx1 - 0.15, y - 0.009, y + 0.009, F - 0.004, F + 0.014, s19, s19, 'Труба PE-Xa 16, шаг 150 мм');
        if (y + 0.15 < ry1 - 0.1) { const x = k % 2 ? rx0 + 0.15 : rx1 - 0.15; box(M.pipe, x - 0.009, x + 0.009, y, y + 0.15, F - 0.004, F + 0.014, s19, s19, 'Труба PE-Xa 16'); }
      }
      own.userData.openRoom = r.name;
    }
  };

  // ---------- что показывать на шаге n ----------
  const ROOF_OFF = new Set(['pol', 'pech', 'uteplenie', 'seti', 'obshivka', 'plitka', 'shchit'].map(no));
  const partStep = (p, y, wallTop) => {
    if (/^Лаги пола/.test(p)) return no('obvyazka');
    if (/^(Распорки связей|Связи, труба)/.test(p)) return y > wallTop ? no('fermy') : no('svyazi');
    if (/^Терраса: (балки пола|лаги)/.test(p)) return no('terrasa');
    if (/^(Терраса|Фермы|Столики|Связи по|Ветровые|Проходной)/.test(p)) return no('fermy');
    if (/^(Обрешётка)/.test(p)) return no('krovlya');
    if (/^Дымоход/.test(p)) return 99;
    return no('steny');
  };
  const runStep = (t) => {
    if (/Ввод воды|Ввод кабеля|свой выпуск/i.test(t)) return [no('truby'), no('svai')];
    if (/Желоб|Водосточ/i.test(t)) return [99, 0];                                // свои желоба есть в кровле
    if (/Дымоход/i.test(t)) return [99, 0];
    if (/горение|Датчик CO/i.test(t)) return [no('pech'), no('pech')];
    if (/^Тёплый пол/i.test(t)) return [99, 0];
    if (/Щит дома|GSM|Тех\. узел|котёл|Коллектор|Водонагреватель/i.test(t)) return [no('shchit'), no('shchit')];
    return [no('seti'), no('seti')];
  };
  const engStep = (t) => {
    if (/вариант А|опция|баню|бани|огород|Садовый|канистр|Генератор|Ревизия траншеи|Быстроток/i.test(t)) return [99, 0];
    if (/Нагорный|лоток вдоль/i.test(t)) return [no('voda-s-gory'), no('voda-s-gory')];
    return [no('truby'), no('svai')];
  };

  function apply(n) {
    const b = B(), h = b.house, F = h.FFL;
    makeOwn();
    unhighlight();
    const off = ROOF_OFF.has(n), at = (i) => n >= i, NEW = [];
    const put = (o, from, to = 99, k) => { const v = n >= from && n <= to; show(o, v); if (v && n === from) NEW.push([o, k]); };
    const roofPart = (o, from, k) => { if (off) show(o, false); else put(o, from, 99, k); };

    // земля и участок
    const earth = n === 1 ? 'before' : 'after';
    if (state.earth !== earth) V.setEarth(earth);
    const keep = new Set([b.house.root, b.bath && b.bath.root, b.shed && b.shed.root, b.eng, scene.getObjectByName('terrain'), nodeGroup]);
    const last = scene.children.indexOf(b.eng);                                 // безымянное, что добавили слои позже, — тоже участок
    scene.children.forEach((c, i) => { if ((c.name || i > last) && !keep.has(c) && !c.isLight) show(c, n >= no('terrasa') && wasOn(c)); });

    // дом
    const g = h.groups;
    show(g.layers, false);
    put(g.piles, no('svai'));
    put(g.frame0, no('obvyazka'));
    const fr = h.root.getObjectByName('frame'), onlyFloor = n === no('pol');
    show(fr, at(no('obvyazka')));
    fr.children.forEach((m) => {
      const p = m.userData.part || '', s = partStep(p, m.position.y, h.wallTop);
      if (s >= no('fermy') && !/^Терраса: (балки пола|лаги)/.test(p)) roofPart(m, s);
      else if (onlyFloor && s !== no('obvyazka')) show(m, false);
      else put(m, s);
    });
    // оболочка: контуры стен идут тройками — обшивка, середина, внутренний лист
    const shell = g.shell.children, ex = shell.filter((m) => m.geometry.type === 'ExtrudeGeometry');
    show(g.shell, at(no('pech')) || at(no('fasad')));
    shell.forEach((m) => {
      const i = ex.indexOf(m);
      if (i >= 0) { if (i % 3 === 0) put(m, no('fasad')); else if (i % 3 === 1) show(m, false); else put(m, no('obshivka')); return; }
      if (m.geometry.type === 'CylinderGeometry') { put(m, no('pech')); return; }
      const big = m.geometry.parameters && m.geometry.parameters.width > 13 && m.geometry.parameters.height > 0.2;
      if (big) show(m, false); else put(m, no('fasad'));
    });
    show(g.openings, false); if (!onlyFloor) put(g.openings, no('okna'), 99, 0.35);
    put(g.skirt, no('fasad'));
    if (g.roof) { show(g.roof, at(no('krovlya')) && !off); g.roof.children.forEach((m) => { if (n === no('krovlya') && m === own.userData.slope) show(m, false); else put(m, /Солнечн/.test(titleOf(m)) ? no('priemka') : no('krovlya'), 99, 0.5); }); }
    if (g.terrace) put(g.terrace, no('terrasa'), 99, 0.3);

    // комнаты
    show(g.interior, at(no('pech')));
    const st0 = h.storeyGroups[0];
    st0.children.forEach((m) => {
      const t = titleOf(m), gt = m.geometry && m.geometry.type;
      if (/^labels/.test(m.name)) return show(m, false);
      if (n === N) return show(m, wasOn(m));                                 // готовый дом: как в обычном виде, с мебелью
      if (m.name === 'ceiling') return show(m, at(no('terrasa')));
      if (m.name) return show(m, n === N && wasOn(m));                       // interior-new и другое от слоёв оформления
      if (gt === 'ShapeGeometry') { if (n === no('plitka') && t === own.userData.openRoom) show(m, false); else put(m, no('plitka'), 99, 0.28); return; }
      if (gt === 'CylinderGeometry') return put(m, no('pech'));
      if (gt === 'BoxGeometry') {
        const q = m.geometry.parameters, thin = Math.min(q.width, q.height, q.depth);
        if (/дверь/i.test(t) || thin < 0.08) return put(m, no('shchit'), 99, 0.4);
        return put(m, no('obshivka'), 99, 0.3);
      }
      const s = /печь|камин|лист под|очаг/i.test(t) ? no('pech') : /унитаз|душ|раковин|тумба|водонагр|бойлер|стирал|инсталл|тех\. ?шкаф|полотенц/i.test(t) ? no('shchit') : N;
      if (s === N || n === N) show(m, n === N && wasOn(m)); else put(m, s, 99, 0.5);
    });

    // сети
    (h.engRuns || []).forEach((r) => { const [a, z] = runStep(titleOf(r)); put(r, a, z); });
    if (b.eng) { show(b.eng, [no('voda-s-gory'), no('truby'), no('svai')].includes(n)); b.eng.children.forEach((c) => { const [a, z] = engStep(titleOf(c)); put(c, a, z); }); }

    // баня и блок
    if (b.bath) {
      const bg = b.bath.groups, late = at(no('terrasa'));
      for (const k of Object.keys(bg)) show(bg[k], k === 'piles' ? at(no('svai')) : k !== 'frame0' && k !== 'layers' && late);
      const bf = b.bath.root.getObjectByName('frame'); show(bf, false);
      if (n === no('svai')) NEW.push([bg.piles]);
      if (n === no('terrasa')) NEW.push([b.bath.root, 0.22]);
    }
    if (b.shed) put(b.shed.root, no('tehblok'), 99, 0.3);

    // своя геометрия
    show(own, true);
    own.children.forEach((m) => {
      const [a, z, hl] = m.userData.b;
      let v = n >= a && n <= z;
      if (onlyFloor && m.geometry.type === 'ExtrudeGeometry') v = false;
      m.visible = v; if (v && n === hl && m.material !== undefined && !/Площадка/.test((m.userData.info || {}).title || '')) NEW.push([m, S[n - 1].cveta ? 0 : 0.35]);
    });
    if (planes[0]) planes[0].constant = off && n !== no('pech') ? h.wallTop - 0.02 : 1e5;
    // мембрана на две трети: режем своей плоскостью поперёк дома
    own.children.forEach((m) => {
      if (!m.userData.part23 || !planes[0]) return;
      const p = planes[0].clone(); p.normal.set(-1, 0, 0).applyQuaternion(h.root.quaternion);
      p.constant = 2.2 - p.normal.dot(h.root.position); m.material.clippingPlanes = [planes[0], p];
    });
    if (n < N) for (const [o, k] of NEW) if (k !== 0) highlight(o, k);
    if (renderer.shadowMap) renderer.shadowMap.needsUpdate = true;
    void F;
    V.render();
  }

  // ---------- камера ----------
  let tw = 0;
  const avail = () => {
    const r = panel.getBoundingClientRect(), W = innerWidth, Hh = innerHeight;
    return small() ? { w: W, h: Math.max(200, r.top), px: 0, py: Hh - r.top } : { w: W - (r.width + 24), h: Hh, px: r.width + 24, py: 0 };
  };
  const small = () => matchMedia('(max-width: 720px)').matches;
  const shift = () => {
    if (!on) return;
    const a = avail();
    camera.view = { enabled: true, fullWidth: 1, fullHeight: 1, offsetX: a.px / 2 / innerWidth, offsetY: a.py / 2 / innerHeight, width: 1, height: 1 };
    camera.updateProjectionMatrix(); V.render();
  };
  const fly = (pos, tgt, fast) => {
    const a = avail(), k = Math.max(1, innerHeight / a.h * 0.95, innerHeight * (small() ? 1.35 : 1.6) / a.w), p1 = tgt.clone().add(pos.clone().sub(tgt).multiplyScalar(k));
    const p0 = camera.position.clone(), t0 = controls.target.clone(), my = ++tw, t1 = performance.now(), dur = fast || matchMedia('(prefers-reduced-motion: reduce)').matches ? 1 : 900;
    const step = (now) => {
      if (my !== tw || !on) return;
      const q = Math.min(1, Math.max(0, (now - t1) / dur)), e = q < 0.5 ? 2 * q * q : 1 - (-2 * q + 2) ** 2 / 2;
      camera.position.lerpVectors(p0, p1, e); controls.target.lerpVectors(t0, tgt, e); V.render();
      if (q < 1) requestAnimationFrame(step); else if (renderer.shadowMap) { renderer.shadowMap.needsUpdate = true; V.render(); }
    };
    requestAnimationFrame(step);
  };
  const flyStage = (fast) => {
    const [who, p, t] = S[cur - 1].kam, root = (who === 'shed' && B().shed ? B().shed : B().house).root;
    const base = who === 'shed' ? 0 : 0;
    const w = (a) => root.localToWorld(new T.Vec3(a[0], a[1] + base, a[2]));
    root.updateMatrixWorld(true);
    fly(w(p), w(t), fast);
  };

  // ---------- узел крупно ----------
  const nodeGroup = new T.Group(); nodeGroup.name = 'build-node'; nodeGroup.visible = false; nodeGroup.position.set(0, 200, 0); nodeGroup.scale.setScalar(0.003); scene.add(nodeGroup);
  let node = null, nodeSnap = null, marks = [], bg0 = null, fog0 = null;
  const turn = (x, y, deg) => { const a = deg * Math.PI / 180; return [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a)]; };
  const buildNode = (u) => {
    while (nodeGroup.children.length) nodeGroup.remove(nodeGroup.children[0]);
    const inc = u.naklon || 0;
    for (const c of u.chasti) {
      const [k, col, x, y, z] = c, clear = col === '#8fb9d8' || col === '#5fa0dc';
      const m = new T.Std({ color: col, roughness: 0.8, metalness: 0.05, transparent: clear, opacity: clear ? 0.7 : 1 });
      let o;
      if (k === 'b') {
        o = new T.Mesh(new T.Box(c[5], c[6], c[7]), m);
        const own2 = c[8] || 0, tilt = c[9] ? inc : 0, [a, b] = turn(x, y, tilt); o.position.set(a, b, z); o.rotation.z = (own2 + tilt) * Math.PI / 180;
      } else {
        o = new T.Mesh(new T.Cyl(c[5] / 2, c[5] / 2, c[6], 28), m); o.position.set(x, y, z);
        if (c[7] === 'x') o.rotation.z = Math.PI / 2; else if (c[7] === 'z') o.rotation.x = Math.PI / 2;
      }
      o.castShadow = o.receiveShadow = false; nodeGroup.add(o);
    }
  };
  const openNode = (id) => {
    const u = D.uzly[id]; if (!u) return;
    if (!node) {
      nodeSnap = new Map(scene.children.map((c) => [c, c.visible]));
      bg0 = scene.background; fog0 = scene.fog;
      scene.children.forEach((c) => { if (!c.isLight && c !== nodeGroup) c.visible = false; });
      scene.background = new T.Color('#b4bfc4'); scene.fog = null;
    }
    node = id; buildNode(u); nodeGroup.visible = true; nodeGroup.updateMatrixWorld(true);
    marksBox.innerHTML = ''; marks = u.podpisi.map(([text, x, y, z, t], i) => {
      const e = document.createElement('div'); e.className = 'bmark'; e.textContent = i + 1; e.title = text; marksBox.appendChild(e);
      const [a, b] = turn(x, y, t ? u.naklon || 0 : 0); return { e, p: nodeGroup.localToWorld(new T.Vec3(a, b, z)) };
    });
    render();
    const tg = nodeGroup.localToWorld(new T.Vec3(...u.cel)), d = new T.Vec3(...u.kam).normalize().multiplyScalar(u.dist);
    shift(); fly(tg.clone().add(d), tg, true); loop();
  };
  const closeNode = (stay) => {
    if (!node) return;
    node = null; nodeGroup.visible = false; marksBox.innerHTML = ''; marks = [];
    nodeSnap.forEach((v, c) => { c.visible = v; }); scene.background = bg0; scene.fog = fog0;
    if (!stay) { render(); flyStage(true); }
  };
  const loop = () => {
    if (!node) return;
    for (const m of marks) {
      const q = m.p.clone().project(camera);
      m.e.style.transform = `translate(${((q.x + 1) / 2 * innerWidth).toFixed(1)}px, ${((1 - q.y) / 2 * innerHeight).toFixed(1)}px) translate(-50%, -50%)`;
    }
    requestAnimationFrame(loop);
  };

  // ---------- память ----------
  const KEY = 'ashty-stroyka';
  let mem = { done: {}, cur: 1 };
  try { mem = { ...mem, ...JSON.parse(localStorage.getItem(KEY) || '{}') }; } catch { /* без памяти */ }
  const save = () => { try { localStorage.setItem(KEY, JSON.stringify(mem)); } catch { /* приватный режим */ } };

  // ---------- панель ----------
  const css = document.createElement('style');
  css.textContent = `
#app.bld #summary, #app.bld .views, #app.bld .show, #app.bld #labels, #app.bld #varSeg, #app.bld .brand { display: none !important; }
#build { position: absolute; z-index: 6; right: 16px; top: 72px; bottom: 16px; width: 384px; display: flex; flex-direction: column; background: var(--panel-solid, #fff); color: var(--ink); border-radius: 14px; box-shadow: var(--shadow, 0 8px 30px rgba(0,0,0,.2)); font-size: 15px; line-height: 1.42; overflow: hidden; }
#build[hidden], .bmarks[hidden] { display: none !important; }
#build button { font: inherit; color: inherit; cursor: pointer; }
.bhead { padding: 14px 16px 10px; border-bottom: 1px solid var(--line, #ddd); }
.btop { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--ink-2); }
.btop > span { flex: 1; }
.btop button { border: 1px solid var(--line, #ddd); background: none; border-radius: 8px; padding: 6px 10px; min-height: 34px; font-size: 13px; }
.bhead h2 { font-family: var(--display); font-weight: 500; font-size: 22px; line-height: 1.18; margin: 8px 0 10px; text-wrap: balance; }
.bprog { display: flex; gap: 3px; }
.bprog button { flex: 1; height: 22px; padding: 0; border: 0; background: none; position: relative; }
.bprog button::before { content: ""; position: absolute; left: 0; right: 0; top: 8px; height: 6px; border-radius: 3px; background: var(--line, #ccc); }
.bprog button.dn::before { background: #2f8f5b; }
.bprog button.cr::before { top: 5px; height: 12px; background: #ff8420; }
.bbody { flex: 1; overflow-y: auto; padding: 14px 16px 18px; overscroll-behavior: contain; }
.bbody p { margin: 0 0 10px; }
.bbody h3 { font-size: 15px; font-weight: 650; margin: 18px 0 6px; letter-spacing: 0; text-transform: none; color: var(--ink); }
.bbody ol, .bbody ul { margin: 0; padding-left: 22px; }
.bbody li { margin: 0 0 6px; }
.bnew { display: flex; gap: 8px; align-items: baseline; font-size: 13.5px; color: var(--ink-2); }
.bnew i { flex: none; width: 11px; height: 11px; border-radius: 3px; background: #ff8420; }
.bstop { margin: 18px 0 0; padding: 11px 13px; border-radius: 10px; background: #fbe4dc; color: #64210c; }
.bstop b { display: block; margin-bottom: 2px; }
.bnodes { display: grid; gap: 6px; margin: 12px 0 2px; }
.bnodes button { text-align: left; border: 1.5px solid #ff8420; background: none; border-radius: 10px; padding: 9px 12px; min-height: 44px; }
.bbody table { width: 100%; border-collapse: collapse; font-size: 14px; }
.bbody td { padding: 5px 0; border-bottom: 1px solid var(--line, #ddd); vertical-align: top; }
.bbody td + td { text-align: right; padding-left: 12px; white-space: nowrap; font-variant-numeric: tabular-nums; }
.bbody td + td.wr { white-space: normal; max-width: 45%; }
.bmeta { display: grid; grid-template-columns: auto 1fr; gap: 4px 14px; margin: 14px 0 0; font-size: 14px; }
.bmeta dt { color: var(--ink-2); } .bmeta dd { margin: 0; }
.blist { list-style: none; padding: 0 !important; }
.blist button { width: 100%; text-align: left; border: 0; border-bottom: 1px solid var(--line, #ddd); background: none; padding: 10px 2px; min-height: 44px; display: flex; gap: 10px; }
.blist button span:first-child { flex: none; width: 24px; color: var(--ink-2); font-variant-numeric: tabular-nums; }
.blist button.cr { font-weight: 650; } .blist .ok { margin-left: auto; color: #2f8f5b; }
.bleg { list-style: none; padding: 0 !important; }
.bleg li { display: flex; gap: 10px; }
.bleg b, .bmark { flex: none; width: 24px; height: 24px; border-radius: 50%; background: #20262b; color: #fff; font: 600 13px/24px system-ui, sans-serif; text-align: center; }
.bmarks { position: absolute; inset: 0; pointer-events: none; overflow: hidden; z-index: 3; }
.bmark { position: absolute; left: 0; top: 0; box-shadow: 0 0 0 2px #fff; }
.bfoot { display: grid; grid-template-columns: 1fr 1fr 1.2fr; gap: 8px; padding: 10px 12px; border-top: 1px solid var(--line, #ddd); }
.bfoot button { min-height: 46px; border-radius: 10px; border: 1px solid var(--line, #ccc); background: none; padding: 0 6px; }
.bfoot button:disabled { opacity: .4; cursor: default; }
#build .bfoot .nx { background: var(--accent); border-color: var(--accent); color: #fff; }
#build .bfoot .dn[aria-pressed="true"] { background: #2f8f5b; border-color: #2f8f5b; color: #fff; }
#build button:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
#bfold { display: none; }
@media (max-width: 720px) {
  #app.bld .modes { top: calc(8px + env(safe-area-inset-top, 0px)); bottom: auto; }
  #app.bld .top { display: none; }
  #build { left: 0; right: 0; width: auto; top: auto; bottom: 0; height: 56%; border-radius: 16px 16px 0 0; padding-bottom: env(safe-area-inset-bottom, 0px); font-size: 16px; }
  #build.fold { height: auto; } #build.fold .bbody { display: none; }
  #bfold { display: block; }
  .bhead { padding: 10px 14px 6px; } .bhead h2 { font-size: 20px; margin: 6px 0 6px; } .bbody { padding: 12px 14px 16px; }
  .bfoot { padding: 8px 10px; }
}`;
  document.head.appendChild(css);
  const app = $('#app'), seg = $('#modeSeg');
  const btn = document.createElement('button'); btn.type = 'button'; btn.dataset.mode = 'build'; btn.textContent = 'Стройка'; btn.setAttribute('aria-pressed', 'false');
  seg.insertBefore(btn, seg.children[1] || null);
  const panel = document.createElement('aside'); panel.id = 'build'; panel.hidden = true; panel.setAttribute('aria-label', 'Этапы стройки');
  const marksBox = document.createElement('div'); marksBox.className = 'bmarks';
  app.append(marksBox, panel);
  panel.innerHTML = '<div class="bhead"><div class="btop"><span id="bnum"></span><button type="button" data-a="list">Все шаги</button><button type="button" id="bfold" data-a="fold">Свернуть</button></div><h2 id="btitle"></h2><div class="bprog"></div></div><div class="bbody" tabindex="0"></div><div class="bfoot"><button type="button" class="pv" data-a="prev">Назад</button><button type="button" class="dn" data-a="done" aria-pressed="false"></button><button type="button" class="nx" data-a="next">Дальше</button></div>';
  const prog = panel.querySelector('.bprog'), body = panel.querySelector('.bbody');
  prog.innerHTML = S.map((s, i) => `<button type="button" data-go="${i + 1}" aria-label="Шаг ${i + 1}: ${s.imya}" title="${i + 1}. ${s.imya}"></button>`).join('');
  const esc = (t) => String(t).replace(/[&<>"]/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const li = (a) => a.map((x) => `<li>${esc(x)}</li>`).join('');
  let cur = 1, on = false, list = false;

  function render() {
    const s = S[cur - 1], u = node && D.uzly[node];
    $('#bnum').textContent = u ? 'Узел крупно — поверните пальцем' : `Шаг ${cur} из ${N} · ${s.dni} дн.`;
    $('#btitle').textContent = list ? 'Все шаги' : u ? u.imya : s.imya;
    panel.querySelector('[data-a="list"]').textContent = list ? 'Закрыть' : 'Все шаги';
    [...prog.children].forEach((b, i) => { b.className = (mem.done[S[i].id] ? 'dn ' : '') + (i + 1 === cur ? 'cr' : ''); });
    const dn = panel.querySelector('.dn[data-a]'), d = !!mem.done[s.id];
    dn.textContent = d ? 'Готово ✓' : 'Готово?'; dn.setAttribute('aria-pressed', String(d));
    panel.querySelector('.pv').disabled = !u && cur === 1; panel.querySelector('.nx').disabled = !u && cur === N;
    panel.querySelector('.pv').textContent = u ? 'К шагу' : 'Назад';
    let out = '';
    if (list) {
      out = `<ul class="blist">${S.map((x, i) => `<li><button type="button" data-go="${i + 1}" class="${i + 1 === cur ? 'cr' : ''}"><span>${i + 1}</span><span>${esc(x.imya)}</span>${mem.done[x.id] ? '<span class="ok">✓</span>' : ''}</button></li>`).join('')}</ul>`;
    } else if (u) {
      out = `<ol class="bleg">${u.podpisi.map((p, i) => `<li><b>${i + 1}</b><span>${esc(p[0])}</span></li>`).join('')}</ol>`
        + (s.uzly.length > 1 ? `<div class="bnodes">${s.uzly.filter((x) => x !== node).map((x) => `<button type="button" data-node="${x}">${esc(D.uzly[x].imya)}</button>`).join('')}</div>` : '')
        + '<p style="margin-top:14px;color:var(--ink-2);font-size:13.5px">Схема для понимания. Размеры швов, косынок и болтов — по чертежам конструктора, отступы дымохода — по паспорту.</p>';
    } else {
      out = `<p>${esc(s.chto)}</p>${s.cveta ? `<p class="bnew">${esc(s.cveta)}</p>` : cur < N ? '<p class="bnew"><i></i><span>Оранжевым — то, что делаем на этом шаге.</span></p>' : ''}${s.vid ? `<p class="bnew">${esc(s.vid)}</p>` : ''}`
        + (s.uzly.length ? `<div class="bnodes">${s.uzly.map((x) => `<button type="button" data-node="${x}">Крупно: ${esc(D.uzly[x].imya)}</button>`).join('')}</div>` : '')
        + `<h3>По порядку</h3><ol>${li(s.poryadok)}</ol>`
        + `<h3>Как проверить</h3><ul>${li(s.proverka)}</ul>`
        + `<h3>Где ошибаются</h3><ul>${li(s.oshibki)}</ul>`
        + `<div class="bstop"><b>Стоп</b>${esc(s.nelzya)}</div>`
        + (s.otezd ? `<h3>Уезжаем зимой</h3><ol>${li(s.otezd)}</ol><h3>Приезжаем зимой</h3><ol>${li(s.priezd)}</ol>` : '')
        + `<h3>Материалы</h3><table>${s.materialy.map(([a, b]) => `<tr><td>${esc(a)}</td><td${b.length > 18 ? ' class="wr"' : ''}>${esc(b)}</td></tr>`).join('')}</table>`
        + `<dl class="bmeta"><dt>Кто</dt><dd>${esc(s.kto)}</dd><dt>Срок</dt><dd>${esc(s.dni)} рабочих дней, оценка</dd><dt>Наём</dt><dd>${esc(s.naem)}</dd><dt>Уехать?</dt><dd>${esc(s.uehat)}</dd><dt>Инструмент</dt><dd>${esc(s.instrument)}</dd></dl>`;
    }
    body.innerHTML = out; body.scrollTop = 0;
    const card = $('#card'); if (card) card.hidden = true;
  }
  const go = (n, fast) => { closeNode(true); cur = Math.min(N, Math.max(1, n)); list = false; mem.cur = cur; save(); render(); apply(cur); shift(); flyStage(fast); };

  let earth0 = null, view0 = null, cam0 = null;
  const enter = () => {
    if (on) return;
    on = true; earth0 = state.earth; view0 = camera.view; cam0 = [camera.position.clone(), controls.target.clone()];
    app.classList.add('bld'); panel.hidden = false; go(mem.cur || 1);
  };
  const exit = () => {
    if (!on) return;
    closeNode(true); unhighlight(); on = false; tw++;
    snap.forEach((v, o) => { o.visible = v; }); snap.clear();
    if (planes && planes[0]) planes[0].constant = 1e5;
    if (own) own.visible = false;
    if (state.earth !== earth0) V.setEarth(earth0);
    camera.view = view0; camera.updateProjectionMatrix();
    camera.position.copy(cam0[0]); controls.target.copy(cam0[1]);
    app.classList.remove('bld'); panel.hidden = true;
    if (renderer.shadowMap) renderer.shadowMap.needsUpdate = true;
    V.render();
  };
  // выход — до штатного обработчика (фаза захвата), вход — после него
  document.addEventListener('click', (e) => { const b = e.target.closest && e.target.closest('[data-mode]'); if (on && b && b.dataset.mode !== 'build') exit(); }, true);
  seg.addEventListener('click', (e) => { const b = e.target.closest('[data-mode="build"]'); if (b) setTimeout(enter, 0); });
  panel.addEventListener('click', (e) => {
    const b = e.target.closest('button'); if (!b) return;
    if (b.dataset.go) return go(+b.dataset.go);
    if (b.dataset.node) return openNode(b.dataset.node);
    const a = b.dataset.a;
    if (a === 'prev') return node ? closeNode() : go(cur - 1);
    if (a === 'next') return go(cur + 1);
    if (a === 'done') { const id = S[cur - 1].id; if (mem.done[id]) delete mem.done[id]; else mem.done[id] = 1; save(); return render(); }
    if (a === 'list') { list = !list; panel.classList.remove('fold'); render(); shift(); }
    if (a === 'fold') { const f = panel.classList.toggle('fold'); b.textContent = f ? 'Развернуть' : 'Свернуть'; shift(); if (!node) flyStage(); }
  });
  addEventListener('resize', () => { if (on) { shift(); } });
  window.__build = { go, openNode, closeNode, enter, exit, get on() { return on; }, get cur() { return cur; }, N, data: D };
})();
