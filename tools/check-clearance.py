#!/usr/bin/env python3
"""Проверка: трубы и кабели в земле и в подполье дома не попадают в сваи.
Запуск: python3 tools/check-clearance.py [файл модели]. Код 1, если зазор между осями < 0,30 м."""
import math, re, sys, pathlib
root = pathlib.Path(__file__).resolve().parent.parent
f = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else root / "model/dom-v-ashty-v2.html"
src = re.sub(r"\\u([0-9A-Fa-f]{4})", lambda m: chr(int(m[1], 16)), f.read_text(encoding="utf-8"))
C, a = (115.28, 88.73), math.radians(108)
loc = lambda E, N: ((E-C[0])*math.cos(a)+(N-C[1])*math.sin(a), -(E-C[0])*math.sin(a)+(N-C[1])*math.cos(a))
def to(center, rot):                                   # местные координаты постройки → местные координаты дома
    b = math.radians(rot)
    return lambda x, y: loc(center[0]+x*math.cos(b)-y*math.sin(b), center[1]+x*math.sin(b)+y*math.cos(b))
rows = (-2.88, -.96, .96, 2.88)
piles = [(-6.48+i*12.96/7, y) for i in range(8) for y in rows] + [(-1.815, -2.88), (1.64, -2.88)]
piles += [(x, y) for x in (-10.05, -8.47, -6.9) for y in rows] + [(-10.05, 4.25)]
sys.path.insert(0, str(root / "tools"))
import site_v3                                         # тех. блок, лестница к бане, резервуар — из плана v3
shed = to(*site_v3.SHED)
piles += [shed(x, y) for x, y in site_v3.SHED_PILES]
piles += [loc(*p) for p in site_v3.BATH_STAIR_PILES]
tank = [to(site_v3.TANK_AT, site_v3.TANK_ROT)(x, y) for x in (-1.6, 0, 1.6) for y in (-1, 0, 1)]
def dist(p, q, c):
    dx, dy = q[0]-p[0], q[1]-p[1]; L = dx*dx+dy*dy
    t = 0 if L == 0 else max(0, min(1, ((c[0]-p[0])*dx+(c[1]-p[1])*dy)/L))
    return math.hypot(p[0]+t*dx-c[0], p[1]+t*dy-c[1])
num = r"-?\d*\.?\d+"
nodes = {k: (float(x), float(y)) for k, x, y in re.findall(rf"(\w+):\[({num}),({num})\]", src)}
runs = []
i, j = src.index("Bg=[{system"), src.index("Rp=[Pt(")
for name, pts in re.findall(r'name:"([^"]+)"[^\[]*?pts:\[(.*?)\],(?:note|variant)', src[i:j].replace("\n", "")):
    P = []
    for m in re.finditer(rf"\$t\(({num}),({num})\)|\[({num}),({num})\]|_t\.(\w+)|ln\(({num}),({num})\)", pts):
        if m[1]: P.append((float(m[1]), float(m[2])))
        elif m[3]: P.append(loc(float(m[3]), float(m[4])))
        elif m[6]: P.append(shed(float(m[6]), float(m[7])))
        elif m[5] in nodes: P.append(loc(*nodes[m[5]]))
    runs.append(("земля", name, P))
runs.append(("земля", "Вода и кабель в баню", [loc(*p) for p in site_v3.BATH_RUN]))
i = src.index("Rp=[Pt("); j = src.index("Up=[", i)
for name, pts in re.findall(r'Pt\("\w+","([^"]+)",\[(\[.*?\])\],"', src[i:j].replace("\n", "")):
    P3 = [tuple(map(float, m)) for m in re.findall(rf"\[({num}),({num}),({num})\]", pts)]
    for p, q in zip(P3, P3[1:]):
        if min(p[2], q[2]) < -.3: runs.append(("подполье", name, [p[:2], q[:2]]))
bad, seen = 0, {}
for kind, name, P in runs:
    for p, q in zip(P, P[1:]):
        for c in piles:
            d = dist(p, q, c)
            if d < seen.get((kind, name), (9,))[0]: seen[(kind, name)] = (d, c)
for kind, name, P in runs:                             # чужие трассы не идут над резервуаром
    if kind == "земля" and not re.search("залив|перелив|резервуар|вода", name, re.I):
        for p, q in zip(P, P[1:]):
            d = min(dist(p, q, c) for c in tank)
            if d < .5: bad += 1; print(f"МАЛО  {d:4.2f} м  {name} — резервуар")
for (kind, name), (d, c) in sorted(seen.items(), key=lambda t: t[1][0]):
    if d > 1.2: continue
    ok = d >= .30; bad += not ok
    print(f"{'  ок ' if ok else 'МАЛО '} {d:4.2f} м  {kind}: {name}  — свая ({c[0]:.2f}; {c[1]:.2f})")
sys.exit(bool(bad))
