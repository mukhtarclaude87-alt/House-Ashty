"""Вещи своими руками из простых материалов: пень, казан, канат, рейка, спилы, ветки, известь.
Оси как в furniture.py: спинка у −Y, лицо к +Y, пол Z=0."""
import math, random
import bpy, numpy as np
from mathutils import Matrix, Vector
import furniture as F
from ashty import *


def rings(seed, dark, light, bark, cracks=3, n=256):
    """Торец бревна: годовые кольца, сердцевина, трещины от сушки."""
    rr = np.random.default_rng(seed); yy, xx = np.mgrid[:n, :n] / (n - 1) * 2 - 1; ox, oy = rr.uniform(-.13, .13, 2); x, y = xx - ox * (1 - np.hypot(xx, yy)), yy - oy * (1 - np.hypot(xx, yy))
    a = np.arctan2(y, x); r = np.hypot(x, y) * (1 + sum(rr.uniform(.01, .03) * np.sin(k * a + rr.uniform(0, 6)) for k in (2, 3, 5)))
    t = np.cumsum(rr.uniform(.6, 1.6, 60)); w = np.interp(r, np.linspace(0, 1.05, 60), t); s = (w % 1.) ** 2.2
    c = [np.array([int(h[i:i+2], 16) / 255 for i in (1, 3, 5)]) for h in (dark, light, bark)]
    k = np.clip(.25 + .5 * s + .28 * np.clip(1 - r * 1.5, 0, 1) + rr.normal(0, .03, (n, n)), 0, 1)[..., None]; im = c[1] * (1 - k) + c[0] * k
    for i in range(cracks):
        b = rr.uniform(-3.1, 3.1); d = np.abs((a - b + np.pi) % (2 * np.pi) - np.pi) * r; im[(d < .012 * np.clip(r * 1.4 - .15, 0, 1)) & (r < rr.uniform(.75, .97))] *= .35
    e = np.clip((r - .93) / .05, 0, 1)[..., None]; return np.clip(im * (1 - e) + c[2] * e, 0, 1).astype(np.float32)


def mats(P):
    """Материалы поделок — один раз на сцену."""
    if "craft" in P: return P["craft"]
    W = lambda n, t, r=.55, s=1.: [F.wood(n, tuple(hexc(x) for x in t), i, r, s) for i in range(3)]
    C = dict(ends=[F.image_mat("спил%d" % i, rings(11 + i, *q), .62) for i, q in enumerate((("#9C6B3E", "#DDB280", "#5A4230"), ("#B07C48", "#EBCB9C", "#6B5038"), ("#8E5A38", "#CB8F60", "#4A3426")))],
             trunk=W("ствол", ("#8E6540", "#A97D52", "#C09567"), .6, .8), slab=W("плаха", ("#7A5233", "#94683F", "#AC7F52"), .5, .7), lath=W("рейка лиственница", ("#A36F42", "#BB8655", "#CC9A69"), .55),
             branch=principled("ветка ошкуренная", hexc("#A98860"), .7), iron=principled("чугун", hexc("#232323"), .55, .55), copper=principled("медь", hexc("#B4683F"), .3, 1.), stone=F.plaster("валун", hexc("#77736B"), .9, .5, .2, 20),
             rope=F.fabric("канат джут", hexc("#B8935F"), 200, .9, .22, .1, coarse=True), ropes=[F.fabric("канат%d" % i, hexc(h), 200, .9, .2, .1, coarse=True) for i, h in enumerate(("#E3D6BC", "#C39A62", "#A4552F", "#6E4A30", "#3A2C24"))],
             linen=F.fabric("мешковина", hexc("#D8C8A8"), 160, .8, .1, .1, coarse=True), relief=F.plaster("лепнина", hexc("#EFE4CD"), .93, .4, .05, 8.), burnt=principled("обожжённая доска", hexc("#3A291D"), .85))
    P["craft"] = C; return C


def blob(R, rr, n=20, k=.05):
    """Неровная окружность — как у настоящего ствола."""
    f = [(q, rr.uniform(.2, 1) * k, rr.uniform(0, 6.28)) for q in (2, 3, 5)]; return [R * (1 + sum(b * math.sin(q * 6.2832 * i / n + p) for q, b, p in f)) for i in range(n)]


def disc(it, prof, z, mat, M=Matrix(), down=False):
    """Плоский торец с рисунком колец."""
    n = len(prof); V = [(0, 0, 0)] + [(r * math.cos(6.2832 * i / n), r * math.sin(6.2832 * i / n), 0) for i, r in enumerate(prof)]; Fa = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]
    if down: Fa = [f[::-1] for f in Fa]
    me = bpy.data.meshes.new(it.name); me.from_pydata(V, [], Fa); uv = me.uv_layers.new(name="uv"); q = max(prof)
    for l in me.loops: p = V[l.vertex_index]; r = prof[l.vertex_index - 1] if l.vertex_index else 1; k = math.hypot(p[0], p[1]) / r * .5 if l.vertex_index else 0; a = math.atan2(p[1], p[0]); uv.data[l.index].uv = (.5 + k * math.cos(a), .5 + k * math.sin(a))
    me.update(); return it.add(me, mat, M @ Matrix.Translation((0, 0, z)), False)


def trunk(it, prof, h, mat, z=0, M=Matrix(), taper=.06, lev=4, x=0, y=0):
    """Боковина пня: чуть шире внизу."""
    n = len(prof); V = []; Fa = []
    for j in range(lev + 1):
        t = j / lev; s = 1 + taper * (1 - t) ** 2
        V += [(x + r * s * math.cos(6.2832 * i / n), y + r * s * math.sin(6.2832 * i / n), z + h * t) for i, r in enumerate(prof)]
    for j in range(lev): Fa += [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for i in range(n)]
    me = bpy.data.meshes.new(it.name); me.from_pydata(V, [], Fa); me.update(); return it.add(me, mat, M)


def stump(P, d=.4, h=.46, seed=1, name="пень"):
    """Тумба или табурет из пня: ошкурен, масло, снизу войлок."""
    C = mats(P); it = F.Item(name); rr = random.Random(seed); p = blob(d / 2, rr, 24, .035)
    it.cyl(d * .36, .02, 0, 0, 0, P["black"]); trunk(it, p, h - .02, C["trunk"][2], .02); disc(it, p, h, C["ends"][seed % 3]); return it


def slab_table(P, w=.92, d=.66):
    """Журнальный столик: спил ствола на трёх сварных ногах."""
    C = mats(P); it = F.Item("столик"); rr = random.Random(4); p = blob(w / 2, rr, 32, .05); S = Matrix.Diagonal((1, d / w, 1, 1))
    trunk(it, p, .065, C["trunk"][2], .335, S, 0, 1); disc(it, p, .4, C["ends"][0], S); disc(it, p, .335, C["trunk"][0], S, True)
    for a in (.6, 2.7, 4.7):
        x, y = .3 * math.cos(a), .2 * math.sin(a)
        for s in (-.3, .3): it.rod((x * 1.25, y * 1.3, 0), (x * .8 + .09 * math.cos(a + 1.57) * s * 3, y * .8 + .09 * math.sin(a + 1.57) * s * 3, .335), .007, P["steel"], 8)
    return it


def lath_lamp(P, L=1.3, drop=.92):
    """Люстра-хребет: рейки разной длины повторяют горы за окном. Начало — потолок."""
    C = mats(P); it = F.Item("люстра из реек"); rr = random.Random(8); n = 27
    ridge = lambda t: .12 + .15 * math.exp(-((t - .3) / .13) ** 2) + .24 * math.exp(-((t - .66) / .11) ** 2) + .05 * math.sin(t * 21)
    top = -drop + .02
    for y in (-.13, .13): it.box(L, .02, .02, 0, y, top, P["steel"], .001)
    for x in (-L / 2, 0, L / 2): it.box(.02, .28, .02, x, 0, top, P["steel"], .001)
    for x in (-.42, .42): it.rod((x, 0, top), (x, 0, 0), .003, P["black"], 6); it.cyl(.035, .02, x, 0, -.02, P["black"])
    for i in range(n):
        t = i / (n - 1); x = (t - .5) * (L - .03)
        for y, k in ((-.13, 1.), (.13, .8)): h = ridge(t if y < 0 else 1 - t * .92) * k + rr.uniform(0, .02); it.box(.03, .016, h + .05, x, y * 1.12, top - h, C["lath"][2], .001)
    for x in (-.4, 0, .4): it.cyl(.012, .06, x, 0, top - .05, P["black"]); it.lathe([(0, 0), (.026, .02), (.03, .045), (.014, .075), (0, .08)], x, 0, top - .13, P["bulb"], 16)
    return it


def rope_picture(P, w=1.32, h=.78, seed=2):
    """Горы из каната: слоями уложены верёвки пяти цветов. Центр — середина, лицо к +Y."""
    C = mats(P); it = F.Item("картина из каната"); rr = np.random.default_rng(seed); it.box(w, .018, h, 0, .009, -h / 2, C["linen"], 0)
    for s in (-1, 1): it.box(.03, .035, h + .06, s * (w / 2 + .015), .0175, -h / 2 - .03, C["slab"], .002); it.box(w, .035, .03, 0, .0175, (h / 2 if s > 0 else -h / 2 - .03), C["slab"], .002)
    r = .0075; X = np.linspace(-w / 2 + .012, w / 2 - .012, 23)
    def ridge(base, amp, k): f = rr.uniform(0, 6, 5); return base + sum(np.sin(X / w * 6.28 * q * k + f[i]) * amp / q ** 1.05 for i, q in enumerate((.7, 1.3, 2.4, 4.1, 6.5)))
    R = [ridge(.12, .07, 1.), ridge(-.03, .06, 1.2), ridge(-.17, .04, 1.1), ridge(-.27, .02, .8)]; col = [1, 2, 3, 4]
    for j, top in enumerate(R):
        low = R[j + 1] if j + 1 < len(R) else np.full_like(X, -h / 2)
        for i in range(12 if j < 3 else 8):
            y = top - i * 2 * r; ok = (y > low + r) & (y > -h / 2 + r)
            for a in np.split(np.arange(len(X)), np.where(~ok)[0]):
                a = a[ok[a]]
                if len(a) > 2: it.tube([Vector((X[q], .024 + .001 * j, y[q])) for q in a], r, C["ropes"][col[j]] if i or j else C["ropes"][0])
    s = [Vector((.33 + .0048 * a * math.cos(a), .024, .245 + .0048 * a * math.sin(a))) for a in np.arange(.6, 17.5, .55)]; it.tube(s, r, C["ropes"][2]); return it


def driftwood_lamp(P):
    """Торшер: коряга из ручья в плоском валуне, льняной абажур."""
    C = mats(P); it = F.Item("торшер"); it.lathe([(0, 0), (.15, 0), (.17, .03), (.15, .065), (.08, .08), (0, .082)], 0, 0, 0, C["stone"], 18, Matrix.Diagonal((1, .82, 1, 1)))
    it.tube([Vector(p) for p in ((0, 0, .06), (.03, .02, .3), (-.05, .0, .6), (.02, -.03, .9), (-.01, .01, 1.2), (0, 0, 1.4))], .02, C["branch"]); it.tube([Vector(p) for p in ((-.04, 0, .55), (-.12, .03, .72), (-.13, .05, .9), (-.17, .04, 1.02))], .01, C["branch"]); it.tube([Vector(p) for p in ((.02, -.02, .82), (.09, -.05, .95), (.1, -.03, 1.1))], .009, C["branch"])
    it.lathe([(.11, .24), (.19, 0), (.187, 0), (.107, .237)], 0, 0, 1.34, C["linen"]); it.lathe([(0, 0), (.03, .02), (.03, .05), (0, .07)], 0, 0, 1.41, P["bulb"], 20); return it


def half_log(P, L=.95, r=.18, h=.43):
    """Скамья: полубревно на сварных ногах. Длина вдоль X."""
    C = mats(P); it = F.Item("скамья"); n = 9; pr = [(r * math.cos(math.pi + math.pi * i / n) * (1.03 if i % 3 else .98), r * .8 * math.sin(math.pi + math.pi * i / n)) for i in range(n + 1)]
    V = [(x, a, h + b) for x in (-L / 2, 0, L / 2) for a, b in pr]; m = n + 1; Fa = [(j * m + i, (j + 1) * m + i, (j + 1) * m + i + 1, j * m + i + 1) for j in range(2) for i in range(n)]
    me = bpy.data.meshes.new(it.name); me.from_pydata(V, [], Fa); me.update(); it.add(me, C["trunk"][0]); it.box(L, 2 * r * .99, .012, 0, 0, h - .004, C["slab"], .004)
    for s in (-1, 1):   # торцы
        p = [(s * L / 2, a, h + b) for a, b in pr]; me = bpy.data.meshes.new(it.name); me.from_pydata(p, [], [tuple(range(m))[::s]]); uv = me.uv_layers.new(name="uv")
        for l in me.loops: a, b = pr[l.vertex_index]; uv.data[l.index].uv = (.5 + a / r * .48, .5 + b / r * .48 / .8)
        me.update(); it.add(me, C["ends"][1], Matrix(), False)
        for q in (-1, 1): it.rod((s * L * .36, q * .16, 0), (s * L * .33, q * .07, h - .13), .012, P["steel"], 8, True)
        it.rod((s * L * .36, -.15, .02), (s * L * .36, .15, .02), .01, P["steel"], 8, True)
    return it


def branch_hooks(P, L=1.05, n=5, seed=3):
    """Вешалка: доска с необрезным краем и рогатины. Лицо к +Y, середина доски — Z=0."""
    C = mats(P); it = F.Item("вешалка из веток"); rr = random.Random(seed); it.box(L, .028, .13, 0, .014, -.065, C["slab"], .008)
    for i in range(n):
        x = -L / 2 + L / n * (i + .5); a, b = rr.uniform(-.03, .03), rr.uniform(.05, .08)
        it.tube([Vector(p) for p in ((x, .02, -.03), (x + a * .3, .06, -.035), (x + a, .1, .0), (x + a * 1.6, .115, b))], .011, C["branch"]); it.tube([Vector(p) for p in ((x + a * .3, .05, -.035), (x - .03 - a, .08, -.02), (x - .05 - a, .09, .03))], .008, C["branch"])
    return it


def kazan(P, d=.34, h=.16):
    """Раковина из чугунного казана на плахе; трубка и вентиль из меди. Стена — Y=0, вперёд +Y."""
    C = mats(P); it = F.Item("казан"); R = d / 2; y = R + .015; z = .665; t = [i / 9 * math.pi / 2 for i in range(10)]
    it.box(.56, y + R * .72, .05, 0, (y + R * .72) / 2, z - .05, C["slab"], .014, seg=3)
    out = [(R * .97 * math.sin(a), h * (1 - math.cos(a))) for a in t]; inn = [(R * .92 * math.sin(a), .008 + (h - .008) * (1 - math.cos(a))) for a in t][::-1]
    it.lathe(out + [(R, h + .002), (R, h + .008), (R * .92, h + .008)] + inn, 0, y, z - .012, C["iron"], 40); it.cyl(.022, .004, 0, y, z - .003, C["copper"])
    for s in (-1, 1): it.tube([Vector(p) for p in ((s * R * .97, y - .04, z + h - .03), (s * (R + .035), y - .035, z + h - .015), (s * (R + .035), y + .035, z + h - .015), (s * R * .97, y + .04, z + h - .03))], .007, C["iron"])
    k = C["copper"]; it.tube([Vector(p) for p in ((0, .0, z + .34), (0, .06, z + .34), (0, y - .02, z + .34), (0, y, z + .33), (0, y, z + .27))], .011, k); it.cyl(.024, .012, 0, .006, z + .328, k, rot=(math.pi / 2, 0, 0)); it.cyl(.016, .05, .0, .07, z + .335, k); [it.rod((-.03, .07, z + .39), (.03, .07, z + .39), .005, k, 8), it.rod((0, .04, z + .39), (0, .1, z + .39), .005, k, 8)]
    for s in (-1, 1): it.rod((s * .2, .01, z - .05), (s * .2, .2, z - .05), .008, P["steel"], 8, True); it.rod((s * .2, .01, z - .22), (s * .2, .2, z - .055), .008, P["steel"], 8, True)
    return it


def rope_ring(it, c, R, r, mat, axis="x", turns=2):
    """Канат кольцом — рама зеркала."""
    for q in range(turns):
        for s in range(3):   # три пряди, свитые в канат
            P0 = []
            for t in np.linspace(0, 6.2832, 97): f = t * 14 + s * 2.0944; k = R + q * r * 1.9 + r * .5 * math.cos(f); w = r * .5 * math.sin(f); u, v = k * math.cos(t), k * math.sin(t); P0.append(Vector((c[0] + w, c[1] + u, c[2] + v)) if axis == "x" else Vector((c[0] + u, c[1] + w, c[2] + v)))
            it.tube(P0, r * .56, mat)


def rosette(P, R=.46):
    """Лепная розетка из известкового раствора — по мотивам резьбы по камню. Центр — середина, лицо к +Y."""
    C = mats(P); it = F.Item("розетка из штукатурки"); m = C["relief"]; E = lambda x, z, a, l, w, t: it.lathe([(0, -1), (.5, -.86), (.87, -.5), (1, 0), (.87, .5), (.5, .86), (0, 1)], 0, 0, 0, m, 14, Matrix.Translation((x, 0, z)) @ Matrix.Rotation(-a, 4, "Y") @ Matrix.Diagonal((l, t * 1.7, w, 1)))
    def ring(q, r, n=48): a = np.linspace(0, 6.2832, n + 1); it.tube([Vector((q * math.cos(t), .0, q * math.sin(t))) for t in a], r * 1.4, m)
    E(0, 0, 0, .05, .05, .022); ring(.075, .009)
    for i in range(12): a = i * math.pi / 6; E(.165 * math.cos(a), .165 * math.sin(a), a, .075, .026, .017)
    ring(.26, .011)
    for i in range(24): a = (i + .5) * math.pi / 12; s = 1 if i % 2 else -1; E(.31 * math.cos(a), .31 * math.sin(a), a + s * .75, .045, .016, .014)
    ring(.36, .011); ring(R - .02, .008)
    for i in range(36): a = i * math.pi / 18; E(.38 * math.cos(a), .38 * math.sin(a), a, .012, .012, .012)
    return it


def slices(P, polys, z, seed=5, keep=None):
    """Потолок бани: спилы Ø 5–20 см толщиной 2 см вплотную, фон — обожжённая доска."""
    C = mats(P); it = F.Item("потолок из спилов"); rr = random.Random(seed); D = []; cell = {}; inside = lambda x, y, P0: sum((a[1] > y) != (b[1] > y) and x < (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]) + a[0] for a, b in zip(P0, P0[1:] + P0[:1])) % 2
    for poly in polys:
        x0, x1 = min(p[0] for p in poly), max(p[0] for p in poly); y0, y1 = min(p[1] for p in poly), max(p[1] for p in poly)
        def room(x, y):   # расстояние до ближайшего спила и до стены
            d = min(abs(x - a[0]) if a[0] == b[0] and min(a[1], b[1]) - .1 < y < max(a[1], b[1]) + .1 else abs(y - a[1]) if a[1] == b[1] and min(a[0], b[0]) - .1 < x < max(a[0], b[0]) + .1 else 9 for a, b in zip(poly, poly[1:] + poly[:1])) + .012
            for i in range(int(x / .2) - 2, int(x / .2) + 3):
                for j in range(int(y / .2) - 2, int(y / .2) + 3):
                    for X, Y, R in cell.get((i, j), ()): d = min(d, math.hypot(x - X, y - Y) - R)
            return d
        for lim, tries in ((.082, 1500), (.05, 4000), (.03, 9000), (.024, 9000)):
            for _ in range(tries):
                x, y = rr.uniform(x0, x1), rr.uniform(y0, y1)
                if not inside(x, y, poly) or (keep and not keep(x, y)): continue
                R = min(room(x, y) - .0005, .1)
                if R >= lim: D.append((x, y, R)); cell.setdefault((int(x / .2), int(y / .2)), []).append(D[-1])
    B = {i: ([], [], []) for i in range(3)}; sd = ([], [])
    for x, y, R in D:
        n = 16 if R > .07 else 12 if R > .04 else 9; p = blob(R * .985, rr, n, .02); a0 = rr.uniform(0, 6.28); zz = z - .02 - rr.uniform(0, .004); V, Fa, U = B[rr.choice((0, 1, 1, 2))]; k = len(V); V.append((x, y, zz)); U.append((.5, .5)); k2 = len(sd[0])
        for i, r in enumerate(p):
            t = 6.2832 * i / n; X, Y = x + r * math.cos(t), y + r * math.sin(t); V.append((X, Y, zz)); U.append((.5 + .485 * math.cos(t + a0), .5 + .485 * math.sin(t + a0))); Fa.append((k, k + 1 + (i + 1) % n, k + 1 + i)); sd[0].extend([(X, Y, zz), (X, Y, z)]); sd[1].append((k2 + 2 * i, k2 + 2 * ((i + 1) % n), k2 + 2 * ((i + 1) % n) + 1, k2 + 2 * i + 1))
    for i, (V, Fa, U) in B.items():
        me = bpy.data.meshes.new(it.name); me.from_pydata(V, [], Fa); uv = me.uv_layers.new(name="uv"); [setattr(uv.data[l.index], "uv", U[l.vertex_index]) for l in me.loops]; me.update(); it.add(me, C["ends"][i], Matrix(), False)
    me = bpy.data.meshes.new(it.name); me.from_pydata(*[sd[0], [], sd[1]]); me.update(); it.add(me, principled("кора", hexc("#4A3626"), .9)); print("спилов", len(D), "занято", round(sum(math.pi * d[2] ** 2 for d in D), 2), "м²"); return it


def copper_bowl(it, P, x, y, z, R=.16):
    """Медный таз вместо раковины."""
    C = mats(P); it.lathe([(0, .012), (R * .55, .014), (R * .86, .05), (R * .97, .1), (R * 1.06, .108), (R * 1.06, .1), (R, .094), (R * .9, .045), (R * .58, 0), (0, 0)], x, y, z, C["copper"], 36)
