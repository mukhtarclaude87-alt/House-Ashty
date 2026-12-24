"""Баня внутри, в осях бани. python bath.py --exp <папка> --views rest,steam,wash --q draft --out <папка>"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from interior import *

LINDEN = T("#CDAE84", "#DABF98", "#E4CDA9") if False else variants.T("#C9A87C", "#D8BB92", "#E3CAA5")
VIEWS_B = {
    "rest":  dict(cam=(-2.35, -1.45, 1.3), look=(-.1, .55), lens=15.5, shift=.05, ev=.1),
    "steam": dict(cam=(.33, -.17, 1.42), look=(2.5, 1.2), lens=16.5, shift=-.07, ev=.5),
    "wash":  dict(cam=(.62, -.42, 1.4), look=(2.75, -1.6), lens=16, shift=-.08, ev=.3),
}


def scene_bath(exp, view, VS=None):
    VS = VS or {"rest": ("rest", "steam"), "steam": ("steam",), "wash": ("wash",)}[view]
    reset(); ex = Export(exp, "bath"); P = variants.make("C"); o0 = bpy.data.objects.new("ноль", None); bpy.context.scene.collection.objects.link(o0)
    lin = lambda u: outside.boards(f"липа{u}", o0, u, 2, .096, LINDEN, .003, .55, 2.6, .55)
    ceil = outside.boards("потолок", o0, 1, 0, .096, LINDEN, .003, .55, 2.6, .55); aspen = [wood("осина", variants.T("#D6BE99", "#E1CDAB", "#EBDBBE"), i, .55) for i in range(3)]
    dark = [wood("термолипа", variants.T("#6B4A30", "#825D3E", "#96704D"), i, .6) for i in range(3)]; rooms = ("Комната отдыха", "Парная", "Моечная", "Туалет")
    white = plaster("белёная стена", hexc("#EDE7DB"), .92, .12); floor = outside.boards("пол бани", o0, 0, 1, .14, outside.LARCH, .004, .5, 2.8, .7); stone = tiles("керамогранит", hexc("#6E6A64"), .3, .3, hexc("#57534E"), .003, .6, .06, stone=.22)
    mats = outside.Mats(ex)
    def want(e):
        p = e["path"]
        if not e["vis"] or not p or outside.SKIP.search(p) or (p.startswith("site") and (e.get("count") or 0) > 1000): return False
        if p.startswith("house-one/interior") or p.startswith("house-shed/interior"): return False
        if p.startswith("house-bath/interior") and "ceiling" not in p: return e["info"] in rooms or (e["info"] in (("",) if view != "wash" else ("", "Межкомнатная дверь")) and e["mat"][0] - ex.off in (132, 133, 134))
        return True
    def mat(k, e):
        q = k - ex.off if k > 84 else k
        if e["path"].startswith("house-bath"):
            if q in (120, 132): return white
            if q == 131: return ceil
            if q in (133, 125): return aspen[2]
            if e["info"] in rooms: return floor if q == 127 else stone
        return mats(k, e)
    ex.load(want, mat)
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.startswith("terrain"): o.data.polygons.foreach_set("use_smooth", np.ones(len(o.data.polygons), bool))
    st, bl = P["steel"], P["black"]; rocks = plaster("камни", hexc("#5C5954"), .9, .8, .3, 40); H = 2.3; basalt = tiles("сланец", hexc("#3F3D3A"), .3, .15, hexc("#2E2C2A"), .002, .6, .2, .5, u=1, stone=.35)
    # комната отдыха: липа до 1 м, выше белёная стена; портал печи в сланце
    panel("ов", (-2.75, -1.75, 0), (-1.86, -1.735, 1.0), lin(0)); panel("ов", (-1.85, -1.75, 0), (-.65, -1.735, .84), lin(0)); panel("ов", (-.65, -1.75, 0), (.15, -1.735, 1.0), lin(0))
    panel("л", (.135, -1.75, 0), (.15, -1.4, 1.0), lin(1)); panel("л", (.135, -.7, 0), (.15, .42, 1.0), lin(1)); panel("портал", (.12, .42, 0), (.15, 1.75, H), basalt); panel("лист", (-.6, .47, 0), (.12, 1.48, .006), P["stove_floor"]); panel("зад", (-1.65, 1.735, 0), (.12, 1.75, 1.0), lin(0))
    for a, b in (((-2.75, -1.75), (.15, -1.728)),): panel("рейка", (a[0], a[1], 1.0), (-1.86, b[1], 1.03), aspen); panel("рейка", (-.65, a[1], 1.0), (.15, b[1], 1.03), aspen)
    panel("рейка", (.128, -.7, 1.0), (.15, .42, 1.03), aspen); panel("рейка", (-1.65, 1.728, 1.0), (.12, 1.75, 1.03), aspen)
    f = Item("портал печи"); f.box(.05, .5, .52, .1, .975, .35, st, .005); f.box(.012, .36, .36, .07, .975, .43, P["stove_glass"], 0); f.box(.004, .36, .36, .085, .975, .43, P["firebrick"], 0)
    for i in range(6): f.lathe([(.001, .2 - .02 * i), (.02, .08), (.024, .03), (.01, 0)], .078, .86 + i * .045, .44, P["flame"], 10)
    f.box(.02, .015, .12, .062, 1.19, .55, P["metal"], .003); logs(P, .55, .5, .3).place(-.95, 1.52, 180)
    t = Item("стол"); t.box(1., .6, .035, -1.4, -1., .715, aspen, .004); [t.box(.03, .5, .03, -1.4 + s * .38, -1., .685, st, .002) for s in (-1, 1)]; [t.box(.03, .03, .69, -1.4 + s * .38, -1. + q * .22, 0, st, .002) for s in (-1, 1) for q in (-1, 1)]
    def bench(x, y, w, d, h=.44):
        n = max(2, round(d / .1)); [t.box(w, d / n - .012, .03, x, y - d / 2 + d / n * (i + .5), h - .03, aspen, .006) for i in range(n)]; [t.box(.03, d - .05, .03, x + s * (w / 2 - .08), y, h - .06, st, .002) for s in (-1, 1)]; [t.box(.03, .03, h - .06, x + s * (w / 2 - .08), y + q * (d / 2 - .04), 0, st, .002) for s in (-1, 1) for q in (-1, 1)]
    bench(-1.4, -1.555, 1.15, .36); [K.stump(P, .34, .44, i).place(x, -.73) for i, x in ((4, -1.7), (6, -1.12))]
    # самовар-чайник и чашки
    t.lathe([(0, 0), (.06, 0), (.085, .04), (.08, .1), (.045, .13), (.02, .14), (0, .15)], -1.3, -1.02, .75, P["ceramic"][1]); t.tube([Vector((-1.22, -1.02, .8)), Vector((-1.17, -1.02, .84)), Vector((-1.15, -1.02, .88))], .008, P["ceramic"][1]); [mug(P, t, x, y, .75, P["ceramic"][0]) for x, y in ((-1.55, -.9), (-1.62, -1.12), (-1.1, -.88))]; t.lathe([(0, .008), (.06, .008), (.1, .03), (.103, .03), (.065, 0), (0, 0)], -1.45, -1.12, .75, P["ceramic"][0])
    pendant(P, .56, "weave").place(-1.4, -1., 0, H - .02)
    c = Item("чайная"); c.box(.42, .68, .82, -.075, -.05, 0, aspen[2], .003); c.box(.45, .72, .03, -.085, -.05, .82, dark, .003); c.box(.004, .003, .7, -.288, -.05, .06, bl, 0); K.copper_bowl(c, P, -.08, .12, .85, .15); c.tube([Vector((.06, .12, .85)), Vector((.06, .12, 1.1)), Vector((-.02, .12, 1.16)), Vector((-.06, .12, 1.08))], .01, bl); c.box(.18, .66, .025, .04, -.05, 1.42, aspen, .003); [jar(c, .04, -.3 + i * .12, 1.445, .04, .12, P["glassware"], aspen[0]) for i in range(3)]; [mug(P, c, .03, .1 + i * .1, 1.445, P["ceramic"][i % 2]) for i in range(2)]
    K.branch_hooks(P, 1.0).place(-1.64, 1., 270, 1.66)
    for y, m in ((.72, P["towels"][0]), (1.02, P["towels"][1])): towel(P, m, .34, .8).place(-1.585, y, 270, 1.62)
    # потолок: спилы на обожжённой доске, над топкой — стальной лист
    rest = [(-2.75, -1.75), (.15, -1.75), (.15, 1.75), (-1.65, 1.75), (-1.65, .25), (-2.75, .25)]; brn = K.mats(P)["burnt"]
    if "rest" in VS: panel("потолок фон", (-2.75, -1.75, H - .012), (.15, .25, H), brn); panel("потолок фон", (-1.65, .25, H - .012), (.15, 1.75, H), brn); panel("потолок лист", (-.45, .42, H - .018), (.15, 1.53, H - .012), P["stove_floor"]); K.slices(P, [rest], H - .012, keep=lambda x, y: not (x > -.52 and .35 < y < 1.6))
    # парная
    I3 = .015
    if "steam" in VS:
        panel("п1", (.25, .1, 0), (.25 + I3, 1.75, H), lin(1)); panel("п2", (.25, 1.75 - I3, 0), (2.75, 1.75, H), lin(0)); panel("п3", (2.75 - I3, -.25, 0), (2.75, 1.75, H), lin(1)); panel("п4", (1.35, -.25, 0), (2.75, -.25 + I3, H), lin(0))
        s = Item("печь-каменка"); X, Y = .775, .975; s.box(.5, .5, .5, X, Y, .05, P["stove"], .008)
        for i in range(9): [s.box(.012, .56, .012, X + q * .275, Y, .08 + i * .1, st, .002) for q in (-1, 1)]; [s.box(.56, .012, .012, X, Y + q * .275, .08 + i * .1, st, .002) for q in (-1, 1)]
        rr = random.Random(5)
        for i in range(230):
            a = rr.uniform(-.24, .24); b = rr.uniform(-.24, .24); z = rr.uniform(.08, .93)
            if max(abs(a), abs(b)) < .19 and z < .84: continue
            k = rr.uniform(.035, .055); s.lathe([(0, -k * .7), (k * .7, -k * .5), (k, 0), (k * .75, k * .5), (0, k * .72)], X + a, Y + b, z, rocks, 8, Euler((rr.uniform(0, 3), rr.uniform(0, 3), 0)).to_matrix().to_4x4())
        s.cyl(.06, H - .9, X, Y, .9, P["metal"]); g = Item("ограждение"); [g.box(.03, .03, 1., X + .38, Y - .4 + i * .8, 0, aspen, .004) for i in (0, 1)]; [g.box(.025, .86, .06, X + .38, Y, .25 + i * .3, aspen, .005) for i in range(3)]
        p = Item("полок")
        def shelf(x0, x1, z):
            n = round((x1 - x0) / .1); [p.box((x1 - x0) / n - .012, 1.96, .028, x0 + (x1 - x0) / n * (i + .5), .75, z - .028, aspen, .007) for i in range(n)]; [p.box(x1 - x0, .04, .07, (x0 + x1) / 2, y, z - .1, aspen, .004) for y in (-.1, .75, 1.6)]
        shelf(1.45, 2.12, .55); shelf(2.02, 2.74, 1.05); [p.box(.02, 1.96, .06, 2.03, .75, .82 - i * .1, aspen, .004) for i in range(3)]; [p.box(.05, .05, .5, 1.5, y, 0, aspen, .004) for y in (-.18, 1.66)]
        p.box(.03, 1.9, .09, 2.70, .75, 1.4, aspen, .006); p.box(.03, 1.9, .09, 2.70, .75, 1.55, aspen, .006); L = principled("лента", (1, 1, 1), .5, 0, Emission_Color=rgba((1, .55, .22)), Emission_Strength=9.); p.box(.01, 1.9, .008, 2.68, .75, 1.38, L, 0); p.box(.01, 1.9, .008, 2.06, .75, .97, L, 0)
        k = Item("шайка"); k.cyl(.13, .2, 1.72, .15, .55, dark, r2=.15, b=.004); k.cyl(.125, .002, 1.72, .15, .71, principled("вода", (.02, .05, .05), .03)); [k.lathe([(.132 + z * .1, 0), (.137 + z * .1, 0), (.139 + z * .1, .015), (.134 + z * .1, .015)], 1.72, .15, .55 + z, P["metal"]) for z in (.03, .14)]; k.rod((1.72, .1, .72), (1.62, .45, .82), .009, aspen[0]); k.lathe([(0, 0), (.05, .01), (.055, .05), (.052, .05), (.045, .012), (0, .006)], 1.73, .08, .66, dark[0])
        V = Item("веник"); lf = P["leaf"]
        for i in range(90): a, r = rr.uniform(0, 6.28), rr.uniform(.0, .13); V.cushion(.05, .08, .004, 2.35 + r * math.cos(a) * .6, .55 + rr.uniform(0, .33), 1.055 + rr.uniform(0, .07), lf, rot=(rr.uniform(-.5, .5), rr.uniform(-.5, .5), rr.uniform(-.5, .5)), p=2, n=5)
        V.cyl(.022, .28, 2.35, .42, 0, P["bark"], rot=(math.pi / 2, 0, 0)); V.parts[-1].location.z = 1.08; [V.box(.36, .3, .012, 2.4, 1.35, 1.055, P["towels"][0], .005)]
        lamp = Item("светильник"); lamp.box(.2, .06, .12, 2.6, 1.7, 1.85, P["spot_body"], .02); lamp.box(.16, .01, .08, 2.6, 1.665, 1.87, P["bulb"], .004)
    if "wash" in VS:
        wt = tiles("плитка бани", hexc("#D9D2C4"), .3, .6, hexc("#B7B0A2"), .003, .4, .04, u=0, stone=.12); wt1 = tiles("плитка бани1", hexc("#D9D2C4"), .3, .6, hexc("#B7B0A2"), .003, .4, .04, u=1, stone=.12)
        panel("м1", (.25, -1.75, 0), (1.94, -1.742, H), wt); panel("м2", (1.94, -1.75, 0), (2.56, -1.742, 1.48), wt); panel("м3", (2.56, -1.75, 0), (2.75, -1.742, H), wt); panel("м4", (2.742, -1.75, 0), (2.75, -.35, H), wt1); panel("м5", (1.35, -.358, 0), (2.75, -.35, H), wt)
        s = Item("душ"); s.box(.88, .88, .02, 2.3, -1.3, 0, P["tray"], .005); s.box(.008, .8, 1.9, 1.86, -1.33, .02, P["shower_glass"], 0); s.box(.02, .02, 1.9, 1.86, -.92, .02, bl, .002); s.box(.02, .82, .02, 1.86, -1.33, 1.92, bl, .002); s.rod((2.45, -1.7, 1.), (2.45, -1.7, 2.05), .01, bl); s.rod((2.45, -1.7, 2.05), (2.45, -1.42, 2.05), .01, bl); s.cyl(.1, .012, 2.45, -1.42, 2.03, bl); s.rod((2.33, -1.69, 1.05), (2.57, -1.69, 1.05), .02, bl)
        bk = Item("обливное ведро"); bk.cyl(.17, .3, 2.2, -1.0, 1.72, dark, r2=.2, b=.004); [bk.lathe([(.176 + z * .1, 0), (.182 + z * .1, 0), (.184 + z * .1, .02), (.178 + z * .1, .02)], 2.2, -1.0, 1.72 + z, bl) for z in (.04, .22)]; [bk.box(.02, .02, .3, 2.2 + q * .22, -1.0, 1.85, st, .002) for q in (-1, 1)]; bk.box(.5, .04, .03, 2.2, -1., 2.14, st, .003); bk.rod((2.2, -.86, 1.75), (2.2, -.84, 1.2), .004, P["linen"])
        t2 = t; bench(1.4, -1.55, .72, .34); b = Item("бойлер"); b.box(.42, .34, .62, 1.4, -1.57, 1.32, P["washer"], .06, seg=5); towel(P, P["towels"][0], .36, .75).place(1.6, -.375, 180, 1.62); towel(P, P["towels"][1], .36, .7).place(2.02, -.375, 180, 1.62); x = Item("крючки"); x.box(.95, .02, .08, 1.8, -.37, 1.62, aspen, .003)
    for x, y in ((-2.2, -.3), (-.5, .3), (-.6, -1.2), (1.0, -1.05), (2.2, -.7)) if len(VS) > 2 else {"rest": ((-2.2, -.3), (-.5, .3), (-.6, -1.2)), "steam": (), "wash": ((1.0, -1.05), (2.2, -.7))}[view]: spot(P).place(x, y, 0, H)
    if view != "rest" and len(VS) < 3:
        l = bpy.data.lights.new("л", "AREA"); l.size = .6; l.energy = 20 if view == "steam" else 40; l.color = (1, .76, .5) if view == "steam" else (1, .87, .72); o = bpy.data.objects.new("л", l); bpy.context.scene.collection.objects.link(o); o.location = (1.4, .6 if view == "steam" else -1., 2.22); o.visible_camera = False; o.visible_glossy = False
    return P


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--exp", required=True); a.add_argument("--views", default="rest"); a.add_argument("--out", default="."); a.add_argument("--q", default="draft"); a.add_argument("--ev", type=float); A = a.parse_args()
    for v in A.views.split(","):
        t = time.time(); V = VIEWS_B[v]; scene_bath(A.exp, v); sky(24, 215, 1., 1., .9); c = camera(V["cam"], (*V["look"], 0), V["lens"], V["shift"]); c.data.clip_start = V.get("clip", .05)
        W, H, S = dict(quick=(560, 315, 24), draft=(720, 405, 40), final=(1440, 810, 28))[A.q]
        render(os.path.join(A.out, f"bath-{v}.{'jpg' if A.q == 'final' else 'png'}"), W, H, S, V["ev"] if A.ev is None else A.ev, noise=.03 if A.q != "final" else .04); print("ГОТОВО баня", v, round(time.time() - t), "с", flush=True)
