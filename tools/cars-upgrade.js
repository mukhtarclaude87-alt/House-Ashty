/* Машины на парковке: Li Auto L9 и BMW M3 Touring вместо прежних процедурных коробок.
 * Встраивается в HTML после visual-upgrade.js скриптом tools/build-model.py; сетки — tools/assets/cars.json,
 * их строит tools/render/cars.py. Место, направление, габариты и кабель зарядки не меняются. */
(() => {
  'use strict';
  const V = window.__viewer;
  if (!V) return;
  const DATA = __CARS_JSON__;
  const { scene } = V;
  const uSnow = window.__visual?.uniforms?.uSnow || { value: 0 };

  const bytes = (s) => Uint8Array.from(atob(s), (c) => c.charCodeAt(0));
  // x вперёд, y влево, z вверх → оси three.js: x, z, −y
  const decode = (m, lo) => {
    const p = new Int16Array(bytes(m.p).buffer), n = new Int8Array(bytes(m.n).buffer), F = new Uint16Array(bytes(m.i).buffer);
    const P = new Float32Array(m.v * 3), N = new Float32Array(m.v * 3);
    for (let i = 0; i < m.v; i++) {
      const X = p[3 * i] * DATA.q + lo[0], Y = p[3 * i + 1] * DATA.q + lo[1], Z = p[3 * i + 2] * DATA.q + lo[2];
      let a = n[2 * i] / 127, b = n[2 * i + 1] / 127; const c = 1 - Math.abs(a) - Math.abs(b), t = Math.max(-c, 0);
      a += a >= 0 ? -t : t; b += b >= 0 ? -t : t;
      const l = Math.hypot(a, b, c) || 1;
      P.set([X, Z, -Y], 3 * i); N.set([a / l, c / l, -b / l], 3 * i);
    }
    return { P, N, F };
  };
  // копии: [сдвиг x, y, z, знак по ширине]
  const merge = (list) => {
    let v = 0, f = 0;
    for (const [m, at] of list) { v += (m.P.length / 3) * at.length; f += m.F.length * at.length; }
    const P = new Float32Array(v * 3), N = new Float32Array(v * 3), I = new Uint32Array(f);
    let o = 0, k = 0;
    for (const [m, at] of list) for (const [dx, dy, dz, s] of at) {
      const n = m.P.length / 3;
      for (let i = 0; i < n; i++) {
        P[3 * (o + i)] = m.P[3 * i] + dx; P[3 * (o + i) + 1] = m.P[3 * i + 1] + dy; P[3 * (o + i) + 2] = m.P[3 * i + 2] * s + dz;
        N[3 * (o + i)] = m.N[3 * i]; N[3 * (o + i) + 1] = m.N[3 * i + 1]; N[3 * (o + i) + 2] = m.N[3 * i + 2] * s;
      }
      for (let i = 0; i < m.F.length; i += 3) {
        I[k++] = m.F[i] + o; I[k++] = m.F[i + (s > 0 ? 1 : 2)] + o; I[k++] = m.F[i + (s > 0 ? 2 : 1)] + o;
      }
      o += n;
    }
    return { P, N, I };
  };

  // снег зимой ложится на верхние грани, с рваным краем
  const snowy = (mat, amount) => {
    mat.onBeforeCompile = (sh) => {
      sh.uniforms.uSnow = uSnow;
      sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vCarP;')
        .replace('#include <begin_vertex>', '#include <begin_vertex>\nvCarP = position;');
      sh.fragmentShader = sh.fragmentShader
        .replace('#include <common>', `#include <common>
          uniform float uSnow; varying vec3 vCarP;
          float carH(vec2 p) { return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
          float carN(vec2 p) { vec2 i = floor(p), f = fract(p); f = f * f * (3. - 2. * f);
            return mix(mix(carH(i), carH(i + vec2(1, 0)), f.x), mix(carH(i + vec2(0, 1)), carH(i + vec2(1, 1)), f.x), f.y); }`)
        .replace('#include <normal_fragment_maps>', `#include <normal_fragment_maps>
          { float up = inverseTransformDirection(normal, viewMatrix).y + (carN(vCarP.xz * 9.) - .5) * .16 + (carN(vCarP.xz * 34.) - .5) * .06;
            float s = smoothstep(.80, .90, up) * uSnow * ${amount.toFixed(2)};
            diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.86, .90, .96), s); diffuseColor.a = mix(diffuseColor.a, 1., s);
            roughnessFactor = mix(roughnessFactor, .85, s); metalnessFactor *= 1. - s; }`)
        .replace('#include <lights_physical_fragment>', `#include <lights_physical_fragment>
          #ifdef USE_CLEARCOAT
            material.clearcoat *= 1. - uSnow * smoothstep(.80, .90, inverseTransformDirection(normal, viewMatrix).y) * ${amount.toFixed(2)};
          #endif`);
    };
    mat.customProgramCacheKey = () => 'car-snow-' + amount;
  };

  let Phys, Geometry, Attr, Mesh, Group;
  const cache = {};
  const model = (kind) => {
    if (cache[kind]) return cache[kind];
    const c = DATA.cars[kind], parts = {};
    const put = (set, lo, at) => { for (const k in set) (parts[k] ||= []).push([decode(set[k], lo), at]); };
    put(c.half, DATA.lo, [[0, 0, 0, 1], [0, 0, 0, -1]]);
    put(c.full, DATA.lo, [[0, 0, 0, 1]]);
    // колесо собрано для левого борта: лицом к y > 0, то есть к −z
    put(c.wheel, [-0.45, -0.45, -0.45], c.wheels.flatMap((x) => [[x, c.r, -c.track, 1], [x, c.r, c.track, -1]]));
    return (cache[kind] = Object.keys(parts).map((k) => {
      const g = merge(parts[k]), geo = new Geometry();
      geo.setAttribute('position', new Attr(g.P, 3)); geo.setAttribute('normal', new Attr(g.N, 3)); geo.setIndex(new Attr(g.I, 1));
      const [color, roughness, metalness, clearcoat, opacity, glow] = c.mats[k];
      const m = new Phys({ color, roughness, metalness, clearcoat, clearcoatRoughness: 0.04, opacity, transparent: opacity < 1 });
      m.name = `car-${kind}-${k}`;
      if (glow) { m.emissive.set(color); m.emissiveIntensity = glow; }
      if (opacity < 1) m.depthWrite = false;
      if (k === 'gap') { m.polygonOffset = true; m.polygonOffsetFactor = m.polygonOffsetUnits = -2; }
      if (['paint', 'trim', 'glass', 'glassdark'].includes(k)) snowy(m, k === 'glass' ? 0.55 : 0.95);
      return { k, geo, m };
    }));
  };

  const swap = () => {
    const old = [];
    scene.getObjectByName('site')?.traverse((o) => { if (o.userData.spec && !o.userData.carNew && /L9|M3/.test(o.userData.spec.name || '')) old.push(o); });
    for (const o of old) {
      const kind = /L9/.test(o.userData.spec.name) ? 'l9' : 'm3t';
      let info = null;
      o.traverse((x) => {
        if (!x.isMesh) return;
        info ||= x.userData.info; Mesh ||= x.constructor;
        if (!Attr) for (Attr = x.geometry.attributes.position.constructor; Object.getPrototypeOf(Attr) !== Function.prototype;) Attr = Object.getPrototypeOf(Attr); // базовый BufferAttribute
        if (x.material.isMeshPhysicalMaterial) Phys ||= x.material.constructor;
      });
      Geometry ||= scene.getObjectByName('terrain-core').geometry.constructor; Group ||= o.constructor;
      const parts = model(kind);
      while (o.children.length) o.remove(o.children[0]);   // иначе луч клика цеплял бы скрытые коробки
      const g = new Group(); g.name = 'car-' + kind;
      for (const { k, geo, m } of parts) {
        const e = new Mesh(geo, m);
        e.name = `car-${kind}-${k}`; e.userData.info = info; e.userData.vuSnow = 1;
        e.castShadow = !['gap', 'clear', 'glass', 'cabin'].includes(k); e.receiveShadow = true;
        g.add(e);
      }
      o.add(g); o.userData.carNew = true;
    }
    return old.length;
  };

  const n = swap();
  // участок пересобирается целиком (смена варианта дома) — ставим машины заново
  scene.addEventListener('childadded', () => queueMicrotask(() => { if (swap()) V.render(); }));
  if (V.setVariant) { const was = V.setVariant; V.setVariant = (...a) => { const r = was(...a); if (swap()) V.render(); return r; }; }
  V.render();
  window.__cars = { count: n, swap };
})();
