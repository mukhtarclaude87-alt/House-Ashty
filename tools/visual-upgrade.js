/* Слой улучшенной графики для модели «Дом в Ашты».
 * Встраивается в конец HTML скриптом tools/build-model.py. Геометрию проекта не меняет:
 * только растительность, фактуру рельефа, небо, свет и вид по сезонам. */
(() => {
  'use strict';
  const V = window.__viewer;
  if (!V) return;
  const { scene, renderer, state } = V;
  const small = matchMedia('(max-width: 720px)').matches;

  // ---------- классы three.js достаём из самой сцены (библиотека вшита в модель) ----------
  const core = scene.getObjectByName('terrain-core');
  const anyInst = scene.getObjectByName('trees').children[0];
  const C = {
    Geometry: core.geometry.constructor,
    Attr: anyInst.geometry.attributes.position.constructor,
    Inst: anyInst.constructor,
    Std: core.material.constructor,
    Tex: core.material.map.constructor,
    Mat4: core.matrix.constructor,
    Color: core.material.color.constructor,
    Vec3: core.position.constructor,
    Quat: core.quaternion.constructor,
    Group: scene.getObjectByName('terrain').constructor,
  };
  const DOUBLE = 2;
  const rng = (s) => () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
  const uni = { uSnow: { value: 0 }, uSpring: { value: 0 }, uSun: { value: 1 } };

  // ---------- текстуры ----------
  const canvasTex = (w, h, draw, srgb = true) => {
    const c = document.createElement('canvas');
    c.width = w; c.height = h;
    draw(c.getContext('2d'), w, h);
    const t = new C.Tex(c);
    t.colorSpace = srgb ? 'srgb' : '';
    t.anisotropy = 8;
    t.needsUpdate = true;
    return t;
  };
  const leafTex = canvasTex(256, 256, (g, w) => {
    const r = rng(11);
    for (let i = 0; i < 95; i++) {
      const a = r() * 6.283, d = Math.sqrt(r()) * w * 0.4;
      const l = 150 + r() * 105, s = 11 + r() * 9;
      g.save();
      g.translate(w / 2 + Math.cos(a) * d, w / 2 + Math.sin(a) * d);
      g.rotate(r() * 6.283);
      g.fillStyle = `rgb(${l},${l},${l * 0.9})`;
      g.beginPath();
      g.moveTo(-s, 0);
      g.quadraticCurveTo(0, -s * 0.75, s, 0);
      g.quadraticCurveTo(0, s * 0.75, -s, 0);
      g.fill();
      g.strokeStyle = `rgba(90,90,70,.45)`;
      g.beginPath(); g.moveTo(-s, 0); g.lineTo(s, 0); g.stroke();
      g.restore();
    }
  });
  const needleTex = canvasTex(256, 256, (g, w) => {
    const r = rng(5);
    g.lineCap = 'round';
    for (let k = 0; k < 9; k++) {
      const x0 = w / 2, y0 = w * 0.04, ang = (k - 4) * 0.24, len = w * (0.93 - Math.abs(k - 4) * 0.07);
      const n = 40;
      for (let i = 2; i < n; i++) {
        const t = (i / n) * len, x = x0 + Math.sin(ang) * t, y = y0 + Math.cos(ang) * t;
        for (const s of [-1, 1]) {
          const a = ang + s * (0.75 + r() * 0.35), L = 13 + r() * 9, l = 130 + r() * 120;
          g.strokeStyle = `rgb(${l},${l},${l})`; g.lineWidth = 3;
          g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.sin(a) * L, y + Math.cos(a) * L); g.stroke();
        }
      }
    }
  });
  const grassTex = canvasTex(256, 128, (g, w, h) => {
    const r = rng(23);
    for (let i = 0; i < 85; i++) {
      const x = w * (0.06 + r() * 0.88), H = h * (0.35 + r() * 0.62), b = (r() - 0.5) * 44, t = 2 + r() * 3;
      const l = 130 + r() * 125;
      g.fillStyle = `rgb(${l},${l},${l * 0.85})`;
      g.beginPath(); g.moveTo(x - t, h); g.quadraticCurveTo(x, h - H * 0.6, x + b, h - H);
      g.quadraticCurveTo(x + t, h - H * 0.5, x + t, h); g.fill();
    }
  });

  // ---------- шейдерные вставки ----------
  const NOISE = `
    float vuH(vec2 p){ p=fract(p*vec2(123.34,456.21)); p+=dot(p,p+45.32); return fract(p.x*p.y); }
    float vuN(vec2 p){ vec2 i=floor(p),f=fract(p); f=f*f*(3.-2.*f);
      return mix(mix(vuH(i),vuH(i+vec2(1,0)),f.x),mix(vuH(i+vec2(0,1)),vuH(i+vec2(1,1)),f.x),f.y); }
    float vuF(vec2 p){ float a=.5,s=0.; for(int i=0;i<5;i++){ s+=a*vuN(p); p=p*2.03+17.1; a*=.5; } return s; }`;
  const patch = (mat, key, fn) => {
    if (mat.userData.vu) return;
    mat.userData.vu = key;
    const prev = mat.onBeforeCompile;
    mat.onBeforeCompile = function (sh, r) {
      if (prev) prev.call(this, sh, r);
      Object.assign(sh.uniforms, uni);
      fn(sh);
    };
    mat.customProgramCacheKey = () => 'vu-' + key;
    mat.needsUpdate = true;
  };
  const SNOW_CODE = (lo, hi, amount) => `
    { vec3 vuW = inverseTransformDirection(normal, viewMatrix);
      float vuS = smoothstep(${lo}, ${hi}, vuW.y) * uSnow * ${amount};
      diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.86,.90,.96), vuS);
      roughnessFactor = mix(roughnessFactor, .85, vuS); metalnessFactor *= 1. - vuS; }`;
  const snowy = (mat, lo, hi, amount = '1.0') => patch(mat, `snow${lo}${hi}${amount}`, (sh) => {
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uSnow;')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + SNOW_CODE(lo, hi, amount));
  });

  // Рельеф: снимок участка остаётся основой, поверх — луг, осыпь на крутом, снег.
  const terrainShader = (sh) => {
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uSnow; uniform float uSpring;' + NOISE)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
      if (uEarth < 1.5) {
        vec2 q = vWPos.xz;
        float f1 = vuF(q * .13), f2 = vuF(q * .9 + 4.), f3 = vuF(q * 5.);
        float st = 1. - clamp(inverseTransformDirection(normalize(vNormal), viewMatrix).y, 0., 1.);
        float ph = dot(diffuseColor.rgb, vec3(.33));
        vec3 meadow = mix(vec3(.085,.135,.035), vec3(.21,.22,.075), smoothstep(.25,.75,f1));
        meadow = mix(meadow, vec3(.13,.19,.05), uSpring * .6);
        meadow *= .55 + .55 * f3 + .35 * f2;
        vec3 scree = mix(vec3(.20,.18,.15), vec3(.34,.31,.27), f3) * (.65 + .6 * f2);
        float bare = clamp(smoothstep(.26,.46, st + (f2-.5)*.26) + smoothstep(.62,.80,f1)*.35 + vGrade*.75, 0., 1.);
        vec3 nat = mix(meadow, scree, bare) * (.75 + ph * .9);
        // мелкая фактура вблизи: трава, камешки, трещины осыпи; на расстоянии гаснет, чтобы не рябило
        vec3 wn = abs(inverseTransformDirection(normalize(vNormal), viewMatrix));
        vec2 qd = wn.y > .62 ? vWPos.xz : (wn.x > wn.z ? vWPos.zy : vWPos.xy);
        float near = 1. - smoothstep(18., 70., length(vWPos - cameraPosition));
        if (near > .01) {
          float g1 = vuN(qd * vec2(38., 31.)), g2 = vuN(qd * 14. + 9.), g3 = vuN(qd * 4.7 + 3.);
          float blades = pow(vuN(qd * vec2(61., 47.) + g2 * 2.), 2.);
          float stones = smoothstep(.62, .78, g2 * .6 + g3 * .4) * (.55 + .6 * g1);
          vec3 fineG = nat * (.62 + .5 * g1 + .55 * blades) * (.86 + .3 * g3);
          vec3 fineS = mix(nat * (.7 + .45 * g1), vec3(.42,.40,.36) * (.7 + .5 * g1), stones * .6);
          nat = mix(nat, mix(fineG, fineS, bare), near);
        }
        diffuseColor.rgb = mix(diffuseColor.rgb, nat, .86 * smoothstep(1., 4., vStream));
        float s = uSnow * (1. - smoothstep(.34,.62, st + (f2-.5)*.3)) * smoothstep(.12,.34, f1*.5+f2*.5+.05);
        diffuseColor.rgb = mix(diffuseColor.rgb, vec3(.84,.88,.95) * (.93 + .1*f3), s * smoothstep(1., 4., vStream));
      }`);
  };
  const farShader = (sh) => {
    sh.vertexShader = sh.vertexShader.replace('#include <common>', '#include <common>\nvarying vec3 vuP;')
      .replace('#include <project_vertex>', '#include <project_vertex>\nvuP = (modelMatrix * vec4(transformed,1.)).xyz;');
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uSnow; varying vec3 vuP;' + NOISE)
      .replace('#include <roughnessmap_fragment>', `#include <roughnessmap_fragment>
      { float f1 = vuF(vuP.xz*.012), f2 = vuF(vuP.xz*.07+3.), f3 = vuF(vuP.xz*.35);
        float st = 1. - clamp(inverseTransformDirection(normalize(vNormal), viewMatrix).y, 0., 1.);
        vec3 forest = vec3(.055,.095,.035) * (.6+.9*f3), grass = vec3(.19,.20,.085) * (.7+.6*f2), rock = vec3(.33,.30,.27) * (.6+.8*f3);
        vec3 c = mix(grass, forest, smoothstep(.45,.58, f1*.6+f2*.4) * (1.-smoothstep(150.,215.,vuP.y)));
        c = mix(c, rock, smoothstep(.13,.32, st + (f2-.5)*.25));
        diffuseColor.rgb = mix(c, vec3(.82,.87,.95), uSnow * (1.-smoothstep(.22,.5,st+(f3-.5)*.35)) * .92); }`);
  };
  const cloudShader = (mat) => {
    if (mat.userData.vu) return;
    mat.userData.vu = 'sky';
    Object.assign(mat.uniforms, uni);
    mat.fragmentShader = mat.fragmentShader
      .replace('void main()', 'uniform float uSun;' + NOISE + '\nvoid main()')
      .replace(/gl_FragColor\s*=\s*vec4\(\s*retColor\s*,\s*1\.0\s*\)\s*;/, `
        if (direction.y > .015) {
          vec2 p = direction.xz / (direction.y + .16) * 1.35;
          float d = vuF(p + vuF(p*1.7)*.55), c = smoothstep(.50,.80,d) * smoothstep(.015,.16,direction.y);
          float lit = .62 + .5 * smoothstep(.0,.35, d - vuF(p + vec2(.09,.05) + vuF(p*1.7)*.55) + .15);
          retColor = mix(retColor, vec3(.93,.96,1.) * lit * (.12 + .80*uSun), c*.82);
        }
        gl_FragColor = vec4( retColor, 1.0 );`);
    mat.needsUpdate = true;
  };

  // ---------- геометрия ----------
  const build = (P, N, U, K, I) => {
    const g = new C.Geometry();
    g.setAttribute('position', new C.Attr(new Float32Array(P), 3));
    g.setAttribute('normal', new C.Attr(new Float32Array(N), 3));
    if (U) g.setAttribute('uv', new C.Attr(new Float32Array(U), 2));
    g.setAttribute('color', new C.Attr(new Float32Array(K), 3));
    g.setIndex(I);
    return g;
  };
  const norm = (a) => { const l = Math.hypot(...a) || 1; return a.map((x) => x / l); };
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];

  // Лиственная крона: карточки с листвой на поверхности нескольких «облаков»; нормали — от центра кроны.
  const leafyCrown = (seed, bb, cards, size) => {
    const r = rng(seed), P = [], N = [], U = [], K = [], I = [];
    const cy = (bb.min.y + bb.max.y) / 2, ry = (bb.max.y - bb.min.y) / 2;
    const rx = Math.max(bb.max.x, -bb.min.x), rz = Math.max(bb.max.z, -bb.min.z);
    const blobs = [[0, cy, 0, 0.72]];
    for (let i = 0; i < 9; i++) {
      const a = i * 2.4 + r(), t = 0.5 + r() * 0.12, h = (r() - 0.42) * 1.1;
      blobs.push([Math.cos(a) * rx * t, cy + h * ry * 0.62, Math.sin(a) * rz * t, 0.36 + r() * 0.16]);
    }
    for (let i = 0; i < cards; i++) {
      const b = blobs[i % blobs.length], u = r() * 2 - 1, a = r() * 6.283, s = Math.sqrt(1 - u * u);
      const d = [s * Math.cos(a), u, s * Math.sin(a)], rad = b[3] * (0.78 + r() * 0.24);
      const p = [b[0] + d[0] * rad * rx, b[1] + d[1] * rad * ry, b[2] + d[2] * rad * rz];
      const o = norm([p[0] / rx, (p[1] - cy) / ry + 0.25, p[2] / rz]);
      const f = norm([d[0] + (r() - 0.5) * 1.3, d[1] + (r() - 0.5) * 1.3, d[2] + (r() - 0.5) * 1.3]);
      const x = norm(cross(f, [r() - 0.5, r() - 0.5, r() - 0.5])), y = cross(f, x);
      const z = size * (0.75 + r() * 0.5), k = P.length / 3;
      const depth = Math.min(1, Math.hypot(p[0] / rx, (p[1] - cy) / ry, p[2] / rz));
      const ao = (0.45 + 0.6 * depth * depth) * (0.72 + 0.28 * ((p[1] - bb.min.y) / (2 * ry))) * (0.9 + r() * 0.2);
      for (const [sx, sy] of [[-1, -1], [1, -1], [1, 1], [-1, 1]]) {
        P.push(p[0] + (x[0] * sx + y[0] * sy) * z, p[1] + (x[1] * sx + y[1] * sy) * z * 0.85, p[2] + (x[2] * sx + y[2] * sy) * z);
        N.push(...o); U.push((sx + 1) / 2, (sy + 1) / 2); K.push(ao, ao, ao);
      }
      I.push(k, k + 1, k + 2, k, k + 2, k + 3);
    }
    return build(P, N, U, K, I);
  };
  // Хвойная крона: ярусы опущенных лап.
  const coniferCrown = (seed, bb, tiers, per, droop) => {
    const r = rng(seed), P = [], N = [], U = [], K = [], I = [];
    const R = Math.max(bb.max.x, -bb.min.x), y0 = bb.min.y, H = bb.max.y - bb.min.y;
    for (let t = 0; t < tiers; t++) {
      const v = t / (tiers - 1), n = Math.max(4, Math.round(per * (1 - v * 0.55)));
      for (let i = 0; i < n; i++) {
        const a = (i / n) * 6.283 + t * 1.9 + r() * 0.5;
        const L = R * (1.12 * Math.pow(1 - v, 0.8) + 0.1) * (0.8 + r() * 0.35), w = L * 0.52 + R * 0.06;
        const y = y0 + H * (v * 0.93 + r() * 0.03), dn = L * droop * (0.6 + r() * 0.7) * (1 - v * 1.2);
        const c = Math.cos(a), s = Math.sin(a), k = P.length / 3, roll = (r() - 0.5) * w * 0.6;
        const pts = [[0, -w, 0, 0], [0, w, 0, 1], [L, w, 1, 1], [L, -w, 1, 0]];
        for (const [l, q, far, uu] of pts) {
          P.push(c * l - s * q, y - far * dn + (q > 0 ? roll : -roll), s * l + c * q);
          N.push(...norm([c * 0.75, 0.65 + v * 0.4, s * 0.75])); U.push(uu, 1 - far);
          const ao = (far ? 1 : 0.38) * (0.75 + 0.3 * v); K.push(ao, ao, ao);
        }
        I.push(k, k + 1, k + 2, k, k + 2, k + 3);
      }
    }
    return build(P, N, U, K, I);
  };
  // Ствол с ветвями; twigs — голая крона для зимы.
  const wood = (seed, bb, twigs) => {
    const r = rng(seed), P = [], N = [], K = [], I = [];
    const seg = (a, b, ra, rb, n) => {
      const d = norm([b[0] - a[0], b[1] - a[1], b[2] - a[2]]);
      const x = norm(cross(d, Math.abs(d[1]) > 0.9 ? [1, 0, 0] : [0, 1, 0])), z = cross(d, x), k = P.length / 3;
      for (const [p, q] of [[a, ra], [b, rb]]) for (let i = 0; i < n; i++) {
        const t = (i / n) * 6.283, m = [0, 1, 2].map((j) => x[j] * Math.cos(t) + z[j] * Math.sin(t));
        P.push(...p.map((v, j) => v + m[j] * q)); N.push(...m);
        const g = 0.85 + r() * 0.3; K.push(g, g, g);
      }
      for (let i = 0; i < n; i++) { const j = (i + 1) % n; I.push(k + i, k + n + i, k + j, k + j, k + n + i, k + n + j); }
    };
    const top = bb.max.y, R = Math.max(bb.max.x, -bb.min.x), bush = bb.min.y < 0;
    const grow = (p, d, L, rad, depth) => {
      const e = p.map((v, i) => v + d[i] * L);
      seg(p, e, rad, rad * 0.62, depth > 1 ? 5 : 3);
      if (!depth) return;
      const n = depth > 1 ? 3 : 4;
      for (let i = 0; i < n; i++) {
        const a = r() * 6.283, s = 0.75;
        grow(e, norm([d[0] + Math.cos(a) * s, d[1] * 0.8 + 0.22, d[2] + Math.sin(a) * s]), L * (0.6 + r() * 0.2), rad * 0.55, depth - 1);
      }
    };
    if (!bush) { seg([0, -0.03, 0], [0.004, 0.2, 0], 0.026, 0.019, 7); seg([0.004, 0.2, 0], [0, top * 0.62, 0.006], 0.019, 0.01, 7); }
    const limbs = twigs ? 9 : 7;
    for (let i = 0; i < limbs; i++) {
      const a = i * 2.4, y = bush ? 0 : bb.min.y + (i / limbs) * (top * 0.62 - bb.min.y);
      const d = norm([Math.cos(a) * 0.8, bush ? 1 : 0.55, Math.sin(a) * 0.8]);
      if (twigs) grow([0, y, 0], d, R * (bush ? 0.6 : 0.5) * (1.1 - i / limbs * 0.4), bush ? 0.012 : 0.0085, 2);
      else if (!bush) seg([0, y, 0], [d[0] * R * 0.75, y + d[1] * R * 0.75, d[2] * R * 0.75], 0.009, 0.003, 4);
    }
    return build(P, N, null, K, I);
  };

  // ---------- растительность ----------
  const leafMat = new C.Std({ map: leafTex, alphaTest: 0.42, side: DOUBLE, vertexColors: true, roughness: 0.85 });
  const needleMat = new C.Std({ map: needleTex, alphaTest: 0.36, side: DOUBLE, vertexColors: true, roughness: 0.9 });
  const barkMat = new C.Std({ color: 0x6b5a49, vertexColors: true, roughness: 0.95 });
  const birchMat = new C.Std({ color: 0xd9d5cb, vertexColors: true, roughness: 0.8 });
  // Листва: нормаль от центра кроны одинакова для обеих сторон карточки, плюс просвет на солнце.
  const foliage = (mat, snow) => patch(mat, 'leaf' + snow, (sh) => {
    sh.fragmentShader = sh.fragmentShader
      .replace('#include <common>', '#include <common>\nuniform float uSnow;')
      .replace('#include <normal_fragment_begin>', '#include <normal_fragment_begin>\nnormal = normalize(vNormal);')
      .replace('#include <normal_fragment_maps>', '#include <normal_fragment_maps>\n' + SNOW_CODE('.35', '.95', snow))
      .replace('#include <emissivemap_fragment>', '#include <emissivemap_fragment>\ntotalEmissiveRadiance += diffuseColor.rgb * .05;');
  });
  foliage(leafMat, '.25'); foliage(needleMat, '.8');
  snowy(barkMat, '.45', '.9', '.8'); snowy(birchMat, '.45', '.9', '.8');

  const EVERGREEN = /сосна|можжевельник|ель|пихта/i;
  const BLOSSOM = { 'Абрикос': 0xf6d3d6, 'Алыча / слива': 0xf7f1ee, 'Яблоня': 0xf4dfe2, 'Груша': 0xf5f3ec };
  const summerTone = (hsl, r) => {
    // исходный цвет вида сохраняем, убираем «неоновость»
    hsl.s *= 0.82; hsl.l = Math.min(0.52, hsl.l * 1.32 + (r - 0.5) * 0.05); hsl.h += (r - 0.5) * 0.02;
  };
  const crowns = [];
  let seed = 100;
  const upgradePlants = () => {
    for (const gname of ['trees', 'plants']) {
      const g = scene.getObjectByName(gname);
      if (!g || g.userData.vu) continue;
      g.userData.vu = true;
      for (const m of [...g.children]) {
        if (!m.isInstancedMesh || !m.instanceColor) continue; // стволы без цвета обрабатываются вместе с кроной
        const title = m.userData.info?.title || '';
        const verts = m.geometry.attributes.position.count;
        m.geometry.computeBoundingBox();
        const bb = m.geometry.boundingBox.clone();
        const evergreen = EVERGREEN.test(title), many = m.count > 200;
        const bush = bb.min.y < 0;
        let geo;
        if (evergreen) geo = verts < 60 ? coniferCrown(seed++, bb, 11, 9, 0.12) : coniferCrown(seed++, bb, small ? 11 : 15, 11, 0.42);
        else geo = leafyCrown(seed++, bb, many ? (small ? 90 : 150) : bush ? 120 : (small ? 260 : 460), many ? 0.125 : bush ? 0.17 : 0.085);
        m.geometry = geo;
        m.material = evergreen ? needleMat : leafMat;
        m.receiveShadow = true;
        const base = [];
        for (let i = 0; i < m.count; i++) { const c = new C.Color(); m.getColorAt(i, c); base.push(c); }
        // голые ветви зимой
        let bare = null;
        const birch = /бер[её]за/i.test(title);
        if (!evergreen) {
          bare = new C.Inst(wood(seed++, bb, true), birch ? birchMat : barkMat, m.count);
          bare.instanceMatrix = m.instanceMatrix;
          bare.castShadow = true; bare.visible = false; bare.frustumCulled = m.frustumCulled;
          bare.userData.info = m.userData.info;
          g.add(bare);
        }
        const next = g.children[g.children.indexOf(m) + 1];
        if (next?.isInstancedMesh && next.geometry.type === 'CylinderGeometry') {
          next.geometry = evergreen ? wood(seed++, { min: { x: -0.02, y: 0.2 }, max: { x: 0.02, y: 1.45 } }, false) : wood(seed++, bb, false);
          next.material = birch ? birchMat : barkMat;
          crowns.push({ m, bare, base, title, evergreen, trunk: next });
        } else crowns.push({ m, bare, base, title, evergreen });
      }
    }
  };
  const tintPlants = () => {
    const c = new C.Color(), hsl = {}, s = state.season;
    for (const k of crowns) {
      const r = rng(k.title.length * 97 + 7), bloom = s === 'spring' && BLOSSOM[k.title];
      const winter = s === 'winter' && !k.evergreen;
      k.m.visible = !winter;
      if (k.bare) k.bare.visible = winter;
      if (k.trunk) k.trunk.visible = !winter || !k.bare;
      k.base.forEach((b, i) => {
        c.copy(b); c.getHSL(hsl); summerTone(hsl, r());
        if (s === 'spring' && !k.evergreen) { hsl.h = hsl.h * 0.6 + 0.225 * 0.4; hsl.l = Math.min(0.56, hsl.l * 1.12); hsl.s *= 0.95; }
        if (k.evergreen) { hsl.l = Math.min(0.36, Math.max(hsl.l, 0.27)); hsl.s = Math.min(hsl.s, 0.34); hsl.h = Math.min(hsl.h, /каза|продолг/.test(k.title) ? 0.33 : 0.285); }
        if (bloom) c.set(bloom).multiplyScalar(0.92 + r() * 0.12); else c.setHSL(hsl.h, hsl.s, hsl.l);
        k.m.setColorAt(i, c);
      });
      k.m.instanceColor.needsUpdate = true;
    }
  };

  // ---------- трава: только там, где рельеф свободен от построек, дорожек и воды ----------
  let grass = null;
  const addGrass = () => {
    const site = scene.getObjectByName('site');
    const x0 = -54, z0 = -49, x1 = 60, z1 = 83, cell = 0.25, nx = (x1 - x0) / cell, nz = (z1 - z0) / cell;
    const busy = new Uint8Array(nx * nz), v = [new C.Vec3(), new C.Vec3(), new C.Vec3()];
    const mark = (o) => {
      if (/^(trees|plants|eng|frame|layers)/.test(o.name)) return;
      if (o.isMesh && !o.isInstancedMesh) {
        const p = o.geometry.attributes.position, ix = o.geometry.index, n = ix ? ix.count : p.count;
        for (let i = 0; i + 2 < n; i += 3) {
          for (let j = 0; j < 3; j++) v[j].fromBufferAttribute(p, ix ? ix.getX(i + j) : i + j).applyMatrix4(o.matrixWorld);
          const ax = Math.max(0, Math.floor((Math.min(v[0].x, v[1].x, v[2].x) - x0) / cell - 0.4)), bx = Math.min(nx - 1, Math.ceil((Math.max(v[0].x, v[1].x, v[2].x) - x0) / cell));
          const az = Math.max(0, Math.floor((Math.min(v[0].z, v[1].z, v[2].z) - z0) / cell - 0.4)), bz = Math.min(nz - 1, Math.ceil((Math.max(v[0].z, v[1].z, v[2].z) - z0) / cell));
          if (bx < ax || bz < az) continue;
          const [A, B, D] = v, det = (B.z - D.z) * (A.x - D.x) + (D.x - B.x) * (A.z - D.z);
          for (let a = ax; a <= bx; a++) for (let b = az; b <= bz; b++) {
            if (Math.abs(det) > 1e-6 && bx - ax + bz - az > 4) {
              const X = x0 + (a + 0.5) * cell, Z = z0 + (b + 0.5) * cell;
              const s = ((B.z - D.z) * (X - D.x) + (D.x - B.x) * (Z - D.z)) / det, t = ((D.z - A.z) * (X - D.x) + (A.x - D.x) * (Z - D.z)) / det;
              if (s < -0.1 || t < -0.1 || s + t > 1.1) continue;
            }
            busy[b * nx + a] = 1;
          }
        }
      }
      o.children.forEach(mark);
    };
    scene.updateMatrixWorld(true);
    mark(site);
    for (const n of ['house-one', 'house-bath', 'house-shed']) mark(scene.getObjectByName(n));

    // высоты берём из сетки рельефа
    const pos = core.geometry.attributes.position, gr = core.geometry.attributes.aGrade, st = core.geometry.attributes.aStream, nor = core.geometry.attributes.normal;
    const ix = core.geometry.index, r = rng(77), want = small ? 40000 : 260000;
    const tris = ix ? ix.count / 3 : pos.count / 3, M = [], c = new C.Color(), cols = [];
    const q = new C.Quat(), up = new C.Vec3(0, 1, 0), S = new C.Vec3(), T = new C.Vec3();
    for (let i = 0; i < want; i++) {
      const t = Math.floor(r() * tris) * 3, id = [0, 1, 2].map((j) => (ix ? ix.getX(t + j) : t + j));
      if (nor.getY(id[0]) < 0.74 || gr.getX(id[0]) > 0.25 || st.getX(id[0]) < 2.5) continue;
      let a = r(), b = r(); if (a + b > 1) { a = 1 - a; b = 1 - b; }
      const at = (f) => pos[f](id[0]) * (1 - a - b) + pos[f](id[1]) * a + pos[f](id[2]) * b;
      const x = at('getX'), z = at('getZ');
      if (busy[Math.floor((z - z0) / cell) * nx + Math.floor((x - x0) / cell)]) continue;
      // гуще у дома и бани, реже к краям участка
      const far = Math.min(Math.hypot(x, z - 0), Math.hypot(x + 4, z + 20)) / 42;
      if (r() < far) continue;
      const patchy = Math.sin(x * 0.31 + Math.sin(z * 0.23) * 2) + Math.sin(z * 0.27 - x * 0.11);
      if (patchy < -0.9 && r() < 0.8) continue;
      const s = 0.55 + r() * 0.75;
      T.set(x, at('getY') - 0.03, z); q.setFromAxisAngle(up, r() * 6.283); S.set(s, s * (0.55 + r() * 0.6), s);
      M.push(new C.Mat4().compose(T, q, S)); cols.push([0.19 + r() * 0.055, 0.3 + r() * 0.16, 0.2 + r() * 0.13, r()]);
    }
    const P = [], N = [], U = [], K = [], I = [];
    for (let k = 0; k < 3; k++) {
      const a = (k * Math.PI) / 3, cx = Math.cos(a) * 0.36, cz = Math.sin(a) * 0.36, n = P.length / 3;
      P.push(-cx, 0, -cz, cx, 0, cz, cx, 0.34, cz, -cx, 0.34, -cz);
      for (let j = 0; j < 4; j++) N.push(0, 1, 0);
      U.push(0, 0, 1, 0, 1, 1, 0, 1); K.push(0.5, 0.5, 0.5, 0.5, 0.5, 0.5, 1.15, 1.15, 1.15, 1.15, 1.15, 1.15);
      I.push(n, n + 1, n + 2, n, n + 2, n + 3);
    }
    const mat = new C.Std({ map: grassTex, alphaTest: 0.4, side: DOUBLE, vertexColors: true, roughness: 1 });
    foliage(mat, '.55');
    grass = new C.Inst(build(P, N, U, K, I), mat, M.length);
    M.forEach((m, i) => grass.setMatrixAt(i, m));
    grass.name = 'trees'; // переключается вместе с кнопкой «Деревья и зелень»
    grass.receiveShadow = true; grass.frustumCulled = false; grass.raycast = () => {};
    grass.userData.cols = cols; grass.userData.vu = true;
    if (!M.length) { console.error('трава: нет мест', busy.reduce((a, b) => a + b, 0) / busy.length); grass = null; return; }
    const holder = new C.Group(); holder.add(grass); site.add(holder);
    cols.forEach((h, i) => grass.setColorAt(i, c.setHSL(h[0], h[1], h[2])));
  };
  const tintGrass = () => {
    if (!grass) return;
    const c = new C.Color(), s = state.season;
    grass.userData.cols.forEach(([h, sa, l, r], i) => {
      if (s === 'winter') c.setHSL(0.11, 0.25, l * 1.25);
      else if (r > 0.985) c.set(s === 'spring' ? 0xf0d84a : 0xe9e4d8);
      else if (r > 0.97) c.set(s === 'spring' ? 0xb9a1dc : 0xb06aa8);
      else if (s === 'spring') c.setHSL(h + 0.03, sa + 0.08, l * 1.05);
      else c.setHSL(h, sa, l);
      grass.setColorAt(i, c);
    });
    grass.instanceColor.needsUpdate = true;
    grass.count = s === 'winter' ? Math.floor(grass.userData.cols.length * 0.25) : grass.userData.cols.length;
  };

  // ---------- крыши и благоустройство: снег зимой (материалы клонируем, интерьер не трогаем) ----------
  const snowCache = new Map();
  const cloneSnow = (m, lo, hi) => {
    if (!m?.isMeshStandardMaterial || m.transparent) return m;
    const id = m.uuid + lo;
    if (!snowCache.has(id)) {
      const c = m.clone();
      c.clippingPlanes = m.clippingPlanes; // общие плоскости среза должны остаться общими
      c.userData = { ...m.userData, vu: undefined };
      c.onBeforeCompile = m.onBeforeCompile;
      snowy(c, lo, hi);
      snowCache.set(id, c);
    }
    return snowCache.get(id);
  };
  const upgradeSurfaces = () => {
    for (const n of ['house-one', 'house-bath', 'house-shed']) {
      scene.getObjectByName(n)?.getObjectByName('roof')?.traverse((o) => {
        if (o.isMesh && !o.userData.vuSnow) { o.userData.vuSnow = 1; o.material = Array.isArray(o.material) ? o.material.map((m) => cloneSnow(m, '.55', '.8')) : cloneSnow(o.material, '.55', '.8'); }
      });
    }
    const site = scene.getObjectByName('site');
    site.traverse((o) => {
      if (!o.isMesh || o.isInstancedMesh || o.userData.vuSnow) return;
      o.userData.vuSnow = 1;
      if (!Array.isArray(o.material)) o.material = cloneSnow(o.material, '.6', '.9');
    });
    patch(core.material, 'terrain', terrainShader);
    const far = scene.getObjectByName('terrain-far');
    if (far) patch(far.material, 'far', farShader);
    const sky = scene.children.find((o) => o.isMesh && o.material.isShaderMaterial);
    if (sky) cloudShader(sky.material);
  };

  // ---------- сезон и свет ----------
  const light = scene.children.find((o) => o.isDirectionalLight);
  const hemi = scene.children.find((o) => o.isHemisphereLight);
  const refresh = () => {
    uni.uSnow.value = state.season === 'winter' ? 1 : 0;
    uni.uSpring.value = state.season === 'spring' ? 1 : 0;
    const sun = Math.max(0, Math.min(1, (light.intensity - 0.15) / 2.6));
    uni.uSun.value = sun;
    scene.environmentIntensity = 0.32 + 0.16 * sun;   // мягче тени
    hemi.intensity = 0.2 + 0.3 * sun;
    renderer.toneMappingExposure = (state.season === 'winter' ? 0.72 : 0.86) + 0.12 * sun;
    V.render();
  };
  const seasonal = () => { tintPlants(); tintGrass(); refresh(); };

  const t0 = performance.now();
  light.shadow.radius = 2.2;
  upgradePlants();
  upgradeSurfaces();
  addGrass();
  seasonal();
  V.setGreen(state.green);
  document.querySelector('#seasonSeg')?.addEventListener('click', () => seasonal());
  document.querySelector('#sunRange')?.addEventListener('input', () => refresh());
  // Фасад «Тёплого аула»: коричневый профлист (ориентир RAL 8025), тёмная доска
  for (const k of ['house', 'bath', 'shed']) window.__viewer.state.built[k]?.root.traverse((m) => {
    const t = m.isMesh ? m.userData.info?.title || m.parent?.userData?.info?.title || '' : ''; if (!/^(Наружная стена|Фасад к долине|Фронтон)/.test(t)) return;
    for (const x of [].concat(m.material)) { const h = x.color.getHex(); if (h === 0xd7d3cb) x.color.set(0x79604c); else if (h === 0xffffff && x.map) x.color.set(0xc09a7c); }
  });
  const ms = Math.round(performance.now() - t0);
  console.info(`Слой графики: ${ms} мс, травы ${grass?.count ?? 0}`);
  window.__visual = { ms, grass: grass?.count, refresh: seasonal, uniforms: uni };
})();
