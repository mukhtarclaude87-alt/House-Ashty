/* Участок по плану v3: то, что проще построить заново, чем править в исходнике.
 * Координаты — wn.v3 из tools/site_v3.py. Встраивается перед visual-upgrade.js: слой графики
 * сам убирает траву из-под этих предметов и кладёт на них снег.
 * Всё лежит в группе «works» и прячется вместе с ней в режиме «Земля → До работ». */
(() => {
  'use strict';
  const V = window.__viewer;
  if (!V?.kit) return;
  const { M, Mesh, Group, Geometry, Attr, Std, resample, site } = V.kit;
  const S = site.v3, rad = Math.PI / 180;
  const loc = (at, rot, x, y) => [at[0] + x * Math.cos(rot * rad) - y * Math.sin(rot * rad), at[1] + x * Math.sin(rot * rad) + y * Math.cos(rot * rad)];
  const add = (a, b, k = 1) => a.map((v, i) => v + b[i] * k), sub = (a, b) => a.map((v, i) => v - b[i]);
  const len = (a) => Math.hypot(...a), unit = (a) => { const l = len(a) || 1; return a.map((v) => v / l); };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const ru = (v, n = 1) => v.toFixed(n).replace('.', ',');
  const rng = (s) => () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);

  const mats = {};
  const own = (k, o) => (mats[k] ||= Object.assign(new Std(o), { name: 'site-' + k }));

  const build = () => {
    const B = V.state.built, works = B.site.group.getObjectByName('works');
    if (!works || works.userData.v3) return;
    works.userData.v3 = true;
    const out = new Group(); out.name = 'site-v3';
    const zEx = (E, N) => B.grading.height(E, N), nat = (E, N) => B.terrain.height(E, N);

    // высота по той же сетке 0,5 м, что и нарисованный рельеф, — тогда щебень не проваливается в землю
    const pos = B.terrain.group.getObjectByName('terrain-core').geometry.attributes.position;
    const E0 = pos.getX(0) + 116, N0 = 87 - pos.getZ(0), H = 0.5, cache = new Map();
    const node = (i, j) => { const k = i * 4096 + j; if (!cache.has(k)) cache.set(k, zEx(E0 + i * H, N0 + j * H)); return cache.get(k); };
    const zt = (E, N) => {
      const x = (E - E0) / H, y = (N - N0) / H, i = Math.floor(x), j = Math.floor(y), u = x - i, v = y - j;
      const a = node(i, j), b = node(i + 1, j), c = node(i, j + 1), d = node(i + 1, j + 1);
      return u + v <= 1 ? a + (b - a) * u + (c - a) * v : d + (c - d) * (1 - u) + (b - d) * (1 - v);
    };

    // ── накопитель треугольников: материал + подпись → одна сетка ──
    const bags = new Map();
    const bag = (mat, title, text = '') => {
      const k = mat.uuid + title;
      if (!bags.has(k)) bags.set(k, { mat, title, text, P: [], U: [], N: [], I: [] });
      return bags.get(k);
    };
    const poly3 = (b, pts, uv) => {                         // выпуклый многоугольник, обход против часовой со стороны нормали
      let n = [0, 0, 0];                                    // сумма по вееру: не ломается на почти совпавших точках
      for (let i = 2; i < pts.length; i++) n = add(n, cross(sub(pts[i - 1], pts[0]), sub(pts[i], pts[0])));
      if (len(n) < 1e-7) return;
      n = unit(n); const o = b.P.length / 3;
      pts.forEach((p, i) => { b.P.push(p[0] - 116, p[2], 87 - p[1]); b.N.push(n[0], n[2], -n[1]); b.U.push(...(uv ? uv[i] : [p[0], p[1]])); });
      for (let i = 2; i < pts.length; i++) b.I.push(o, o + i - 1, o + i);
    };
    // коробка: центр и три полуоси
    const box = (b, c, u, v, w) => {
      const L = [u, v, w].map((a) => 2 * len(a));
      if (cross(u, v).reduce((s, x, i) => s + x * w[i], 0) < 0) w = w.map((x) => -x);
      for (const [a, d, e, la, ld] of [[u, v, w, L[0], L[1]], [v, w, u, L[1], L[2]], [w, u, v, L[2], L[0]]]) for (const s of [1, -1]) {
        const q = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([i, j]) => add(add(add(c, a, i), d, j * s), e, s));
        poly3(b, q, [[0, 0], [la, 0], [la, ld], [0, ld]]);
      }
    };
    const beam = (b, p, q, w, h) => {                       // брус от точки к точке: w поперёк, h по высоте
      const d = sub(q, p), f = unit(d), side = Math.hypot(f[0], f[1]) < 1e-3 ? [1, 0, 0] : unit([-f[1], f[0], 0]), up = cross(f, side);
      box(b, add(p, d, 0.5), d.map((x) => x / 2), side.map((x) => x * w / 2), up.map((x) => x * h / 2));
    };
    const post = (b, E, N, z0, z1, w = 0.05) => box(b, [E, N, (z0 + z1) / 2], [w / 2, 0, 0], [0, w / 2, 0], [0, 0, (z1 - z0) / 2]);
    const rod = (b, p, q, r, k = 10) => {                   // труба
      const f = unit(sub(q, p)), a = unit(cross(f, Math.abs(f[2]) > 0.9 ? [1, 0, 0] : [0, 0, 1])), c = cross(f, a), L = len(sub(q, p));
      const ring = (o) => Array.from({ length: k }, (_, i) => add(add(o, a, r * Math.cos(i / k * 6.2832)), c, r * Math.sin(i / k * 6.2832)));
      const A = ring(p), Z = ring(q);
      for (let i = 0; i < k; i++) { const j = (i + 1) % k; poly3(b, [A[i], A[j], Z[j], Z[i]], [[i * r, 0], [i * r + r, 0], [i * r + r, L], [i * r, L]]); }
      poly3(b, Z); poly3(b, [...A].reverse());
    };
    const slab = (b, poly, top, th) => {                    // горизонтальная плита по выпуклому контуру
      if (poly.reduce((s, p, i) => { const q = poly[(i + 1) % poly.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0) < 0) poly = [...poly].reverse();
      poly3(b, poly.map((p) => [p[0], p[1], top])); poly3(b, [...poly].reverse().map((p) => [p[0], p[1], top - th]));
      poly.forEach((p, i) => { const q = poly[(i + 1) % poly.length], l = len(sub(q, p)); poly3(b, [[...p, top - th], [...q, top - th], [...q, top], [...p, top]], [[0, 0], [l, 0], [l, th], [0, th]]); });
    };
    const stone = (b, E, N, z, r, R) => {                   // валун
      const k = 7, ring = (h, q) => Array.from({ length: k }, (_, i) => { const a = i / k * 6.2832 + R * 6, t = r * q * (0.8 + 0.35 * Math.abs(Math.sin(i * 12.9 + R * 78))); return [E + Math.cos(a) * t, N + Math.sin(a) * t, z + h * r]; });
      const a = ring(-0.3, 0.95), c = ring(0.25, 1), d = ring(0.55, 0.6);
      for (const [p, q] of [[a, c], [c, d]]) for (let i = 0; i < k; i++) { const j = (i + 1) % k; poly3(b, [p[i], p[j], q[j], q[i]]); }
      poly3(b, d);
    };
    // щебень по рельефу: каждый треугольник сетки рельефа обрезается контуром
    const clip = (sub0, tri) => {
      let P = sub0;
      for (let i = 0; i < 3 && P.length; i++) {
        const a = tri[i], b = tri[(i + 1) % 3], side = (p) => (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0]), R = [];
        P.forEach((p, k) => {
          const q = P[(k + 1) % P.length], s = side(p), t = side(q);
          if (s >= 0) R.push(p);
          if ((s >= 0) !== (t >= 0)) { const f = s / (s - t); R.push([p[0] + (q[0] - p[0]) * f, p[1] + (q[1] - p[1]) * f]); }
        });
        P = R;
      }
      return P;
    };
    const drape = (b, poly, lift) => {
      if (poly.reduce((s, p, i) => { const q = poly[(i + 1) % poly.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0) < 0) poly = [...poly].reverse();
      const X = poly.map((p) => p[0]), Y = poly.map((p) => p[1]);
      const i0 = Math.floor((Math.min(...X) - E0) / H), i1 = Math.ceil((Math.max(...X) - E0) / H), j0 = Math.floor((Math.min(...Y) - N0) / H), j1 = Math.ceil((Math.max(...Y) - N0) / H);
      for (let i = i0; i < i1; i++) for (let j = j0; j < j1; j++) {
        const e = E0 + i * H, n = N0 + j * H, c = [[e, n], [e + H, n], [e, n + H], [e + H, n + H]];
        for (const t of [[c[0], c[1], c[2]], [c[1], c[3], c[2]]]) {
          const q = clip(poly, t);
          if (q.length > 2) poly3(b, q.map((p) => [p[0], p[1], zt(p[0] + (t[0][0] + t[1][0] + t[2][0] - 3 * p[0]) * 1e-4, p[1] + (t[0][1] + t[1][1] + t[2][1] - 3 * p[1]) * 1e-4) + lift]));
        }
      }
    };
    const offset = (P, d) => P.map((p, i) => {               // параллельная линия, + влево по ходу
      const a = P[Math.max(0, i - 1)], b = P[Math.min(P.length - 1, i + 1)], u = unit([b[0] - a[0], b[1] - a[1]]);
      return [p[0] - u[1] * d, p[1] + u[0] * d];
    });
    const strip = (b, P, w, lift) => { const L = offset(P, w / 2), R = offset(P, -w / 2); for (let i = 1; i < P.length; i++) drape(b, [R[i - 1], R[i], L[i], L[i - 1]], lift); };

    // ── верхняя дорога: полотно по сетке рельефа, иначе у ворот сквозь него торчит земля ──
    {
      const old = B.site.group.children.filter((o) => o.userData.info?.title === 'Сельская дорога'), R = V.kit.roads, near = (P) => Math.min(...P.map((p) => Math.hypot(p[0] - 98, p[1] - 36)));
      const k = ['left', 'bottom', 'right'].reduce((a, b) => (near(R[a + '_in']) <= near(R[b + '_in']) ? a : b)), mesh = old.find((o) => { const q = o.geometry.attributes.position; for (let i = 0; i < q.count; i++) if (Math.hypot(q.getX(i) + 18, q.getZ(i) - 51) < 4) return true; return false; });
      if (mesh) {
        const a = R[k + '_in']; let b = R[k + '_out'];
        if (len(sub(a[0], b[0])) + len(sub(a.at(-1), b.at(-1))) > len(sub(a[0], b.at(-1))) + len(sub(a.at(-1), b[0]))) b = [...b].reverse();
        const L = a.slice(1).reduce((s, p, i) => s + len(sub(p, a[i])), 0), n = Math.ceil(L / 1.5);
        const even = (P) => { const Q = resample(P, 0.1); return Array.from({ length: n + 1 }, (_, i) => Q[Math.round(i / n * (Q.length - 1))]); }, A = even(a), C = even(b), g = bag(mesh.material, 'Сельская дорога', 'По топосъёмке');
        for (let i = 1; i <= n; i++) drape(g, [A[i - 1], A[i], C[i], C[i - 1]], 0.04);
        g.base = true; mesh.removeFromParent();
      }
    }

    // ── двор и раструб ──
    const gravel = own('gravel', {}); if (!gravel.map) { gravel.copy(M.gravel); gravel.name = 'site-gravel'; gravel.polygonOffset = true; gravel.polygonOffsetFactor = -3; }
    const area = (P) => Math.abs(P.reduce((s, p, i) => { const q = P[(i + 1) % P.length]; return s + p[0] * q[1] - q[0] * p[1]; }, 0)) / 2;
    const yText = `Щебень 20 см по геотекстилю, ${ru(area(S.yard), 0)} м². Стоянка — уклон 3 % к востоку, у ворот съезд с дороги 10 %. L9 и M3 выезжают носом на дорогу с одной перекладкой, «Газель» — только задом`;
    drape(bag(gravel, 'Двор на две машины', yText), S.yard, 0.03);
    drape(bag(gravel, 'Раструб у ворот', 'Ворота отодвинуты от дороги: машина стоит перед ними, не перекрывая проезд'), S.flare, 0.03);


    const walk = own('path', {}); if (!walk.map) { walk.copy(gravel); walk.name = 'site-path'; walk.color.set(0xe8e2d6); }
    strip(bag(walk, 'Аллея: двор → терраса', 'Щебень с отсевом, 1,6 м: ступеней нет, уклон до 6 %; на стройке — временная дорога 3 м'), resample(S.alley.map((p) => p.slice(0, 2)), 0.6), 1.6, 0.034);
    // щебень у террасы: сходятся аллея, садовая лестница и трап
    drape(bag(walk, 'Площадка у террасы', 'Щебень вровень с настилом: сюда приходит аллея, отсюда — терраса, трап к бане и лестница в сад'), S.hub, 0.03);

    // подпорная стенка по восточному краю и колесоотбойный брус
    {
      const g = M.gabion || M.stone, cap = M.paving, Y = S.yard, ramp = S.ramp[0], wall = [];
      for (let k = 0; k < 5; k++) {
        const a = Y[k], b = Y[k + 1], L = len(sub(b, a)), u = unit(sub(b, a)), n = [u[1], -u[0]], m = Math.max(1, Math.round(L / 0.5));
        for (let i = 0; i < m; i++) {
          const c = add(a, u, (i + 0.5) * L / m), o = add(c, n, 0.75), top = zEx(...add(c, n, -0.05)), low = Math.min(nat(...o), zEx(...o));
          if (Math.hypot(c[0] - 113.1, c[1] - 46.08) < 1.55 || top - low < 0.2) { wall.push(null); continue; }
          wall.push({ a: add(a, u, i * L / m), b: add(a, u, (i + 1) * L / m), n, top, low, h: top - low });
        }
      }
      const run = wall.filter(Boolean), hMax = Math.max(...run.map((s) => s.h)), total = run.reduce((s, x) => s + len(sub(x.b, x.a)), 0);
      const title = 'Подпорная стенка двора', text = `Габион или сухая кладка из местного камня, ${ru(total, 0)} м, высота над землёй до ${ru(hMax)} м; за ней щебень и дренаж, внизу выпуски воды через 2 м`;
      for (const s of run) {
        const mid = add(add(s.a, s.b).map((x) => x / 2), s.n, 0.24), d = sub(s.b, s.a), hh = s.top + 0.02 - (s.low - 0.25);
        box(bag(g, title, text), [...mid, s.low - 0.25 + hh / 2], [d[0] / 2, d[1] / 2, 0], [s.n[0] * 0.22, s.n[1] * 0.22, 0], [0, 0, hh / 2]);
        box(bag(cap, title, text), [...mid, s.top + 0.05], [d[0] / 2 * 1.02, d[1] / 2 * 1.02, 0], [s.n[0] * 0.26, s.n[1] * 0.26, 0], [0, 0, 0.03]);
      }
      // брус — где перепад больше 0,45 м
      const t2 = 'Колесоотбойный брус', x2 = 'Лиственница 180 × 180 на стальных стойках, низ на 15 см над щебнем: машина не съедет со стенки';
      let st = null, pr = null;
      const flush = () => { if (st && len(sub(pr.b, st.a)) > 0.9) { const i = (s, p) => add(p, s.n, -0.12), a = i(st, st.a), b = i(pr, pr.b); beam(bag(M.larch, t2, x2), [...a, zEx(...a) + 0.3], [...b, zEx(...b) + 0.3], 0.18, 0.18); for (const p of resample([a, b], 1.4)) post(bag(M.steel, t2, x2), p[0], p[1], zEx(p[0], p[1]) - 0.2, zEx(p[0], p[1]) + 0.24, 0.08); } st = null; };
      for (const s of wall) { if (!s || s.h < 0.45 || (st && (s.n[0] !== st.n[0] || len(sub(s.b, st.a)) > 2.6))) flush(); if (s && s.h >= 0.45) { st ||= s; pr = s; } }
      flush();
      B.site.wall = { length: total, h: hMax };
    }
    // упоры для колёс перед стоянкой
    for (const c of site.cars) {
      const p = site.pads.find((x) => x.id === 'parking'), x = c.x + (c.kind === 'l9' ? 5.22 : 4.8) - 0.5, a = loc(p.at, p.rot, x, c.y - 0.85), b = loc(p.at, p.rot, x, c.y + 0.85);
      beam(bag(M.larch, 'Упор для колёс', 'Брус 100 × 100: машина не наедет на лоток и тех. блок'), [...a, zEx(...a) + 0.07], [...b, zEx(...b) + 0.07], 0.12, 0.1);
    }
    // столбы ворот стоят на склоне: доводим их до земли
    for (const p of S.post) { const z = zEx(...p); post(bag(M.steel, 'Столб ворот', 'Труба 100 × 100 × 5 на бетоне, 1,2 м в земле'), p[0], p[1], z - 0.3, z + 1.9, 0.104); }

    // ── вода: каменные лотки, решётки ──
    {
      const R = rng(5), wet = own('stone', { color: 0xe4e0d6, roughness: 0.95, polygonOffset: true, polygonOffsetFactor: -4 });
      if (!wet.map && M.paving.map) { wet.map = M.paving.map; }
      const canal = (P, title, text, w = 0.45) => {
        strip(bag(wet, title, text), resample(P, 0.5), w, 0.03);
        for (const s of [1, -1]) for (const p of offset(resample(P, 0.42), s * (w / 2 + 0.04))) if (R() < 0.8) stone(bag(M.stone, title, text), p[0] + (R() - 0.5) * 0.08, p[1] + (R() - 0.5) * 0.08, zEx(p[0], p[1]), 0.07 + R() * 0.08, R());
      };
      const grate = (P, title, text) => { const b = bag(M.grating || M.steel, title, text), Q = resample(P, 0.5); strip(b, Q, 0.3, 0.045); };
      const D = S.ditch, i = D.alley.findIndex((p) => p[1] < 54.5), q = D.hill.length;
      canal(D.hill.slice(0, q - 1), 'Нагорный лоток', 'Камень, 0,5 × 0,4 м: перехватывает воду со склона выше дома');
      grate([D.hill[q - 2], D.hill[q - 1]], 'Переход аллеи', 'Труба Ø160 под щебнем и решётка');
      canal(D.alley.slice(0, i + 1), 'Лоток аллеи', 'С нагорной стороны, глубина 0,3 м; вода бежит вниз, к двору');
      grate(D.alley.slice(i, -1), 'Решётка по краю двора', 'Лоток под решёткой, ездить можно');
      canal(D.alley.slice(-2), 'Выпуск на луг', 'Каменная отмостка гасит поток');
      grate([S.post[1], S.post[0]].map((p) => add(p, [0.35, 0.1])), 'Решётка у ворот', 'Вода с дороги не идёт во двор');
      canal(D.gate.slice(1), 'Выпуск решётки ворот', 'Каменный лоток вдоль южного края двора');
      canal([...D.stair, ...D.out.slice(1)], 'Сухой ручей', 'Русло из местного камня 0,4–0,6 м: дождь и талая вода уходят на восток, в кювет нижнего проезда');
      for (const [a, b, name] of [[[116.85, 70.4], [116.7, 69.4], 0], [[122.75, 70.9], [122.85, 69.9], 0], [[137.75, 72.95], [137.85, 71.95], 0]]) {
        const c = add(a, b).map((x) => x / 2), z = Math.max(zEx(...a), zEx(...b), zEx(...c)) + 0.06, u = unit(sub(b, a)), n = [-u[1] * 0.5, u[0] * 0.5];
        slab(bag(M.paving, 'Плита через лоток', 'Плитняк 6–8 см, под ним труба Ø160'), [add(a, n), add(b, n), add(b, n, -1), add(a, n, -1)], z, 0.08);
      }
    }

    // ── залив резервуара с дороги ──
    {
      const [e, n] = S.fill, z = zEx(e, n), t = 'Ящик залива воды', x = 'Водовоз стоит на верхней дороге: камлок Ду50, дальше труба Ду63 сама стекает в резервуар';
      box(bag(M.trim, t, x), [e, n, z + 0.6], [0.16, 0, 0], [0, 0.22, 0], [0, 0, 0.24]); post(bag(M.steel, t, x), e, n, z - 0.2, z + 0.4, 0.06);
      rod(bag(M.stainless, t, x), [e - 0.16, n, z + 0.6], [e - 0.3, n, z + 0.6], 0.035);
    }
    // ступень от двора к двери тех. блока и к дровнику
    for (const x of [0.45, -2.7]) {
      const c = loc(S.shed.at, S.shed.rot, x, -2.08), y = zEx(...add(c, [0, -0.2])), top = (B.shed.FFL - 0.03 + y) / 2, a = loc([0, 0], S.shed.rot, 0.5, 0), d = loc([0, 0], S.shed.rot, 0, 0.14);
      box(bag(M.paving, 'Ступень к тех. блоку', 'Одна ступень от двора к решётке-мостику'), [...c, top - 0.15], [...a, 0], [...d, 0], [0, 0, 0.15]);
    }

    // ── ограждения: стойки, поручень, прутья не реже 11 см ──
    const rail = (P, h, title, text, zf = zt, { bars = true, wood = true } = {}) => {
      const st = bag(M.steel, title, text), Q = resample(P, 1.4).map((p) => [p[0], p[1], zf(p[0], p[1])]);
      Q.forEach((p, i) => {
        post(st, p[0], p[1], p[2] - 0.25, p[2] + h, 0.05);
        if (!i) return;
        const a = Q[i - 1], L = Math.hypot(p[0] - a[0], p[1] - a[1]), k = Math.ceil(L / 0.115);
        beam(wood ? bag(M.larch, title, text) : st, add(a, [0, 0, h]), add(p, [0, 0, h]), 0.07, 0.045);
        beam(st, add(a, [0, 0, 0.12]), add(p, [0, 0, 0.12]), 0.03, 0.03);
        if (bars) for (let j = 1; j < k; j++) { const c = add(a, sub(p, a), j / k); post(st, c[0], c[1], c[2] + 0.12, c[2] + h - 0.02, 0.014); }
      });
    };
    rail(S.rail[0], 1.1, 'Ограждение у бровки', 'Высота 1,1 м, просветы 10–11 см: откос под домом 45°');
    rail(S.rail[1], 1.1, 'Ограждение поляны', 'Высота 1,1 м по бровке, просветы 10–11 см');

    // ── трап за домом над мощёным лотком ──
    {
      const W = S.walk, t = 'Трап к бане', x = `Вдоль стены к горе, ширина ${ru(W.w)} м, 17 м почти ровно: доска по стальной раме, под ней лоток и трубы. Землю под ним почти не режем; щиты съёмные`;
      const at = (s, y) => loc(W.at, W.rot, s, y), zw = (s) => { for (let i = 1; i < W.pts.length; i++) if (s <= W.pts[i][0] || i === W.pts.length - 1) { const [a, b] = [W.pts[i - 1], W.pts[i]]; return a[1] + (b[1] - a[1]) * (s - a[0]) / (b[0] - a[0]); } };
      const s0 = W.pts[0][0], s1 = W.pts[W.pts.length - 1][0], y0 = W.y - W.w / 2, y1 = W.y + W.w / 2;
      for (let s = s0 + 0.07; s < s1; s += 0.15) beam(bag(M.larch, t, x), [...at(s, y0), zw(s) - 0.02], [...at(s, y1), zw(s) - 0.02], 0.14, 0.04);
      for (let i = 1; i < W.pts.length; i++) for (const y of [y0 + 0.05, y1 - 0.05]) beam(bag(M.steel, t, x), [...at(W.pts[i - 1][0], y), zw(W.pts[i - 1][0]) - 0.08], [...at(W.pts[i][0], y), zw(W.pts[i][0]) - 0.08], 0.04, 0.08);
      for (let s = s0 + 0.3; s < s1; s += 1.6) for (const y of [y0 + 0.13, y1 - 0.05]) { const p = at(s, y), z = zEx(...p), top = zw(s) - 0.1; if (top - z > 0.03) post(bag(M.steel, t, x), p[0], p[1], z - 0.25, top, 0.06); }
    }

    // ── лестница к бане: два марша на косоурах ──
    {
      const K = S.bath, w = K.w, t = 'Лестница к бане', n1 = 9, n2 = 12, h = (K.top - K.deck) / (n1 + n2), g = 0.3;
      const text = `${n1 + n2} подъём по ${Math.round(h * 1000)} мм, проступь 300, ширина ${ru(w)} м: два марша с площадкой, косоуры 160 × 60 на сваях Ø76, доска с зазором 10 мм, поручни с двух сторон`;
      const larch = bag(M.larch, t, text), steel = bag(M.steel, t, text), pile = bag(M.galv, t, text);
      const flight = (o, dir, n, z0) => {                    // верх марша o, спуск по dir, n проступей
        const u = unit(dir), s = [-u[1], u[0]];
        for (let i = 0; i < n; i++) for (const k of [0.075, 0.225]) { const c = add(o, u, g * i + k), z = z0 - h * (i + 1) - 0.02; box(larch, [...c, z], [u[0] * 0.07, u[1] * 0.07, 0], [s[0] * w / 2, s[1] * w / 2, 0], [0, 0, 0.02]); }
        const e = add(o, u, g * n), z1 = z0 - h * (n + 1);
        for (const k of [1, -1]) {
          const q = (p, z) => [...add(p, s, k * (w / 2 - 0.09)), z];
          beam(steel, q(o, z0 - h - 0.12), q(e, z1 - 0.12), 0.06, 0.16);
        }
        return { u, s, o, e, z0, z1 };
      };
      const A = flight(K.a, sub(K.b, K.a), n1 - 1, K.top);
      const u2 = unit(sub(K.d, K.c)), c2 = add(K.c, u2, 0.6), F = flight(c2, u2, n2 - 1, A.z1);
      const sd = (f, p, k, d = w / 2) => add(p, f.s, k * d);
      const mid = [sd(A, A.e, -1), sd(F, F.o, -1), sd(F, F.o, 1), sd(A, A.e, 1)];
      slab(larch, mid, A.z1, 0.04);
      mid.forEach((p, i) => { const q = mid[(i + 1) % 4], c = add(p, q).map((x) => x / 2); beam(steel, [...p, A.z1 - 0.1], [...q, A.z1 - 0.1], 0.06, 0.12); });
      // нижняя площадка упирается в край настила бани
      const ev = [Math.cos(K.edge * rad), Math.sin(K.edge * rad)], hit = (p) => { const d = u2, r = sub(K.d, p), k = (r[0] * ev[1] - r[1] * ev[0]) / (d[0] * ev[1] - d[1] * ev[0]); return add(p, d, k); };
      const eL = sd(F, F.e, 1), eR = sd(F, F.e, -1), low = [eR, hit(eR), hit(eL), eL];
      slab(larch, low, K.deck, 0.04);
      for (const [p, q] of [[eR, hit(eR)], [eL, hit(eL)], [eR, eL]]) beam(steel, [...p, K.deck - 0.1], [...q, K.deck - 0.1], 0.06, 0.12);
      // сваи
      const piles = [], pl = (p, top) => { piles.push(p.map((v) => +v.toFixed(2))); rod(pile, [...p, zEx(...p) - 0.4], [...p, top], 0.038); };
      const m2 = add(F.o, F.u, g * (n2 - 1) / 2), zm = (F.z0 + F.z1) / 2 - h / 2 - 0.2;
      for (const k of [1, -1]) { pl(sd(A, A.e, k, w / 2 - 0.09), A.z1 - 0.16); pl(sd(F, F.o, k, w / 2 - 0.09), A.z1 - 0.16); pl(sd(F, m2, k, w / 2 - 0.09), zm); pl(sd(F, F.e, k, w / 2 - 0.09), K.deck - 0.16); }
      for (const p of [A.e, F.o, F.e]) { const f = p === A.e ? A : F, z = (p === F.e ? K.deck : A.z1) - 0.18; beam(steel, [...sd(f, p, 1, w / 2 - 0.05), z], [...sd(f, p, -1, w / 2 - 0.05), z], 0.08, 0.05); }
      // перила: ломаная по обоим краям
      for (const k of [1, -1]) {
        const o = w / 2 + 0.01, P = [[...sd(A, A.o, k, o), K.top], [...sd(A, A.e, k, o), A.z1], [...sd(F, F.o, k, o), A.z1], [...sd(F, F.e, k, o), F.z1], [...(k > 0 ? hit(eL) : hit(eR)), K.deck]];
        for (let i = 1; i < P.length; i++) {
          const a = P[i - 1], b = P[i], L = len(sub(b, a)), m = Math.max(1, Math.round(L / 1.3)), c = Math.ceil(L / 0.115);
          beam(larch, add(a, [0, 0, 1]), add(b, [0, 0, 1]), 0.07, 0.045); beam(steel, add(a, [0, 0, 0.1]), add(b, [0, 0, 0.1]), 0.03, 0.03);
          for (let j = i > 1 ? 1 : 0; j <= m; j++) { const p = add(a, sub(b, a), j / m); post(steel, p[0], p[1], p[2] - 0.12, p[2] + 1, 0.045); }
          for (let j = 1; j < c; j++) { const p = add(a, sub(b, a), j / c); post(steel, p[0], p[1], p[2] + 0.1, p[2] + 0.98, 0.014); }
        }
      }
      B.site.bathStair = { piles, hang: Math.max(...[A.o, A.e, F.o, m2, F.e, K.d].map((p, i) => [K.top, A.z1, A.z1, (F.z0 + F.z1) / 2, K.deck, K.deck][i] - zEx(...p))) };
    }

    // ── малая детская ──
    {
      const P = S.play, z = P.level + 0.03, at = (x, y) => loc(P.at, P.rot, x, y), t = 'Качели', x = 'Одно сиденье, балка 2,0 м; под ними кора 30 см. Зону приземления сверить с паспортом качелей';
      const st = bag(M.steel, t, x), top = 2.0;
      for (const y of [-1.0, 1.0]) for (const k of [-0.75, 0.75]) beam(st, [...at(1.25 + k, y + Math.sign(y) * 0.15), z - 0.05], [...at(1.25, y), z + top], 0.06, 0.06);
      beam(st, [...at(1.25, -1.1), z + top], [...at(1.25, 1.1), z + top], 0.08, 0.08);
      for (const y of [-0.22, 0.22]) rod(st, [...at(1.25, y), z + 0.42], [...at(1.25, y), z + top], 0.008, 5);
      slab(bag(M.rubber, t, x), [at(1.14, -0.25), at(1.36, -0.25), at(1.36, 0.25), at(1.14, 0.25)], z + 0.44, 0.04);
      const s = [[-2.35, 0.1], [-0.95, 0.1], [-0.95, 1.5], [-2.35, 1.5]].map((p) => at(...p));
      s.forEach((p, i) => { const q = s[(i + 1) % 4]; beam(bag(M.larch, 'Песочница', '1,4 × 1,4 м, с крышкой-скамьёй'), [...p, z + 0.12], [...q, z + 0.12], 0.16, 0.24); });
      slab(bag(M.sand, 'Песочница', '1,4 × 1,4 м, с крышкой-скамьёй'), s, z + 0.16, 0.1);

      // горка по склону
      const [a, b] = S.slide, L = len(sub(b, a)), u = unit(sub(b, a)), n = [-u[1], u[0]], N = 24, prof = [];
      for (let i = 0; i <= N; i++) prof.push(i / N * L);
      const zs = prof.map((d) => zEx(...add(a, u, d)) + 0.2);
      zs[0] = P.level + 0.22; for (let i = 1; i <= N; i++) zs[i] = Math.max(zs[i], zs[i - 1] - 0.21);
      for (let r = 0; r < 3; r++) for (let i = 1; i < N; i++) zs[i] = Math.max(zEx(...add(a, u, prof[i])) + 0.1, (zs[i - 1] + zs[i] * 2 + zs[i + 1]) / 4);
      for (let i = 1; i <= N; i++) zs[i] = Math.min(zs[i], zs[i - 1] - 0.015);
      const drop = zs[0] - zs[N], tt = 'Горка по склону', tx = `Нержавеющий лоток 0,5 м, длина ${ru(L)} м, перепад ${ru(drop)} м: лежит на откосе, падать неоткуда; внизу кора`;
      for (let i = 1; i <= N; i++) {
        const p = add(a, u, prof[i - 1]), q = add(a, u, prof[i]);
        beam(bag(M.stainless, tt, tx), [...p, zs[i - 1]], [...q, zs[i]], 0.5, 0.02);
        for (const k of [1, -1]) beam(bag(M.plasticRed, tt, tx), [...add(p, n, k * 0.27), zs[i - 1] + 0.08], [...add(q, n, k * 0.27), zs[i] + 0.08], 0.04, 0.2);
        if (i % 6 === 0) for (const k of [1, -1]) { const c = add(q, n, k * 0.22), z0 = zEx(...c); if (zs[i] - z0 > 0.08) post(bag(M.steel, tt, tx), c[0], c[1], z0 - 0.2, zs[i], 0.05); }
      }
      const e = [add(add(b, u, -0.4), n, 0.9), add(add(b, u, 1.4), n, 0.9), add(add(b, u, 1.4), n, -0.9), add(add(b, u, -0.4), n, -0.9)];
      drape(bag(M.soil, 'Кора под горкой', 'Кора 30 см'), e, 0.04);

      // ограждение нижнего края площадки, проёмы — горка и лестница к поляне
      const edge = (x0, x1) => rail([at(x0, -P.W / 2 + 0.08), at(x1, -P.W / 2 + 0.08)], 0.9, 'Перила малой детской', 'Высота 0,9 м, просветы 10–11 см', () => P.level);
      const sx = sub(a, P.at)[0] * Math.cos(P.rot * rad) + sub(a, P.at)[1] * Math.sin(P.rot * rad);
      edge(sx + 0.35, P.L / 2); edge(-P.L / 2 + 1.05, sx - 0.35);

      // поляна: ворота для мяча и скамья
      for (const [e0, n0, r] of [[130.9, 79.6, 5], [139.4, 80.6, 185]]) {
        const q = (px, py, dz) => { const c = loc([e0, n0], r, px, py); return [...c, zt(...loc([e0, n0], r, 0, 0)) + dz]; }, g = bag(M.white, 'Ворота для мяча', '1,8 × 1,2 м, переносные');
        for (const y of [-0.9, 0.9]) { beam(g, q(0, y, -0.05), q(0, y, 1.2), 0.06, 0.06); beam(g, q(0, y, 1.2), q(-0.7, y, 0.03), 0.03, 0.03); }
        beam(g, q(0, -0.93, 1.2), q(0, 0.93, 1.2), 0.06, 0.06); beam(g, q(-0.7, -0.9, 0.03), q(-0.7, 0.9, 0.03), 0.03, 0.03);
      }
      const o = [130.6, 77.0], zb = zEx(...o), d = [...loc([0, 0], 100, 0.8, 0), 0], c = [...loc([0, 0], 100, 0, 0.21), 0], sb = bag(M.larch, 'Скамья у поляны', '');
      box(sb, [...o, zb + 0.44], d, c, [0, 0, 0.025]);
      for (const k of [-0.75, 0.75]) box(bag(M.steel, 'Скамья у поляны', ''), [...add(o, d, k), zb + 0.2], [d[0] * 0.04, d[1] * 0.04, 0], c.map((v) => v * 0.9), [0, 0, 0.22]);
    }

    // ── проезд по траве: две колеи ──
    {
      const m = own('rut', { color: 0xb9b69a, roughness: 1, polygonOffset: true, polygonOffsetFactor: -2 }); if (!m.map) m.map = M.gravel.map;
      const soft = (Q) => [Q[0], ...Q.slice(1).flatMap((q, i) => [add(Q[i], sub(q, Q[i]), 0.25), add(Q[i], sub(q, Q[i]), 0.75)]), Q.at(-1)], P = resample(soft(soft(soft(S.service))), 0.5), t = 'Проезд по траве', x = 'Тачка, квадроцикл, мини-экскаватор: 2,6 м, две колеи со щебнем в дёрне; съезд со двора 19 %';
      for (const k of [0.75, -0.75]) strip(bag(m, t, x), offset(P, k), 0.45, 0.02);
    }

    // ── фонари-столбики ──
    {
      const lit = own('lamp', { color: 0xfff1d0, emissive: 0xffc56b, emissiveIntensity: 0.9, roughness: 0.4 }), t = 'Фонарь-столбик', x = '24 В, 2700 К, 5–7 Вт, свет вниз; кабель в гофре вдоль дорожек, датчик движения';
      for (const [e, n] of S.lamps) { const z = zEx(e, n); rod(bag(M.trim, t, x), [e, n, z - 0.2], [e, n, z + 0.62], 0.045); rod(bag(lit, t, x), [e, n, z + 0.62], [e, n, z + 0.7], 0.04); rod(bag(M.trim, t, x), [e, n, z + 0.7], [e, n, z + 0.75], 0.075); }
    }

    let tris = 0;
    for (const b of bags.values()) {
      const g = new Geometry();
      g.setAttribute('position', new Attr(b.P, 3)); g.setAttribute('normal', new Attr(b.N, 3)); g.setAttribute('uv', new Attr(b.U, 2)); g.setIndex(b.I);
      const m = new Mesh(g, b.mat); m.castShadow = b.mat !== gravel && b.mat !== walk && !b.base; m.receiveShadow = true; m.userData.info = { title: b.title, text: b.text };
      (b.base ? B.site.group : out).add(m); tris += b.I.length / 3;
    }
    works.add(out);
    window.__site = { meshes: bags.size, tris, wall: B.site.wall, bath: B.site.bathStair, slide: out.children.find((o) => /Горка/.test(o.userData.info.title))?.userData.info.text };
    V.setEarth(V.state.earth); V.render();
  };

  build();
  V.scene.addEventListener('childadded', () => queueMicrotask(build)); // участок пересобирается при смене варианта дома
})();
