"""Рендер комнат дома: python interior.py --exp <папка> --var A --views living,kitchen --out <папка> [--q draft|final]"""
import argparse, math, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from ashty import *
from furniture import *
import outside, variants
import crafts as K

# вид: камера, куда смотрит, объектив, сдвиг, отсечение ближней плоскостью, экспозиция
VIEWS = {
    "living":  dict(cam=(2.1, .55, 1.4), look=(-5.2, -2.3), lens=18.5, shift=-.055),
    "kitchen": dict(cam=(-2.95, -1.75, 1.42), look=(-2.3, 2.6), lens=22, shift=-.06),
    "dining":  dict(cam=(-6.1, .3, 1.42), look=(-3.0, -2.75), lens=19, shift=-.07),
    "craft":   dict(cam=(-2.75, -2.05, 1.45), look=(-4.95, .5), lens=21, shift=-.01),
    "stove":   dict(cam=(-3.35, .1, 1.3), look=(2.2, -1.75), lens=23, shift=-.06),
    "bed":     dict(cam=(2.62, -2.5, 1.38), look=(5.2, -.5), lens=18.5, shift=-.09),
    "kids":    dict(cam=(2.36, .95, 1.5), look=(6.3, 1.42), lens=19, shift=-.09, clip=.68),
    "hall":    dict(cam=(-6.62, 1.42, 1.4), look=(-4.35, 1.22), lens=18.5, shift=-.07, clip=.62),
    "shower":  dict(cam=(1.5, .52, 1.42), look=(1.36, 2.6), lens=18.5, shift=-.08, clip=.56, portrait=True),
    "wc":      dict(cam=(.07, .3, 1.35), look=(.03, 2.6), lens=23.5, shift=-.07, clip=.75, portrait=True),
}


def panel(name, lo, hi, mat):
    it = Item(name); it.box(*[hi[i] - lo[i] for i in range(3)], (lo[0] + hi[0]) / 2, (lo[1] + hi[1]) / 2, lo[2], mat, 0); return it


def finishes(P):
    """Плитка и панели тонким слоем поверх стен модели."""
    e = .008; H = 2.6
    # санузлы
    panel("wc зад", (-.45, 2.35, 0), (.55, 2.36, 1.4), P["accent"]); panel("wc зад коробка", (-.45, 2.36, 0), (.55, 2.75, 1.398), P["carcass"])
    panel("wc лев", (-.45, 1.0, 0), (-.45 + e, 2.75, 1.2), P["wet1"]); panel("wc прав", (.55 - e, 1.0, 0), (.55, 2.75, 1.2), P["wet1"])
    panel("душ зад", (.65, 2.75 - e, 0), (.80, 2.75, H), P["wet"]); panel("душ зад2", (.80, 2.75 - e, 0), (1.2, 2.75, 1.68), P["wet"]); panel("душ зад3", (1.2, 2.75 - e, 0), (2.25, 2.75, H), P["accent"]); panel("душ прав", (2.25 - e, 1.0, 0), (2.25, 2.75, H), P["wet1"]); panel("душ лев", (.65, 1.0, 0), (.65 + e, 2.75, H), P["wet1"])
    # негорючая стена и лист у печи
    panel("стена печи", (2.25 - .03, -2.75, 0), (2.25, -1.3, H), P["stove_wall"]); panel("лист", (1.0, -2.75, 0), (2.22, -1.35, .006), P["stove_floor"])
    # плинтусы
    b = P["black"] if P["key"] == "B" else P["trim"]
    for a, c in (((-6.35, -2.75), (2.25, -2.735)), ((2.35, -2.75), (6.35, -2.735)), ((2.235, -1.3), (2.25, -.93)), ((2.35, -.065), (3.2, -.05)), ((6.335, -2.75), (6.35, -.05)), ((-3.8, .72), (-3.785, .5)), ((-6.35, .485), (-3.8, .5))):
        panel("плинтус", (min(a[0], c[0]), min(a[1], c[1]), 0), (max(a[0], c[0]), max(a[1], c[1]), .06), b)
    if P["key"] == "B":   # фанера на перегородке за ТВ и у кровати
        for i in range(5): panel("фанера", (-6.35 + i * .52, .482, 0), (-6.35 + i * .52 + .512, .5, 1.2), P["ply_wall"])
    if P["key"] == "C":   # балки-накладки
        for x, y1 in ((-5.4, .5), (-3.9, .5), (-2.4, 2.75), (-.9, 2.75), (.6, .9)): it = Item("балка"); it.box(.1, y1 + 2.75, .07, x, (y1 - 2.75) / 2, H - .07, P["bunk"], .006)
    for lo, hi in (((-3.92, .7), (-3.78, 1.5)), ((-.3, .89), (.4, 1.01)), ((1.4, .89), (2.1, 1.01)), ((2.24, .1), (2.36, .9)), ((2.24, -.9), (2.36, -.1))): panel("порог", (*lo, -.02), (*hi, .005), P["floor"])
    # откосы окон и карниз рулонных штор
    for x, w, k in ((-4.6625, 3.375, 3), (-.0875, 3.375, 3), (4.675, 3.35, 3)):
        for i in range(k): blind(P, w / k - .04, .28).place(x - w / 2 + w / k * (i + .5), -2.80, 0, 2.43)
    for i in range(2): blind(P, 1.0, .28).place(-6.4, -1.675 - .54 + i * 1.075, 270, 2.43)


def living(P):
    kitchen(P).place(-2.475, 2.45, 180); fridge(P).place(-.85, 2.44, 180)
    r = Item("мелочи кухни"); Y = 2.55; Z = .911
    m2 = P["shelf"] if isinstance(P["shelf"], list) else P["ply"]
    board(r, .26, .38, -3.52, 2.66, Z, m2); board(r, .2, .3, -3.36, 2.6, Z, m2, .2)
    jar(r, -3.62, 2.42, Z, .05, .13, P["ceramic"][1], m2[0]); jar(r, -3.5, 2.4, Z, .042, .1, P["ceramic"][0], m2[0])
    r.lathe([(0, 0), (.075, 0), (.085, .05), (.07, .16), (.03, .18), (0, .185)], -1.27, 2.5, Z, P["steel"]); r.tube([Vector((-1.35, 2.5, Z + .12)), Vector((-1.4, 2.5, Z + .2)), Vector((-1.27, 2.5, Z + .27)), Vector((-1.2, 2.5, Z + .17))], .007, P["black"])
    r.lathe([(0, .01), (.1, .01), (.115, .1), (.12, .1), (.105, 0), (0, 0)], -1.55, 2.38, .918, P["steel"]); r.box(.2, .02, .018, -1.55, 2.18, 1.0, P["black"], .006)
    zs = (1.53, 1.89)
    if P["up"] == "closed": dishes(P, r, -3.62, 2.62, zs[0], 1); jar(r, -3.0, 2.62, zs[0], .05, .15, P["glassware"], m2[0]); jar(r, -2.86, 2.63, zs[0], .05, .12, P["glassware"], m2[0]); dishes(P, r, -3.5, 2.62, zs[1], 4); jar(r, -2.8, 2.62, zs[1], .07, .2, P["vase"])
    else:
        dishes(P, r, -3.62, 2.62, zs[0], 1); dishes(P, r, -2.85, 2.62, zs[0], 2); dishes(P, r, -3.5, 2.62, zs[1], 4)
        for i in range(5): jar(r, -2.8 + i * .13, 2.63, zs[1], .05, .13 + .03 * (i % 2), P["glassware"], m2[0])
    # стол
    table(P).place(-4.6, -1.12, 90); sx = .56
    for s in (-1, 1):
        for i in (-1, 0, 1): chair(P).place(-4.6 + s * (.7 + .03 * ((i + 1) % 2)), -1.12 + i * .56, 90 if s > 0 else 270)
        chair(P).place(-4.6, -1.12 + s * 1.12, 180 if s > 0 else 0)
    if P["pendant"] == "dome3":
        for s in (-1, 0, 1): pendant(P, 1.02, "dome").place(-4.6, -1.12 + s * .52, 0, 2.6)
    elif P["key"] == "C": K.lath_lamp(P, 1.3, .55).place(-4.6, -1.12, 90, 2.53)
    elif P["pendant"] == "weave": pendant(P, .95).place(-4.6, -1.12, 0, 2.53)
    else:
        for s in (-1, 1): pendant(P, 1.0).place(-4.6, -1.12 + s * .45, 0, 2.6)
    t = Item("на столе"); dry_vase(P, .62).place(-4.62, -1.0, 0, .75); t.lathe([(0, .012), (.07, .012), (.15, .06), (.155, .06), (.08, 0), (0, 0)], -4.55, -1.45, .75, P["ceramic"][1]); fr = [principled("яблоко", hexc("#8E2F22"), .35), principled("груша", hexc("#A9A043"), .4)]
    for i in range(5): a = i * 1.26; t.lathe([(0, 0), (.026, .008), (.036, .035), (.028, .062), (.006, .064), (0, .058)], -4.55 + .062 * math.cos(a), -1.45 + .062 * math.sin(a), .775, fr[i % 2], 20)
    mug(P, t, -4.3, -.75, .75, P["ceramic"][0]); mug(P, t, -4.88, -1.3, .75, P["ceramic"][1])
    # гостиная
    rug(P, *P["rug_size"], P["rug"]).place(-.45, -1.85, 0)
    s = sofa(P).place(-.5, -.72, 180)
    pillow(P, P["cush"][0]).place(0, 0); s0 = Item("подушки")
    s0.cushion(.46, .46, .14, -1.32, -.68, .5, P["cush"][0], rot=(math.radians(-66), 0, .12), p=3.2, puff=.62, wrinkle=.008); s0.cushion(.46, .46, .14, .32, -.70, .5, P["cush"][1], rot=(math.radians(-66), 0, -.1), p=3.2, puff=.62, wrinkle=.008)
    for o in list(bpy.data.objects):
        if o.name.startswith("подушка_"): bpy.data.objects.remove(o)
    seat = [o for o in s.parts if o.name.startswith("диван")]; bpy.context.view_layer.update()
    s0.cloth(.62, 1.35, .27, -.88, .98, P["throw"], [o for o in seat if len(o.data.polygons) > 30], rot=0, thick=.008, stiff=.5, frames=34, res=.035)
    X, Y = -.45, -1.95; (K.slab_table(P) if P["key"] == "C" else coffee(P)).place(X, Y, 90); c = Item("на столике"); books(P, c, X - .12, Y + .15, .405, .01); [c.box(.2 - i * .02, .27 - i * .03, .025, X + .02, Y - .12, .404 + i * .025, P["books"][k], .002, rot=(0, 0, .12 * i)) for i, k in enumerate((2, 5, 1))]; mug(P, c, X + .08, Y + .2, .404, P["ceramic"][0]); c.lathe([(0, .008), (.06, .008), (.1, .035), (.103, .035), (.065, 0), (0, 0)], X + .03, Y - .1, .48, P["ceramic"][1])
    stove(P).place(1.78, -1.96, 90); stove_guard(P)
    tv(P, .97, .56).place(-2.375, -2.66, 0, 1.25); k = Item("кронштейн ТВ"); k.box(.2, .02, .2, -2.375, -2.74, 1.15, P["black"], .002); k.box(.05, .06, .05, -2.375, -2.705, 1.225, P["black"], .002)
    tv_unit(P, .96, .28).place(-2.375, -2.58, 0); b = Item("на тумбе"); jar(b, -2.72, -2.6, .503, .06, .19, P["vase"]); books(P, b, -2.3, -2.6, .503, .22, .2, 3)
    if VIEW not in ("dining",): plant(P, 1.55, 3).place(-6.0, .12, 0)
    plant(P, .5, 5, "bush", 34, leaf=(.05, .08)).place(-3.4, -2.86, 0, .352); plant(P, .42, 9, "bush", 30, leaf=(.05, .08)).place(1.35, -2.86, 0, .352) if P["key"] == "A" else None
    if P["key"] == "C": K.rosette(P).place(-4.62, .498, 180, 1.62)
    else: picture(P, .5, .7, P["pic"][0]).place(-4.95, .5, 180, 1.62); picture(P, .5, .7, P["pic"][1]).place(-4.32, .5, 180, 1.62)
    for x, y in ((-5.4, -1.9), (-5.4, -.2), (-3.2, -1.9), (-3.0, .9), (-1.9, 1.35), (-.7, .35), (.9, -.3), (.9, -1.9), (-1.1, -1.9)): spot(P).place(x, y, 0, 2.6)
    K.driftwood_lamp(P).place(-1.95, -.5) if P["key"] == "C" else floor_lamp(P).place(.95, -.42)


def stove_guard(P):
    """Экран от детей: рамка с прутками перед печью и сбоку от прохода."""
    it = Item("экран печи"); b = P["black"]; H = .75
    for a, c in (((1.12, -2.62), (1.12, -1.5)), ((1.12, -1.5), (2.2, -1.5))):
        a, c = Vector((*a, 0)), Vector((*c, 0)); n = round((c - a).length / .07)
        for z in (.05, H): it.rod(a + Vector((0, 0, z)), c + Vector((0, 0, z)), .008, b, 8)
        for i in range(n + 1): p = a.lerp(c, i / n); it.rod(p + Vector((0, 0, .0 if i in (0, n) else .05)), p + Vector((0, 0, H)), .008 if i in (0, n) else .004, b, 8)


def floor_lamp(P):
    it = Item("торшер"); b = P["black"]; it.cyl(.13, .015, 0, 0, 0, b); it.cyl(.009, 1.45, 0, 0, .015, b); it.lathe([(.09, .2), (.15, 0), (.147, 0), (.087, .197)], 0, 0, 1.36, P["blind"]); it.lathe([(0, 0), (.03, .02), (.03, .05), (0, .07)], 0, 0, 1.42, P["bulb"], 20); return it


def bedroom(P):
    bed(P).place(4.3, -1.12, 180)
    if P["key"] == "C": K.stump(P, .26, .48, 2).place(3.28, -.2); K.stump(P, .4, .48, 1).place(5.42, -.27)
    else: nightstand(P, .24, .28).place(3.3, -.2, 180); nightstand(P, .4).place(5.42, -.26, 180)
    [sconce(P).place(x, -.05, 180, 1.28) for x in (3.36, 5.42)]
    t = Item("тумбы"); [t.box(.15, .21, .024, 5.46, -.28, .5 + i * .024, P["books"][k], .002, rot=(0, 0, .2 * i)) for i, k in enumerate((3, 6))]; mug(P, t, 3.3, -.18, .5, P["ceramic"][1])
    wardrobe(P, 1.55).place(6.05, -.825, 90); desk(P, 1.02, .6).place(6.05, -2.2, 90); office_chair(P).place(5.42, -2.15, 90 + 180 + 15)
    n = Item("ноутбук"); n.box(.22, .32, .014, 6.0, -2.2, .75, P["metal"], .004); n.box(.01, .32, .21, 6.12, -2.2, .76, P["metal"], .003, rot=(0, .2, 0)); n.box(.002, .3, .19, 6.108, -2.2, .77, P["screen"], 0, rot=(0, .2, 0)); jar(n, 6.22, -1.82, .75, .05, .14, P["vase"])
    rug(P, 2.3, 1.3, P["rug"]).place(4.3, -1.95, 0)
    if P["key"] == "C": K.rope_picture(P, 1.32, .62).place(4.3, -.05, 180, 1.6)
    else: picture(P, .7, .5 * 1.0, P["pic"][1]).place(4.3, -.05, 180, 1.62)
    for x, y in ((3.0, -2.2), (5.2, -2.2), (5.2, -1.2), (3.0, -1.2)): spot(P).place(x, y, 0, 2.6)
    plant(P, .95, 8, "ficus", 50, leaf=(.05, .1)).place(2.62, -2.4)


def kids(P):
    bunk(P, side=-1).place(5.325, 2.275, 180); bunk(P, side=1).place(5.325, .525, 0)
    wardrobe(P, 1.05, .58).place(2.65, 1.625, 270); desk(P, 1.9).place(3.3, 2.475, 180); shelf_low(P).place(3.75, .25)
    for x in (2.85, 3.75): chair(P).place(x, 2.0, 0)
    t = Item("детское"); sh = P["shelf"] if isinstance(P["shelf"], list) else P["ply"]; t.box(1.2, .2, .025, 3.55, 2.65, 1.45, sh, .003); books(P, t, 3.0, 2.65, 1.475, .5, .22, 4); jar(t, 3.72, 2.65, 1.475, .05, .13, P["ceramic"][1])
    m, n, out = new_mat("глобус"); f = n.noise(n("ShaderNodeTexCoord").outputs["Object"], 7, 5); n.put(out.inputs[0], n("ShaderNodeBsdfPrincipled", {"Base Color": n.ramp(f, [(.5, hexc("#5F8791")), (.52, hexc("#D3BE8B")), (.62, hexc("#8C8F5C"))]), "Roughness": .35}))
    x, y, z = 3.98, .27, .85; t.cyl(.06, .015, x, y, z, P["black"]); t.cyl(.007, .06, x, y, z, P["black"]); t.lathe([(max(.0001, .11 * math.sin(a)), .165 - .11 * math.cos(a)) for a in np.linspace(0, math.pi, 24)], x, y, z, m)
    g = [principled("куб%d" % i, hexc(c), .5) for i, c in enumerate(("#B4562F", "#C9A25B", "#6A7F78", "#D8CDB8"))]; [t.box(.06, .06, .06, 3.4 + .065 * (i % 3) , .22, .85 + .06 * (i // 3), g[i % 4], .005, rot=(0, 0, .2 * i)) for i in range(5)]
    [t.box(.21, .15, .02 + .004 * i, 3.1 + i * .7, 2.42, .75, P["books"][i + 1], .002, rot=(0, 0, .2 - .3 * i)) for i in range(2)]; [t.cyl(.004, .17, 3.52 + .012 * i, 2.62, .75, g[i % 4]) for i in range(5)]; t.cyl(.04, .1, 3.54, 2.62, .75, P["ceramic"][1], cap=True)
    it = Item("лампа"); [sconce(P).place(x, 2.75, 180, 1.32) for x in (2.75, 4.12)]
    for yy, d in ((2.72, 180), (.08, 0)): [sconce(P).place(6.1 if yy > 1 else 6.1, yy, d, z) for z in (.95, 2.0)]
    rug(P, 1.55, 1.05, P["rug"]).place(3.85, 1.32, 0)
    for x, y in ((3.3, 1.3), (4.6, 1.4), (5.8, 1.4)): spot(P).place(x, y, 0, 2.6)
    blind(P, .78, .3, 1.5).place(6.42, 1.4, 90, 2.43)


def hall(P):
    W = Item("шкафы"); wardrobe(P, .8, .6, 2.4, 2).place(-5.95, 2.45, 180); wardrobe(P, 1.05).place(-5.025, 2.45, 180); d = Item("сушильный шкаф"); d.box(.595, .58, 1.85, 0, -.01, 0, P["washer"], .008); d.box(.58, .02, 1.7, 0, .29, .04, P["washer"], .006); d.box(.4, .004, .06, 0, .302, 1.64, P["black_glass"], .001); d.box(.02, .03, .4, -.24, .315, .85, P["black"], .004); d.place(-4.2, 2.45, 180); panel("антресоль", (-4.5, 2.16, 1.88), (-3.9, 2.75, 2.4), P["wardrobe"])
    if P["key"] == "C": K.half_log(P, .95).place(-5.15, .795); K.branch_hooks(P).place(-5.15, .6, 0, 1.66)
    else:
        b = Item("скамья"); sh = P["table_top"]; b.box(.9, .35, .04, -5.15, .775, .42, sh, .004); [b.box(.03, .33, .42, -5.15 + s * .42, .775, 0, P["steel"], .002) if P["key"] == "B" else b.box(.035, .33, .42, -5.15 + s * .425, .775, 0, sh, .003) for s in (-1, 1)]; b.box(.86, .3, .02, -5.15, .775, .16, sh, .002); b.cushion(.88, .34, .06, -5.15, .775, .455, P["cush"][0], p=9, puff=.4, wrinkle=.002)
        b.box(1.0, .02, .09, -5.15, .61, 1.62, sh, .003); [b.cyl(.008, .07, -5.55 + i * .2, .65, 1.64, P["black"], rot=(math.pi / 2, 0, 0)) for i in range(5)]
    for i, x in enumerate((-5.5, -5.12, -4.78)): coat(P, P["coats"][i], i, (.82, .74, .5)[i]).place(x, .63, 0, 1.62)
    bt = [principled("сапог1", hexc("#3C3A36"), .6), principled("сапог2", hexc("#A07B3E"), .7), principled("сапог3", hexc("#5B3A28"), .6)]
    for i in range(6): boot(P, bt[i // 2], .14 - .02 * (i % 3)).place(-5.48 + i * .125, .79, 0, 0 if P["key"] == "C" else .18)
    m = Item("коврик"); m.box(.6, .95, .012, -5.95, 1.2, 0, principled("коврик", (.03, .03, .03), 1.), .004); it = Item("зеркало"); it.box(.006, .5, 1.5, -3.905 - .005, 1.9, .5, principled("зеркало", (.92, .93, .93), .02, 1.), 0) if False else None
    for x in (-5.6, -4.6): spot(P).place(x, 1.4, 0, 2.6)


def shower_room(P):
    shower(P).place(1.8, 2.3, 180) if False else None
    s = Item("душ"); g = P["shower_glass"]; k = P["tap"]; s.box(.9, .9, .03, 1.8, 2.3, 0, P["tray"], .006); s.box(.9, .008, 1.95, 1.8, 1.855, .03, g, 0); s.box(.008, .9, 1.95, 1.355, 2.3, .03, g, 0)
    s.box(.9, .02, .02, 1.8, 1.855, 1.97, k, .002); s.box(.02, .9, .02, 1.355, 2.3, 1.97, k, .002); s.box(.02, .02, 1.95, 1.355, 1.855, .03, k, .002); s.box(.012, .03, .3, 1.75, 1.835, .95, k, .003)
    s.rod((1.95, 2.70, 1.0), (1.95, 2.70, 2.12), .01, k); s.rod((1.95, 2.70, 2.12), (1.95, 2.42, 2.12), .01, k); s.cyl(.11, .012, 1.95, 2.42, 2.1, k); s.rod((1.83, 2.69, 1.05), (2.07, 2.69, 1.05), .02, k); s.box(.4, .1, .02, 1.6, 2.69, 1.15, P["black"], .002); [s.cyl(.028, .17 - .02 * i, 1.48 + .08 * i, 2.69, 1.17, P["ceramic"][i % 2]) for i in range(3)]
    washer(P).place(.955, 2.46, 180); w = Item("над машиной"); w.box(.62, .6, .03, .965, 2.45, .855, P["table_top"], .003); w.cyl(.23, .95, 1.0, 2.5, 1.5, P["washer"], b=.03, n=64) if False else None
    [w.box(.3, .2, .055, .95, 2.5, .886 + i * .056, P["towels"][i % 2], .024, seg=4) for i in range(3)]
    v = Item("тумба"); v.box(.44, .6, .42, .875, 1.35, .42, P["wardrobe"] if P["key"] != "B" else P["ply"], .003); v.box(.006, .585, .005, 1.096, 1.35, .625, P["black"], 0); v.box(.46, .62, .03, .88, 1.35, .84, P["table_top"], .003); basin(P, .5, .36, .12).place(.87, 1.35, 270, .87)
    m = Item("зеркало"); m.box(.02, .55, .8, .672, 1.35, 1.25, P["black"], .003); m.box(.002, .53, .78, .684, 1.35, 1.26, principled("зеркало", (.92, .93, .93), .015, 1.), 0); m.box(.012, .45, .02, .69, 1.35, 2.08, P["led3000"], 0); jar(m, .75, 1.6, .87, .035, .12, P["ceramic"][1])
    towel(P, P["towels"][1], .42, .75).place(2.225, 1.4, 90, 1.6); x = Item("крючок"); x.box(.02, .5, .02, 2.225, 1.4, 1.6, P["black"], .003)
    for a, b in ((1.1, 1.4), (1.85, 1.4), (1.8, 2.3)): spot(P).place(a, b, 0, 2.6)


def wc(P):
    toilet(P).place(.05, 2.09, 180); b = Item("кнопка"); b.box(.24, .012, .16, .05, 2.345, 1.0, P["black"], .003)
    c = Item("шкаф инженерки"); [c.box(.496, .02, 1.18, .05 + s * .249, 2.345, 1.402, P["wardrobe"], .0015) for s in (-1, 1)]; [c.box(.012, .02, .16, .05 + s * .04, 2.325, 1.45, P["black"], .003) for s in (-1, 1)]; c.box(1., .03, .02, .05, 2.36, 1.39, P["table_top"], .002)
    r = Item("прочее"); my = 1.6 if P["key"] == "C" else 1.76
    if P["key"] == "C": K.kazan(P, .3, .15).place(-.442, my, 270)
    else: basin(P, .42, .27, .12).place(-.31, my, 270, .76); r.box(.25, .4, .03, -.32, my, .73, P["table_top"], .003)
    r.lathe([(0, .0), (.21, 0), (.215, .01), (.2, .016), (0, .016)], -.442, my, 1.5, principled("зеркало", (.92, .93, .93), .015, 1.), M=Matrix.Rotation(math.pi / 2, 4, "Y"))
    if P["key"] == "C": K.rope_ring(r, (-.432, my, 1.5), .22, .011, K.mats(P)["rope"])
    else: r.lathe([(.205, 0), (.22, 0), (.22, .022), (.205, .022)], -.442, my, 1.5, P["black"], M=Matrix.Rotation(math.pi / 2, 4, "Y"))
    r.cyl(.055, .1, .5, 2.0, .7, P["linen"], rot=(math.pi / 2, 0, 0)); r.box(.02, .14, .02, .53, 2.0, .75, P["black"], .003); towel(P, P["towels"][0], .3, .5).place(-.42, 1.17, 270, 1.35)
    for y in (1.35, 2.0): spot(P).place(.05, y, 0, 2.6)


# ось, координата стены, проём от и до, высота, петля, куда открывается, стекло; те же двери в bake.py
DOORS = [("x", -3.85, .7, 1.5, 2.05, 1, -1, 0), ("y", .95, -.3, .4, 2.05, 1, 1, 0), ("y", .95, 1.4, 2.1, 2.05, 1, 1, 0), ("x", 2.3, .1, .9, 2.05, -1, 1, 0), ("x", 2.3, -.9, -.1, 2.05, 1, 1, 0)]


def door(P, A, C, lo, hi, h, hinge, swing, glazed, mat, leaf=True, ang=83):
    it = Item("дверь"); W = hi - lo; T = .1; m = mat; hd = P["handle"]
    def b(t, d, z, w, th, hh, mm, bv=.002): it.box(*((th, w) if A == "x" else (w, th)), hh, *((C + d, t) if A == "x" else (t, C + d)), z, mm, bv)
    for s, q in ((-1, lo), (1, hi)):
        b(q - s * .004, 0, 0, .012, T + .012, h, m)
        for d in (-1, 1): b(q + s * .033, d * (T / 2 + .007), 0, .07, .014, h + .068, m, .003)
    b((lo + hi) / 2, 0, h - .008, W, T + .012, .012, m)
    for d in (-1, 1): b((lo + hi) / 2, d * (T / 2 + .007), h - .002, W, .014, .07, m, .003)
    if not leaf: return
    lf = Item("дверь"); w = W - .03; k = -hinge   # полотно вдоль местного x от петли
    if glazed:
        lf.box(w, .008, h - .03, w / 2, 0, .015, P["shower_glass"], 0); [lf.box(.04, .02, .08, .02, 0, z, P["black"], .002) for z in (.3, 1.5)]; lf.box(.03, .05, .35, w - .06, 0, .85, P["table_top"], .003)
    else:
        lf.box(w, .026, h - .025, w / 2, 0, .008, m, 0)
        for x0, x1 in ((0, .1), (w - .1, w)): lf.box(x1 - x0, .04, h - .025, (x0 + x1) / 2, 0, .008, m, .002)
        for z0, z1 in ((0, .16), (.92, 1.04), (h - .13, h - .018)): lf.box(w - .2, .04, z1 - z0, w / 2, 0, z0 + .008, m, .002)
        for s in (-1, 1): lf.cyl(.024, .008, w - .055, s * .024, .985, hd, rot=(math.pi / 2, 0, 0)); lf.rod((w - .055, s * .02, 1.0), (w - .055, s * .055, 1.0), .008, hd); lf.rod((w - .05, s * .055, 1.0), (w - .17, s * .055, 1.0), .008, hd)
    q = hi - .015 if hinge > 0 else lo + .015; ang = math.radians(ang)
    base = Vector((0, k, 0)) if A == "x" else Vector((k, 0, 0)); out = Vector((swing, 0, 0)) if A == "x" else Vector((0, swing, 0)); d = base * math.cos(ang) + out * math.sin(ang)
    P0 = (C + swing * (T / 2 + .012), q) if A == "x" else (q, C + swing * (T / 2 + .012)); lf.place(*P0, math.degrees(math.atan2(d.y, d.x)))


ROOM = dict(living=living, kitchen=living, dining=living, craft=living, stove=living, bed=bedroom, kids=kids, hall=hall, shower=shower_room, wc=wc)


VIEW = ""


def scene(exp, key, view):
    global VIEW; VIEW = view
    reset(); ex = Export(exp); P = variants.make(key)
    import re
    keep = re.compile(r"Межкомнатная дверь|^$"); rooms = ("Кухня-гостиная", "Тамбур-прихожая", "Туалет", "Душевая-постирочная", "Спальня родителей", "Детская на 4 места")
    def drop(e):
        p = e["path"]
        if p.startswith("house-one") and "storey0" in p and "ceiling" not in p:
            if e["info"] in rooms: return False
            return not (e["info"] == "" and e["mat"][0] == 24)   # двери ставим свои, как в 3D-модели
        if p.startswith(("house-shed", "house-bath")): return True
        return False
    mats = outside.Mats(ex)
    def mat(k, e):
        if e["path"].startswith("house-one"):
            if k in (12, 24): return P["wall"]
            if k in (23,): return P["ceil"]
            if k == 25: return P["trim"]
            if e["info"] in rooms: return P["floor"] if k == 19 else P["tile_floor"]
            if k in (17,): return P["trim"]
        return mats(k, e)
    far = lambda e: e["path"].startswith("site") and (e.get("count") or 0) > 1000   # трава из окна не видна, а считается долго
    ex.load(lambda e: e["vis"] and e["path"] and not outside.SKIP.search(e["path"]) and not drop(e) and not far(e), mat)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("terrain"): o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
    # низ наличника и низ перемычки лежат в одной плоскости (чёрная щель) — опускаем наличник на 4 мм
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("house-one/interior") and any(m and m.name.startswith("дверь") for m in o.data.materials):
            z = min((o.matrix_world @ v.co).z for v in o.data.vertices)
            if abs(z - 2.07) < .006: o.matrix_world = Matrix.Translation((0, 0, -.004)) @ o.matrix_world
    finishes(P); ROOM[view](P); shut = dict(kids=3, shower=2, wc=1).get(view)   # камера стоит в проёме: полотно закрыло бы кадр
    for i, d in enumerate(DOORS): door(P, *d, P["table_top"], i != shut, 14 if i == 4 and view in ("stove", "living", "dining") else 83)
    if view in ("hall",): pass
    return P


def light(view):
    sky(26, 238, 1., 1., .9)
    if view in ("hall", "shower", "wc"):   # комнаты без большого окна: мягкий отражённый свет светильников
        c = dict(hall=(-5.1, 1.6), shower=(1.4, 1.75), wc=(.05, 1.6))[view]; l = bpy.data.lights.new("л", "AREA"); l.size = .7; l.energy = dict(hall=55, shower=42, wc=26)[view]; l.color = (1, .86, .70); o = bpy.data.objects.new("л", l); bpy.context.scene.collection.objects.link(o); o.location = (*c, 2.55); o.visible_camera = False; o.visible_glossy = False


EXPO = dict(craft=-.75, living=-1.35, kitchen=-.6, dining=-1.4, stove=-1.3, bed=-1.2, kids=1.05, hall=-.1, shower=.2, wc=.3)

if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--exp", required=True); a.add_argument("--var", default="A"); a.add_argument("--views", default="living"); a.add_argument("--out", default="."); a.add_argument("--q", default="draft"); a.add_argument("--ev", type=float); A = a.parse_args()
    os.makedirs(A.out, exist_ok=True)
    for v in A.views.split(","):
        t = time.time(); V = VIEWS[v]; P = scene(A.exp, A.var, v); light(v); t1 = time.time()
        c = camera(V["cam"], (*V["look"], 0), V["lens"], V["shift"]); c.data.clip_start = V.get("clip", .05)
        W, H, S = dict(quick=(560, 315, 24), draft=(720, 405, 40), mid=(1200, 675, 72), final=(1440, 810, 28))[A.q]
        if V.get("portrait"): W, H = H, int(H * 1.25)
        render(os.path.join(A.out, f"{A.var}-{v}.{'jpg' if A.q == 'final' else 'png'}"), W, H, S, EXPO[v] + (v == "kids") * dict(A=0, B=.5, C=1.)[A.var] if A.ev is None else A.ev, noise=.03 if A.q != "final" else .04)
        print("ГОТОВО", A.var, v, "сцена", round(t1 - t), "рендер", round(time.time() - t1), "с", flush=True)
