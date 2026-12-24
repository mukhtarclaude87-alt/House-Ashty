"""Дом и участок снаружи. python exterior.py --exp <папка> --views day,evening,terrace,bath --var A --q draft"""
import argparse, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from interior import *

FACADE = {"A": dict(wall="#D7D3CB"), "B": dict(wall="#3B3E41", wood=variants.BIRCH), "C": dict(wall="#6E5644", wood=variants.T("#5A3C27", "#734E33", "#8A6243"))}
# камера, взгляд, объектив, (высота солнца, сторона), экспозиция, свет в доме
VIEWS_X = {
    "day":     dict(cam=(-17.5, -12.5, 1.6), look=(-1.5, 0, 1.2), lens=30, sun=(34, 236), ev=-2.55, lit=False),
    "river":   dict(cam=(2., -21, 3.5), look=(-.5, 0, .9), lens=30, sun=(34, 236), ev=-2.55, lit=False),
    "evening": dict(cam=(-17.5, -12.5, 1.6), look=(-1.5, 0, 1.2), lens=30, sun=(-3.5, 300), ev=2.6, lit=True),
    "terrace": dict(cam=(-7.2, 1.5, 1.5), look=(-9.7, -3.4, .55), lens=20, sun=(30, 215), ev=-2.25, lit=False),
    "bath":    dict(cam=(9.2, -11.5, -1.2), look=(17.6, -4.2, -2.3), lens=30, sun=(-3., 300), ev=3.3, lit=True),
    "cars":    dict(cam=(-45.5, 25.5, 1.3), look=(-31., 13.5, -.3), lens=30, sun=(34, 236), ev=-2.55, lit=False),
    "cars2":   dict(cam=(-43.0, 14.2, .35), look=(-34.8, 17.9, -.45), lens=30, sun=(34, 200), ev=-2.55, lit=False),
    "alley":   dict(cam=(-26.6, 15.0, 1.0), look=(-9., 3., .5), lens=26, sun=(34, 236), ev=-2.55, lit=False),
    "fire":    dict(cam=(-25.6, 10.4, .1), look=(-20.4, 7.4, -1.75), lens=24, sun=(30, 215), ev=-2.45, lit=False),
    "play":    dict(cam=(-21.5, -5.2, -.9), look=(-14.2, .9, -2.0), lens=26, sun=(34, 236), ev=-2.55, lit=False),
    "site":    dict(cam=(-50., -34., 24.), look=(-13., 3., -3.), lens=30, sun=(38, 236), ev=-2.55, lit=False),
}


def scene_out(exp, key, view):
    reset(); ex = Export(exp); V = VIEWS_X[view]; outside.HAZE = 3. if V["sun"][0] > 0 else .035; outside.build(ex, "house-shed" if view != "bath" else "house-shed,house-bath", over=FACADE[key]); P = variants.make(key)
    if view in ("day", "river", "evening"): finishes(P); living(P); bedroom(P)
    if view in ("day", "river", "evening", "terrace"): import terrace; terrace.terrace(P)
    if V["lit"]:
        for x, y, e in ((-4.6, -1.1, 90), (-1.2, -.6, 90), (.9, -1.4, 60), (4.2, -1.2, 70), (-5.1, 1.6, 40)) if view == "evening" else ():
            point(x, y, 2.35, e)
        if view == "evening": [point(-8.6, s * 1.4, 2.5, 26) for s in (-1, 1)]
        if view == "bath":
            M = Export(exp, "bath").shift.inverted(); [point(*(M @ Vector(p)), e) for p, e in (((-1.2, -.5, 2.1), 70), ((1.5, .7, 2.0), 25), ((-3.3, -.7, 2.2), 14), ((-5.4, 1.2, .4), 8))]
            it = Item("пар"); m, n, out = new_mat("пар"); pr = n("ShaderNodeTexCoord").outputs["Object"]; f = n.noise(pr, 2.2, 5, .6, .8); n.put(out.inputs[1], n("ShaderNodeVolumePrincipled", {"Density": n.math("MULTIPLY", n.ramp(f, [(.48, (0, 0, 0)), (.75, (1, 1, 1))]), .55), "Color": rgba((.95, .96, 1))}))
            c = M @ Vector((-5.4, -1.05, 1.0)); it.cyl(.75, 1.5, c.x, c.y, c.z - .55, m, r2=.95, b=0)
    return V


def point(x, y, z, e, k=(1, .72, .44)):
    l = bpy.data.lights.new("л", "POINT"); l.energy = e; l.color = k; l.shadow_soft_size = .15; o = bpy.data.objects.new("л", l); bpy.context.scene.collection.objects.link(o); o.location = (x, y, z)


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--exp", required=True); a.add_argument("--var", default="A"); a.add_argument("--views", default="day"); a.add_argument("--out", default="."); a.add_argument("--q", default="draft"); a.add_argument("--ev", type=float); A = a.parse_args()
    for v in A.views.split(","):
        t = time.time(); V = scene_out(A.exp, A.var, v); sky(*V["sun"], 1., 1. if V["sun"][0] > 0 else 0., 1.2, 1.); camera(V["cam"], V["look"], V["lens"], vertical=False)
        W, H, S = dict(quick=(560, 315, 20), draft=(720, 405, 36), final=(1440, 810, 28))[A.q]
        render(os.path.join(A.out, f"{A.var}-out-{v}.{'jpg' if A.q == 'final' else 'png'}"), W, H, S, V["ev"] if A.ev is None else A.ev, noise=.04, bounces=6); print("ГОТОВО снаружи", A.var, v, round(time.time() - t), "с", flush=True)
