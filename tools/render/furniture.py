"""Мебель и предметы для рендеров. Местные оси предмета: спинка у −Y, лицо к +Y, пол Z=0.
place(предмет, x, y, r) ставит его как в модели: r=0 — лицом к +Y, r=180 — лицом к −Y."""
import math, random
import bpy, bmesh, numpy as np
from mathutils import Matrix, Vector, Euler
from ashty import *

R = random.Random(7)


# ───────────── материалы ─────────────
def wood(name, tones, axis=0, rough=.45, scale=1., coat=0.):
    """Массив/шпон: волокно вдоль axis, сдвиг рисунка у каждого предмета."""
    m, n, out = new_mat(f"{name}_{axis}")
    oi = n("ShaderNodeObjectInfo"); tc = n("ShaderNodeTexCoord").outputs["Object"]
    sh = n("ShaderNodeVectorMath", {0: tc, 1: n("ShaderNodeCombineXYZ", {i: n.math("MULTIPLY", oi.outputs["Random"], 9. + 5 * i) for i in range(3)})}, operation="ADD")
    st = [22. * scale] * 3; st[axis] = 1.0 * scale
    v = n("ShaderNodeVectorMath", {0: sh, 1: tuple(st)}, operation="MULTIPLY")
    g1 = n.noise(v, 1., 5, .6, .9); g2 = n.noise(v, 6., 5, .7, .2)
    st2 = [5. * scale] * 3; st2[axis] = .35 * scale
    big = n.noise(n("ShaderNodeVectorMath", {0: sh, 1: tuple(st2)}, operation="MULTIPLY"), 1., 2)
    c = n.ramp(n.math("ADD", n.math("MULTIPLY", g1, .7), n.math("MULTIPLY", big, .3)), [(.33, tones[0]), (.5, tones[1]), (.68, tones[2])])
    c = n.mix(c, rgba([x * .62 for x in tones[0]]), n.math("MULTIPLY", n.ramp(g2, [(.55, (0, 0, 0)), (.75, (1, 1, 1))]), .35))
    b = n("ShaderNodeBump", {"Strength": .18, "Distance": .001, "Height": g2})
    p = n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": n.math("ADD", rough - .06, n.math("MULTIPLY", g2, .14)), "Normal": b, "Coat Weight": coat, "Coat Roughness": .25})
    n.put(out.inputs[0], p); return m


def fabric(name, color, scale=420., bump=.5, var=.16, sheen=.25, second=None, coarse=False):
    m, n, out = new_mat(name); tc = n("ShaderNodeTexCoord").outputs["Object"]
    a = n("ShaderNodeTexWave", {"Vector": tc, "Scale": scale / 20, "Distortion": 1.2, "Detail": 2.}, bands_direction="X")
    b = n("ShaderNodeTexWave", {"Vector": tc, "Scale": scale / 20, "Distortion": 1.2, "Detail": 2.}, bands_direction="Y")
    z = n("ShaderNodeTexWave", {"Vector": tc, "Scale": scale / 20, "Distortion": 1.2, "Detail": 2.}, bands_direction="Z")
    w = n.math("DIVIDE", n.math("ADD", n.math("ADD", a, b), z), 3.)
    f = n.noise(tc, 60 if coarse else 260, 4, .7); big = n.noise(tc, 5, 3)
    c = n.mix(rgba([x * (1 - var) for x in color]), rgba([min(1, x * (1 + var)) for x in (second or color)]), n.math("ADD", n.math("MULTIPLY", f, .75), n.math("MULTIPLY", big, .25)))
    h = n.math("ADD", n.math("MULTIPLY", w, .5), n.math("MULTIPLY", f, 1.4 if coarse else .7))
    p = n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": .92, "Specular IOR Level": .2, "Sheen Weight": sheen, "Sheen Roughness": .5,
        "Normal": n("ShaderNodeBump", {"Strength": bump, "Distance": .004 if coarse else .0012, "Height": h})})
    n.put(out.inputs[0], p); return m


def plaster(name, color, rough=.88, bump=.12, patch=.0, scale=6.):
    m, n, out = new_mat(name); P = n("ShaderNodeNewGeometry").outputs["Position"]
    f = n.noise(P, 180, 4, .6); big = n.noise(P, scale / 3, 6, .62, .6)
    c = rgba(color)
    if patch: c = n.mix(rgba([x * (1 - patch) for x in color]), rgba([min(1, x * (1 + patch * .6)) for x in color]), n.ramp(big, [(.32, (0, 0, 0)), (.68, (1, 1, 1))]))
    h = n.math("ADD", n.math("MULTIPLY", f, .3), n.math("MULTIPLY", big, 2. if patch else .3))
    n.put(out.inputs[0], n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": rough, "Specular IOR Level": .3, "Normal": n("ShaderNodeBump", {"Strength": bump, "Distance": .004, "Height": h})})); return m


def tiles(name, color, w, h, grout=(.55, .53, .50), gap=.0025, rough=.25, var=.06, stagger=0., bump=.5, u=None, stone=0.):
    """Плитка по мировым координатам. u — ось горизонтали (0/1); None — пол (x, y)."""
    m, n, out = new_mat(name); P = n("ShaderNodeNewGeometry").outputs["Position"]; s = n("ShaderNodeSeparateXYZ", {0: P}).outputs
    a, b = (s[0], s[1]) if u is None else (s[u], s[2])
    row = n.math("FLOOR", n.math("DIVIDE", b, h)); a2 = n.math("ADD", n.math("DIVIDE", a, w), n.math("MULTIPLY", row, stagger))
    col = n.math("FLOOR", a2); fx, fy = n.math("FRACT", a2), n.math("FRACT", n.math("DIVIDE", b, h))
    ex = n.math("MINIMUM", fx, n.math("SUBTRACT", 1., fx)); ey = n.math("MINIMUM", fy, n.math("SUBTRACT", 1., fy))
    d = n.math("MINIMUM", n.math("MULTIPLY", ex, w), n.math("MULTIPLY", ey, h))
    t = n("ShaderNodeMapRange", {"Value": d, "From Min": gap / 2, "From Max": gap / 2 + .0015}).outputs[0]
    r = n("ShaderNodeTexWhiteNoise", {"Vector": n("ShaderNodeCombineXYZ", {0: col, 1: row})}, noise_dimensions="2D").outputs[0]
    base = n.mix(rgba([x * (1 - var) for x in color]), rgba([min(1, x * (1 + var)) for x in color]), r)
    if stone:
        off = n("ShaderNodeVectorMath", {0: P, 1: n("ShaderNodeCombineXYZ", {0: n.math("MULTIPLY", r, 7.), 1: n.math("MULTIPLY", r, 3.)})}, operation="ADD")
        f = n.noise(off, 5, 8, .62, .5); base = n.mix(base, rgba([x * (1 - stone) for x in color]), n.ramp(f, [(.38, (0, 0, 0)), (.7, (1, 1, 1))]))
    wv = n.noise(P, 9, 2); c = n.mix(rgba(grout), base, t)
    p = n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": n("ShaderNodeMapRange", {"Value": t, "To Min": .85, "To Max": rough}).outputs[0],
        "Normal": n("ShaderNodeBump", {"Strength": bump, "Distance": .002, "Height": n.math("ADD", t, n.math("MULTIPLY", wv, .5 if rough < .2 else .05))})})
    n.put(out.inputs[0], p); return m


def planks(name, tones, w=.19, l=1.4, axis=0, gap=.0015, rough=.42, grain=.8):
    """Пол доской: мировые координаты, вдоль axis."""
    m, n, out = new_mat(name); s = n("ShaderNodeSeparateXYZ", {0: n("ShaderNodeNewGeometry").outputs["Position"]}).outputs
    a, b = s[axis], s[1 - axis]; v = n.math("DIVIDE", b, w); i = n.math("FLOOR", v); fv = n.math("FRACT", v)
    r1 = n("ShaderNodeTexWhiteNoise", {"W": i}, noise_dimensions="1D").outputs[0]
    u = n.math("ADD", n.math("DIVIDE", a, l), n.math("MULTIPLY", r1, 5.)); j = n.math("FLOOR", u); fu = n.math("FRACT", u)
    r2 = n("ShaderNodeTexWhiteNoise", {"Vector": n("ShaderNodeCombineXYZ", {0: i, 1: j})}, noise_dimensions="2D").outputs[0]
    p = n("ShaderNodeCombineXYZ", {0: n.math("ADD", n.math("MULTIPLY", a, 1.5), n.math("MULTIPLY", r2, 31.)), 1: n.math("ADD", n.math("MULTIPLY", b, 20.), n.math("MULTIPLY", r2, 17.))})
    g1 = n.noise(p, 1., 6, .6, 1.1); g2 = n.noise(p, 5., 5, .7, .3)
    base = n.ramp(r2, [(0, tones[0]), (.5, tones[1]), (1, tones[2])])
    c = n.mix(base, rgba([x * .6 for x in tones[0]]), n.math("MULTIPLY", n.ramp(g1, [(.42, (0, 0, 0)), (.75, (1, 1, 1))]), .6 * grain))
    c = n.mix(c, rgba([x * .72 for x in tones[1]]), n.math("MULTIPLY", n.ramp(g2, [(.52, (0, 0, 0)), (.76, (1, 1, 1))]), .4 * grain))
    d = n.math("MINIMUM", n.math("MULTIPLY", n.math("MINIMUM", fv, n.math("SUBTRACT", 1., fv)), w), n.math("MULTIPLY", n.math("MINIMUM", fu, n.math("SUBTRACT", 1., fu)), l))
    t = n("ShaderNodeMapRange", {"Value": d, "From Min": gap / 2, "From Max": gap / 2 + .0015}).outputs[0]
    c = n.mix(n.mix(c, rgba((.05, .035, .025)), .8), c, t)
    n.put(out.inputs[0], n("ShaderNodeBsdfPrincipled", {"Base Color": c, "Roughness": n.math("ADD", rough - .05, n.math("MULTIPLY", g2, .16)),
        "Normal": n("ShaderNodeBump", {"Strength": .3, "Distance": .0015, "Height": n.math("ADD", t, n.math("MULTIPLY", g2, .15))})})); return m


def image_mat(name, arr, rough=.9, bump=0., scale=300., emit=0.):
    h, w = arr.shape[:2]; im = bpy.data.images.new(name, w, h); px = np.ones((h, w, 4), np.float32); px[..., :3] = arr[::-1]
    im.colorspace_settings.name = "sRGB"; im.pixels.foreach_set(px.ravel()); im.pack()
    m, n, out = new_mat(name); t = n("ShaderNodeTexImage"); t.image = im
    kw = {"Base Color": t.outputs[0], "Roughness": rough, "Specular IOR Level": .2}
    if bump:
        tc = n("ShaderNodeTexCoord").outputs["Object"]
        kw["Normal"] = n("ShaderNodeBump", {"Strength": bump, "Distance": .004, "Height": n.math("ADD", n.noise(tc, scale, 3, .7), n.math("MULTIPLY", n("ShaderNodeTexWave", {"Vector": tc, "Scale": 28., "Distortion": .4}, bands_direction="Y"), .8))}); kw["Sheen Weight"] = .3
    if emit: kw["Emission Color"] = t.outputs[0]; kw["Emission Strength"] = emit
    n.put(out.inputs[0], n("ShaderNodeBsdfPrincipled", kw)); return m


def emissive(name, k, strength):
    m, n, out = new_mat(name); n.put(out.inputs[0], n("ShaderNodeEmission", {"Color": n("ShaderNodeBlackbody", {0: k}), "Strength": strength})); return m


# ───────────── геометрия ─────────────
class Item:
    """Предмет: части в местных осях, ставится как целое."""
    def __init__(self, name): self.name, self.parts = name, []
    def add(self, me, mat, M=Matrix(), smooth=True):
        me.materials.clear(); me.materials.append(mat)
        if smooth: me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        o = bpy.data.objects.new(f"{self.name}_{len(self.parts)}", me); bpy.context.scene.collection.objects.link(o); o.matrix_world = M; self.parts.append(o); return o
    def box(self, w, d, h, x=0, y=0, z=0, mat=None, b=.003, rot=None, seg=2):
        """x, y — центр, z — низ."""
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); bmesh.ops.scale(bm, vec=(w, d, h), verts=bm.verts)
        b = min(b, .49 * min(w, d, h))
        if b > 0: bmesh.ops.bevel(bm, geom=list(bm.edges), offset=b, segments=seg, profile=.5, affect="EDGES")
        me = bpy.data.meshes.new(self.name); bm.to_mesh(me); bm.free()
        if isinstance(mat, (list, tuple)): mat = mat[int(np.argmax((w, d, h)))]
        M = Matrix.Translation((x, y, z + h / 2)) @ (Euler(rot).to_matrix().to_4x4() if rot else Matrix())
        o = self.add(me, mat, M, seg > 1); self.shade(o); return o
    def shade(self, o):
        me = o.data
        try: me.set_sharp_from_angle(angle=math.radians(50))
        except Exception: pass
    def cyl(self, r, h, x=0, y=0, z=0, mat=None, r2=None, rot=None, b=.0015, n=40, cap=True):
        bm = bmesh.new(); bmesh.ops.create_cone(bm, cap_ends=cap, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=h)
        if b and cap: bmesh.ops.bevel(bm, geom=[e for e in bm.edges if e.calc_length() < 2.2 * math.pi * max(r, r2 or 0) / n and abs(e.verts[0].co.z - e.verts[1].co.z) < 1e-6], offset=min(b, h * .3), segments=2, affect="EDGES")
        me = bpy.data.meshes.new(self.name); bm.to_mesh(me); bm.free()
        if isinstance(mat, (list, tuple)): mat = mat[2]
        o = self.add(me, mat, Matrix.Translation((x, y, z + h / 2)) @ (Euler(rot).to_matrix().to_4x4() if rot else Matrix())); self.shade(o); return o
    def rod(self, a, b, r, mat, n=16, square=False):
        a, b = Vector(a), Vector(b); d = b - a
        if square: o = self.box(2 * r, 2 * r, d.length, 0, 0, -d.length / 2, mat, .002)
        else: o = self.cyl(r, d.length, 0, 0, -d.length / 2, mat, n=n)
        o.matrix_world = Matrix.Translation((a + b) / 2) @ d.to_track_quat("Z", "Y").to_matrix().to_4x4(); return o
    def lathe(self, prof, x=0, y=0, z=0, mat=None, n=48, M=None):
        """prof: [(r, z)…] — тело вращения."""
        P = np.array(prof, float); a = np.linspace(0, 2 * np.pi, n, endpoint=False)
        V = np.stack([np.outer(P[:, 0], np.cos(a)), np.outer(P[:, 0], np.sin(a)), np.repeat(P[:, 1:2], n, 1)], -1).reshape(-1, 3)
        F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(P) - 1) for j in range(n)]
        me = bpy.data.meshes.new(self.name); me.from_pydata(V.tolist(), [], F); me.update()
        o = self.add(me, mat, Matrix.Translation((x, y, z)) @ (M or Matrix())); self.shade(o); return o
    def cushion(self, w, d, h, x=0, y=0, z=0, mat=None, rot=None, p=5., puff=.55, n=26, seed=None, wrinkle=.006):
        """Подушка: сплюснутое тело с мягкими краями и складками, z — низ."""
        rr = np.random.default_rng(R.randrange(9999) if seed is None else seed)
        u = np.linspace(-1, 1, n); u = np.sign(u) * np.abs(u) ** .75; X, Y = np.meshgrid(u, u, indexing="ij")
        e = np.clip(1 - np.abs(X) ** p, 0, 1) ** puff * np.clip(1 - np.abs(Y) ** p, 0, 1) ** puff
        pinch = 1 - .045 * (np.abs(X * Y)) ** 3 + .0 * X
        k = rr.normal(size=(5, 3)); W = sum(np.sin(a * 5 * X + b * 5 * Y + c * 3) for a, b, c in k) / 5
        top = np.stack([X * w / 2 * pinch, Y * d / 2 * pinch, e * (h / 2 + wrinkle * W)], -1); bot = np.stack([X * w / 2 * pinch, Y * d / 2 * pinch, -e * h / 2], -1)
        V = np.concatenate([top.reshape(-1, 3), bot.reshape(-1, 3)]); F = []
        for i in range(n - 1):
            for j in range(n - 1):
                q = [i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1]; F.append(q); F.append([v + n * n for v in q[::-1]])
        me = bpy.data.meshes.new(self.name); me.from_pydata(V.tolist(), [], F); me.update()
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.to_mesh(me); bm.free()
        o = self.add(me, mat, Matrix.Translation((x, y, z + h / 2)) @ (Euler(rot).to_matrix().to_4x4() if rot else Matrix()))
        s = o.modifiers.new("s", "SUBSURF"); s.levels = s.render_levels = 1; return o
    def plane(self, w, h, M, mat):
        me = bpy.data.meshes.new(self.name); me.from_pydata([(-w/2, -h/2, 0), (w/2, -h/2, 0), (w/2, h/2, 0), (-w/2, h/2, 0)], [], [(0, 1, 2, 3)])
        uv = me.uv_layers.new(name="uv"); uv.data.foreach_set("uv", [0, 0, 1, 0, 1, 1, 0, 1]); me.update(); return self.add(me, mat, M, False)
    def cloth(self, w, d, x, y, z, mat, colliders, rot=0., res=.03, frames=45, thick=.012, stiff=6., pins=None, sub=1):
        """Ткань падает на предметы-опоры (настоящая физика) и застывает."""
        nx, ny = max(6, int(w / res)), max(6, int(d / res)); bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=nx, y_segments=ny, size=.5)
        for v in bm.verts: v.co.x *= w; v.co.y *= d; v.co.z = .002 * math.sin(9 * v.co.x) * math.cos(7 * v.co.y)
        me = bpy.data.meshes.new(self.name); bm.to_mesh(me); bm.free()
        o = self.add(me, mat, Matrix.Translation((x, y, z)) @ Matrix.Rotation(rot, 4, "Z")); s = bpy.context.scene
        col = [c.modifiers.new("c", "COLLISION") and c for c in colliders]
        for c in colliders: c.collision.thickness_outer = .004; c.collision.cloth_friction = 25
        k = o.modifiers.new("cl", "CLOTH"); k.settings.quality = 6; k.settings.mass = .35; k.settings.tension_stiffness = 12; k.settings.bending_stiffness = stiff; k.settings.air_damping = 2
        k.collision_settings.distance_min = .005; k.collision_settings.use_self_collision = False; k.point_cache.frame_end = frames
        bpy.context.view_layer.update()
        for f in range(1, frames + 1): s.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get(); m2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); o.modifiers.clear(); o.data = m2
        for c in colliders: c.modifiers.remove(c.modifiers["c"])
        s.frame_set(1); m2.polygons.foreach_set("use_smooth", np.ones(len(m2.polygons), bool))
        t = o.modifiers.new("t", "SOLIDIFY"); t.thickness = thick; t.offset = 1; q = o.modifiers.new("s", "SUBSURF"); q.levels = q.render_levels = sub; return o
    def place(self, x, y, r=0, z=0):
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(r), 4, "Z")
        for o in self.parts: o.matrix_world = M @ o.matrix_world
        return self


# ───────────── предметы ─────────────
def table(P, w=1.8, d=.95):
    it = Item("стол"); top, st = P["table_top"], P["steel"]
    it.box(w, d, .038, 0, 0, .712, top, .004)
    if P["key"] == "B":   # рамы из профтрубы 60×30, сварка
        for s in (-1, 1):
            X = s * (w / 2 - .2)
            it.box(.03, d - .2, .06, X, 0, 0, st); it.box(.03, d - .2, .04, X, 0, .672, st)
            for t in (-1, 1): it.box(.03, .06, .64, X, t * (d / 2 - .13), .04, st)
        it.box(w - .43, .03, .06, 0, 0, .15, st)
    else:
        leg = P["table_leg"]
        for s in (-1, 1):
            for t in (-1, 1): it.rod((s * (w / 2 - .09), t * (d / 2 - .09), 0), (s * (w / 2 - .16), t * (d / 2 - .15), .7), .024, leg if not isinstance(leg, (list, tuple)) else leg[2], 20)
        it.box(w - .3, .025, .07, 0, d / 2 - .14, .642, leg); it.box(w - .3, .025, .07, 0, -d / 2 + .14, .642, leg)
    return it


def chair(P, kind=None):
    kind = kind or P["chair"]; it = Item("стул"); w, d, sh = .44, .43, .455
    if kind == "wood":      # деревянный с мягким сиденьем
        m = P["chair_wood"]
        for s in (-1, 1):
            it.rod((s * .19, .19, 0), (s * .175, .165, sh - .02), .015, m[2]); it.rod((s * .19, -.2, 0), (s * .18, -.17, sh), .015, m[2]); it.rod((s * .18, -.17, sh), (s * .185, -.25, .8), .014, m[2])
        it.box(.42, .4, .025, 0, 0, sh - .03, m, .01); it.cushion(.42, .41, .055, 0, 0, sh - .008, P["seat_fab"], p=7, puff=.5, wrinkle=.001)
        for i, z in enumerate((.66, .755)): it.box(.37, .016, .055, 0, -.225 - i * .018, z, m, .007, rot=(.16, 0, 0))
    elif kind == "steel":   # сварная рама + гнутая фанера
        m = P["steel"]; q = P["ply"]
        for s in (-1, 1):
            X = s * .19; it.rod((X, .18, 0), (X, .17, sh - .01), .0095, m); it.rod((X, -.2, 0), (X, -.17, sh), .0095, m); it.rod((X, -.17, sh), (X, -.25, .82), .0095, m); it.rod((X, .17, sh - .015), (X, -.17, sh - .015), .0095, m)
        it.rod((-.19, .17, sh - .015), (.19, .17, sh - .015), .0095, m); it.rod((-.19, -.172, sh - .015), (.19, -.172, sh - .015), .0095, m)
        it.box(.41, .4, .014, 0, .0, sh, q, .006); it.box(.4, .012, .2, 0, -.228, .62, q, .005, rot=(.2, 0, 0))
    else:                   # венский: гнутые спинка и ножки
        m = P["chair_wood"][2]; it.cyl(.21, .03, 0, 0, sh - .03, P["chair_wood"][0], b=.01, n=48); it.lathe([(0, .012), (.12, .012), (.17, .01), (.185, 0)], 0, 0, sh, P["seat_fab"])
        for s in (-1, 1): it.rod((s * .165, .165, 0), (s * .14, .13, sh - .02), .0155, m)
        for r, z0, w0 in ((.0145, 0., .2), (.011, sh, .11)):
            pts = [Vector((-w0, -.19, 0)), Vector((-w0 * .88, -.165, sh)), Vector((-w0 * .92, -.215, .68)), Vector((-w0 * .62, -.245, .85 if z0 == 0 else .76)), Vector((0, -.255, .895 if z0 == 0 else .8))]
            if z0: pts = pts[1:]
            pts += [Vector((-p.x, p.y, p.z)) for p in pts[-2::-1]]; it.tube(pts, r, m)
    return it


def _tube(self, pts, r, mat, res=10):
    c = bpy.data.curves.new(self.name, "CURVE"); c.dimensions = "3D"; c.bevel_depth = r; c.bevel_resolution = 4; c.resolution_u = res; c.use_fill_caps = True
    s = c.splines.new("NURBS"); s.points.add(len(pts) - 1)
    for p, q in zip(s.points, pts): p.co = (*q, 1)
    s.use_endpoint_u = True; s.order_u = 4; c.materials.append(mat)
    o = bpy.data.objects.new(self.name, c); bpy.context.scene.collection.objects.link(o); self.parts.append(o); return o
Item.tube = _tube


def sofa(P, w=2.38, d=1.0):
    it = Item("диван"); f = P["sofa"]; a = .16; iw = w - 2 * a
    for s in (-1, 1):
        for t in (-1, 1): it.cyl(.018, .12, s * (w / 2 - .12), t * (d / 2 - .1), 0, P["sofa_leg"], r2=.024)
    it.box(w - .02, d - .06, .2, 0, 0, .12, f, .03, seg=4)
    for s in (-1, 1): it.box(a, d, .46, s * (w / 2 - a / 2), 0, .13, f, .045, seg=5)
    it.box(w - .06, .16, .62, 0, -d / 2 + .09, .13, f, .05, seg=5)
    seats = 2 if w > 2 else 1; sw = iw / seats
    for i in range(seats):
        X = -iw / 2 + sw * (i + .5)
        it.cushion(sw + .006, d - .17, .17, X, .075, .305, f, p=9, puff=.42, wrinkle=.004)
        it.cushion(sw - .02, .42, .2, X, -d / 2 + .25, .53, f, rot=(math.radians(78), 0, 0), p=5, puff=.5, wrinkle=.007)
    return it


def pillow(P, mat, s=.45, h=.14): it = Item("подушка"); it.cushion(s, s, h, 0, 0, 0, mat, p=3.2, puff=.62, wrinkle=.007); return it


def kitchen(P):
    """Прямая кухня 2,65 м: мойка и плита на местах модели. Местный x зеркален плану (r=180)."""
    it = Item("кухня"); L, D = 2.65, .6; f = P["kitchen"]; h = P["handle"]; up = P["kitchen_up"]
    mods = [.225, .6, .3, .8, .725]; x = -L / 2; it.box(L, D - .07, .1, 0, -.035, 0, P["plinth"], 0)
    it.box(L, D - .025, .77, 0, -.0125, .1, P["carcass"], 0)
    fr = P["front"]; g = .003
    def front(w, hh, X, z, m, Y=D / 2 - .012):
        it.box(w - g, .019, hh - g, X, Y, z + g / 2, m, .0015)
        if fr == "shaker":   # рамка
            b = .06
            for s in (-1, 1):
                if w > .3: it.box(b, .008, hh - g, X + s * (w / 2 - b / 2 - g / 2), Y + .0125, z + g / 2, m, .0015)
                if hh > .16 and w > .3: it.box(w - 2 * b, .008, b, X, Y + .0125, z + (g / 2 if s < 0 else hh - b - g / 2), m, .0015)
        if fr != "slot":
            if fr == "shaker":
                for s in ((-1, 1) if w > .7 else (1,)): it.cyl(.013, .022, X + (s * w * .22 if w > .7 else 0), Y + .028, z + hh - .042, h, rot=(math.pi / 2, 0, 0))
            else: it.box(min(.16, w * .5), .012, .01, X, Y + .022, z + hh - .035, h, .003)
    for i, w in enumerate(mods):
        X = x + w / 2; x += w
        if i == 1:            # плита + духовка
            it.box(w - g, .02, .6, X, D / 2 - .012, .27, P["black_glass"], .002); it.box(w * .74, .014, .012, X, D / 2 + .03, .77, h, .004)
            for s in (-1, 1): it.box(.012, .03, .012, X + s * w * .34, D / 2 + .012, .77, h, .002)
            front(w, .165, X, .1, f)
        elif i == 4:
            for z, hh in ((.1, .3), (.4, .3), (.7, .165)): front(w, hh, X, z, f)
        elif i == 3:
            front(w / 2, .765, X - w / 4, .1, f); front(w / 2, .765, X + w / 4, .1, f)
        else: front(w, .765, X, .1, f)
    it.box(L + .01, D + .02, .038, 0, 0, .872, P["counter"], .003)
    # мойка, смеситель, панель
    it.box(.52, .4, .006, .2, .0, .909, P["sink"], .003); it.box(.46, .34, .004, .2, 0, .9122, P["sink_in"], .002)
    k = P["tap"]; it.cyl(.024, .05, .2, -.22, .91, k); it.tube([Vector((.2, -.22, .95)), Vector((.2, -.22, 1.22)), Vector((.2, -.2, 1.34)), Vector((.2, -.08, 1.34)), Vector((.2, -.05, 1.22)), Vector((.2, -.05, 1.18))], .0115, k)
    it.box(.58, .5, .006, -.8, 0, .909, P["black_glass"], .002)
    # фартук
    it.box(L, .01, .6, 0, -D / 2 + .005, .91, P["splash"], 0)
    # верх
    zu = 1.5
    if P["up"] == "closed":
        x = -L / 2
        for i, w in enumerate([.225, .6, .6, .6, .625]):
            X = x + w / 2; x += w
            if i == 1: it.box(w, .32, .75, X, -D / 2 + .16, zu + .06, P["carcass"], 0); it.box(w - g, .019, .69, X, -D / 2 + .33, zu + .12, up, .0015); it.box(w - .01, .34, .06, X, -D / 2 + .17, zu, P["steel"], .003); continue
            if i in (3, 4) and P["open_shelf"]:
                continue
            it.box(w, .32, .81, X, -D / 2 + .16, zu, P["carcass"], 0); it.box(w - g, .019, .81 - g, X, -D / 2 + .33, zu, up, .0015)
        if P["open_shelf"]:
            for z in (zu + .0, zu + .36): it.box(1.225, .25, .03, L / 2 - .6125, -D / 2 + .125, z, P["shelf"], .003)
    else:
        for z in (zu, zu + .36): it.box(L - .9, .26, .03, .45, -D / 2 + .13, z, P["shelf"], .003)
        for X in (-.4, .45, L / 2 - .03):
            it.box(.02, .02, .8, X, -D / 2 + .02, zu - .02, P["steel"], .002)
            for z in (zu, zu + .36): it.box(.02, .24, .02, X, -D / 2 + .13, z - .02, P["steel"], .002)
        it.box(.6, .4, .06, -.8, -D / 2 + .2, 1.55, P["steel"], .004); it.box(.26, .26, .99, -.8, -D / 2 + .14, 1.61, P["steel"], .004)
    # подсветка фартука
    if P["up"] == "closed": it.box(L - .9, .012, .008, .42, -D / 2 + .28, zu - .01, P["led4000"], 0)
    return it


def dishes(P, it, x, y, z, seed=0):
    r = random.Random(seed); c = P["ceramic"]
    for i in range(r.randint(3, 5)): it.lathe([(0, .004), (.05, .004), (.085, .02), (.088, .02), (.055, 0), (0, 0)], x, y, z + i * .008, c[i % len(c)])
    for i in range(3): it.lathe([(0, .006), (.03, .006), (.068, .05), (.071, .05), (.034, 0), (0, 0)], x + .2, y, z + i * .017, c[(i + 1) % len(c)])
    for i in range(3): mug(P, it, x + .38 + i * .1, y + r.uniform(-.02, .02), z, c[i % len(c)])


def mug(P, it, x, y, z, mat):
    it.lathe([(0, .005), (.034, .005), (.037, .085), (.04, .085), (.038, 0), (0, 0)], x, y, z, mat); it.tube([Vector((x + .037, y, z + .068)), Vector((x + .072, y, z + .07)), Vector((x + .07, y, z + .025)), Vector((x + .036, y, z + .02))], .0045, mat)


def jar(it, x, y, z, r, h, mat, lid=None):
    it.lathe([(0, 0), (r * .92, 0), (r, .01), (r, h * .8), (r * .72, h * .95), (r * .72, h), (r * .64, h), (r * .64, h * .9), (0, h * .9)], x, y, z, mat)
    if lid: it.cyl(r * .76, .02, x, y, z + h, lid)


def board(it, w, h, x, y, z, mat, lean=.14): it.box(w, .018, h, x, y, z, mat, .008, rot=(-lean, 0, 0))


def fridge(P):
    it = Item("холодильник"); m = P["fridge"]; it.box(.595, .58, 1.95, 0, -.01, .02, m, .004); g = P["black"]
    for z, h in ((.03, .72), (.756, 1.2)): it.box(.594, .045, h, 0, .3, z, m, .008); it.box(.02, .018, h * .5, .26, .33, z + (h * .4 if z < .5 else h * .08), g, .004)
    return it


def stove(P, w=.58, d=.48, h=.84):
    """Печь-камин: стальной корпус, стекло, труба до потолка, огонь."""
    it = Item("печь"); m, g = P["stove"], P["black"]
    it.box(w - .06, d - .06, .05, 0, 0, .02, g); t = .035
    it.box(w, d, .29, 0, 0, .07, m, .006); it.box(w, d, .1, 0, 0, h - .1, m, .006); it.box(w, .05, h - .4, 0, -d / 2 + .025, .33, m, .003)
    for s in (-1, 1): it.box(t, d, h - .4, s * (w / 2 - t / 2), 0, .33, m, .003)
    it.box(w - 2 * t, d - .1, .02, 0, 0, .36, P["firebrick"]); it.box(w - 2 * t, .02, h - .47, 0, -d / 2 + .06, .36, P["firebrick"], 0)
    it.box(w - 2 * t - .004, .008, h - .47, 0, d / 2 - .012, .365, P["stove_glass"], 0)
    for a, b, z in ((-.13, .02, .4), (.1, .06, .4), (-.02, -.05, .46)): it.rod((a - .1, b - .03, z), (a + .12, b + .03, z + .02), .034, P["ember"], 14)
    r = random.Random(3)
    for i in range(9):
        X, Y, H = r.uniform(-.13, .13), r.uniform(-.06, .06), r.uniform(.1, .24)
        it.lathe([(.001, H), (.008, H * .7), (.022, H * .35), (.026, H * .15), (.012, 0)], X, Y, .45, P["flame"], 12, Matrix.Rotation(r.uniform(-.25, .25), 4, "Y"))
    it.cyl(.075, 2.6 - h + .06, 0, 0, h - .01, m); it.cyl(.095, .03, 0, 0, 2.57, m); it.box(.012, .02, .2, w / 2 - .06, d / 2 + .014, .55, P["metal"], .003)
    return it


def logs(P, w=.42, h=.42, d=.3, seed=1):
    it = Item("дрова"); r = random.Random(seed); y = .055
    rows = int(h / .085)
    for j in range(rows):
        for i in range(int(w / .09)):
            X = -w / 2 + .05 + i * .09 + (j % 2) * .03; it.cyl(r.uniform(.036, .046), d + r.uniform(-.02, .02), X, r.uniform(-.01, .01), 0, P["log"], rot=(math.pi / 2, 0, r.uniform(-.05, .05)), n=9, b=.003)
            it.parts[-1].location.z = .06 + j * .08
    s = P["steel"]
    for a in (-1, 1):
        for b in (-1, 1): it.box(.016, .016, h + .1, a * (w / 2 + .02), b * d * .4, 0, s, .002)
        it.box(.016, d * .8, .016, a * (w / 2 + .02), 0, .0, s, .002)
    bpy.context.view_layer.update()   # иначе place() не увидит высоту рядов
    it.box(w + .05, .016, .016, 0, d * .4, 0, s, .002); it.box(w + .05, .016, .016, 0, -d * .4, 0, s, .002); return it


def pendant(P, drop=1.0, kind=None):
    """Подвес: z=0 — потолок."""
    kind = kind or P["pendant"]; it = Item("подвес"); b = P["black"]; m = P["shade"]
    it.cyl(.05, .02, 0, 0, -.02, b); H = -drop
    if kind == "dome": it.cyl(.0025, drop - .16, 0, 0, H + .16, b); it.lathe([(.03, .17), (.035, .15), (.06, .135), (.13, .1), (.175, .045), (.185, 0), (.18, 0), (.168, .045), (.125, .092), (.03, .13)], 0, 0, H, m); it.lathe([(0, .02), (.022, .03), (.03, .055), (.022, .08), (0, .09)], 0, 0, H, P["bulb"], 24)
    elif kind == "weave":
        it.cyl(.0025, drop - .25, 0, 0, H + .25, b); prof = [(.05, .27), (.12, .25), (.2, .17), (.225, .08), (.2, 0)]
        for k in range(44):
            a = 2 * math.pi * k / 44
            for sgn in (-1, 1): it.tube([Vector((r * math.cos(a + sgn * i * .13), r * math.sin(a + sgn * i * .13), H + z)) for i, (r, z) in enumerate(prof)], .0026, m, 4)
        for r, z in prof[1:]: it.lathe([(r, z - .004), (r + .004, z), (r, z + .004), (r - .003, z), (r, z - .004)], 0, 0, H, m)
        it.lathe([(0, .06), (.03, .075), (.04, .11), (.03, .145), (0, .155)], 0, 0, H, P["bulb"], 24)
    return it


def bar_lamp(P, L=1.4, drop=1.0):
    it = Item("линейный подвес"); b = P["black"]
    for s in (-1, 1): it.cyl(.0018, drop, s * L * .4, 0, -drop, b)
    it.box(L, .035, .05, 0, 0, -drop - .03, b, .003); it.box(L - .02, .025, .004, 0, 0, -drop - .033, P["led3000"], 0); return it


def spot(P, w=300):
    it = Item("спот"); it.cyl(.04, .075, 0, 0, -.075, P["spot_body"]); it.cyl(.03, .002, 0, 0, -.0765, P["led_spot"]); return it


def sconce(P):
    it = Item("бра"); b = P["black"]; it.cyl(.045, .018, 0, .009, -.009, b, rot=(math.pi / 2, 0, 0)); it.parts[-1].location.z = 0
    it.rod((0, 0, 0), (0, .11, .0), .006, b); it.lathe([(.035, .1), (.05, 0), (.047, 0), (.032, .097)], 0, .12, -.06, P["shade2"]); it.lathe([(0, 0), (.018, .012), (.02, .03), (0, .05)], 0, .12, -.045, P["bulb"], 20); return it


def bed(P, w=1.6, l=2.0):
    """Изголовье у −Y."""
    it = Item("кровать"); m = P["bed_wood"]; st = P["steel"]; W, Lb = w + .1, l + .06; y0 = -l / 2 - .05
    if P["key"] == "B":
        for s in (-1, 1):
            it.box(.04, Lb, .06, s * W / 2, 0, .26, st)
            for t in (-1, 1): it.box(.05, .05, .27, s * (W / 2 - .02), t * (Lb / 2 - .1), 0, st)
        for t in (-1, 1): it.box(W + .04, .04, .06, 0, t * Lb / 2, .26, st)
        it.box(W + .5, .022, .75, 0, y0 - .0, .32, P["ply"], .003)
    else:
        for s in (-1, 1): it.box(.03, Lb, .16, s * W / 2, 0, .16, m)
        it.box(W + .03, .03, .16, 0, Lb / 2, .16, m)
        for s in (-1, 1):
            for t in (-1, 1): it.box(.06, .06, .17, s * (W / 2 - .06), t * (Lb / 2 - .1), 0, m)
        if P["key"] == "A": it.box(W + .03, .07, .62, 0, y0, .3, P["headboard"], .03, seg=5)
        else:
            it.box(W + .06, .035, .1, 0, y0, .92, m); it.box(W + .06, .035, .1, 0, y0, .36, m)
            for i in range(13): it.box(.035, .022, .48, -W / 2 + .06 + i * (W - .12) / 12, y0, .45, m)
            for s in (-1, 1): it.box(.05, .05, .96, s * W / 2, y0, .1, m)
    mat = it.box(w, l, .2, 0, .0, .3, P["sheet"], .05, seg=5); base = it.parts[-1]
    pil = []
    for s in (-1, 1):
        pil.append(it.cushion(.68, .48, .17, s * .39, -l / 2 + .27, .49, P["linen"], rot=(.42, 0, s * .03), p=3.6, puff=.58, wrinkle=.012))
    for s in (-1, 1): it.cushion(.48, .48, .15, s * .33, -l / 2 + .47, .5, P["cush"][0 if s < 0 else 1], rot=(.95, 0, s * .06), p=3.2, puff=.6, wrinkle=.008)
    it.cloth(w + .52, l - .28, 0, .3, .56, P["duvet"], [base], thick=.03, stiff=3, frames=38, res=.045)
    it.cloth(w + .5, .62, 0, .62, .66, P["throw"], [base, it.parts[-1]], thick=.008, stiff=.6, frames=34, res=.035)
    return it


def nightstand(P, w=.42, d=.38, h=.48):
    it = Item("тумбочка")
    if P["key"] == "B":
        for s in (-1, 1):
            for t in (-1, 1): it.box(.02, .02, h, s * (w / 2 - .01), t * (d / 2 - .01), 0, P["steel"], .002)
        it.box(w, d, .02, 0, 0, h, P["ply"]); it.box(w - .02, d - .02, .16, 0, 0, h - .18, P["ply"])
    else:
        it.box(w, d, .34, 0, 0, h - .34, P["bed_wood"]); it.box(w - .01, .018, .33, 0, d / 2 + .003, h - .335, P["bed_wood"]); it.cyl(.01, .02, 0, d / 2 + .02, h - .17, P["handle"], rot=(math.pi / 2, 0, 0))
        for s in (-1, 1):
            for t in (-1, 1): it.cyl(.013, h - .34, s * (w / 2 - .04), t * (d / 2 - .04), 0, P["bed_wood"])
    return it


def wardrobe(P, w, d=.6, h=2.4, doors=None, mat=None):
    it = Item("шкаф"); m = mat or P["wardrobe"]; n = doors or max(2, round(w / .5)); it.box(w, d - .02, h, 0, -.01, 0, P["carcass"], 0); dw = w / n
    for i in range(n):
        X = -w / 2 + dw * (i + .5); it.box(dw - .004, .019, h - .07, X, d / 2 - .005, .065, m, .0015)
        if P["front"] == "shaker":
            for s in (-1, 1): it.box(.06, .008, h - .07, X + s * (dw / 2 - .032), d / 2 + .007, .065, m, .0015); it.box(dw - .12, .008, .07, X, d / 2 + .007, .065 if s < 0 else h - .075, m, .0015)
        s = 1 if i % 2 == 0 else -1; it.box(.012, .024, .22, X + s * (dw / 2 - .045), d / 2 + .02, 1.0, P["handle"], .003)
    return it


def bunk(P, w=1.93, d=.95, side=1):
    """Двухъярусная кровать 0,84×1,93; лестница со стороны side (вдоль x)."""
    it = Item("двухъярусная"); steel = P["key"] == "B"; m = P["steel"] if steel else P["bunk"]; L, D, H = 2.05, .9, 1.78; a = .04 if steel else .06
    for s in (-1, 1):
        for t in (-1, 1): it.box(a, a, H, s * (L / 2 - a / 2), t * (D / 2 - a / 2), 0, m)
    for z in (.27, 1.27):
        for t in (-1, 1): it.box(L - 2 * a, .025, .12 if not steel else .05, 0, t * (D / 2 - .015), z, m)
        for s in (-1, 1): it.box(.025, D - 2 * a, .12 if not steel else .05, s * (L / 2 - .015), 0, z, m)
        it.box(L - .1, D - .08, .015, 0, 0, z + .03, P["ply"], 0); mt = it.box(L - .11, D - .09, .13, 0, 0, z + .05, P["sheet"], .035, seg=4)
        it.cushion(.5, .62, .12, -side * (L / 2 - .33), 0, z + .16, P["linen"], p=3.6, puff=.6, wrinkle=.01)
        c = P["kids"][0 if z < 1 else 1]; it.box(1.35, D - .06, .05, side * .28, 0, z + .165, c, .024, seg=4); it.box(1.36, .02, .12, side * .28, D / 2 - .035, z + .08, c, .009, seg=3) if z < 1 else None
    # ограждение верхнего яруса
    for z in (1.55, 1.7) if not steel else (1.55, 1.64, 1.74):
        rr = .03 if steel else .08; it.box(L - 2 * a - .45, .02, rr, -side * .225, D / 2 - .015, z - rr / 2 + .02, m); it.box(L - 2 * a, .02, rr, 0, -D / 2 + .015, z - rr / 2 + .02, m)
        for s in (-1, 1): it.box(.02, D - 2 * a, rr, s * (L / 2 - .015), 0, z - rr / 2 + .02, m)
    it.box(a, .02, .4, side * (L / 2 - .5), D / 2 - .015, 1.36, m)
    X = side * (L / 2 - .27)
    for s in (-1, 1): it.box(.03, .03, 1.75, X + s * .19, D / 2 + .015, 0, m)
    for i in range(5): it.box(.36, .04, .025, X, D / 2 + .015, .28 + i * .26, P["ply"] if steel else m)
    return it


def desk(P, w, d=.55, h=.75):
    it = Item("письменный стол"); it.box(w, d, .027, 0, 0, h - .027, P["desk_top"], .003); s = P["steel"]
    for a in (-1, 1):
        X = a * (w / 2 - .06); it.box(.03, d - .08, .03, X, 0, h - .058, s, .002); it.box(.03, d - .08, .03, X, 0, 0, s, .002)
        for t in (-1, 1): it.box(.03, .03, h - .06, X, t * (d / 2 - .055), 0, s, .002)
    it.box(w - .15, .03, .03, 0, -d / 2 + .06, h - .058, s, .002); return it


def office_chair(P):
    it = Item("рабочее кресло"); b = P["black"]; f = P["seat_fab"]
    for i in range(5):
        a = 2 * math.pi * i / 5 + .3; it.rod((0, 0, .1), (.27 * math.cos(a), .27 * math.sin(a), .065), .014, b); it.cyl(.027, .03, .27 * math.cos(a), .27 * math.sin(a), .012, b, rot=(math.pi / 2, 0, a))
    it.cyl(.025, .34, 0, 0, .1, b); it.cushion(.48, .47, .09, 0, .01, .43, f, p=6, puff=.5, wrinkle=.002); it.cushion(.44, .5, .07, 0, -.235, .74, f, rot=(math.radians(82), 0, 0), p=6, puff=.5, wrinkle=.002); it.tube([Vector((0, -.05, .44)), Vector((0, -.25, .44)), Vector((0, -.29, .55)), Vector((0, -.275, .8))], .013, b); return it


def shelf_low(P, w=1.1, d=.38, h=.85, cols=3):
    it = Item("стеллаж"); m = P["toy"]; t = .018
    for z in (0, h / 2 - t / 2, h - t): it.box(w, d, t, 0, 0, z, m, .002)
    for i in range(cols + 1): it.box(t, d, h, -w / 2 + t / 2 + i * (w - t) / cols, 0, 0, m, .002)
    it.box(w, .006, h, 0, -d / 2 + .003, 0, m, 0); cw = (w - t) / cols
    for i in range(cols):
        for j in range(2):
            X = -w / 2 + t / 2 + cw * (i + .5); Z = j * (h / 2 - t / 2) + t; k = (i + 2 * j) % 4
            if k in (0, 2, 3) and not (j == 1 and i == 1): it.box(cw - .05, d - .06, h / 2 - .1, X, .015, Z + .002, P["bins"][k % len(P["bins"])], .015, seg=3); it.box(.09, .008, .022, X, d / 2 - .01, Z + h / 2 - .17, P["black"], .003)
            else: books(P, it, X - cw / 2 + .04, 0, Z, cw - .08, .22, 5 + i)
    return it


def books(P, it, x, y, z, w, h=.24, seed=0, d=.16):
    r = random.Random(seed); X = x
    while X < x + w - .03:
        t = r.uniform(.014, .038); hh = h * r.uniform(.72, 1); it.box(t, d * r.uniform(.8, 1), hh, X + t / 2, y, z, r.choice(P["books"]), .0015); X += t + .001


def plant(P, h=1.3, seed=1, kind="ficus", n=70, pot=None, leaf=(.055, .13)):
    it = Item("растение"); r = random.Random(seed); pr = .13 * min(1, h / 1.0) + .03; ph = pr * 1.7
    it.lathe([(0, .01), (pr * .7, 0), (pr * .78, .01), (pr, ph * .95), (pr, ph), (pr * .92, ph), (pr * .9, ph * .88), (0, ph * .88)], 0, 0, 0, pot or P["pot"]); it.cyl(pr * .9, .01, 0, 0, ph * .87, P["soil"])
    V, F = [], []
    def lf(p, dr, up, L, W):
        side = dr.cross(up).normalized(); up2 = side.cross(dr); k = len(V)
        for t, w, c in ((0, .08, 0), (.3, .9, .06), (.6, .85, .05), (.85, .45, -.02), (1, .02, -.12)):
            for s in (-1, 0, 1): V.append(tuple(p + dr * (L * t) + side * (s * W * w) + up2 * (L * c + (abs(s) * W * .25))))
        for i in range(4): F.extend([(k + i * 3, k + i * 3 + 1, k + i * 3 + 4, k + i * 3 + 3), (k + i * 3 + 1, k + i * 3 + 2, k + i * 3 + 5, k + i * 3 + 4)])
    stems = 3 if kind == "ficus" else 1
    for s in range(stems):
        a = 2 * math.pi * s / stems + r.random(); pts = [Vector((.02 * math.cos(a), .02 * math.sin(a), ph * .85))]; top = h * r.uniform(.72, 1) if s else h
        for i in range(1, 7): t = i / 6; pts.append(Vector((math.cos(a) * .17 * h * t ** 1.4 + r.uniform(-.02, .02), math.sin(a) * .17 * h * t ** 1.4 + r.uniform(-.02, .02), ph * .85 + (top - ph) * t)))
        it.tube(pts, .007 + .004 * h, P["bark"], 6)
        for q in range(n // stems):
            t = r.uniform(.28, 1) * 6; i = min(5, int(t)); p = pts[i].lerp(pts[i + 1], t - i); b = r.uniform(0, 6.283); el = r.uniform(-.1, .8); dr = Vector((math.cos(b) * math.cos(el), math.sin(b) * math.cos(el), math.sin(el))); stl = r.uniform(.05, .2) * h ** .5; pp = p + dr * stl
            it.tube([p, p + dr * stl * .5 + Vector((0, 0, .015)), pp], .0018, P["bark"], 3); L = r.uniform(*leaf) * 1.5; d2 = (dr + Vector((0, 0, -.55))).normalized(); lf(pp, d2, Vector((0, 0, 1)), L, L * .3)
    me = bpy.data.meshes.new("листья"); me.from_pydata(V, [], F); me.update(); it.add(me, P["leaf"]); return it


def dry_vase(P, h=.75, seed=2, n=11):
    it = Item("ваза с ветками"); it.lathe([(0, 0), (.06, 0), (.085, .06), (.08, .16), (.035, .23), (.04, .26), (.032, .26), (.028, .23), (0, .2)], 0, 0, 0, P["vase"]); r = random.Random(seed)
    for i in range(n):
        a = r.uniform(0, 6.28); k = r.uniform(.12, .3); H = h * r.uniform(.7, 1); pts = [Vector((0, 0, .2)), Vector((math.cos(a) * k * .25, math.sin(a) * k * .25, H * .6)), Vector((math.cos(a) * k, math.sin(a) * k, H))]; it.tube(pts, .0016, P["dry"], 5)
        for j in range(14): t = r.uniform(.45, 1); p = pts[1].lerp(pts[2], (t - .45) / .55) + Vector((r.uniform(-.02, .02),) * 3); it.lathe([(0, 0), (.007, .008), (.004, .022), (0, .028)], *p, P["dry"], 6, Euler((r.uniform(-.8, .8), r.uniform(-.8, .8), 0)).to_matrix().to_4x4())
    return it


def picture(P, w, h, mat, frame=None):
    """Висит на стене, лицо к +Y, центр в нуле."""
    it = Item("картина"); f = frame or P["frame"]; t = .018
    for s in (-1, 1): it.box(w + 2 * t, .025, t, 0, .0125, s * (h + t) / 2 - t / 2, f, .002); it.box(t, .025, h, s * (w + t) / 2, .0125, -h / 2, f, .002)
    it.plane(w, h, Matrix.Translation((0, .008, 0)) @ Matrix.Rotation(math.pi / 2, 4, "X") @ Matrix.Rotation(math.pi, 4, "Y") @ Matrix.Scale(-1, 4, (1, 0, 0)) if False else Matrix.Translation((0, .008, 0)) @ Euler((math.pi / 2, 0, math.pi)).to_matrix().to_4x4(), mat); return it


def rug(P, w, d, mat):
    it = Item("ковёр"); n = 40; X, Y = np.meshgrid(np.linspace(-.5, .5, n), np.linspace(-.5, .5, n), indexing="ij"); rr = np.random.default_rng(4)
    Z = .009 + .002 * np.sin(X * 11 + 1) * np.sin(Y * 9); V = np.stack([X * w, Y * d, Z], -1).reshape(-1, 3); F = [(i * n + j, (i + 1) * n + j, (i + 1) * n + j + 1, i * n + j + 1) for i in range(n - 1) for j in range(n - 1)]
    me = bpy.data.meshes.new("ковёр"); me.from_pydata(V.tolist(), [], F); uv = me.uv_layers.new(name="uv"); q = np.zeros(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", q); uv.data.foreach_set("uv", np.c_[X.ravel() + .5, Y.ravel() + .5][q].astype(np.float32).ravel()); me.update()
    o = it.add(me, mat); s = o.modifiers.new("t", "SOLIDIFY"); s.thickness = .008; s.offset = -1; return it


def blind(P, w, drop, h=2.1):
    """Рулонная штора в проёме: z=0 — верх проёма."""
    it = Item("рулонная штора"); it.cyl(.021, w, 0, 0, 0, P["blind_tube"], rot=(0, math.pi / 2, 0)); it.parts[-1].location.z = -.03; it.box(w - .02, .0012, drop, 0, .02, -.03 - drop, P["blind"], 0); it.cyl(.008, w - .02, 0, .02, 0, P["blind_tube"], rot=(0, math.pi / 2, 0)); it.parts[-1].location.z = -.03 - drop; return it


def coffee(P, w=.9, d=.55):
    it = Item("столик")
    if P["key"] == "B":
        it.box(w, d, .025, 0, 0, .375, P["ply"]); s = P["steel"]
        for a in (-1, 1):
            for b in (-1, 1): it.box(.02, .02, .375, a * (w / 2 - .02), b * (d / 2 - .02), 0, s, .002)
            it.box(.02, d - .04, .02, a * (w / 2 - .02), 0, .355, s, .002)
        it.box(w - .05, d - .05, .015, 0, 0, .13, P["ply"])
    else:
        m = P["table_top"]; it.cyl(.36, .028, 0, 0, .375, m[0], b=.008, n=72)
        for i in range(3): a = 2.1 * i + .5; it.rod((.27 * math.cos(a), .27 * math.sin(a), 0), (.2 * math.cos(a), .2 * math.sin(a), .38), .017, m[2])
    return it


def tv(P, w=1.12, h=.65):
    it = Item("телевизор"); it.box(w, .035, h, 0, 0, -h / 2, P["black"], .004); it.box(w - .012, .003, h - .016, 0, .0185, -h / 2 + .008, P["screen"], 0); return it


def tv_unit(P, w=1.1, d=.34, h=.34):
    it = Item("тумба ТВ"); m = P["wardrobe"] if P["key"] != "B" else P["ply"]; it.box(w, d, h, 0, 0, .16, P["shelf"], .003); n = 3
    for i in range(n): it.box(w / n - .008, .018, h - .05, -w / 2 + w / n * (i + .5), d / 2 + .002, .185, m, .0015)
    if P["key"] == "B":
        for s in (-1, 1): it.box(.025, d - .04, .025, s * (w / 2 - .15), 0, 0, P["steel"], .002); [it.box(.025, .025, .16, s * (w / 2 - .15), t * (d / 2 - .035), 0, P["steel"], .002) for t in (-1, 1)]
    else:
        for s in (-1, 1): [it.cyl(.012, .16, s * (w / 2 - .12), t * (d / 2 - .07), 0, P["sofa_leg"], r2=.018) for t in (-1, 1)]
    return it


def toilet(P):
    it = Item("унитаз"); c = P["ceramic"][0]
    def ring(w, l, y, z, n=40): return [Vector((w / 2 * math.sin(a), y + (l / 2) * math.cos(a) * (1 if math.cos(a) > 0 else .8), z)) for a in np.linspace(0, 2 * math.pi, n, endpoint=False)]
    def loft(rings, mat, cap=True):
        n = len(rings[0]); V = [tuple(p) for r in rings for p in r]; F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(len(rings) - 1) for j in range(n)]
        if cap: F += [tuple(range(n))[::-1], tuple(range((len(rings) - 1) * n, len(rings) * n))]
        me = bpy.data.meshes.new("унитаз"); me.from_pydata(V, [], [f[::-1] for f in F]); me.update(); o = it.add(me, mat); it.shade(o); return o
    loft([ring(.19, .3, -.08, .1), ring(.24, .4, -.05, .14), ring(.31, .46, -.02, .24), ring(.355, .51, 0, .36), ring(.36, .52, 0, .4)], c); loft([ring(.365, .52, 0, .403), ring(.368, .525, 0, .41), ring(.365, .52, 0, .43), ring(.34, .49, 0, .436)], c)
    return it


def basin(P, w=.55, d=.42, h=.13, counter=True):
    it = Item("раковина"); it.box(w, d, h, 0, 0, 0, P["ceramic"][0], .025, seg=5); it.box(w - .07, d - .13, .004, 0, .03, h - .001, P["basin_in"], .002); k = P["tap"]
    it.cyl(.021, .1, 0, -d / 2 + .055, h, k); it.rod((0, -d / 2 + .055, h + .085), (0, -d / 2 + .2, h + .1), .011, k); it.rod((0, -d / 2 + .05, h + .1), (.0, -d / 2 + .02, h + .16), .006, k); return it


def washer(P):
    it = Item("стиральная машина"); c = P["washer"]; it.box(.6, .56, .85, 0, -.02, 0, c, .012); it.lathe([(.225, 0), (.225, .03), (.17, .045), (.16, .03), (.16, .01)], 0, .26, .46, P["metal"], M=Matrix.Rotation(-math.pi / 2, 4, "X")); it.lathe([(0, .035), (.1, .03), (.16, .015)], 0, .26, .46, P["black_glass"], M=Matrix.Rotation(-math.pi / 2, 4, "X")); it.box(.58, .006, .1, 0, .262, .735, P["black_glass"], .002); return it


def shower(P, s=.9):
    it = Item("душ"); it.box(s, s, .035, 0, 0, 0, P["tray"], .006); g = P["shower_glass"]; b = P["tap"]
    it.box(s, .008, 1.95, 0, s / 2 - .01, .035, g, 0); it.box(.008, s, 1.95, -s / 2 + .01, 0, .035, g, 0) if False else it.box(.008, s, 1.95, s / 2 - .01, 0, .035, g, 0)
    for z in (.035, 1.96): it.box(s, .022, .022, 0, s / 2 - .01, z, b, .002); it.box(.022, s, .022, s / 2 - .01, 0, z, b, .002)
    it.box(.02, .02, 1.94, s / 2 - .01, s / 2 - .01, .035, b, .002)
    X, Y = -.25, -s / 2 + .05; it.rod((X, Y, 1.0), (X, Y, 2.12), .01, b); it.rod((X, Y, 2.12), (X, Y + .3, 2.12), .01, b); it.cyl(.11, .012, X, Y + .3, 2.1, b); it.rod((X - .1, Y, 1.05), (X + .1, Y, 1.05), .02, b); return it


def towel(P, mat, w=.4, h=.7): it = Item("полотенце"); it.cushion(w, h, .03, 0, 0, 0, mat, rot=(math.pi / 2, 0, 0), p=14, puff=.4, wrinkle=.008); it.parts[-1].location.z = -h / 2; return it


def coat(P, mat, seed=0, H=.82):
    """Куртка на крючке: сечение от ворота к подолу, складки растут книзу."""
    it = Item("куртка"); r = random.Random(seed); ph = [r.uniform(0, 6.28) for _ in range(3)]; n, m = 72, 26; V = []; prof = [(0, .05, .03), (.03, .075, .045), (.09, .15, .06), (.16, .2, .07), (.5, .2, .085), (1, .23, .10)]
    for i in range(m):
        t = i / (m - 1); k = next(q for q in range(len(prof) - 1) if prof[q][0] <= t <= prof[q + 1][0]); a, b = prof[k], prof[k + 1]; f = (t - a[0]) / (b[0] - a[0]); f = f * f * (3 - 2 * f); w = a[1] + (b[1] - a[1]) * f; d = a[2] + (b[2] - a[2]) * f
        for j in range(n):
            th = 2 * math.pi * j / n; fold = 1 + t ** 1.2 * (.16 * math.sin(7 * th + ph[0] + 1.2 * t) + .09 * math.sin(12 * th + ph[1])); V.append((w * math.cos(th) * (1 + (fold - 1) * .4), .085 + d * math.sin(th) * fold, -H * t))
    F = [(i * n + j, i * n + (j + 1) % n, (i + 1) * n + (j + 1) % n, (i + 1) * n + j) for i in range(m - 1) for j in range(n)]
    me = bpy.data.meshes.new("куртка"); me.from_pydata(V, [], F); me.update(); it.add(me, mat)
    for s in (-1, 1):
        pts = [Vector((s * .15, .1, -.1)), Vector((s * .225, .11, -.2)), Vector((s * .25, .13, -.42)), Vector((s * .235, .16, -.68))]; it.tube(pts, .052, mat); it.lathe([(.046, 0), (.05, .012), (.046, .03)], s * .235, .16, -.7, P["black"])
    it.tube([Vector((-.05, .1, -.02)), Vector((-.09, .13, -.07)), Vector((0, .17, -.12)), Vector((.09, .13, -.07)), Vector((.05, .1, -.02))], .022, mat); it.box(.006, .004, H * .8, .0, .176, -H * .97, P["metal"], .001); return it


def boot(P, mat, h=.2):
    it = Item("обувь"); it.cushion(.1, .27, .1, 0, 0, .012, mat, p=3, puff=.5, wrinkle=.001); it.box(.095, .26, .018, 0, 0, 0, P["black"], .008); it.cyl(.045, h, 0, -.08, .05, mat, r2=.05, b=.01); return it
