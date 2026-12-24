"""Общая часть рендеров: загрузка сцены модели v2 в Blender (bpy), материалы, свет, камера.
Система координат: оси дома. X — вдоль дома (− терраса, + баня), Y — поперёк (− река, + гора), Z=0 — чистый пол."""
import json, math, os
import bpy, numpy as np
from mathutils import Matrix, Vector

C = Matrix(((1, 0, 0, 0), (0, 0, -1, 0), (0, 1, 0, 0), (0, 0, 0, 1)))  # Y вверх → Z вверх
TYPES = {"Float32Array": np.float32, "Uint32Array": np.uint32, "Uint16Array": np.uint16, "Uint8Array": np.uint8}


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.view_settings.view_transform = "AgX"
    return s


# ───────────── узлы ─────────────
class N:
    """Короткая запись дерева узлов."""
    def __init__(self, tree): self.t = tree
    def __call__(self, kind, inputs=None, **props):
        n = self.t.nodes.new(kind)
        for k, v in props.items(): setattr(n, k, v)
        for k, v in (inputs or {}).items(): self.put(n.inputs[k], v)
        return n
    def put(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket): self.t.links.new(v, sock)
        elif isinstance(v, bpy.types.Node): self.t.links.new(v.outputs[0], sock)
        else: sock.default_value = v
    def mix(self, a, b, f, mode="MIX"):
        n = self.t.nodes.new("ShaderNodeMix"); n.data_type = "RGBA"; n.blend_type = mode; n.clamp_result = False
        self.put(n.inputs[0], f); self.put(n.inputs[6], a); self.put(n.inputs[7], b); return n.outputs[2]
    def math(self, op, a, b=None, clamp=False):
        n = self.t.nodes.new("ShaderNodeMath"); n.operation = op; n.use_clamp = clamp
        self.put(n.inputs[0], a)
        if b is not None: self.put(n.inputs[1], b)
        return n.outputs[0]
    def ramp(self, f, stops):
        n = self.t.nodes.new("ShaderNodeValToRGB"); self.put(n.inputs[0], f); e = n.color_ramp.elements
        while len(e) < len(stops): e.new(0.5)
        for el, (p, c) in zip(e, stops): el.position = p; el.color = (*c, 1) if len(c) == 3 else c
        return n.outputs[0]
    def noise(self, vec, scale, detail=4, rough=.55, dist=0):
        n = self("ShaderNodeTexNoise", {"Scale": scale, "Detail": detail, "Roughness": rough, "Distortion": dist})
        if vec is not None: self.put(n.inputs["Vector"], vec)
        return n.outputs[0]


def rgba(c): return (*c[:3], 1.0)
def hexc(h):
    h = h.lstrip("#"); v = [int(h[i:i+2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in v)


def new_mat(name):
    m = bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    m.node_tree.nodes.clear()
    n = N(m.node_tree); out = n("ShaderNodeOutputMaterial")
    return m, n, out


def principled(name, color, rough=.5, metal=0., **kw):
    m, n, out = new_mat(name)
    p = n("ShaderNodeBsdfPrincipled", {"Base Color": rgba(color) if isinstance(color, (tuple, list)) else color, "Roughness": rough, "Metallic": metal})
    for k, v in kw.items(): n.put(p.inputs[k.replace("_", " ")], v)
    n.put(out.inputs[0], p); return m


def glass(name="стекло", tint=(.93, .97, .96)):
    """Оконное стекло: свет проходит без преломления, отражение по Френелю."""
    m, n, out = new_mat(name)
    # у задней грани узел Fresnel сам берёт 1/IOR — возвращаем обратно, иначе полное внутреннее отражение гасит свет
    back = n("ShaderNodeNewGeometry").outputs["Backfacing"]
    fr = n("ShaderNodeFresnel", {"IOR": n("ShaderNodeMapRange", {"Value": back, "To Min": 1.45, "To Max": 1 / 1.45}).outputs[0]})
    fr = n.math("MULTIPLY", fr, n.math("SUBTRACT", 1., n("ShaderNodeLightPath").outputs["Is Shadow Ray"]))
    mix = n("ShaderNodeMixShader", {0: fr, 1: n("ShaderNodeBsdfTransparent", {"Color": rgba(tint)}), 2: n("ShaderNodeBsdfGlossy", {"Roughness": 0.0})})
    n.put(out.inputs[0], mix); return m


# ───────────── загрузка ─────────────
class Export:
    def __init__(self, folder, frame="house"):
        self.dir = folder
        self.meta = json.load(open(os.path.join(folder, "scene.json"), encoding="utf-8"))
        self.bin = np.fromfile(os.path.join(folder, "scene.bin"), np.uint8)
        self.house, self.bath = self.meta["house"], self.meta["bath"]
        cars = sum(1 for m in self.meta["mats"] if (m.get("name") or "").startswith("car-")); w = [e['mat'][0] for e in self.meta['meshes'] if e['info'] == 'Наружная стена' and e['path'].startswith('house-bath')]; self.off = w[0] - 117 if w else cars - 15 if cars else 0   # номера материалов после машин сдвинуты: раньше на машины шло 15
        root = np.array(self.meta["root"]).reshape(4, 4).T
        R = Matrix(root.tolist())
        # ноль — чистый пол дома
        self.W = Matrix.Translation((0, 0, -self.meta["FFL"])) @ C @ R.inverted()
        self.shift = Matrix()  # перенос из осей дома в оси бани
        if frame == "bath":
            h, b = self.house, self.bath; a = math.radians(h["rot"]); d = [b["center"][i] - h["center"][i] for i in (0, 1)]
            M = Matrix.Translation((d[0] * math.cos(a) + d[1] * math.sin(a), -d[0] * math.sin(a) + d[1] * math.cos(a), self.meta["bathFFL"] - self.meta["FFL"])) @ Matrix.Rotation(math.radians(b["rot"] - h["rot"]), 4, "Z")
            self.shift = M.inverted(); self.W = self.shift @ self.W
    def arr(self, r):
        o, n, t = r; t = TYPES[t]
        return self.bin[o:o + n * np.dtype(t).itemsize].view(t) if o % 4 == 0 else np.frombuffer(self.bin[o:o + n * np.dtype(t).itemsize].tobytes(), t)
    def mesh(self, e, name):
        P = self.arr(e["pos"]).reshape(-1, 3)
        I = self.arr(e["idx"]).reshape(-1, 3) if e["idx"] else np.arange(len(P)).reshape(-1, 3)
        me = bpy.data.meshes.new(name)
        me.vertices.add(len(P)); me.vertices.foreach_set("co", P.astype(np.float32).ravel())
        me.loops.add(I.size); me.loops.foreach_set("vertex_index", I.ravel().astype(np.int32))
        me.polygons.add(len(I)); me.polygons.foreach_set("loop_start", np.arange(0, I.size, 3, dtype=np.int32))
        if e["groups"] and len(e["mat"]) > 1:
            mi = np.zeros(len(I), np.int32)
            for s, c, k in e["groups"]: mi[s // 3:(s + c) // 3 if c else None] = k or 0
            me.polygons.foreach_set("material_index", mi)
        if e["uv"]:
            uv = self.arr(e["uv"]).reshape(-1, 2)
            if len(uv) == len(P):
                l = me.uv_layers.new(name="uv"); l.data.foreach_set("uv", uv[I.ravel()].astype(np.float32).ravel())
        if e.get("col"):
            c = self.arr(e["col"]).reshape(len(P), -1).astype(np.float32)
            a = me.color_attributes.new("col", "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", np.c_[c[:, :3], np.ones(len(P), np.float32)].ravel())
        for k in ("aGrade", "aStream"):
            if e.get(k): a = me.attributes.new(k, "FLOAT", "POINT"); a.data.foreach_set("value", self.arr(e[k]).astype(np.float32))
        me.update(); me.validate()
        return me
    def world(self, m): return self.W @ Matrix(np.array(m).reshape(4, 4).T.tolist())
    def load(self, want, mats, coll=None):
        """want(entry) → bool; mats(id, entry) → материал Blender."""
        coll = coll or bpy.context.scene.collection
        made = []
        for i, e in enumerate(self.meta["meshes"]):
            if not want(e): continue
            me = self.mesh(e, f"{e['path']}#{i}")
            for k in e["mat"]: me.materials.append(mats(k, e))
            M = self.world(e["m"])
            if e.get("count"):
                im = self.arr(e["im"]).reshape(-1, 4, 4).transpose(0, 2, 1)
                ic = self.arr(e["ic"]).reshape(-1, 3) if e.get("ic") else None
                for j in range(e["count"]):
                    o = bpy.data.objects.new(f"i{i}_{j}", me); o.matrix_world = M @ Matrix(im[j].tolist())
                    if ic is not None: o.color = (*map(float, ic[j]), 1)
                    coll.objects.link(o)
                made.append((e, None))
            else:
                o = bpy.data.objects.new(me.name, me); o.matrix_world = M; coll.objects.link(o); made.append((e, o))
        return made


# ───────────── свет, камера, рендер ─────────────
def sky(elev=38, azim=200, strength=1.0, sun=1.0, sun_size=.8, haze=1.0):
    """azim — откуда светит солнце, градусы от оси +X дома против часовой."""
    s = bpy.context.scene
    w = bpy.data.worlds.new("небо"); s.world = w
    if not w.node_tree: w.use_nodes = True
    w.node_tree.nodes.clear(); n = N(w.node_tree)
    t = n("ShaderNodeTexSky")
    for ty in ("MULTIPLE_SCATTERING", "NISHITA", "SINGLE_SCATTERING"):
        try: t.sky_type = ty; break
        except TypeError: pass
    t.sun_elevation = math.radians(elev); t.sun_rotation = math.radians(90 - azim)
    t.sun_size = math.radians(sun_size); t.sun_intensity = sun; t.altitude = 1600
    for a in ("aerosol_density", "dust_density"):
        if hasattr(t, a): setattr(t, a, haze)
    n.put(n("ShaderNodeOutputWorld").inputs[0], n("ShaderNodeBackground", {"Color": t.outputs[0], "Strength": strength}))
    return w


def camera(pos, look, lens=24, shift_y=0., fstop=None, focus=None, vertical=True):
    s = bpy.context.scene
    c = bpy.data.cameras.new("cam"); o = bpy.data.objects.new("cam", c); s.collection.objects.link(o)
    p, l = Vector(pos), Vector(look)
    if vertical: l.z = p.z  # вертикали не заваливаем, кадр двигаем сдвигом
    o.location = p; o.rotation_euler = (l - p).to_track_quat("-Z", "Y").to_euler()
    c.lens = lens; c.sensor_width = 36; c.shift_y = shift_y; c.clip_start = .02; c.clip_end = 3000
    if fstop: c.dof.use_dof = True; c.dof.aperture_fstop = fstop; c.dof.focus_distance = focus or (Vector(look) - p).length
    s.camera = o; return o


def render(path, w=1920, h=1080, samples=128, exposure=0., look="AgX - Medium High Contrast", bounces=8, noise=.02):
    s = bpy.context.scene; r = s.render; c = s.cycles
    r.resolution_x, r.resolution_y, r.resolution_percentage = w, h, 100
    c.samples = samples; c.use_adaptive_sampling = True; c.adaptive_threshold = noise
    c.use_denoising = True; c.denoiser = "OPENIMAGEDENOISE"; c.denoising_input_passes = "RGB_ALBEDO_NORMAL"
    c.max_bounces = bounces; c.diffuse_bounces = min(bounces, 5); c.glossy_bounces = 4; c.transparent_max_bounces = 12; c.transmission_bounces = 8
    c.sample_clamp_indirect = 6; c.caustics_reflective = c.caustics_refractive = False; c.blur_glossy = .6
    r.threads_mode = "AUTO"; r.use_persistent_data = True
    s.view_settings.exposure = exposure
    try: s.view_settings.look = look
    except TypeError: pass
    r.image_settings.file_format = "JPEG" if path.endswith("jpg") else "PNG"; r.image_settings.quality = 88
    r.filepath = os.path.abspath(path); bpy.ops.render.render(write_still=True)
