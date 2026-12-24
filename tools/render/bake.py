"""Интерьер «Тёплый аул» для 3D-модели: та же мебель, что в рендерах, + запечённый свет (день и лампы).

    <python с bpy> tools/render/bake.py --part house|bath [--spp 160] [--dry]  → tools/assets/interior-<part>.json

Мелочь и мебель — свет в вершинах; стены, пол, потолок и плитка — карты света (атлас 40 точек на метр).
Формат: массивы по материалам, квантование 16 бит, gzip + base64; читает tools/interior-upgrade.js."""
import warnings; warnings.filterwarnings("ignore")
import argparse, base64, gzip, io, json, math, os, sys, time, types
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ashty, bpy, bmesh, numpy as np
from mathutils import Matrix, Vector, Euler, kdtree

META = {}
hexs = lambda c: "#" + "".join("%02x" % round(255 * (12.92 * x if x <= .0031308 else 1.055 * x ** (1 / 2.4) - .055)) for x in np.clip(c[:3], 0, 1))


def wrap(mod, name, fn):
    o = getattr(mod, name)
    def f(*a, **k):
        m = o(*a, **k); META[m.name] = fn(*a, **k); return m
    setattr(mod, name, f)


wrap(ashty, "principled", lambda name, color, rough=.5, metal=0., **kw: dict(k="glow" if "Emission_Strength" in kw else "glass" if "Transmission_Weight" in kw else "plain", c=hexs(kw["Emission_Color"] if "Emission_Strength" in kw else color), r=rough, m=metal))
wrap(ashty, "glass", lambda name="стекло", tint=(.93, .97, .96): dict(k="glass", c=hexs(tint), r=.03, m=0))
import furniture as F
wrap(F, "wood", lambda name, tones, axis=0, rough=.45, scale=1., coat=0.: dict(k="wood", c=[hexs(t) for t in tones], a=axis, r=rough))
wrap(F, "fabric", lambda name, color, scale=420., bump=.5, var=.16, sheen=.25, second=None, coarse=False: dict(k="fabric", c=hexs(color), r=.95, coarse=coarse))
wrap(F, "plaster", lambda name, color, rough=.88, bump=.12, patch=.0, scale=6.: dict(k="plaster", c=hexs(color), r=rough, patch=patch))
wrap(F, "tiles", lambda name, color, w, h, grout=(.55, .53, .50), gap=.0025, rough=.25, var=.06, stagger=0., bump=.5, u=None, stone=0.: dict(k="tiles", c=hexs(color), g=hexs(grout), w=w, h=h, gap=gap, r=rough, v=var, st=stagger, stone=stone))
wrap(F, "planks", lambda name, tones, w=.19, l=1.4, axis=0, gap=.0015, rough=.42, grain=.8: dict(k="planks", c=[hexs(t) for t in tones], w=w, l=l, a=axis, r=rough))
wrap(F, "emissive", lambda name, k, strength: dict(k="glow", c="#ffd9a8" if k < 2900 else "#ffe6c4" if k < 3500 else "#fff3e2", r=1, m=0))
META["рулонная ткань"] = dict(k="fabric", c="#e2dacb", r=.95, coarse=False, thin=1); META["пламя"] = dict(k="glow", c="#ff8a2a", r=1, m=0, fire=1); META["лист"] = dict(k="plain", c="#3a5a2c", r=.5, m=0); META["глобус"] = dict(k="plain", c="#7f9a86", r=.4, m=0)
IMAGES = {}
_im = F.image_mat
def image_mat(name, arr, rough=.9, bump=0., scale=300., emit=0.):
    m = _im(name, arr, rough, bump, scale, emit); META[m.name] = dict(k="image", c="#ffffff", r=rough, img=m.name); IMAGES[m.name] = (np.clip(arr, 0, 1) * 255).astype(np.uint8); return m
F.image_mat = image_mat

# ── облегчённая геометрия ──
I = F.Item; ITEMS = []
_init, _box, _cyl, _lathe, _cush, _cloth, _place = I.__init__, I.box, I.cyl, I.lathe, I.cushion, I.cloth, I.place
def init(s, name): _init(s, name); ITEMS.append(s)
def cuts(o, dims, step=.3):
    """Режем длинные грани, чтобы в вершинах хватало точек для теней."""
    if max(dims) < .45 or sorted(dims)[1] < .16: return
    bm = bmesh.new(); bm.from_mesh(o.data)
    for ax in range(3):
        n = int(dims[ax] / step)
        for i in range(1, n + 1):
            c = [0, 0, 0]; c[ax] = -dims[ax] / 2 + dims[ax] * i / (n + 1); no = [0, 0, 0]; no[ax] = 1
            bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], plane_co=c, plane_no=no)
    bm.to_mesh(o.data); bm.free()
def box(s, w, d, h, x=0, y=0, z=0, mat=None, b=.003, rot=None, seg=2):
    if min(w, d, h) < .014 or max(w, d, h) < .05: b = 0
    o = _box(s, w, d, h, x, y, z, mat, b, rot, 1 if b <= .008 else min(3, seg)); o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool)); s.shade(o); cuts(o, (w, d, h)); return o
def cyl(s, r, h, x=0, y=0, z=0, mat=None, r2=None, rot=None, b=.0015, n=40, cap=True):
    R = max(r, r2 or 0); return _cyl(s, r, h, x, y, z, mat, r2, rot, b if R > .1 else 0, 6 if R < .008 else 10 if R < .03 else 16 if R < .1 else 32, cap)
def lathe(s, prof, x=0, y=0, z=0, mat=None, n=48, M=None):
    R = max(p[0] for p in prof); return _lathe(s, prof, x, y, z, mat, min(n, 5 if R < .01 else 10 if R < .03 else 16 if R < .09 else 28), M)
def cushion(s, w, d, h, x=0, y=0, z=0, mat=None, rot=None, p=5., puff=.55, n=26, seed=None, wrinkle=.006):
    o = _cush(s, w, d, h, x, y, z, mat, rot, p, puff, min(n, 9 if max(w, d) < .32 else 14 if max(w, d) < .6 else 18), seed, wrinkle); o.modifiers.clear(); return o
def cloth(s, *a, **k):
    o = _cloth(s, *a, **k); [o.modifiers.remove(m) for m in list(o.modifiers) if m.type == "SUBSURF"]; m = o.modifiers.new("d", "DECIMATE"); m.ratio = .45; o.modifiers.move(1, 0); return o
def tube(self, pts, r, mat, res=10):
    c = bpy.data.curves.new(self.name, "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 0 if r < .004 else 1 if r < .02 else 2; c.resolution_u = 2 if r < .004 else 4; c.use_fill_caps = True
    s = c.splines.new("NURBS"); s.points.add(len(pts) - 1)
    for p, q in zip(s.points, pts): p.co = (*q, 1)
    s.use_endpoint_u = True; s.order_u = 4; c.materials.append(mat); o = bpy.data.objects.new(self.name, c); bpy.context.scene.collection.objects.link(o); self.parts.append(o); return o
I.__init__, I.box, I.cyl, I.lathe, I.cushion, I.cloth, I.tube = init, box, cyl, lathe, cushion, cloth, tube

import outside, variants, interior
wrap(outside, "boards", lambda name, ref, along, across, width, tones, gap=.004, rough=.6, length=3., grain=1., bump=.35: dict(k="planks", c=[hexs(t) for t in tones], w=width, l=length, a=along, x=across, r=rough))
PANELS = []
_panel = interior.panel
def panel(name, lo, hi, mat):
    d = np.subtract(hi, lo)
    if isinstance(mat, (list, tuple)): return _panel(name, lo, hi, mat)
    if d.min() < .05 and sorted(d)[1] * d.max() > .08: PANELS.append((name, np.array(lo, float), np.array(hi, float), mat)); return None
    return _panel(name, lo, hi, mat)
interior.panel = panel
import bath, terrace


# ── данные помещений (из модели) ──
def house_spec(P):
    H = 2.6; w, f, t = P["wall"], P["floor"], P["tile_floor"]
    rooms = [([(-6.35, -2.75), (2.25, -2.75), (2.25, .9), (-.55, .9), (-.55, 2.75), (-3.8, 2.75), (-3.8, .5), (-6.35, .5)], f), ([(-6.35, .6), (-3.9, .6), (-3.9, 2.75), (-6.35, 2.75)], t), ([(-.45, 1), (.55, 1), (.55, 2.75), (-.45, 2.75)], t),
             ([(.65, 1), (2.25, 1), (2.25, 2.75), (.65, 2.75)], t), ([(2.35, -2.75), (6.35, -2.75), (6.35, -.05), (2.35, -.05)], f), ([(2.35, .05), (6.35, .05), (6.35, 2.75), (2.35, 2.75)], f)]
    holes = [("y", -2.75, -6.35, -2.975, .35, 2.45), ("y", -2.75, -1.775, 1.6, .35, 2.45), ("y", -2.75, 3.0, 6.35, .35, 2.45), ("x", -6.35, -2.75, -.6, .35, 2.45), ("x", -6.35, .7, 1.7, 0, 2.45), ("y", 2.75, .8, 1.2, 1.7, 2.45), ("x", 6.35, 1.0, 1.8, .9, 2.45)]
    doors = [("x", -3.85, .7, 1.5, 2.05, 1, -1, 0), ("y", .95, -.3, .4, 2.05, 1, 1, 0), ("y", .95, 1.4, 2.1, 2.05, 1, 1, 0), ("x", 2.3, .1, .9, 2.05, -1, 1, 0), ("x", 2.3, -.9, -.1, 2.05, 1, 1, 0)]
    return dict(H=H, wall=w, ceil=P["ceil"], rooms=rooms, holes=holes, doors=doors, ext=.25, L=13.2, W=6, sill=P["counter"][0], roof=(-10.2, 7.1, -3.6, 3.6), deck=(-10.2, -6.6, -3, 3))


def bath_spec(P, mats):
    white, floor, stone, ceil = mats
    rooms = [([(-2.75, -1.75), (.15, -1.75), (.15, 1.75), (-1.65, 1.75), (-1.65, .25), (-2.75, .25)], floor), ([(-2.75, .35), (-1.75, .35), (-1.75, 1.75), (-2.75, 1.75)], stone), ([(.25, -.25), (2.75, -.25), (2.75, 1.75), (.25, 1.75)], floor), ([(.25, -1.75), (2.75, -1.75), (2.75, -.35), (.25, -.35)], stone)]
    holes = [("y", -1.75, -1.85, -.65, .85, 2.05), ("y", -1.75, 1.95, 2.55, 1.5, 2.0), ("y", 1.75, -2.5, -2.0, 1.5, 2.0), ("x", -2.75, -1.1, -.3, 0, 2.0)]
    doors = [("x", .2, -1.375, -.725, 2.0, -1, -1, 0), ("y", -.3, .325, .975, 1.9, 1, -1, 1), ("y", .3, -2.55, -1.95, 2.0, 1, -1, 0)]
    return dict(H=2.3, wall=white, ceil=ceil, rooms=rooms, holes=holes, doors=doors, ext=.25, L=6, W=4, sill=P["counter"][0], roof=(-4.2, 3.4, -2.4, 2.4), deck=(-6.4, -3, -2, 2))


class LM:
    """Плоские поверхности с картой света."""
    D = 40
    def __init__(s): s.q = []
    def add(s, o, u, v, W, H, mat, cells=None): s.q.append([Vector(o), Vector(u), Vector(v), W, H, mat, cells or [(0, W, 0, H)]])
    def pack(s, AW=1024):
        order = sorted(range(len(s.q)), key=lambda i: -min(s.q[i][3:5])); x = y = row = 0; s.pos = {}
        for i in order:
            a, b = (math.ceil(k * s.D) + 5 for k in s.q[i][3:5]); r = b > a
            if r: a, b = b, a
            if x + a > AW: x = 0; y += row; row = 0
            s.pos[i] = (x + 2, y + 2, r); x += a; row = max(row, b)
        s.size = (AW, math.ceil((y + row) / 8) * 8)
    def mesh(s):
        V, Fa, UV, mi, mats = [], [], [], [], []
        for i, (o, u, v, W, H, mat, cells) in enumerate(s.q):
            if mat not in mats: mats.append(mat)
            X, Y, r = s.pos[i]
            for a, b, c, d in cells:
                k = len(V); 
                for p, q in ((a, c), (b, c), (b, d), (a, d)):
                    V.append(o + u * p + v * q); t = (q, p) if r else (p, q); UV.append(((X + .5 + t[0] * s.D) / s.size[0], (Y + .5 + t[1] * s.D) / s.size[1]))
                Fa.append((k, k + 1, k + 2, k + 3)); mi.append(mats.index(mat))
        me = bpy.data.meshes.new("свет"); me.from_pydata([tuple(p) for p in V], [], Fa); l = me.uv_layers.new(name="lm"); l.data.foreach_set("uv", np.array(UV, np.float32).ravel())
        for m in mats: me.materials.append(m)
        me.polygons.foreach_set("material_index", mi); me.update(); ob = bpy.data.objects.new("свет", me); bpy.context.scene.collection.objects.link(ob); return ob


def build(S, lm):
    H = S["H"]; e = .003; doors = [(a, c, lo, hi, 0, h) for a, c, lo, hi, h, *_ in S["doors"]]
    for poly, fl in S["rooms"]:
        xs = sorted({p[0] for p in poly}); ys = sorted({p[1] for p in poly})
        def inside(x, y): return sum((a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0] for a, b in zip(poly, poly[1:] + poly[:1])) % 2
        cells = [(a - xs[0], b - xs[0], c - ys[0], d - ys[0]) for a, b in zip(xs, xs[1:]) for c, d in zip(ys, ys[1:]) if inside((a + b) / 2, (c + d) / 2)]
        lm.add((xs[0], ys[0], e), (1, 0, 0), (0, 1, 0), xs[-1] - xs[0], ys[-1] - ys[0], fl, cells)
        lm.add((xs[0], ys[-1], H - e), (1, 0, 0), (0, -1, 0), xs[-1] - xs[0], ys[-1] - ys[0], S["ceil"], [(a, b, ys[-1] - ys[0] - d, ys[-1] - ys[0] - c) for a, b, c, d in cells])
        for a, b in zip(poly, poly[1:] + poly[:1]):
            L = math.dist(a, b); u = Vector(((b[0] - a[0]) / L, (b[1] - a[1]) / L, 0)); n = Vector((-u.y, u.x, 0)); ax = "y" if abs(u.x) > .5 else "x"; c = a[1] if ax == "y" else a[0]; hs = []
            for A, C, lo, hi, z0, z1 in S["holes"] + doors:
                if A != ax or abs(C - c) > .06: continue
                t = sorted(((lo - (a[0] if ax == "y" else a[1])) * (u.x if ax == "y" else u.y), (hi - (a[0] if ax == "y" else a[1])) * (u.x if ax == "y" else u.y))); t = [max(0, t[0]), min(L, t[1])]
                if t[1] - t[0] > .05: hs.append((*t, z0, z1))
            T = sorted({0, L, *[x for h in hs for x in h[:2]]}); Z = sorted({0, H, *[x for h in hs for x in h[2:]]})
            cells = [(p, q, r, t) for p, q in zip(T, T[1:]) for r, t in zip(Z, Z[1:]) if not any(h[0] - 1e-6 <= p and q <= h[1] + 1e-6 and h[2] - 1e-6 <= r and t <= h[3] + 1e-6 for h in hs)]
            o = Vector((*b, 0)) + n * e; lm.add(o, -u, (0, 0, 1), L, H, S["wall"], [(L - q, L - p, r, t) for p, q, r, t in cells])
    for A, C, lo, hi, *_ in S["doors"]: lm.add((C - .052, lo, e) if A == "x" else (lo, C - .052, e), (1, 0, 0), (0, 1, 0), *((.104, hi - lo) if A == "x" else (hi - lo, .104)), S["rooms"][0][1])
    # откосы и подоконники
    for A, C, lo, hi, z0, z1 in S["holes"]:
        s = 1 if C > 0 else -1; dep = .115; k = Vector((s, 0, 0)) if A == "x" else Vector((0, s, 0)); t = Vector((0, 1, 0)) if A == "x" else Vector((1, 0, 0)); o = k * abs(C)
        for q, sg in ((lo, 1), (hi, -1)):
            a = o + t * (q + sg * e) + Vector((0, 0, z0)); m = t * sg; u = Vector((-m.y, m.x, 0)); st = a if (u - k).length < .1 else a + k * dep; lm.add(st, u, (0, 0, 1), dep, z1 - z0, S["wall"])
        a = o + t * lo + Vector((0, 0, z1 - e)); u, st = (t, a) if k.cross(t).z > 0 else (-t, a + t * (hi - lo)); lm.add(st + k * dep if False else st, u, k, hi - lo, dep, S["wall"]) if u.cross(k).z < 0 else lm.add(st, k, u, dep, hi - lo, S["wall"])
        if z0 > .1:
            it = F.Item("подоконник"); c = t * (lo + hi) / 2 + k * (abs(C) + .035); w = hi - lo + .03
            it.box(*((.21, w) if A == "x" else (w, .21)), .03, c.x, c.y, z0 - .004, S["sill"], .003)


def door(P, A, C, lo, hi, h, hinge, swing, glazed, mat):
    it = F.Item("дверь"); W = hi - lo; T = .1; m = mat; hd = P["handle"]
    def b(t, d, z, w, th, hh, mm, bv=.002): it.box(*((th, w) if A == "x" else (w, th)), hh, *((C + d, t) if A == "x" else (t, C + d)), z, mm, bv)
    for s, q in ((-1, lo), (1, hi)):
        b(q - s * .004, 0, 0, .012, T + .012, h, m)
        for d in (-1, 1): b(q + s * .033, d * (T / 2 + .007), 0, .07, .014, h + .068, m, .003)
    b((lo + hi) / 2, 0, h - .008, W, T + .012, .012, m)
    for d in (-1, 1): b((lo + hi) / 2, d * (T / 2 + .007), h - .002, W, .014, .07, m, .003)
    lf = F.Item("дверь"); w = W - .03; k = -hinge   # полотно вдоль местного x от петли
    if glazed:
        lf.box(w, .008, h - .03, w / 2, 0, .015, P["shower_glass"], 0); [lf.box(.04, .02, .08, .02, 0, z, P["black"], .002) for z in (.3, 1.5)]; lf.box(.03, .05, .35, w - .06, 0, .85, P["table_top"], .003)
    else:
        lf.box(w, .026, h - .025, w / 2, 0, .008, m, 0)
        for x0, x1 in ((0, .1), (w - .1, w)): lf.box(x1 - x0, .04, h - .025, (x0 + x1) / 2, 0, .008, m, .002)
        for z0, z1 in ((0, .16), (.92, 1.04), (h - .13, h - .018)): lf.box(w - .2, .04, z1 - z0, w / 2, 0, z0 + .008, m, .002)
        for s in (-1, 1): lf.cyl(.024, .008, w - .055, s * .024, .985, hd, rot=(math.pi / 2, 0, 0)); lf.rod((w - .055, s * .02, 1.0), (w - .055, s * .055, 1.0), .008, hd); lf.rod((w - .05, s * .055, 1.0), (w - .17, s * .055, 1.0), .008, hd)
    q = hi - .015 if hinge > 0 else lo + .015; ang = math.radians(83)
    base = Vector((0, k, 0)) if A == "x" else Vector((k, 0, 0)); out = Vector((swing, 0, 0)) if A == "x" else Vector((0, swing, 0)); d = base * math.cos(ang) + out * math.sin(ang)
    P0 = (C + swing * (T / 2 + .012), q) if A == "x" else (q, C + swing * (T / 2 + .012)); lf.place(*P0, math.degrees(math.atan2(d.y, d.x)))


def visible(lo, hi, ax, side, bvh_scene, dg):
    c = (lo + hi) / 2; c[ax] = (hi if side > 0 else lo)[ax] + side * .002; d = Vector((0, 0, 0)); d[ax] = side; o = [i for i in range(3) if i != ax]
    for fx, fy in ((.5, .5), (.2, .3), (.8, .7), (.15, .85), (.85, .15)):
        p = c.copy(); p[o[0]] = lo[o[0]] + (hi - lo)[o[0]] * fx; p[o[1]] = lo[o[1]] + (hi - lo)[o[1]] * fy
        hit, *_ = bpy.context.scene.ray_cast(dg, Vector(p), d, distance=.06)
        if not hit: return True
    return False


def add_panels(lm):
    ob = lm.mesh() if False else None
    lm.pack(); tmp = lm.mesh(); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    for name, lo, hi, mat in PANELS:
        d = hi - lo; ax = int(np.argmin(d)); o = [i for i in range(3) if i != ax]; sides = [s for s in (-1, 1) if visible(lo, hi, ax, s, None, dg)] or [1]
        for s in sides:
            u, v = Vector((0, 0, 0)), Vector((0, 0, 0)); u[o[0]] = 1; v[o[1]] = 1; P0 = Vector(lo); P0[ax] = (hi if s > 0 else lo)[ax]
            if u.cross(v)[ax] * s < 0: P0[o[0]] = hi[o[0]]; u = -u
            lm.add(P0, u, v, d[o[0]], d[o[1]], mat)
        if d[ax] > .007:   # торцы тонкой панели
            it = F.Item(name); o_ = _box(it, *d, *((lo + hi) / 2)[:2], lo[2], mat, 0); bm = bmesh.new(); bm.from_mesh(o_.data); bm.faces.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[f for f in bm.faces if abs(f.normal[ax]) > .5], context="FACES"); bm.to_mesh(o_.data); bm.free()
    bpy.data.objects.remove(tmp)


CANON = {}


def collect():
    """Все предметы → треугольники с нормалями, по материалам."""
    dg = bpy.context.evaluated_depsgraph_get(); out = {}; info = []; seen = set()
    for it in ITEMS:
        lo, hi = np.full(3, 9e9), np.full(3, -9e9)
        for o in it.parts:
            try: o.name
            except ReferenceError: continue
            if o.name in seen: continue
            seen.add(o.name)
            if o.type == "MESH":
                w = o.modifiers.new("wn", "WEIGHTED_NORMAL"); w.keep_sharp = True; w.weight = 100
        bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
        for o in it.parts:
            try: o.name
            except ReferenceError: continue
            ev = o.evaluated_get(dg); me = bpy.data.meshes.new_from_object(ev, depsgraph=dg); me.calc_loop_triangles(); n = len(me.loop_triangles)
            if not n: continue
            M = np.array(o.matrix_world); co = np.zeros(len(me.vertices) * 3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
            N = np.zeros(len(me.loops) * 3, np.float32); me.corner_normals.foreach_get("vector", N); N = N.reshape(-1, 3) @ np.linalg.inv(M[:3, :3]); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-9
            lv = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", lv); tl = np.zeros(n * 3, np.int32); me.loop_triangles.foreach_get("loops", tl)
            if np.linalg.det(M[:3, :3]) < 0: tl = tl.reshape(-1, 3)[:, ::-1].ravel()
            mat = me.materials[0].name if me.materials and me.materials[0] else o.data.materials[0].name; mt = META.get(mat)
            if mt is None: print("нет описания", mat); mt = META[mat] = dict(k="plain", c="#888888", r=.6, m=0)
            mat = CANON.setdefault(json.dumps(mt, sort_keys=True, ensure_ascii=False), mat); mt = META[mat]
            uv = None
            if mt["k"] == "image" and me.uv_layers: uv = np.zeros(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2)[tl]
            ga = ""
            if mt["k"] == "wood": ga = int(np.argmax(np.abs(M[:3, mt["a"]])))
            out.setdefault((mat, ga), []).append((co[lv[tl]], N[tl], uv)); lo, hi = np.minimum(lo, co.min(0)), np.maximum(hi, co.max(0)); bpy.data.meshes.remove(me)
        if hi[0] > lo[0]: info.append([it.name, [round(float(x), 2) for x in (*lo, *hi)]])
    R = {}
    for k, L in out.items():
        P = np.concatenate([a for a, *_ in L]); N = np.concatenate([b for _, b, _ in L]); U = np.concatenate([c if c is not None else np.zeros((len(a), 2)) for a, _, c in L]) if L[0][2] is not None else None
        key = np.concatenate([np.round(P * 4000), np.round(N * 24)] + ([np.round(U * 4000)] if U is not None else []), 1).astype(np.int32); _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); inv = inv.ravel()
        order = np.argsort(first); rank = np.empty_like(order); rank[order] = np.arange(len(order)); first = first[order]; T = rank[inv].reshape(-1, 3); T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
        R[k] = dict(P=P[first].astype(np.float32), N=N[first].astype(np.float32), U=None if U is None else U[first], T=T)
    return R, info


NOSH = ("лоза", "рулонная ткань")


def light_scene(S, R, lamp):
    """Сцена для расчёта: мебель одним телом, коробка дома снаружи, небо или лампы."""
    s = bpy.context.scene
    for it in ITEMS:
        for o in it.parts:
            try: o.hide_render = True
            except ReferenceError: pass
    obs = []
    for nosh in (False, True):
        V, T, NN, mi, mats, spans = [], [], [], [], [], []; off = 0
        for (m, ga), g in R.items():
            k = META[m]["k"]
            if k in ("glass", "glow") or (m in NOSH) != nosh: continue
            mats.append(m); V.append(g["P"]); T.append(g["T"] + off); NN.append(g["N"]); mi += [len(mats) - 1] * len(g["T"]); spans.append(((m, ga), off, len(g["P"]))); off += len(g["P"])
        if not V: continue
        V = np.concatenate(V); T = np.concatenate(T); me = bpy.data.meshes.new("мебель"); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.ravel()); me.loops.add(T.size); me.loops.foreach_set("vertex_index", T.ravel().astype(np.int32)); me.polygons.add(len(T)); me.polygons.foreach_set("loop_start", np.arange(0, T.size, 3, dtype=np.int32)); me.update(calc_edges=True)
        for m in mats:
            me.materials.append(flat(m))
        me.polygons.foreach_set("material_index", np.array(mi, np.int32)); me.polygons.foreach_set("use_smooth", np.ones(len(T), bool)); me.normals_split_custom_set_from_vertices(np.concatenate(NN).tolist())
        me.color_attributes.new("c", "FLOAT_COLOR", "POINT"); me.color_attributes.active_color_index = 0; me.color_attributes.render_color_index = 0
        o = bpy.data.objects.new("мебель", me); s.collection.objects.link(o); o.visible_shadow = not nosh; o["n"] = 1; obs.append((o, spans))
    gray = ashty.principled("снаружи", (.45, .43, .4), 1.); it = F.Item("коробка"); a, b = S["L"] / 2, S["W"] / 2; x0, x1, y0, y1 = S["roof"]
    it.box(x1 - x0, y1 - y0, .15, (x0 + x1) / 2, (y0 + y1) / 2, S["H"] + .3, gray, 0); d = S["deck"]; it.box(d[1] - d[0], d[3] - d[2], .1, (d[0] + d[1]) / 2, 0, -.27, ashty.principled("настил", (.32, .19, .1), 1.), 0)
    it.box(60, 60, .1, 0, 0, -1.6, ashty.principled("трава", (.10, .14, .05), 1.), 0); it.box(S["L"], S["W"], .1, 0, 0, -.2, gray, 0)
    for ax, sg in (("y", -1), ("y", 1), ("x", -1), ("x", 1)):
        L, c = (2 * a, b) if ax == "y" else (2 * b - 2 * S["ext"], a); hs = [(lo, hi, z0, z1) for A, C, lo, hi, z0, z1 in S["holes"] if A == ax and C * sg > 0]
        T = sorted({-L / 2, L / 2, *[x for h in hs for x in h[:2]]}); Z = sorted({-.2, S["H"] + .3, *[x for h in hs for x in h[2:]]}); th = S["ext"] - .02
        for p, q in zip(T, T[1:]):
            for r, t in zip(Z, Z[1:]):
                if any(h[0] - 1e-6 <= p and q <= h[1] + 1e-6 and h[2] - 1e-6 <= r and t <= h[3] + 1e-6 for h in hs): continue
                w = sg * (c - th / 2); it.box(*((q - p, th) if ax == "y" else (th, q - p)), t - r, *(((p + q) / 2, w) if ax == "y" else (w, (p + q) / 2)), r, gray, 0)
    w = bpy.data.worlds.new("небо"); s.world = w; w.use_nodes = True; bg = w.node_tree.nodes["Background"]
    if lamp:
        bg.inputs[1].default_value = 0; seen = []
        for (m, _), g in R.items():
            if META[m]["k"] != "glow": continue
            P, T = g["P"], g["T"]; lab = np.arange(len(P))   # отдельные светильники — по близости
            kd = {}
            for p in P: kd.setdefault(tuple(np.round(p / .35).astype(int)), []).append(p)
            pts = [np.mean(v, 0) for v in kd.values()]; merged = []
            for p in pts:
                for q in merged:
                    if np.linalg.norm(q[0] / q[1] - p) < .3: q[0] += p; q[1] += 1; break
                else: merged.append([p.copy(), 1])
            pw = {"спот": 9., "лампа 2700": 13., "лента 3000": 6., "лента 4000": 7., "пламя": 5., "угли": 4., "лента": 6.}.get(m, 6.)
            if m == "пламя": merged = merged[:1]
            for q, n in merged:
                p = q / n; l = bpy.data.lights.new("л", "POINT"); l.shadow_soft_size = .035; l.energy = pw; l.color = (1, .82, .62) if m not in ("пламя", "угли", "лента") else (1, .5, .2); o = bpy.data.objects.new("л", l); s.collection.objects.link(o); up = m == "спот"; o.location = (p[0], p[1], p[2] - (.05 if up else .02 if m != "пламя" else 0))
                if m == "пламя": o.location = Vector((p[0] - .3, p[1], p[2]))
    else:
        bg.inputs[1].default_value = 1.; bg.inputs[0].default_value = (.93, .98, 1.08, 1)
        for A, C, lo, hi, z0, z1 in S["holes"]:
            l = bpy.data.lights.new("портал", "AREA"); l.shape = "RECTANGLE"; l.size = hi - lo; l.size_y = z1 - z0; l.cycles.is_portal = True; o = bpy.data.objects.new("портал", l); s.collection.objects.link(o); sg = 1 if C > 0 else -1; k = Vector((sg, 0, 0)) if A == "x" else Vector((0, sg, 0)); p = k * (abs(C) + .2); p[1 if A == "x" else 0] = (lo + hi) / 2; p.z = (z0 + z1) / 2; o.location = p; o.rotation_euler = k.to_track_quat("Z", "Y").to_euler()
    return obs


def flat(m):
    q = bpy.data.materials.new("р " + m); q.use_nodes = True; c = META[m]["c"]; c = c[len(c) // 2] if isinstance(c, list) else c; b = q.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*ashty.hexc(c), 1); b.inputs["Roughness"].default_value = 1.; b.inputs["Specular IOR Level"].default_value = 0.; return q


def probes(R, obs):
    """По маленькому треугольнику на вершину: чуть отступает от ребра внутрь грани и от поверхности.
    Точки, упёртые в соседнюю деталь, помечаются и потом берут свет у соседей."""
    from mathutils.bvhtree import BVHTree
    keys = [k for _, sp in obs for k, *_ in sp]; P = np.concatenate([R[k]["P"] for k in keys]).astype(np.float64); N = np.concatenate([R[k]["N"] for k in keys]).astype(np.float64); off = np.cumsum([0] + [len(R[k]["P"]) for k in keys]); T = np.concatenate([R[k]["T"] + o for k, o in zip(keys, off)])
    ln = np.linalg.norm(N, axis=1, keepdims=True); N = np.where(ln > 1e-3, N / np.maximum(ln, 1e-3), (0, 0, 1)); cen = P[T].mean(1); fn = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]); ar = np.linalg.norm(fn, axis=1) + 1e-12
    acc = np.zeros_like(P); w = np.zeros(len(P))
    for c in range(3): np.add.at(acc, T[:, c], (cen - P[T[:, c]]) * ar[:, None]); np.add.at(w, T[:, c], ar)
    d = acc / np.maximum(w, 1e-12)[:, None]; d -= N * (d * N).sum(1, keepdims=True); L = np.linalg.norm(d, axis=1, keepdims=True); d *= np.minimum(.4, .03 / np.maximum(L, 1e-6)); C = P + d + N * .003
    a = np.cross(N, np.where(np.abs(N[:, 2:3]) < .8, (0, 0, 1.), (1., 0, 0))); a /= np.linalg.norm(a, axis=1, keepdims=True); b = np.cross(N, a); z = np.minimum(.006, .3 * L + .0005)
    V = np.stack([C + a * z, C + (-.5 * a + .866 * b) * z, C + (-.5 * a - .866 * b) * z], 1).reshape(-1, 3); me = bpy.data.meshes.new("пробы"); n = len(P); me.vertices.add(3 * n); me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.add(3 * n); me.loops.foreach_set("vertex_index", np.arange(3 * n, dtype=np.int32)); me.polygons.add(n); me.polygons.foreach_set("loop_start", np.arange(0, 3 * n, 3, dtype=np.int32)); me.update(calc_edges=True)
    me.materials.append(ashty.principled("проба", (.5, .5, .5), 1.)); me.color_attributes.new("c", "FLOAT_COLOR", "POINT"); me.color_attributes.active_color_index = 0; me.color_attributes.render_color_index = 0
    o = bpy.data.objects.new("пробы", me); bpy.context.scene.collection.objects.link(o)
    for k in ("camera", "diffuse", "glossy", "transmission", "volume_scatter", "shadow"): setattr(o, "visible_" + k, False)
    bvh = BVHTree.FromPolygons(P.tolist(), T.tolist()); bad = np.zeros(n, bool)
    for i in range(n):
        h = bvh.ray_cast(Vector(C[i]), Vector(N[i]), .4)
        if h[0] is not None and (h[3] < .03 or Vector(N[i]).dot(h[1]) > .05): bad[i] = True   # вплотную к детали или внутри неё
    print("пробы", n, "закрыто", int(bad.sum()), flush=True); return o, keys, off, bad, T


def fill_hidden(c, bad, T, P, N):
    """Закрытым вершинам — свет ближайших открытых в той же плоскости."""
    ok = np.flatnonzero(~bad); kd = kdtree.KDTree(len(ok)); [kd.insert(P[i], j) for j, i in enumerate(ok)]; kd.balance()
    for i in np.flatnonzero(bad):
        q = [ok[j] for _, j, dist in kd.find_n(P[i], 12) if dist < .5]; w = [j for j in q if N[j] @ N[i] > .8] or q
        if w: c[i] = np.median(c[w[:5]], 0)
    return c


def run_bake(lm, shell, obs, spp, R, old=None):
    s = bpy.context.scene; s.render.engine = "CYCLES"; s.cycles.device = "CPU"; s.cycles.samples = spp; s.cycles.max_bounces = 7; s.cycles.diffuse_bounces = 7; s.cycles.use_denoising = False; s.cycles.sample_clamp_indirect = 4; s.cycles.use_adaptive_sampling = False; bk = s.render.bake; bk.use_pass_direct = bk.use_pass_indirect = True; bk.use_pass_color = False; bk.margin = 3
    im = bpy.data.images.new("lm", *lm.size, float_buffer=True)
    real = list(shell.data.materials)
    for i, m in enumerate(real): shell.data.materials[i] = flat(m.name)
    for m in shell.data.materials:
        t = m.node_tree.nodes.new("ShaderNodeTexImage"); t.image = im; m.node_tree.nodes.active = t; [setattr(n, "select", n == t) for n in m.node_tree.nodes]
    sel = lambda o: ([x.select_set(False) for x in bpy.context.selected_objects], o.select_set(True), setattr(bpy.context.view_layer, "objects", None) if False else setattr(bpy.context.view_layer.objects, "active", o))
    t = time.time(); sel(shell); old is None and bpy.ops.object.bake(type="DIFFUSE", target="IMAGE_TEXTURES", use_clear=True); print("карта", round(time.time() - t), "с", flush=True)
    img = np.zeros(lm.size[0] * lm.size[1] * 4, np.float32); im.pixels.foreach_get(img); print('нечисел', np.isnan(img).sum()); img = np.nan_to_num(img.reshape(lm.size[1], lm.size[0], 4)[..., :3], posinf=0.); res = {}
    if old is not None: img = old
    o, keys, off, bad, T = probes(R, obs); t = time.time(); s.cycles.samples = max(4, round(spp / 1.5)); sel(o); bpy.ops.object.bake(type="DIFFUSE", target="VERTEX_COLORS"); n = len(o.data.vertices); print("вершины", n // 3, round(time.time() - t), "с", flush=True)
    c = np.zeros(n * 4, np.float32); o.data.color_attributes[0].data.foreach_get("color", c); c = np.nan_to_num(c, posinf=0.).reshape(-1, 3, 4)[..., :3].mean(1)
    P = np.concatenate([R[k]["P"] for k in keys]); N = np.concatenate([R[k]["N"] for k in keys]); c = fill_hidden(c, bad, T, P, N)
    for k, a, b in zip(keys, off, off[1:]): res[k] = c[a:b]
    for i, m in enumerate(real): shell.data.materials[i] = m
    return img, res


def smooth_vertices(R, res, rad=.05):
    """Шум расчёта убираем усреднением по соседям с близкой нормалью."""
    for k, c in res.items():
        P, N = R[k]["P"], R[k]["N"]; n = len(P); kd = kdtree.KDTree(n); [kd.insert(p, i) for i, p in enumerate(P.tolist())]; kd.balance(); o = c.copy()
        for i in range(n):
            near = kd.find_n(P[i], 14); q = [j for _, j, d in near if d < rad and N[j] @ N[i] > .8]
            o[i] = np.median(c[q], 0) if len(q) > 3 else c[q].mean(0) if q else c[i]
        res[k] = flat_fit(P, N, o, kd)


def flat_fit(P, N, c, kd):
    """Щиты с редкой сеткой (дверцы, шторы): отдельные точки попадают в щели и дают пятна.
    Свет на них — плавный наклон, подобранный по всем точкам плоскости с отбрасыванием выбросов."""
    n = len(P); cell = np.round(P / .04).astype(int); plane = {}; o = c.copy(); done = np.zeros(n, bool)
    for i in range(n): plane.setdefault((tuple(np.round(N[i], 1) + 0.), round(float(P[i] @ N[i]) / .03)), []).append(i)
    for (nv, _), ids in plane.items():
        if max(abs(x) for x in nv) < .95: continue
        ids = np.array(ids); _, u = np.unique(cell[ids], axis=0, return_index=True); q = ids[u]
        if len(q) < 6: continue
        D = np.linalg.norm(P[q][:, None] - P[q][None], axis=2)
        sparse = ((D < .13).sum(1) < 6); near = {tuple(cell[a]): k for k, a in enumerate(q)}
        for k in np.flatnonzero(sparse):
            m = D[k] < .75
            if m.sum() < 6: continue
            X = np.c_[np.ones(m.sum()), P[q[m]] - P[q[k]]]; g = np.exp(-(D[k][m] / .35) ** 2); Y = c[q[m]]; L = Y.mean(1); r = np.abs(L - np.median(L)); w = g / (1 + (r / (np.median(r) + 1e-6)) ** 2)
            for _ in range(4):
                W = w[:, None]; A = X.T @ (X * W) + np.diag([1e-6, .02, .02, .02]) * w.sum(); B = np.linalg.solve(A, X.T @ (Y * W)); r = np.abs(Y - X @ B).mean(1); w = g / (1 + (r / (np.median(r) + 1e-6)) ** 2)
            v = np.clip(B[0], Y.min(0), Y.max(0)); same = ids[(cell[ids] == cell[q[k]]).all(1)]; o[same] = v
    return o


def oidn(img):
    """Очистка от шума библиотекой Intel OIDN, которая идёт вместе с bpy."""
    import ctypes as C, glob
    lib = next(q for d in sys.path for q in glob.glob(os.path.join(d, "bpy", "lib", "libOpenImageDenoise.so*")))
    L = C.CDLL(lib); vp = C.c_void_p; [setattr(getattr(L, n), "restype", vp) for n in ("oidnNewDevice", "oidnNewFilter")]
    dev = vp(L.oidnNewDevice(1)); L.oidnCommitDevice(dev); a = np.ascontiguousarray(img, np.float32); out = np.zeros_like(a); h, w = a.shape[:2]; err = C.c_char_p()
    for kind in (b"RTLightmap", b"RT"):
        f = vp(L.oidnNewFilter(dev, kind)); z = C.c_size_t
        for n, x in ((b"color", a), (b"output", out)): L.oidnSetSharedFilterImage(f, n, x.ctypes.data_as(vp), 3, z(w), z(h), z(0), z(0), z(0))
        if kind == b"RT": L.oidnSetFilterBool(f, b"hdr", True)
        L.oidnCommitFilter(f); L.oidnExecuteFilter(f)
        if not L.oidnGetDeviceError(dev, C.byref(err)) and out.max() > 0: print("OIDN", kind.decode()); return out
        print("OIDN", kind.decode(), err.value)
    return img


def despeckle(a):
    """Яркие и чёрные одиночные точки → медиана соседей."""
    p = np.pad(a, ((1, 1), (1, 1), (0, 0)), "edge"); n = np.stack([p[1 + i:p.shape[0] - 1 + i, 1 + j:p.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j]); m = np.median(n, 0); l, k = a.mean(-1), m.mean(-1)
    bad = (l > 1.35 * k + .002) | (l < .6 * k); return np.where(bad[..., None], m, a)


def smooth_map(lm, img):
    """Чистим каждую поверхность отдельно: края не смешиваются с соседями по атласу."""
    big = np.zeros_like(img); rect = []
    for i, q in enumerate(lm.q):
        x, y, r = lm.pos[i]; a, b = (math.ceil(k * lm.D) + 1 for k in q[3:5]); rect.append((x, y, *((b, a) if r else (a, b))))
        x, y, a, b = rect[-1]; R_ = img[y:y + b, x:x + a].copy(); L0 = R_.mean(-1); hole = L0 < 1e-5; edge = np.ones_like(hole); edge[1:-1, 1:-1] = False; hole |= edge   # крайние точки покрыты наполовину
        if hole.any() and not hole.all():   # пустоты (проёмы) заливаем соседями, иначе тянут чёрное
            acc = R_ * ~hole[..., None]; w = (~hole).astype(np.float32)
            for _ in range(10):
                pa = np.pad(acc, ((1, 1), (1, 1), (0, 0))); pw = np.pad(w, 1); na = sum(pa[1 + i:pa.shape[0] - 1 + i, 1 + j:pa.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)); nw = sum(pw[1 + i:pw.shape[0] - 1 + i, 1 + j:pw.shape[1] - 1 + j] for i in (-1, 0, 1) for j in (-1, 0, 1)); m = (w == 0) & (nw > 0); acc[m] = na[m] / nw[m][:, None]; w[m] = 1
            R_ = acc
        x0, y0 = max(x - 2, 0), max(y - 2, 0); x1, y1 = min(x + a + 2, img.shape[1]), min(y + b + 2, img.shape[0]); big[y0:y1, x0:x1] = np.pad(R_, ((y - y0, y1 - y - b), (x - x0, x1 - x - a), (0, 0)), "edge")
    out = oidn(big); res = big.copy()
    if os.environ.get('LMQ'): [print('пл', q[5].name, [round(float(v), 2) for v in (*q[0], *q[1], *q[2])], round(q[3], 2), round(q[4], 2), 'св', round(float(img[t[1]:t[1] + t[3], t[0]:t[0] + t[2]].mean()), 4)) for q, t in zip(lm.q, rect)]
    for x, y, a, b in rect: Q = out[y:y + b, x:x + a]; res[y - 1:y + b + 1, x - 1:x + a + 1][:b + 2, :a + 2] = np.pad(Q, ((1, 1), (1, 1), (0, 0)), "edge")[:res[y - 1:y + b + 1, x - 1:x + a + 1].shape[0], :res[y - 1:y + b + 1, x - 1:x + a + 1].shape[1]]
    return res


b64 = lambda a: base64.b64encode(a).decode()


def jpeg(arr, q=88):
    from PIL import Image
    f = io.BytesIO(); Image.fromarray(arr).save(f, "JPEG", quality=q, subsampling=0, optimize=True); return b64(f.getvalue())


def main():
    a = argparse.ArgumentParser(); a.add_argument("--part", default="house"); a.add_argument("--spp", type=int, default=160); a.add_argument("--dry", action="store_true"); a.add_argument("--out"); a.add_argument("--cache"); a.add_argument("--verts", action="store_true"); a.add_argument("--pass", dest="ps", default="both"); A = a.parse_args(); t0 = time.time(); lm = LM()
    if A.part == "house":
        ashty.reset(); P = variants.make("C"); interior.VIEW = "bake"; S = house_spec(P)
        interior.finishes(P); [f(P) for f in (interior.living, interior.bedroom, interior.kids, interior.hall, interior.shower_room, interior.wc, terrace.terrace)]
        PANELS[:] = [p for p in PANELS if p[0] not in ("порог",)]
    else:
        ashty.reset(); r = bath.reset; bath.reset = lambda: None; keep = {}
        class Ex:
            off = 0
            def __init__(s, *a): s.off = 85; s.house = s.bath = None
            def load(s, *a): pass
        bath.Export = Ex; bath.outside.Mats = lambda ex: None
        ob, op, ot = bath.outside.boards, F.plaster, F.tiles
        P = bath.scene_bath("", "rest", ("rest", "steam", "wash"))
        mm = {m.name: m for m in bpy.data.materials}; S = bath_spec(P, (mm["белёная стена"], mm["пол бани"], mm["керамогранит"], mm["потолок"] if META.get("потолок", {}).get("k") == "planks" else mm["потолок.001"]))
    for d in S["doors"]: door(P, *d, P["table_top"] if A.part == "house" else P["bunk"])
    build(S, lm); add_panels(lm); lm.pack(); shell = lm.mesh(); R, info = collect(); nv = sum(len(g["P"]) for g in R.values()); nt = sum(len(g["T"]) for g in R.values())
    print(f"{A.part}: вершин {nv}, треугольников {nt}, материалов {len(R)}, атлас {lm.size}, сборка {time.time() - t0:.0f} с", flush=True)
    for k, g in sorted(R.items(), key=lambda x: -len(x[1]["P"]))[:14]: print("  ", k, len(g["P"]), len(g["T"]))
    out = pathlib_out = A.out or os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets", f"interior-{A.part}.json")
    if A.dry: json.dump(info, open("/dev/stdout", "w"), ensure_ascii=False) if False else None; return
    L = {}
    for lamp in ((0, 1) if A.ps == "both" else (int(A.ps),)):
        before = set(bpy.data.objects); obs = light_scene(S, R, lamp); 
        raw = A.cache and f"{A.cache}/{A.part}-{lamp}-{A.spp}.npz"; n = sum(len(g["P"]) for g in R.values())
        z = np.load(raw, allow_pickle=True) if raw and os.path.exists(raw) and not A.verts else None
        if z and z["n"] == n: img, res = z["img"], z["res"].item()
        else:
            old = np.load(raw)["img"] if A.verts else None   # --verts: карта стен из кэша, пересчитать только мебель
            img, res = run_bake(lm, shell, obs, A.spp, R, old)
            if raw: np.savez(raw, img=img, res=np.array(res, dtype=object), n=n)
        smooth_vertices(R, res); L[lamp] = (smooth_map(lm, img), res)
        for o in set(bpy.data.objects) - before: bpy.data.objects.remove(o)
        ITEMS.pop()
        print("проход", lamp, round(time.time() - t0), "с", flush=True)
    if A.ps != "both": return
    J = dict(part=A.part, mats={}, info=info, images={k: jpeg(v, 85) for k, v in IMAGES.items() if any(META[m].get("img") == k for m, _ in R)}, lm=dict(size=lm.size)); blob = bytearray()
    def put(arr):   # по байтам: старшие и младшие отдельно — так лучше сжимается
        arr = np.ascontiguousarray(arr); w = arr.itemsize; o = len(blob); blob.extend(arr.view(np.uint8).reshape(-1, w).T.tobytes()); return [o, arr.size]
    ref = [float(np.percentile(np.concatenate([L[l][0].reshape(-1, 3)] + [c for c in L[l][1].values()]), 99.7)) for l in (0, 1)]; J["range"] = ref
    enc = lambda c, l: np.round(255 * np.sqrt(np.clip(c / ref[l], 0, 1))).astype(np.uint8)
    J["lm"]["day"], J["lm"]["lamp"] = (jpeg(enc(L[l][0], l)) for l in (0, 1)); G = J["meshes"] = []
    allp = np.concatenate([g["P"] for g in R.values()] + [np.array([tuple(v.co) for v in shell.data.vertices])]); lo, hi = allp.min(0) - .01, allp.max(0) + .01; J["lo"], J["step"] = lo.round(4).tolist(), float((hi - lo).max() / 65535)
    q16 = lambda P: np.round((P - lo) / J["step"]).astype(np.uint16)
    def emit(m, ga, P, N, T, extra):
        J["mats"].setdefault(m, META[m]); p = q16(P).astype(np.int32); dp = np.diff(p, axis=0, prepend=np.zeros((1, 3), np.int32)).astype(np.int16); n8 = np.round(N * 127).astype(np.int8); f = T.ravel().astype(np.int32); df = np.diff(f, prepend=0).astype(np.int32)
        G.append(dict(m=m, a=ga, v=len(P), p=[put(dp[:, i]) for i in range(3)], n=[put(n8[:, i]) for i in range(3)], i=put(df), **extra))
    for (m, ga), g in R.items():
        e = {}
        if g["U"] is not None: e["uv"] = [put(np.round(np.clip(g["U"][:, i], 0, 1) * 65535).astype(np.uint16)) for i in (0, 1)]
        if (m, ga) in L[0][1]:
            e["l"] = [[put(enc(L[l][1][(m, ga)], l)[:, i]) for i in range(3)] for l in (0, 1)]
        emit(m, ga, g["P"], g["N"], g["T"], e)
    me = shell.data; uv = np.zeros(len(me.loops) * 2, np.float32); me.uv_layers[0].data.foreach_get("uv", uv); uv = uv.reshape(-1, 2); co = np.array([tuple(v.co) for v in me.vertices])
    for mi, m in enumerate(me.materials):
        fs = [p for p in me.polygons if p.material_index == mi]; ix = np.array([list(p.vertices) for p in fs]); P_ = co[ix.ravel()]; N_ = np.repeat(np.array([tuple(p.normal) for p in fs]), 4, 0); U_ = uv[np.array([list(p.loop_indices) for p in fs]).ravel()]; k = np.arange(len(fs))[:, None] * 4; T_ = np.concatenate([k + [0, 1, 2], k + [0, 2, 3]], 1).reshape(-1, 3)
        emit(m.name, "", P_, N_, T_, dict(lm=[put(np.round(U_[:, i] * 65535).astype(np.uint16)) for i in (0, 1)]))
    # яркость комнат для привыкания глаза: медиана света по стенам, полу и потолку
    J["lum"] = []; g = (np.arange(5) + .5) / 5
    for r in S["rooms"]:
        x0, y0 = np.min(r[0], 0); x1, y1 = np.max(r[0], 0); smp = []
        for p in me.polygons:
            c = np.array(p.center) + np.array(p.normal) * .03; ix = list(p.vertices); q = uv[list(p.loop_indices)]
            if len(ix) != 4 or not (x0 < c[0] < x1 and y0 < c[1] < y1): continue
            if (x1 - x0) * (y1 - y0) > 20 and not (c[1] < .9 or -3.8 < c[0] < -.55): continue
            for a in g:
                for b in g: t = (q[0] * (1 - a) + q[1] * a) * (1 - b) + (q[3] * (1 - a) + q[2] * a) * b; smp.append((t[0], t[1], p.area))
        smp = np.array(smp); px = np.clip((smp[:, :2] * lm.size).astype(int), 0, np.array(lm.size) - 1); o = np.argsort(L[0][0][px[:, 1], px[:, 0]] @ (.3, .6, .1)); row = []
        for l in (0, 1):
            v = L[l][0][px[:, 1], px[:, 0]] @ np.array((.3, .6, .1)); o = np.argsort(v); w = np.cumsum(smp[o, 2]); row.append(round(float(v[o][np.searchsorted(w, w[-1] / 2)]), 4))
        J["lum"].append(row)
    print("яркость комнат", J["lum"])
    J["doors"] = [list(d) for d in S["doors"]]; J["rooms"] = [r[0] for r in S["rooms"]]; J["holes"] = [list(h) for h in S["holes"]]; J["H"] = S["H"]
    J["bin"] = b64(gzip.compress(bytes(blob), 9)); json.dump(J, open(out, "w"), ensure_ascii=False, separators=(",", ":")); print("готово", os.path.getsize(out) // 1024, "кБ, данные", len(blob) // 1024, "→", len(J["bin"]) // 1024, "кБ; диапазоны", ref, "всего", round(time.time() - t0), "с")


main()
