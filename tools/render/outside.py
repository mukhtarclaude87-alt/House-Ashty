"""Участок, дом, баня и тех. блок снаружи: материалы для Cycles поверх геометрии модели v2."""
import math, os, re
import bpy, numpy as np
from mathutils import Matrix, Vector
from ashty import *


def boards(name, ref, along, across, width, tones, gap=.004, rough=.6, length=3., grain=1., bump=.35):
    """Доски: along — вдоль, across — поперёк (0,1,2 — оси ref), у каждой доски свой тон и рисунок."""
    m, n, out = new_mat(name)
    tc = n("ShaderNodeTexCoord"); tc.object = ref
    s = n("ShaderNodeSeparateXYZ", {0: tc.outputs["Object"]}).outputs
    v = n.math("DIVIDE", s[across], width); idx = n.math("FLOOR", v); fr = n.math("FRACT", v)
    r1 = n("ShaderNodeTexWhiteNoise", {"W": idx}, noise_dimensions="1D").outputs[0]
    u = n.math("ADD", s[along], n.math("MULTIPLY", r1, 7.3)); seg = n.math("FLOOR", n.math("DIVIDE", u, length))
    r2 = n("ShaderNodeTexWhiteNoise", {"Vector": n("ShaderNodeCombineXYZ", {0: idx, 1: seg})}, noise_dimensions="2D").outputs[0]
    p = n("ShaderNodeCombineXYZ", {0: n.math("MULTIPLY", u, 1.1), 1: n.math("ADD", n.math("MULTIPLY", s[across], 26.), n.math("MULTIPLY", r2, 40.)), 2: n.math("MULTIPLY", s[3 - along - across], 26.)})
    g1 = n.noise(p, 1.0, 6, .6, .6); g2 = n.noise(p, 4.5, 4, .7)
    base = n.ramp(r2, [(0, tones[0]), (.5, tones[1]), (1, tones[2])])
    dark = n.mix(base, rgba([c * .55 for c in tones[0]]), n.math("MULTIPLY", n.ramp(g1, [(.42, (0, 0, 0)), (.72, (1, 1, 1))]), .55 * grain))
    col = n.mix(dark, rgba([c * .7 for c in tones[1]]), n.math("MULTIPLY", n.ramp(g2, [(.5, (0, 0, 0)), (.75, (1, 1, 1))]), .35 * grain))
    e = gap / width; seam = n.math("ADD", n.math("LESS_THAN", fr, e), n.math("GREATER_THAN", fr, 1 - e), True)
    sg = n.math("LESS_THAN", n.math("FRACT", n.math("DIVIDE", u, length)), gap / length)
    seam = n.math("ADD", seam, sg, True)
    col = n.mix(col, rgba((.012, .009, .007)), n.math("MULTIPLY", seam, .9))
    h = n.math("SUBTRACT", n.math("MULTIPLY", g1, .12), seam)
    b = n("ShaderNodeBump", {"Strength": bump, "Distance": .003, "Height": h})
    p = n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": n.math("ADD", rough - .08, n.math("MULTIPLY", g2, .16)), "Normal": b})
    n.put(out.inputs[0], p); return m


def corrugated(name, ref, along, color, pitch=.115, rough=.42, metal=.1, depth=.008, trap=True):
    """Профлист: волны поперёк оси along."""
    m, n, out = new_mat(name)
    tc = n("ShaderNodeTexCoord"); tc.object = ref
    s = n("ShaderNodeSeparateXYZ", {0: tc.outputs["Object"]}).outputs
    w = n.math("PINGPONG", n.math("DIVIDE", s[along], pitch / 2), 1.)
    h = n.ramp(w, [(.32, (0, 0, 0)), (.46, (1, 1, 1))]) if trap else w
    dirt = n.noise(tc.outputs["Object"], 1.3, 6, .6)
    col = n.mix(rgba(color), rgba([c * .82 for c in color]), n.ramp(dirt, [(.45, (0, 0, 0)), (.8, (1, 1, 1))]))
    p = n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Metallic": metal, "Roughness": n.math("ADD", rough - .05, n.math("MULTIPLY", dirt, .12)), "Normal": n("ShaderNodeBump", {"Strength": .9, "Distance": depth, "Height": h})})
    n.put(out.inputs[0], p); return m


def leaves(name, img, conifer=False):
    m, n, out = new_mat(name)
    t = n("ShaderNodeTexImage"); t.image = img
    col = n.mix(t.outputs[0], n("ShaderNodeObjectInfo").outputs["Color"], 1., "MULTIPLY")
    vc = n("ShaderNodeVertexColor"); vc.layer_name = "col"
    col = n.mix(col, vc.outputs[0], .6, "MULTIPLY")
    rnd = n("ShaderNodeObjectInfo").outputs["Random"]
    col = n("ShaderNodeHueSaturation", {"Hue": n.math("ADD", .49, n.math("MULTIPLY", rnd, .02)), "Saturation": .95, "Value": n.math("ADD", 1.25, n.math("MULTIPLY", rnd, .35)), "Color": col})
    d = n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": .55, "Specular IOR Level": .25})
    tr = n("ShaderNodeBsdfTranslucent", {"Color": n.mix(col, rgba((1.0, 1.15, .45)), .8, "MULTIPLY")})
    mx = n("ShaderNodeMixShader", {0: .2 if conifer else .4, 1: d, 2: tr})
    a = n("ShaderNodeMixShader", {0: n.math("GREATER_THAN", t.outputs[1], .42), 1: n("ShaderNodeBsdfTransparent"), 2: mx})
    n.put(out.inputs[0], a); return m


def terrain_mat(img=None):
    m, n, out = new_mat("рельеф")
    geo = n("ShaderNodeNewGeometry"); P = geo.outputs["Position"]
    nz = n("ShaderNodeSeparateXYZ", {0: geo.outputs["Normal"]}).outputs[2]
    f1, f2, f3, f4 = n.noise(P, .09, 5), n.noise(P, .8, 5), n.noise(P, 6, 6, .65), n.noise(P, 45, 5, .7)
    meadow = n.ramp(f1, [(.3, (.045, .078, .018)), (.55, (.085, .115, .028)), (.75, (.15, .15, .055))])
    meadow = n.mix(meadow, rgba((.022, .04, .010)), n.math("MULTIPLY", n.ramp(f3, [(.35, (1, 1, 1)), (.6, (0, 0, 0))]), .7))
    rock = n.ramp(f3, [(.3, (.10, .088, .072)), (.5, (.21, .19, .16)), (.7, (.34, .31, .27))])
    rock = n.mix(rock, n.ramp(f4, [(.35, (.35, .35, .35)), (.65, (1.3, 1.3, 1.3))]), .8, "MULTIPLY")
    g = n("ShaderNodeAttribute"); g.attribute_name = "aGrade"
    steep = n.math("SUBTRACT", 1., nz)
    bare = n.math("ADD", n.ramp(n.math("ADD", steep, n.math("MULTIPLY", n.math("SUBTRACT", f2, .5), .35)), [(.24, (0, 0, 0)), (.42, (1, 1, 1))]), n.math("MULTIPLY", g.outputs["Fac"], .55), True)
    col = n.mix(meadow, rock, bare)
    b = n("ShaderNodeBump", {"Strength": .8, "Distance": .05, "Height": n.math("ADD", f3, n.math("MULTIPLY", f4, .35))})
    n.put(out.inputs[0], n("ShaderNodeBsdfPrincipled", {"Base Color": col, "Roughness": .95, "Specular IOR Level": .1, "Normal": b})); return m


def far_mat():
    m, n, out = new_mat("дальние склоны")
    geo = n("ShaderNodeNewGeometry"); P = geo.outputs["Position"]
    nz = n("ShaderNodeSeparateXYZ", {0: geo.outputs["Normal"]}).outputs[2]; z = n("ShaderNodeSeparateXYZ", {0: P}).outputs[2]
    f1, f2, f3 = n.noise(P, .012, 6), n.noise(P, .07, 6), n.noise(P, .5, 6, .7)
    forest = n.ramp(f3, [(.3, (.008, .018, .006)), (.7, (.035, .06, .018))]); grass = n.ramp(f2, [(.3, (.07, .09, .028)), (.7, (.15, .15, .06))])
    rock = n.ramp(f3, [(.3, (.10, .09, .08)), (.7, (.33, .30, .27))])
    c = n.mix(grass, forest, n.ramp(n.math("ADD", n.math("MULTIPLY", f1, .6), n.math("MULTIPLY", f2, .4)), [(.47, (0, 0, 0)), (.53, (1, 1, 1))]))
    c = n.mix(c, rock, n.ramp(n.math("ADD", n.math("SUBTRACT", 1., nz), n.math("MULTIPLY", n.math("SUBTRACT", f2, .5), .4)), [(.2, (0, 0, 0)), (.38, (1, 1, 1))]))
    # воздушная дымка: чем дальше, тем голубее
    d = n("ShaderNodeCameraData").outputs["View Distance"]
    hz = n.math("SUBTRACT", 1., n.math("EXPONENT", n.math("MULTIPLY", d, -1 / 900.)))
    p = n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": 1., "Specular IOR Level": 0.})
    n.put(out.inputs[0], n("ShaderNodeMixShader", {0: n.math("MULTIPLY", hz, .75), 1: p, 2: n("ShaderNodeEmission", {"Color": rgba((.42, .55, .75)), "Strength": HAZE})})); return m


def frosted(name):
    m, n, out = new_mat(name); n.put(out.inputs[0], n("ShaderNodeMixShader", {0: .12, 1: n("ShaderNodeBsdfTranslucent", {"Color": rgba((.86, .9, .9))}), 2: n("ShaderNodeBsdfGlossy", {"Roughness": .25})})); return m


LARCH = ((.35, .205, .10), (.43, .265, .135), (.29, .165, .08))
OAK = ((.50, .335, .19), (.565, .39, .23), (.44, .285, .155))


def car_mat(n, d, col):
    k = d["name"].split("-")[-1]
    if k in ("paint",): return principled(n, col, d["rough"], d["metal"], Coat_Weight=.15 if "l9" in d["name"] else 1., Coat_Roughness=.3 if "l9" in d["name"] else .03)
    if k == "lightW": return principled(n, (.9, .93, 1.), .15, Emission_Color=(.9, .94, 1., 1), Emission_Strength=6.)
    return principled(n, col, d["rough"] if d.get("rough") is not None else .5, min(1, d.get("metal") or 0))


class Mats:
    """Материал модели → материал Cycles."""
    def __init__(self, ex, over=None):
        self.ex, self.c = ex, {}; self.over = over or {}
        self.refs = {}
        for part, v, ffl in (("house-one", ex.house, ex.meta["FFL"]), ("house-bath", ex.bath, ex.meta["bathFFL"])):
            e = bpy.data.objects.new("оси " + part, None); bpy.context.scene.collection.objects.link(e); self.refs[part] = e
        # оси бани относительно дома
        h, b = ex.house, ex.bath; a = math.radians(h["rot"]); d = [b["center"][i] - h["center"][i] for i in (0, 1)]
        self.refs["house-bath"].matrix_world = Matrix.Translation((d[0] * math.cos(a) + d[1] * math.sin(a), -d[0] * math.sin(a) + d[1] * math.cos(a), ex.meta["bathFFL"] - ex.meta["FFL"])) @ Matrix.Rotation(math.radians(b["rot"] - h["rot"]), 4, "Z")
        for e in self.refs.values(): e.matrix_world = ex.shift @ e.matrix_world
        self.refs["house-shed"] = self.refs["house-one"]
    def img(self, k):
        m = self.ex.meta["mats"][k]["map"]
        return bpy.data.images.load(os.path.join(self.ex.dir, m["src"]), check_existing=True) if m else None
    def __call__(self, k, e):
        part = e["path"].split("/")[0]; info = e["info"]; grp = e["path"].split("/")[-1]
        key = (k, part)
        d = self.ex.meta["mats"][k]; col = d["color"] or [.8] * 3
        if part.startswith("terrain"): key = ("t", grp)
        if key in self.c: return self.c[key]
        ref = self.refs.get(part, self.refs["house-one"]); im = self.img(k); n = f"{part} {k} {info}"
        if grp in ("terrain-core", "terrain-outer"): m = terrain_mat()
        elif grp == "terrain-far": m = far_mat()
        elif e.get("count") and im: m = leaves(n, im, k - self.ex.off == 109)
        elif d["transparent"] and d["opacity"] < 1 and not im and info != "Ручей" and "чан" not in info: m = glass(n) if d["opacity"] < .5 else frosted(n)
        elif d["transparent"] and d["opacity"] < 1 and not im: m = principled(n, (.02, .06, .06), .04, 0, IOR=1.33)
        elif "Фасад к долине" in info or "Фронтон" in info: m = boards(n, ref, 1, 2, .14, self.over.get("wood", LARCH), .006, .55)
        elif info in ("Терраса", "Ступени", "") and im and grp == "terrace" or (im and "Настил" in info): m = boards(n, ref, 1, 0, .14, LARCH, .006, .6)
        elif im and any(w in info for w in ("стол", "Скамья", "Лестница", "Ступень", "Ширма")) and grp == "terrace": m = boards(n, ref, 1, 0, .09, LARCH, .003, .5)
        elif info == "Наружная стена" and k in (9, 117 + self.ex.off): m = corrugated(n, ref, 0, hexc(self.over.get("wall", "#D7D3CB")), .115, .45, .05)
        elif info == "Кровля" and col[0] < .1: m = principled(n, (.022, .025, .028), .38, .3)
        elif info.startswith("Обшивка"): m = corrugated(n, ref, 0, (.03, .034, .038), .115, .45, .2)
        elif "Солнечные" in info: m = self.solar(n, ref)
        elif im:
            m, t, out = new_mat(n); tx = t("ShaderNodeTexImage"); tx.image = im
            c = t.mix(tx.outputs[0], rgba(col), 1., "MULTIPLY")
            p = t("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": d["rough"] if d.get("rough") is not None else .8, "Metallic": d.get("metal") or 0,
                "Normal": t("ShaderNodeBump", {"Strength": .5, "Distance": .01, "Height": tx.outputs[0]})})
            sh = p
            if d["alphaTest"]: sh = t("ShaderNodeMixShader", {0: t.math("GREATER_THAN", tx.outputs[1], .3), 1: t("ShaderNodeBsdfTransparent"), 2: p})
            t.put(out.inputs[0], sh)
        elif d["vc"]:
            m, t, out = new_mat(n); P = t("ShaderNodeTexCoord").outputs["Object"]; f = t.noise(P, 9, 6, .7)
            t.put(out.inputs[0], t("ShaderNodeBsdfPrincipled", {"Base Color": t.mix(rgba([c * .5 for c in col]), rgba(col), f), "Roughness": .95, "Normal": t("ShaderNodeBump", {"Strength": .6, "Distance": .03, "Height": f})}))
        elif (d.get("name") or "").startswith("car-"): m = car_mat(n, d, col)
        else: m = principled(n, col, d["rough"] if d.get("rough") is not None else .6, min(1, d.get("metal") or 0))
        self.c[key] = m; return m
    def solar(self, name, ref):
        m, n, out = new_mat(name); tc = n("ShaderNodeTexCoord"); tc.object = ref
        s = n("ShaderNodeSeparateXYZ", {0: tc.outputs["Object"]}).outputs
        g = n.math("MAXIMUM", n.math("LESS_THAN", n.math("FRACT", n.math("DIVIDE", s[0], .19)), .02), n.math("LESS_THAN", n.math("FRACT", n.math("DIVIDE", s[1], .087)), .04))
        n.put(out.inputs[0], n("ShaderNodeBsdfPrincipled", {"Base Color": n.mix(rgba((.004, .006, .014)), rgba((.10, .11, .12)), g), "Roughness": .08, "Coat Weight": 1., "Coat Roughness": .02})); return m


HAZE = 3.   # яркость дымки: днём 3, в сумерках почти ноль
SKIP = re.compile(r"labels|^engineering")


def build(ex, interior="house-bath,house-shed", drop=lambda e: False, grass=True, over=None):
    """interior — у каких зданий оставить мебель из модели; дом получает свой интерьер отдельно."""
    mats = Mats(ex, over); parts = interior.split(",")
    def want(e):
        if not e["vis"] or SKIP.search(e["path"]) or drop(e): return False
        if not e["path"]: return False
        p = e["path"].split("/")
        if len(p) > 1 and p[1] == "interior" and p[0] not in parts: return False
        if not grass and e.get("count", 0) and e["count"] > 1000: return False
        return True
    ex.load(want, mats)
    # гладкие нормали у рельефа
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("terrain"):
            o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
        if o.type == "MESH" and any(m and "Парковка" in m.name for m in o.data.materials): o.matrix_world = Matrix.Translation((0, 0, .012)) @ o.matrix_world   # не в одной плоскости с подъездом
    return mats
