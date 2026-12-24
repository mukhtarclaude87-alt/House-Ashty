"""Мебель террасы дома: стол на 8, сварные стулья, дрова, травы, фонари. Пол террасы на 0,17 м ниже чистого пола."""
import math, random
from mathutils import Vector
import furniture as F
import crafts as K
from ashty import hexc, principled

Z = -.17


def chair(st, w0, w1, pad):
    it = F.Item("стул террасы")
    for s in (-1, 1):
        X = s * .205; it.rod((X, .19, 0), (X, .18, .43), .01, st); it.rod((X, -.22, 0), (X, -.18, .43), .01, st); it.rod((X, -.18, .43), (X, -.265, .84), .01, st); it.rod((X, .19, .42), (X, -.18, .42), .01, st)
    it.rod((-.205, .18, .42), (.205, .18, .42), .01, st); it.rod((-.205, -.18, .42), (.205, -.18, .42), .01, st)
    for i in range(5): it.box(.44, .066, .02, 0, .165 - i * .078, .43, w0, .004)
    for i in range(3): it.box(.44, .018, .07, 0, -.197 - i * .021, .56 + i * .1, w0, .004, rot=(.2, 0, 0))
    it.cushion(.4, .38, .045, 0, 0, .455, pad, p=7, puff=.5, wrinkle=.002); return it


def terrace(P):
    larch = [(.35, .205, .10), (.43, .265, .135), (.50, .32, .17)]; w0, w1 = (F.wood(f"лиственница_{a}", larch, a, .6) for a in (0, 1)); st = P["steel"]; pad = F.fabric("подушка террасы", hexc("#D8C9A8"), coarse=True); r = random.Random(3)
    t = F.Item("стол террасы"); y0, x0 = -.72, -8.55
    for i in range(9): t.box(.095, 2.0, .035, x0 - .404 + i * .101, y0, Z + .715, w1, .004)
    for s in (-1, 1):
        y = y0 + s * .72; t.box(.74, .05, .05, x0, y, Z + .0, st, .003); t.box(.05, .05, .62, x0, y, Z + .05, st, .003); t.box(.8, .05, .04, x0, y, Z + .672, st, .003)
    t.box(.04, 1.4, .04, x0, y0, Z + .2, st, .003)
    for k, y in enumerate((-1.37, -.72, -.07)):
        chair(st, w0, w1, pad).place(x0 + .64 + r.uniform(-.02, .05), y, 90 + r.uniform(-4, 4), Z); chair(st, w0, w1, pad).place(x0 - .64 - r.uniform(-.02, .05), y, -90 + r.uniform(-4, 4), Z)
    chair(st, w0, w1, pad).place(x0, y0 - 1.17, 0, Z); chair(st, w0, w1, pad).place(x0, y0 + 1.17, 180, Z)
    d = F.Item("посуда на террасе"); cl = P["vase"]; z = Z + .75; d.lathe([(0, 0), (.055, 0), (.085, .04), (.085, .085), (.045, .125), (.03, .13), (0, .132)], x0, y0, z + .02, cl); d.rod((x0 + .08, y0, z + .07), (x0 + .15, y0, z + .13), .011, cl); d.tube([Vector((x0 - .05, y0, z + .14)), Vector((x0 - .06, y0, z + .22)), Vector((x0 + .06, y0, z + .22)), Vector((x0 + .05, y0, z + .14))], .006, st)
    d.cyl(.16, .018, x0, y0, z, w1); [F.mug(P, d, x0 + a, y0 + b, z, cl) for a, b in ((.28, -.45), (-.28, .4), (.27, .35))]
    d.lathe([(0, 0), (.07, 0), (.14, .05), (.135, .05), (.066, .008), (0, .008)], x0, y0 - .55, z, w1)
    for i in range(6): a = i * 1.05; R = .055 if i else 0; d.lathe([(0, 0), (.028, .012), (.036, .036), (.026, .06), (0, .066)], x0 + R * math.cos(a), y0 - .55 + R * math.sin(a), z + .012 + (.02 if not i else 0), principled("яблоко" if i % 2 else "абрикос", hexc("#9E3B2B" if i % 2 else "#D08A3A"), .35))
    L = F.logs(P, .82, 1.45, .34, 5); L.name = "дрова террасы"; L.place(-6.86, 2.3, 90, Z + .06)
    c = F.Item("дрова террасы"); c.box(.52, 1.06, .02, -6.86, 2.3, Z + 1.62, st, .002)
    b = F.Item("кашпо террасы"); b.box(.36, 1.0, .42, -9.97, 2.2, Z + .06, w1, .006); b.box(.3, .94, .02, -9.97, 2.2, Z + .465, P["soil"], 0); [b.box(.03, .9, .06, -9.97 + s * .14, 2.2, Z, st, .003) for s in (-1, 1)]
    for i, (y, h, n) in enumerate(((1.86, .36, 46), (2.08, .3, 60), (2.32, .4, 44), (2.54, .32, 56))): q = F.plant(P, h, 30 + i, "herb", n, leaf=(.03, .055)); q.name = "кашпо террасы"; bpy_drop(q); q.place(-9.97, y, i * 70, Z + .42)
    m = F.Item("коврик террасы"); m.box(.55, .95, .014, -6.98, 1.2, Z, F.fabric("кокос", hexc("#7A5A38"), coarse=True), .004)
    for s in (0, 1): F.boot(P, principled("сапог уличный", hexc("#3E4A3A"), .5), .26 - .05 * 0).place(-6.78, .42 - s * .13, 90, Z)
    for y in (.45, 1.95):
        l = F.Item("фонарь"); X = -6.66; l.box(.03, .1, .16, X, y, 1.72, P["black"], .004); l.box(.13, .11, .02, X - .08, y, 1.93, P["black"], .003); l.box(.13, .11, .014, X - .08, y, 1.69, P["black"], .003); [l.box(.008, .008, .23, X - .08 + a * .055, y + e * .045, 1.7, P["black"], 0) for a in (-1, 1) for e in (-1, 1)]; l.lathe([(0, 0), (.022, .012), (.027, .04), (.02, .07), (0, .08)], X - .08, y, 1.76, P["bulb"], 16)
    [K.stump(P, .4, .44, 3 + i, "пень террасы").place(x, y, 0, Z) for i, (x, y) in enumerate(((-7.2, -2.45), (-9.75, -2.5)))]
    q = F.pendant(P, .95, "weave"); q.name = "подвес террасы"; q.place(x0, y0, 0, 2.82)


def bpy_drop(q):
    """У трав в ящике свой горшок не нужен: первые две детали — горшок и земля."""
    import bpy
    for o in q.parts[:2]: bpy.data.objects.remove(o)
    q.parts[:] = q.parts[2:]
