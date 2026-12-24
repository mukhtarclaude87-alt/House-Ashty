#!/usr/bin/env python3
"""Машины на парковке: Li Auto L9 и BMW M3 Touring (G81) — параметрические кузова.

    <python с bpy>  tools/render/cars.py build            # обе машины → tools/assets/
    <python с bpy>  tools/render/cars.py render l9 front34 out.png   # контрольный рендер
    ракурсы: front34 side rear34 front rear top wheel nose tail

Кузов — неявная поверхность: сглаженное пересечение бока, верха, носа и кормы («корыто»)
плюс надстройка с остеклением. Сетка строится surface nets, вершины сажаются точно на
поверхность, нормали берутся из градиента поля, поэтому блики гладкие и на лёгкой сетке.
Стёкла, фары, решётки, арки вырезаются по контурам в проекциях.
Чужих моделей нет, всё построено здесь по габаритам.

Оси: x вперёд от заднего бампера (0…L), y влево, z вверх от земли — как у прежних машин.
Выход: tools/assets/cars.json — левая половина (правая зеркалится при загрузке) + колесо;
car-l9.glb, car-m3t.glb — полные машины для рендеров."""
import base64, json, math, pathlib, sys
import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
ASSETS = ROOT / "tools/assets"
A = np.array


# ───────────────────────── кривые и сетки управляющих точек ─────────────────────────
def pchip(t, v, q):
    """Монотонная кубика по точкам (без выбросов), за краями — линейно. v: (n,…)"""
    t, v = np.asarray(t, float), np.asarray(v, float)
    h = np.diff(t); hs = h.reshape(-1, *[1] * (v.ndim - 1)); d = np.diff(v, axis=0) / hs
    m = np.empty_like(v); m[0], m[-1] = d[0], d[-1]
    if len(t) > 2:
        w1, w2 = 2 * hs[1:] + hs[:-1], hs[1:] + 2 * hs[:-1]
        with np.errstate(divide="ignore", invalid="ignore"):
            hm = (w1 + w2) / (w1 / d[:-1] + w2 / d[1:])
        m[1:-1] = np.where(d[:-1] * d[1:] > 0, hm, 0)
    i = np.clip(np.searchsorted(t, q, "right") - 1, 0, len(h) - 1)
    ex = lambda a: a.reshape(-1, *[1] * (v.ndim - 1))
    H, s = ex(h[i]), ex((np.clip(q, t[0], t[-1]) - t[i]) / h[i])
    r = ((1 + 2 * s) * (1 - s) ** 2 * v[i] + s * (1 - s) ** 2 * H * m[i]
         + s * s * (3 - 2 * s) * v[i + 1] + s * s * (s - 1) * H * m[i + 1])
    return r + ex(np.minimum(q - t[0], 0)) * m[0] + ex(np.maximum(q - t[-1], 0)) * m[-1]


def gauss(v, sig, axis=0):
    """Сглаживание с линейным продолжением краёв (sig — в отсчётах)."""
    if sig <= 0: return v
    n = int(3.5 * sig) + 1; k = np.exp(-.5 * (np.arange(-n, n + 1) / sig) ** 2); k /= k.sum()
    v = np.moveaxis(v, axis, 0); e = np.arange(1, n + 1).reshape(-1, *[1] * (v.ndim - 1))
    p = np.concatenate([v[:1] - e[::-1] * (v[1:2] - v[:1]), v, v[-1:] + e * (v[-1:] - v[-2:-1])])
    out = sum(k[j] * p[j:j + len(v)] for j in range(2 * n + 1))
    return np.moveaxis(out, 0, axis)


class Curve:
    def __init__(s, pts, sig=.03, d=.002, pad=.3):
        t, v = zip(*sorted(pts)); s.t = np.arange(t[0] - pad, t[-1] + pad, d)
        s.v = gauss(pchip(t, v, s.t), sig / d)

    def __call__(s, q): return np.interp(q, s.t, s.v)


class Net:
    """Поверхность v(a,b) по таблице сечений: rows = {a: [v при b1, b2, …]}."""
    def __init__(s, rows, bs, sa=.12, sb=.03, da=.01, db=.005, pad=.25):
        a = sorted(rows); s.a = np.arange(a[0] - pad, a[-1] + pad, da); s.b = np.arange(bs[0] - pad, bs[-1] + pad, db)
        v = pchip(a, A([rows[k] for k in a]), s.a)
        v = np.moveaxis(pchip(bs, np.moveaxis(v, 1, 0), s.b), 0, 1)
        s.v = gauss(gauss(v, sa / da, 0), sb / db, 1); s.da, s.db = da, db

    def __call__(s, a, b):
        u = np.clip((a - s.a[0]) / s.da, 0, len(s.a) - 1.001); w = np.clip((b - s.b[0]) / s.db, 0, len(s.b) - 1.001)
        i, j = u.astype(int), w.astype(int); u, w = u - i, w - j
        V = s.v
        return (V[i, j] * (1 - u) + V[i + 1, j] * u) * (1 - w) + (V[i, j + 1] * (1 - u) + V[i + 1, j + 1] * u) * w


def smax(a, b, k):
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.maximum(a, b) + h * h * k / 4


def smin(a, b, k): return -smax(-a, -b, k)
def sstep(t): t = np.clip(t, 0, 1); return t * t * (3 - 2 * t)


# ───────────────────────── контуры на плоскости ─────────────────────────
def rpoly(pts, r=.02, n=5):
    """Скругляет углы; r — число или список радиусов."""
    P = A(pts, float); out = []
    for i, p in enumerate(P):
        a, b = P[i - 1] - p, P[(i + 1) % len(P)] - p; la, lb = np.hypot(*a), np.hypot(*b); a, b = a / la, b / lb
        R = r[i] if isinstance(r, (list, tuple)) else r
        ang = math.acos(np.clip(a @ b, -1, 1)); t = min(R / math.tan(ang / 2) if ang < 3.1 else 0, la * .45, lb * .45)
        if t < 1e-4: out.append(p); continue
        q0, q1 = p + a * t, p + b * t
        for k in range(n + 1):
            u = k / n; out.append(q0 * (1 - u) ** 2 + 2 * p * u * (1 - u) + q1 * u * u)
    return A(out)


def sdpoly(poly, u, v):
    """Знаковое расстояние до многоугольника (внутри < 0)."""
    u, v = np.asarray(u, float), np.asarray(v, float)
    d = np.full(u.shape, 1e9); s = np.zeros(u.shape, bool)
    for a, b in zip(poly, np.roll(poly, -1, 0)):
        e = b - a; wu, wv = u - a[0], v - a[1]
        t = np.clip((wu * e[0] + wv * e[1]) / (e @ e + 1e-12), 0, 1)
        d = np.minimum(d, (wu - e[0] * t) ** 2 + (wv - e[1] * t) ** 2)
        c = (a[1] > v) != (b[1] > v)
        with np.errstate(divide="ignore", invalid="ignore"):
            s ^= c & (u < (b[0] - a[0]) * (v - a[1]) / (b[1] - a[1] + 1e-15) + a[0])
    return np.where(s, -1, 1) * np.sqrt(d)


def chaikin(P, n=2):
    P = A(P, float)
    for _ in range(n if len(P) > 2 else 0):
        q = np.empty((2 * len(P) - 2, 2)); q[0::2] = P[:-1] * .75 + P[1:] * .25; q[1::2] = P[:-1] * .25 + P[1:] * .75; q[0], q[-1] = P[0], P[-1]; P = q
    return P


def resample(P, step, closed=False, keep=12):
    """Точки вдоль ломаной с шагом ≤ step; изломы (> keep°) сохраняются."""
    P = A(P, float)
    if closed: P = np.vstack([P, P[:1]])
    out = [P[0]]
    for a, b in zip(P[:-1], P[1:]):
        n = max(1, math.ceil(np.linalg.norm(b - a) / step))
        out += [a + (b - a) * k / n for k in range(1, n + 1)]
    return A(out[:-1] if closed else out)


# ───────────────────────── сетка по полю ─────────────────────────
class Mesh:
    """Треугольники с нормалями вершин."""
    def __init__(s, P, F, N=None):
        s.P, s.F = np.asarray(P, float).reshape(-1, 3), np.asarray(F, int).reshape(-1, 3)
        s.N = N if N is not None else smooth_normals(s.P, s.F)

    def moved(s, d): return Mesh(s.P + A(d), s.F, s.N)
    def flipped(s): return Mesh(s.P, s.F[:, ::-1], -s.N)

    def tf(s, R, t=(0, 0, 0)):
        R = A(R, float); F = s.F if np.linalg.det(R) > 0 else s.F[:, ::-1]
        N = s.N @ np.linalg.inv(R); N /= np.linalg.norm(N, axis=1, keepdims=True) + 1e-12
        return Mesh(s.P @ R.T + A(t), F, N)


def join(ms):
    P, F, N, k = [], [], [], 0
    for m in ms: P.append(m.P); N.append(m.N); F.append(m.F + k); k += len(m.P)
    return Mesh(np.vstack(P), np.vstack(F), np.vstack(N))


def smooth_normals(P, F):
    n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]]); N = np.zeros_like(P)
    for j in range(3): np.add.at(N, F[:, j], n)
    return N / (np.linalg.norm(N, axis=1, keepdims=True) + 1e-15)


def flat(m, ang=35):
    """Разбивает вершины по углу, чтобы грани остались чёткими."""
    n = np.cross(m.P[m.F[:, 1]] - m.P[m.F[:, 0]], m.P[m.F[:, 2]] - m.P[m.F[:, 0]])
    ar = np.linalg.norm(n, axis=1, keepdims=True); ok = ar[:, 0] > 1e-12; F, n, ar = m.F[ok], n[ok], ar[ok]
    u = n / ar; key = np.unique(np.round(m.P, 6), axis=0, return_inverse=True)[1].reshape(-1)
    inc = {}
    for i, f in enumerate(F):
        for v in f: inc.setdefault(key[v], []).append(i)
    c = math.cos(math.radians(ang)); P, N, out, seen = [], [], [], {}
    for i, f in enumerate(F):
        t = []
        for v in f:
            js = [j for j in inc[key[v]] if u[i] @ u[j] > c]; nn = n[js].sum(0); nn = nn / np.linalg.norm(nn)
            k = (key[v], *np.round(nn, 3))
            if k not in seen: seen[k] = len(P); P.append(m.P[v]); N.append(nn)
            t.append(seen[k])
        out.append(t)
    return Mesh(A(P), A(out), A(N))


def grad(f, P, h=.003):
    g = np.empty_like(P)
    for j in range(3):
        e = np.zeros(3); e[j] = h; g[:, j] = (f(P + e) - f(P - e)) / (2 * h)
    return g


def normals(f, P):
    g = grad(f, P); return g / (np.linalg.norm(g, axis=1, keepdims=True) + 1e-12)


def project(f, P, n=4):
    for _ in range(n):
        g = grad(f, P); d = f(P)[:, None] * g / (np.sum(g * g, 1, keepdims=True) + 1e-9)
        l = np.linalg.norm(d, axis=1, keepdims=True); P = P - d * np.minimum(1, .02 / (l + 1e-12))
    return P


def nets(f, lo, hi, h):
    """Surface nets по полю f(P) на сетке с шагом h → треугольная сетка."""
    ax = [np.arange(lo[j], hi[j] + h, h) for j in range(3)]; n = [len(a) for a in ax]
    V = np.empty(n)
    for i, x in enumerate(ax[0]):
        Y, Z = np.meshgrid(ax[1], ax[2], indexing="ij")
        V[i] = f(np.stack([np.full(Y.size, x), Y.ravel(), Z.ravel()], 1)).reshape(Y.shape)
    S = V < 0; c = [k - 1 for k in n]; acc, cnt = np.zeros((*c, 3)), np.zeros(c)
    crossings = []
    for a in range(3):
        b, d = [j for j in range(3) if j != a]
        lo_, hi_ = [slice(None)] * 3, [slice(None)] * 3; lo_[a], hi_[a] = slice(0, -1), slice(1, None)
        s0, s1 = S[tuple(lo_)], S[tuple(hi_)]; I = np.argwhere(s0 != s1); crossings.append((a, I, s0[tuple(I.T)]))
        J = I.copy(); J[:, a] += 1; v0, v1 = V[tuple(I.T)], V[tuple(J.T)]; p = I.astype(float); p[:, a] += v0 / (v0 - v1)
        for db in (0, -1):
            for dd in (0, -1):
                C = I.copy(); C[:, b] += db; C[:, d] += dd
                ok = ((C >= 0) & (C < A(c))).all(1); q = tuple(C[ok].T); np.add.at(acc, q, p[ok]); np.add.at(cnt, q, 1)
    idx = np.full(c, -1); M = cnt > 0; idx[M] = np.arange(M.sum())
    P = acc[M] / cnt[M][:, None] * h + A([a[0] for a in ax]); F = []
    for a, I, inside in crossings:
        b, d = (a + 1) % 3, (a + 2) % 3; q = []
        ok = np.ones(len(I), bool)
        for db, dd in ((0, 0), (-1, 0), (-1, -1), (0, -1)):
            C = I.copy(); C[:, b] += db; C[:, d] += dd; k = ((C >= 0) & (C < A(c))).all(1); ok &= k
            C = np.clip(C, 0, A(c) - 1); q.append(idx[tuple(C.T)])
        Q = np.stack(q, 1)[ok]; w = ~inside[ok]; Q[w] = Q[w][:, ::-1]
        F += [Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]
    F = np.vstack(F); F = F[(F >= 0).all(1)]
    P = project(f, P)
    return Mesh(P, F, np.zeros_like(P))


def clip(P, F, g):
    """Режет сетку по g=0. Возвращает (внутри g<0, снаружи), вершины общие."""
    v = np.where(np.abs(g) < 1e-6, 1e-6, g); s = v[F] < 0; k = s.sum(1)
    ins, outs = [F[k == 3]], [F[k == 0]]; newP, cache, n = [], {}, len(P)
    def cut(a, b):
        key = (a, b) if a < b else (b, a)
        if key not in cache:
            t = v[key[0]] / (v[key[0]] - v[key[1]]); cache[key] = n + len(newP); newP.append(P[key[0]] * (1 - t) + P[key[1]] * t)
        return cache[key]
    I, O = [], []
    for f, m, c in zip(F[(k == 1) | (k == 2)], s[(k == 1) | (k == 2)], k[(k == 1) | (k == 2)]):
        lone = int(np.argmax(m if c == 1 else ~m)); a, b, d = f[lone], f[(lone + 1) % 3], f[(lone + 2) % 3]
        p, q = cut(a, b), cut(a, d)
        (I if c == 1 else O).append((a, p, q)); (O if c == 1 else I).extend([(p, b, d), (p, d, q)])
    P2 = np.vstack([P, A(newP).reshape(-1, 3)])
    return P2, np.vstack([ins[0], A(I, int).reshape(-1, 3)]), np.vstack([outs[0], A(O, int).reshape(-1, 3)])


def compact(P, F):
    u, i = np.unique(F, return_inverse=True); return P[u], i.reshape(-1, 3)


def weld(P, F, tol=1e-5):
    k, first, inv = np.unique(np.round(P / tol).astype(int), axis=0, return_index=True, return_inverse=True)
    F = inv.reshape(-1)[F]; F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    return P[first], F


def decimate(P, F, target):
    """Упрощение модификатором Decimate; кромка у y=0 остаётся в плоскости."""
    import bpy
    P, F = compact(*weld(P, F))
    if len(F) <= target: return P, F
    me = bpy.data.meshes.new("d"); me.from_pydata(P.tolist(), [], F.tolist()); ob = bpy.data.objects.new("d", me)
    bpy.context.scene.collection.objects.link(ob)
    m = ob.modifiers.new("d", "DECIMATE"); m.ratio = target / len(F); m.use_collapse_triangulate = True
    ev = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()); e = ev.to_mesh()
    p = np.empty(len(e.vertices) * 3); e.vertices.foreach_get("co", p); e.calc_loop_triangles()
    t = np.empty(len(e.loop_triangles) * 3, int); e.loop_triangles.foreach_get("vertices", t)
    bpy.data.objects.remove(ob); bpy.data.meshes.remove(me)
    return p.reshape(-1, 3), t.reshape(-1, 3)


def border(F):
    """Направленные рёбра кромки (a→b), как они идут в своём треугольнике."""
    E = np.vstack([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]); k = np.sort(E, 1)
    _, inv, c = np.unique(k, axis=0, return_inverse=True, return_counts=True)
    return E[c[inv.reshape(-1)] == 1]


# ───────────────────────── простые тела ─────────────────────────
def lathe(prof, n=48, ang=40, arc=None):
    """Вращение профиля [(r, y)] вокруг оси колеса (ось y)."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False) if arc is None else np.linspace(*arc, n)
    p = A(prof, float); m = len(p)
    P = np.stack([np.outer(np.cos(a), p[:, 0]), np.tile(p[:, 1], (n, 1)), np.outer(np.sin(a), p[:, 0])], -1).reshape(-1, 3)
    F = []
    for i in range(n if arc is None else n - 1):
        j = (i + 1) % n
        for k in range(m - 1):
            q = [i * m + k, i * m + k + 1, j * m + k + 1, j * m + k]
            F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    return flat(Mesh(P, F), ang)


def sweep(P, N, prof, closed=False, caps=True, ang=40, side=None, width=None):
    """Профиль [(u, w)] вдоль пути P: u — вбок, w — по нормали N. width — множитель u в точках."""
    P, N = A(P, float), A(N, float); n, m = len(P), len(prof)
    T = (np.roll(P, -1, 0) - np.roll(P, 1, 0)) if closed else np.gradient(P, axis=0)
    T /= np.linalg.norm(T, axis=1, keepdims=True) + 1e-12
    S = np.cross(N, T) if side is None else np.tile(A(side, float), (n, 1)); S /= np.linalg.norm(S, axis=1, keepdims=True) + 1e-12
    k = np.ones(n) if width is None else A(width, float); pr = A(prof, float)
    V = P[:, None] + S[:, None] * (pr[None, :, :1] * k[:, None, None]) + N[:, None] * pr[None, :, 1:2]
    F = []
    loop = m > 2
    for i in range(n if closed else n - 1):
        j = (i + 1) % n
        for a in range(m if loop else m - 1):
            b = (a + 1) % m; q = [i * m + a, j * m + a, j * m + b, i * m + b]
            F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    if loop and caps and not closed:
        F += [(0, b, b + 1) for b in range(1, m - 1)] + [((n - 1) * m, (n - 1) * m + b + 1, (n - 1) * m + b) for b in range(1, m - 1)]
    M = Mesh(V.reshape(-1, 3), F)
    if not loop: M.N = np.repeat(N, m, 0); return orient(M)
    return flat(outward(M), ang)


def orient(M):
    """Обход треугольников — по заданным нормалям."""
    n = np.cross(M.P[M.F[:, 1]] - M.P[M.F[:, 0]], M.P[M.F[:, 2]] - M.P[M.F[:, 0]])
    w = (n * M.N[M.F].sum(1)).sum(1) < 0; M.F[w] = M.F[w][:, ::-1]; return M


def outward(M):
    """Замкнутое тело: объём должен быть положительным."""
    a, b, c = (M.P[M.F[:, j]] - M.P.mean(0) for j in range(3))
    if np.einsum("ij,ij->i", a, np.cross(b, c)).sum() < 0: M.F = M.F[:, ::-1]
    M.N = smooth_normals(M.P, M.F); return M


def box(c, s, ch=.01, rot=None, ang=50):
    """Параллелепипед с фаской ch (выпуклая оболочка)."""
    import bmesh
    h = A(s, float) / 2; ch = min(ch, h.min() * .9); pts = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                g = A([sx, sy, sz])
                for j in range(3): q = h - ch; q[j] = h[j]; pts.append(q * g)
    bm = bmesh.new(); [bm.verts.new(p) for p in pts]; bmesh.ops.convex_hull(bm, input=bm.verts); bmesh.ops.triangulate(bm, faces=bm.faces)
    bm.verts.index_update(); P = A([v.co[:] for v in bm.verts]); F = A([[v.index for v in f.verts] for f in bm.faces]); bm.free()
    if rot is not None: P = P @ A(rot).T
    return flat(outward(Mesh(P + A(c), F)), ang)


def rotm(axis, deg):
    a = math.radians(deg); c, s = math.cos(a), math.sin(a)
    return A({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])


def blob(c, s, e=2.8, nu=14, nv=8, warp=None, rot=None):
    """Суперэллипсоид — корпуса зеркал, подголовники."""
    P, F = [], []; pw = lambda t: np.sign(t) * np.abs(t) ** (2 / e)
    for i in range(nv + 1):
        v = -math.pi / 2 + math.pi * i / nv
        for j in range(nu):
            u = 2 * math.pi * j / nu; P.append([pw(math.cos(v)) * pw(math.cos(u)), pw(math.cos(v)) * pw(math.sin(u)), pw(math.sin(v))])
    for i in range(nv):
        for j in range(nu):
            a, b, c_, d = i * nu + j, i * nu + (j + 1) % nu, (i + 1) * nu + (j + 1) % nu, (i + 1) * nu + j
            F += [(a, b, c_), (a, c_, d)]
    P = A(P) * A(s) / 2
    if warp: P = warp(P)
    if rot is not None: P = P @ A(rot).T
    P, F = weld(P, A(F)); return outward(Mesh(P + A(c), F))


def plane_poly(poly, frame):
    """Плоский многоугольник (веер от центра); frame = (o, u, v)."""
    o, u, v = (A(q, float) for q in frame); p = A(poly, float); P = np.vstack([p.mean(0), p]); n = len(p)
    F = [(0, 1 + i, 1 + (i + 1) % n) for i in range(n)]; N = np.cross(u, v)
    return orient(Mesh(o + P[:, :1] * u + P[:, 1:] * v, F, np.tile(N / np.linalg.norm(N), (n + 1, 1))))


# ───────────────────────── общий каркас машины ─────────────────────────
class Car:
    """Поле кузова + сборка деталей. half — левая половина, full — без зеркала."""
    h = .016

    def __init__(s):
        s.half, s.full = {}, {}; s.regions = []; s.setup()

    def add(s, mat, *ms, full=False):
        d = s.full if full else s.half
        for m in ms: d.setdefault(mat, []).append(m)

    # поле
    def f(s, P): return s.body(P[:, 0], np.abs(P[:, 1]), P[:, 2])

    def flare(s, x, z):
        out = 0
        for (cx, R), (amp, w) in zip(s.arches, s.flares):
            d = np.hypot(x - cx, z - s.r); t = 1 - sstep((d - R) / w); out = out + amp * t * sstep((z - .1) / .15)
        return out

    def tub(s, x, y, z):
        side = y - s.W(x, z) - s.flare(x, z) - s.ridges(x, z)
        t = smax(side, z - s.H(x, y) - s.domes(x, y), s.k_top)
        t = smax(t, s.k_nx * (x - s.xf(z) + s.cf(y)), s.k_nose)
        t = smax(t, s.xr(z) + s.cr(y) - x, s.k_tail)
        return smax(t, s.zb(x) - z, .03)

    def gh(s, x, y, z):
        d = np.maximum(z - s.z_belt, -.02); side = (y - s.G(x) + s.lean[0] * d + s.lean[1] * d * np.abs(d)) * .93
        t = smax(side, z - s.R(x) + s.crown * (y / .7) ** 2, s.k_roof)
        t = smax(t, (x - s.xw(z) + s.cw * (y / .75) ** 2) * s.k_ws, s.k_apil)
        t = smax(t, (s.xg(z) + s.cg * (y / .75) ** 2 - x) * s.k_rg, s.k_dpil)
        return smax(t, s.z_belt - .05 - z, .02)   # ниже пояса надстройки нет

    def ridges(s, x, z): return 0
    def domes(s, x, y): return 0
    def extras(s, x, y, z, t): return t
    def body(s, x, y, z): return s.extras(x, y, z, smin(s.tub(x, y, z), s.gh(x, y, z), s.k_belt))

    # лучи на поверхность
    def hit(s, O, D, tmax=2.4, back=False):
        O = np.atleast_2d(A(O, float)); D = np.broadcast_to(A(D, float), O.shape); T = np.arange(0, tmax, .01)
        V = np.stack([s.f(O + D * t) for t in T], 1); i = np.argmax(V < 0, 1)
        if not (V < 0).any(1).all(): raise ValueError(f"луч мимо кузова: {O[~(V < 0).any(1)][:3]}")
        a, b = T[np.maximum(i - 1, 0)], T[i]
        for _ in range(22):
            m = (a + b) / 2; w = s.f(O + D * m[:, None]) < 0; b = np.where(w, m, b); a = np.where(w, a, m)
        P = O + D * b[:, None]; return P, normals(s.f, P)

    def on_side(s, q): q = A(q, float); return s.hit(np.stack([q[:, 0], np.full(len(q), 1.3), q[:, 1]], 1), (0, -1, 0))
    def on_front(s, q): q = A(q, float); return s.hit(np.stack([np.full(len(q), s.L + .2), q[:, 0], q[:, 1]], 1), (-1, 0, 0))
    def on_rear(s, q): q = A(q, float); return s.hit(np.stack([np.full(len(q), -.2), q[:, 0], q[:, 1]], 1), (1, 0, 0))
    def on_top(s, q): q = A(q, float); return s.hit(np.stack([q[:, 0], q[:, 1], np.full(len(q), 2.)], 1), (0, 0, -1))

    def line(s, view, pts, w=.005, off=.0012, mat="gap", closed=False, step=.05, prof=None):
        """Полоска или накладка по поверхности: швы, молдинги, световые линии."""
        if not closed: pts = chaikin(pts)
        P, N = getattr(s, "on_" + view)(resample(pts, step, closed))
        prof = [(-w / 2, 0), (w / 2, 0)] if prof is None else prof
        s.add(mat, sweep(P + N * off, N, prof, closed))

    # проекции для вырезов
    def gs(s, poly): return lambda P: sdpoly(poly, P[:, 0], P[:, 2])
    def gf(s, poly, x0=None): return lambda P: np.maximum(sdpoly(poly, P[:, 1], P[:, 2]), (s.L * .8 if x0 is None else x0) - P[:, 0])
    def gr(s, poly, x1=.7): return lambda P: np.maximum(sdpoly(poly, P[:, 1], P[:, 2]), P[:, 0] - x1)
    def on_gh(s, g): return lambda P: np.maximum(g(P), s.gh(P[:, 0], np.abs(P[:, 1]), P[:, 2]) - s.tub(P[:, 0], np.abs(P[:, 1]), P[:, 2]) + .001)

    # оболочка: вырезы + вставки + отбортовка
    def shell(s, paint_target):
        fld = s.f; M = nets(fld, (-.06, -.04, .04), (s.L + .06, 1.06, s.top + .06), s.h)
        P, _, F = clip(M.P, M.F, M.P[:, 1]); P[:, 1] = np.where(np.abs(P[:, 1]) < 1e-4, 0, P[:, 1]); P, F = compact(P, F)
        P0, F0 = P, F
        def arch(P):
            g = np.full(len(P), 9.)
            for cx, R in s.arches: g = np.minimum(g, np.maximum(np.hypot(P[:, 0] - cx, P[:, 2] - s.r) - R, s.y_in - P[:, 1]))
            return g
        cuts = [("", arch, 0, 0, 0)] + s.regions
        for name, g, dep, tgt, grow in cuts: P, _, F = clip(P, F, g(P))
        s.skin("paint", P, F, 0, paint_target, flange=.016, deep=[arch] + [g for _, g, dep, *_ in s.regions if dep > .012])
        for i, (name, g, dep, tgt, grow) in enumerate(cuts[1:], 1):
            # вставка чуть больше выреза и утоплена на dep — щелей не видно
            p, fi, _ = clip(P0, F0, g(P0) - grow)
            p, _, fi = clip(p, fi, arch(p))
            for nm, g2, d2, t2, gr2 in cuts[1:i]:
                p, _, fi = clip(p, fi, g2(p) + gr2 * .5)
            if len(fi): s.skin(name, p, fi, dep, tgt, flange=0)
        # тёмная изнанка: сквозь стёкла не видно улицу
        p, _, f = clip(P0, F0, np.minimum.reduce([g(P0) for n, g, *_ in cuts if n in ("", "glass", "glassdark")])); p, f = decimate(p, f, 420)
        n = normals(fld, p); s.add("cabin", Mesh(p - n * .035, f[:, ::-1], -n))

        for g in getattr(s, "covers", []):
            p, f, _ = clip(P0, F0, g(P0)); s.skin("clear", p, f, .001, 120, flange=0)

    def skin(s, mat, P, F, dep, target, flange, deep=()):
        P, F = decimate(P, F, target); P = project(s.f, P, 2)   # упрощение чуть сдвигает вершины — возвращаем
        P[:, 1] = np.where(P[:, 1] < 2e-3, 0, P[:, 1]); P, F = compact(*weld(P, F))
        n = normals(s.f, P); mid = P[:, 1] == 0; n[mid, 1] = 0
        M = Mesh(P - n * dep, F, n)
        if flange:
            E = border(F); m = P[E].mean(1); E = E[(np.min([np.abs(g(m)) for g in deep], 0) < .004) & ~(mid[E[:, 0]] & mid[E[:, 1]])]; a, b = E.T; k = len(P)
            q = P - n * flange
            V = np.vstack([P[a], P[b], q[a], q[b]]); m = len(a); i = np.arange(m)
            W = Mesh(V, np.vstack([np.stack([i + m, i, i + 2 * m], 1), np.stack([i + m, i + 2 * m, i + 3 * m], 1)])); s.add(mat, flat(W, 40))
        s.add(mat, M)

    def liners(s):
        """Подкрылки."""
        for cx, R in s.arches:
            b = math.asin((s.r - s.zb(cx) - .02) / R); a = np.linspace(-b, math.pi + b, 26); y1 = [s.W(A([cx + R * math.cos(t)]), A([max(.2, s.r + R * math.sin(t))]))[0] for t in a]
            P, F = [], []
            for t, y in zip(a, y1):
                x, z = cx + (R + .004) * math.cos(t), s.r + (R + .004) * math.sin(t); P += [(x, y - .012, z), (x, .46, z), (cx, .46, s.r)]
            for i in range(len(a) - 1):
                k = 3 * i; F += [(k, k + 3, k + 1), (k + 3, k + 4, k + 1), (k + 1, k + 4, k + 2)]
            M = Mesh(P, F); s.add("cabin", M, M.flipped())
            # отбортовка арки — ровная кромка по окружности
            q = np.stack([cx + (R + .005) * np.cos(a), s.r + (R + .005) * np.sin(a)], 1); p, n = s.on_side(q[1:-1])
            s.add("paint", sweep(p, n, [(-.0075, -.016), (-.0065, .0015), (.0045, .0025), (.0085, -.002)], ang=60, caps=False))

    def finish(s):
        """→ {материал: сетка}, половина и целое."""
        return {k: join(v) for k, v in s.half.items()}, {k: join(v) for k, v in s.full.items()}

    def seats(s, rows, y=.38, z=.45, w=.50, h=.62):
        for x in rows:
            s.add("cabin", box((x + .02, y, z), (.50, w, .16), .05), box((x - .27, y, z + .33), (.15, w * .94, h), .05, rotm("y", -14)),
                  box((x - .38, y, z + .33 + h / 2 + .09), (.09, .25, .17), .035, rotm("y", -14)))

    def plate(s, rear, z, x=None, tilt=0):
        q = A([[0, z - .056], [0, z + .056]]); P, N = (s.on_rear if rear else s.on_front)(q); sx = -1 if rear else 1
        x = (P[:, 0].min() - .012 if rear else P[:, 0].max() + .012) if x is None else x
        R = rotm("y", tilt * sx)
        s.add("plastic", box((x, .0, z), (.012, .532, .124), .003, R), full=True)
        s.add("plate", box((x + sx * .006, 0, z), (.008, .516, .108), .002, R), full=True)
        # поле региона: только рамка, без цифр
        for y0, y1 in ((-.254, -.251), (.251, .254), (.148, .151)): s.add("gap", box((x + sx * .0105, sx * -(y0 + y1) / 2, z), (.001, .003, .1), .0003, R), full=True)
        for dz in (-.05, .05): s.add("gap", box((x + sx * .0105, 0, z + dz), (.001, .505, .003), .0003, R), full=True)

    def patch(s, poly, view):
        c = poly.mean(0); q = np.vstack([c[None], c + (poly - c) * .55, poly]); n = len(poly); i = np.arange(n); j = (i + 1) % n
        F = np.vstack([np.stack([0 * i, 1 + i, 1 + j], 1), np.stack([1 + i, 1 + n + i, 1 + n + j], 1), np.stack([1 + i, 1 + n + j, 1 + j], 1)])
        P, N = getattr(s, "on_" + view)(q); M = orient(Mesh(P, F, N)); return (P, N), M.F

    def lens(s, P, N, R):
        N = N / np.linalg.norm(N); u = np.cross([0, 0, 1.], N); u /= np.linalg.norm(u); v = np.cross(N, u); B = np.stack([u, N, v], 1)
        s.add("chrome", lathe([(R, -.02), (R, .001), (R * .88, .001), (R * .80, -.010)], 18, 50).tf(B, P)); s.add("lens", lathe([(R * .84, -.010), (R * .68, -.001), (R * .36, .005), (0, .007)], 16, 60).tf(B, P))

    def badge(s, P, N, R):
        u = np.cross([0, 1., 0], N); u /= np.linalg.norm(u); B = np.stack([u, N, np.cross(u, N)], 1)
        s.add("chrome", lathe([(R, -.004), (R * .97, .0035), (R * .86, .0035)], 24, 50).tf(B, P), full=True); s.add("trim", lathe([(R * .86, .003), (0, .0036)], 24, 50).tf(B, P), full=True)

    def mirror(s, c, size, foot, mat="paint"):
        """Корпус зеркала: полный спереди, срезан сзади под стекло; тонкая ножка."""
        def warp(P):
            P = P.copy(); u = P[:, 1] / (size[1] / 2); P[:, 2] *= 1 - .20 * u; P[:, 0] = np.where(P[:, 0] < 0, P[:, 0] * .28, P[:, 0] * (1 - .16 * u)); P[:, 2] += .05 * size[2] * u; return P
        R = rotm("z", -9); s.add(mat, blob(c, size, 2.9, 14, 8, warp, R))
        p = blob((0, 0, 0), (.004, size[1] * .84, size[2] * .76), 3.2, 16, 6).P; q = p[:, 1:] * [1, 1]; k = np.argsort(np.arctan2(q[:, 1], q[:, 0])); hull = [(math.copysign(abs(math.cos(t)) ** .6, math.cos(t)) * size[1] * .41, math.copysign(abs(math.sin(t)) ** .6, math.sin(t)) * size[2] * .36) for t in np.linspace(0, 2 * math.pi, 20, endpoint=False)]
        o = A(c) + R @ A([-size[0] * .14 - .003, 0, .003]); s.add("mirror", plane_poly(hull, (o, R @ A([0, -1., 0]), (0, 0, 1))))
        a, b = A(foot, float), A(c, float) - A([.0, size[1] * .30, size[2] * .36]); t = np.linspace(0, 1, 4)[:, None]
        s.add("trim", sweep(a + (b - a) * t, np.tile([0, 0, 1.], (4, 1)), [(-.045, -.012), (-.035, .012), (.035, .012), (.045, -.012)]))

    def wipers(s, *arms):
        for q in arms:
            pts = resample(q, .10); P, N = s.on_top(np.stack([pts[:, 0], np.abs(pts[:, 1])], 1)); P[:, 1] = pts[:, 1]; N[:, 1] *= np.where(pts[:, 1] < 0, -1, 1)
            s.add("plastic", sweep(P + N * .010, N, [(-.006, -.006), (-.003, .003), (.003, .003), (.006, -.006)]), full=True)

    def wheel_in(s, c, tilt):
        a = np.linspace(0, 2 * np.pi, 20, endpoint=False); R = rotm("y", -tilt); ring = np.stack([0 * a, .18 * np.cos(a), .18 * np.sin(a)], 1) @ R.T + A(c)
        N = np.stack([0 * a, np.cos(a), np.sin(a)], 1) @ R.T
        s.add("cabin", sweep(ring, N, [(-.013, 0), (0, .013), (.013, 0), (0, -.013)], closed=True, ang=100), box(A(c) + A([.02, 0, 0]), (.05, .13, .10), .02, R), box(A(c), (.015, .34, .03), .005, R), full=True)

    def build(s, paint_target=3000):
        s.shell(paint_target); s.liners(); s.details(); H, F = s.finish()
        w = {}; s.wheel(lambda m, *q: w.setdefault(m, []).extend(q)); W = {k: join(v) for k, v in w.items()}
        return H, F, W

    def place(s, W):
        """Четыре колеса из одного: левые как есть, правые — зеркально."""
        out = {}
        for x in s.wheels:
            for sg in (1, -1):
                for k, m in W.items(): out.setdefault(k, []).append(m.tf(np.diag([1, sg, 1]), (x, sg * s.track, s.r)))
        return out


# ───────────────────────── колёса ─────────────────────────
def tyre(R, rim, w, n=40):
    H = R - rim; g = lambda y: [(R - .001, y - .006), (R - .008, y - .004), (R - .008, y + .004), (R - .001, y + .006)]
    side = [(rim - .004, .41), (rim + .3 * H, .488), (rim + .6 * H, .496), (R - .012, .442), (R - .002, .385)]
    p = [(r, -y * w) for r, y in side[2:]] + g(0) + [(r, y * w) for r, y in side[::-1]]
    return lathe(p, n, 30)


def spoke(rs, n_out, half, ang, off, thick=.022, slope=.5):
    """Луч диска: rs — радиусы, n_out — y лицевой грани, half — полуширина, off — боковой сдвиг."""
    c, s = math.cos(ang), math.sin(ang); u, t = A([c, 0, s]), A([-s, 0, c]); P = []
    for r, y, h, o in zip(rs, n_out, half, off):
        b = u * r + t * o
        P += [b + t * (-h * 1.15) + A([0, y - thick, 0]), b + t * (-h) + A([0, y - .004, 0]), b + t * (-h * slope) + A([0, y, 0]),
              b + t * (h * slope) + A([0, y, 0]), b + t * h + A([0, y - .004, 0]), b + t * (h * 1.15) + A([0, y - thick, 0])]
    m, F = 6, []
    for i in range(len(rs) - 1):
        for a in range(m - 1):
            q = [i * m + a, i * m + a + 1, (i + 1) * m + a + 1, (i + 1) * m + a]; F += [(q[0], q[1], q[2]), (q[0], q[2], q[3])]
    M = Mesh(P, F); n = np.cross(M.P[M.F[:, 1]] - M.P[M.F[:, 0]], M.P[M.F[:, 2]] - M.P[M.F[:, 0]])
    if n[:, 1].sum() < 0: M.F = M.F[:, ::-1]
    return flat(M, 28)


def brakes(add, R, y, cal, col):
    add("disc", lathe([(R, y - .024), (R, y), (R * .58, y), (R * .56, y + .02), (.05, y + .02)], 26, 30))
    a0, a1 = cal; p = [(R * .66, y - .05), (R * .66, y + .035), (R * .74, y + .045), (R * 1.0, y + .045), (R * 1.09, y + .03), (R * 1.09, y - .05)]
    add(col, lathe(p[::-1], 9, 35, (a0, a1)))
    for a in (a0, a1):
        c, s = math.cos(a), math.sin(a); M = plane_poly(p, ((0, 0, 0), (c, 0, s), (0, 1, 0))); add(col, M, M.flipped())


# ───────────────────────── Li Auto L9 ─────────────────────────
class L9(Car):
    L, top, r = 5.218, 1.80, .386
    wheels = (1.17, 4.275); track = .858; tw = .265; rim_r = .2667
    k_top, k_nose, k_tail, k_roof, k_apil, k_dpil, k_belt = .075, .085, .085, .10, .09, .09, .022
    k_nx, k_ws, k_rg = 1, .56, .95
    crown = .045

    def setup(s):
        s.arches = [(x, .422) for x in s.wheels]; s.flares = [(.016, .11), (.016, .11)]; s.y_in = .62
        zz = [.2, .36, .6, .85, 1.0, 1.12]
        s.W = Net({0: [.86, .905, .93, .935, .92, .89], .6: [.93, .962, .978, .978, .962, .925], 1.2: [.945, .968, .980, .982, .965, .93],
                   2.6: [.94, .962, .966, .978, .966, .935], 3.7: [.94, .963, .970, .978, .963, .925], 4.3: [.94, .965, .979, .976, .952, .90],
                   4.8: [.915, .94, .957, .950, .925, .87], 5.2: [.86, .89, .91, .90, .87, .81]}, zz, .2, .05)
        yy = [-.3, 0, .3, .6, .8, .92, 1.0]
        H = {5.3: .925, 5.2: .955, 5.08: .985, 4.9: 1.025, 4.6: 1.075, 4.3: 1.112, 4.1: 1.13, 3.8: 1.145, 2.6: 1.15, 1.2: 1.17, .3: 1.18, 0: 1.18}
        s.H = Net({x: [z - .006, z, z - .006, z - .022, z - .045, z - .075, z - .11] for x, z in H.items()}, yy, .08, .05)
        s.xf = Curve([(.15, 5.02), (.22, 5.10), (.30, 5.165), (.42, 5.205), (.55, 5.217), (.75, 5.218), (.88, 5.212), (.97, 5.196), (1.1, 5.15)], .03)
        s.cf = Curve([(-.3, .006), (0, 0), (.3, .006), (.55, .032), (.72, .078), (.84, .140), (.92, .215), (1.0, .345)], .03)
        s.xr = Curve([(.15, .20), (.25, .10), (.34, .035), (.45, .006), (.62, .0), (.78, .012), (.95, .022), (1.08, .03), (1.2, .055)], .03)
        s.cr = Curve([(-.3, .004), (0, 0), (.4, .008), (.65, .034), (.8, .080), (.9, .150), (1.0, .29)], .03)
        s.zb = Curve([(0, .28), (.5, .235), (1.5, .215), (4, .215), (4.7, .22), (5.2, .235)], .05)
        s.z_belt = 1.10; s.lean = (.17, .17)
        s.G = Curve([(0, .80), (.3, .855), (.8, .895), (1.5, .912), (2.6, .912), (3.3, .898), (3.8, .868), (4.3, .81)], .12)
        s.R = Curve([(.1, 1.665), (.4, 1.70), (.8, 1.733), (1.4, 1.757), (2.0, 1.765), (2.6, 1.757), (3.0, 1.735), (3.3, 1.705), (3.6, 1.66)], .10)
        s.xw = Curve([(.95, 4.45), (1.1, 4.19), (1.3, 3.865), (1.5, 3.55), (1.68, 3.27), (1.85, 3.0)], .05); s.cw = .15
        s.xg = Curve([(1.0, .02), (1.1, .045), (1.3, .115), (1.5, .205), (1.66, .30), (1.85, .43)], .04); s.cg = .09

        # остекление
        c = Curve([(3.95, 1.128), (3.0, 1.137), (1.6, 1.152), (.5, 1.18)], 0)
        dlo = rpoly([(3.80, c(3.8)), (3.52, 1.335), (3.02, 1.618), (2.3, 1.652), (1.4, 1.645), (.80, 1.615), (.63, 1.56), (.56, 1.30), (.60, c(.6))], [.02, .4, .12, .5, .5, .1, .08, .1, .05])
        s.dlo = dlo
        ws = rpoly([(-.4, 1.115), (.45, 1.115), (.77, 1.125), (.765, 1.18), (.635, 1.655), (.4, 1.675), (-.4, 1.685)], [0, .2, .04, .05, .06, .2, 0])
        rg = rpoly([(-.4, 1.21), (.66, 1.22), (.70, 1.27), (.60, 1.60), (.5, 1.625), (-.4, 1.63)], [0, .05, .05, .05, .05, 0])
        panes = []
        for a, b in ((2.455, 3.44), (1.40, 2.375), (0, 1.32), (3.47, 4.2)):
            k = .06 if a != 3.47 else 0
            q = rpoly([(a - .02, .9), (b - .02, .9), (b - (.0 if b > 3 else .02), 1.9), (a - .02 + (.06 if a == 0 else 0), 1.9)], 0); panes.append(q)
        inner = lambda P: sdpoly(dlo, P[:, 0], P[:, 2]) + .016
        pane = lambda P: np.maximum(inner(P), np.minimum.reduce([sdpoly(q, P[:, 0], P[:, 2]) for q in panes]))
        side = lambda P: P[:, 1] - .5
        s.pane = pane
        pano = rpoly([(.98, -.4), (3.03, -.4), (2.98, .50), (2.9, .56), (1.05, .56), (.98, .50)], [0, 0, .05, .05, .05, .05])
        # фары и воздухозаборники
        s.lamp = rpoly([(.60, .69), (.875, .715), (.905, .66), (.90, .52), (.865, .465), (.655, .455), (.61, .50)], .025)
        s.grille = rpoly([(-.4, .455), (.50, .455), (.545, .42), (.60, .30), (.55, .275), (-.4, .275)], [0, .03, .03, .03, .03, 0])
        band_f = lambda P: np.maximum(np.abs(P[:, 2] - .905 + .03 * sstep((P[:, 1] - .6) / .35)) - .024, 4.93 - P[:, 0])
        band_r = lambda P: np.maximum(np.abs(P[:, 2] - 1.03) - .037, P[:, 0] - .30)
        low = lambda P: P[:, 2] - .285 - .13 * sstep((.55 - P[:, 0]) / .5)
        s.regions = [
            ("glass", s.on_gh(lambda P: np.maximum(sdpoly(ws, P[:, 1], P[:, 2]), 2.7 - P[:, 0])), .004, 260, .004),
            ("glassdark", s.on_gh(s.gr(rg)), .004, 160, .004),
            ("glassdark", s.on_gh(lambda P: np.maximum(np.maximum(pane(P), P[:, 0] - 2.41), .4 - P[:, 1])), .0055, 260, .001),
            ("glass", s.on_gh(lambda P: np.maximum(np.maximum(pane(P), 2.41 - P[:, 0]), .4 - P[:, 1])), .0055, 220, .001),
            ("trim", s.on_gh(lambda P: np.maximum(sdpoly(dlo, P[:, 0], P[:, 2]), .4 - P[:, 1])), .003, 320, .003),
            ("trim", lambda P: np.maximum(sdpoly(pano, P[:, 0], P[:, 1]), 1.6 - P[:, 2]), .002, 240, .003),
            ("trim", lambda P: np.maximum(np.maximum(np.abs(P[:, 2] - 1.768) - .014, np.abs(P[:, 1]) - .115), np.maximum(3.17 - P[:, 0], P[:, 0] - 3.4)), .003, 40, .002),
            ("trim", band_f, .003, 140, .003), ("trim", band_r, .003, 140, .003),
            ("trim", s.gf(s.lamp), .004, 160, .003), ("mesh", s.gf(s.grille), .030, 120, .005),
            ("plastic", low, .004, 300, .003)]

    def extras(s, x, y, z, t):
        # спойлер над стеклом и лидар над лобовым
        roof = s.R(x) - s.crown * (y / .7) ** 2
        sp = smax(smax(z - roof - .004, roof - .045 - z, .02), smax(np.maximum(.165 + .10 * y * y - x, x - .75), y - .66, .05), .02)
        t = smin(t, sp, .015)
        u = (x - 3.10) / .20; w = .138 - .035 * np.clip(-u, 0, 1)   # корпус лидара: плоский лоб, пологий хвост
        top = 1.800 - .045 * sstep(-u * .9) - .35 * y * y; ld = smax(smax(z - top, x - 3.225 + .5 * (z - 1.76) + 1.2 * y * y, .02), smax(y - w, 2.90 - x, .03), .025)
        return smin(t, np.maximum(ld, 1.70 - z), .015)

    def ridges(s, x, z):
        zl = .975; t = z - zl
        a = .007 * np.exp(-np.sqrt(t * t + 2e-5) / .05) * sstep((x - .1) / .4) * sstep((5.0 - x) / .4)
        t2 = z - .40 - .02 * np.cos((x - 2.7) * 1.2); return a + .008 * np.exp(-np.sqrt(t2 * t2 + 4e-5) / .06) * sstep((x - 1.5) / .35) * sstep((3.95 - x) / .35)

    def domes(s, x, y):
        t = y - .62 - .05 * (4.6 - x); return .006 * np.exp(-np.sqrt(t * t + 2e-5) / .05) * sstep((x - 3.9) / .3)

    def details(s):
        ln = s.line
        # световая полоса «звёздное кольцо»: спереди через весь нос с заходом на крыло
        y = np.linspace(0, .80, 24); zz = lambda y: .905 - .03 * sstep((y - .6) / .35)
        P, N = s.on_front(np.stack([y, zz(y)], 1)); xs = np.linspace(P[-1, 0] - .01, 4.97, 8)
        q = np.array([[x, .905 - .03 * sstep((.80 - .6 + (P[-1, 0] - x) * .35) / .35)] for x in xs]); P2, N2 = s.on_side(q)
        P, N = np.vstack([P, P2]), np.vstack([N, N2]); s.add("lightW", sweep(P + N * .0005, N, [(-.009, -.004), (-.007, .003), (.007, .003), (.009, -.004)]))
        y = np.linspace(0, .80, 20); P, N = s.on_rear(np.stack([y, np.full(20, 1.035)], 1)); xs = np.linspace(P[-1, 0] + .01, .26, 7)
        P2, N2 = s.on_side(np.stack([xs, np.full(7, 1.035)], 1)); P, N = np.vstack([P, P2]), np.vstack([N, N2])
        s.add("lightR", sweep(P + N * .0005, N, [(-.013, -.004), (-.011, .003), (.011, .003), (.013, -.004)]))
        # фары в бампере: три линзы в глянцевом модуле
        for yy, z in ((.70, .655), (.79, .655), (.70, .565), (.79, .565)):
            P, N = s.on_front([(yy, z)]); s.lens(P[0], N[0], .031)
        ln("front", rpoly([(.648, .49), (.86, .495), (.868, .515), (.655, .51)], 0), .0, mat="lightW", off=.0, prof=[(-.004, -.004), (-.003, .001), (.003, .001), (.004, -.004)], closed=True)
        # ламели нижней решётки
        for z in (.315, .355, .395, .432):
            w = np.interp(z, [.29, .42, .45], [.58, .54, .50]); y = np.linspace(0, w, 9); P, N = s.on_front(np.stack([y, np.full(9, z)], 1))
            s.add("plastic", sweep(P - A([.012, 0, 0]), np.tile([1., 0, 0], (9, 1)), [(-.007, -.02), (-.005, .004), (.005, .004), (.007, -.02)], caps=False))
        ln("front", [(-.0, .243), (.45, .243), (.62, .25)], mat="satin", prof=[(-.008, -.004), (-.006, .006), (.006, .006), (.008, -.004)])
        # швы
        ln("side", [(3.62, .30), (3.66, .62), (3.665, .95), (3.655, 1.112)]); ln("side", [(2.44, .30), (2.43, .7), (2.425, 1.128)])
        ln("side", [(1.362, 1.138), (1.372, 1.0), (1.42, .90), (1.52, .81), (1.61, .71), (1.672, .59), (1.70, .45), (1.70, .30)])
        ln("side", [(3.62, .30), (2.44, .30)], step=.1); ln("side", [(2.44, .30), (1.70, .30)], step=.1)
        ln("top", [(5.075, 0), (5.065, .3), (5.03, .55), (4.985, .72), (4.90, .80), (4.6, .835), (4.2, .845), (4.05, .845)])
        ln("rear", [(0, .50), (.52, .50), (.66, .52), (.72, .60), (.735, .80), (.74, .985)]); ln("rear", [(.745, 1.075), (.735, 1.16), (.70, 1.21)])
        ln("side", [(.40, 1.15), (.38, 1.075)]); ln("side", [(.32, .985), (.40, .80), (.50, .66), (.70, .56)])
        # утопленные ручки, лючок
        for x in (2.62, 1.60):
            ln("side", rpoly([(x - .115, .995), (x + .115, .995), (x + .115, 1.033), (x - .115, 1.033)], .016, 4), .004, closed=True, step=.12)
        s.flap = (.70, .845, .085)
        # низ: накладка порога и хром
        ln("side", [(1.74, .335), (2.6, .322), (3.72, .335)], mat="satin", prof=[(-.007, -.003), (-.005, .005), (.005, .005), (.007, -.003)], step=.12)
        # рейлинги
        x = np.linspace(.62, 3.02, 15); P, N = s.on_top(np.stack([x, np.full(15, .665) - .02 * ((x - 1.8) / 1.2) ** 2], 1))
        h = .030 * np.minimum(1, np.minimum(np.arange(15), np.arange(15)[::-1]) / 1.5); P[:, 2] += h
        s.add("trim", sweep(P, np.tile([0, 0, 1.], (15, 1)), [(-.017, -.014), (-.013, .010), (.013, .010), (.017, -.014)]))
        for xx in (.70, 1.45, 2.2, 2.92): p = P[np.argmin(abs(x - xx))]; s.add("trim", box((p[0], p[1], p[2] - .02), (.10, .026, .03), .006))
        # зеркало
        s.mirror((3.60, 1.02, 1.215), (.155, .235, .165), (3.62, .90, 1.12))
        # номера, отражатели, ниша заднего номера
        s.plate(False, .395); s.plate(True, .70)
        ln("rear", rpoly([(0, .625), (.31, .625), (.33, .645), (.33, .77), (.31, .79), (0, .79)], 0), .004)
        ln("rear", [(.60, .415), (.80, .42)], mat="lightR", prof=[(-.012, -.003), (-.010, .003), (.010, .003), (.012, -.003)])
        ln("rear", [(0, .345), (.55, .345), (.70, .36)], mat="satin", prof=[(-.010, -.004), (-.008, .006), (.008, .006), (.010, -.004)])
        # стеклоочистители, стоп-сигнал в спойлере
        s.wipers([(4.10, -.02), (3.98, .28), (3.97, .62)], [(4.12, .10), (4.08, .4), (3.99, .66)])
        ln("rear", [(0, 1.650), (.18, 1.649)], mat="lightR", prof=[(-.005, -.004), (-.004, .002), (.004, .002), (.005, -.004)])
        s.add("tyre", box((.70, -.99, .845), (.03, .06, .06), .012), full=True)
        s.seats((3.05, 2.0, 1.05), .40, .62, .52, .62); s.add("cabin", box((3.55, .42, 1.02), (.42, .84, .20), .06), box((3.42, .0, 1.16), (.04, .62, .17), .01))
        s.wheel_in((3.28, .40, 1.05), 24)

    def wheel(s, add):
        R, q, w = s.r, s.rim_r, s.tw
        add("tyre", tyre(R, q, w))
        add("rim", lathe([(q + .010, .108), (q + .006, .118), (q - .012, .114), (q - .020, .07), (q - .035, -.10)], 32, 40))
        add("trim", lathe([(q - .02, -.03), (.03, -.03)], 32))
        for i in range(5):
            a = 2 * math.pi * i / 5 + math.pi / 2
            for sg in (1, -1):   # парные лопасти: сплошная аэро-плоскость с узкой щелью
                add("rim", spoke([.045, .09, .15, .21, q - .010], [.100, .104, .107, .108, .110], [.019, .024, .032, .040, .046], a, [sg * v for v in (.020, .029, .041, .054, .064)], .03, .86))
            add("trim", spoke([.10, .16, q - .012], [.082, .088, .094], [.012, .034, .060], a + math.pi / 5, [0, 0, 0], .02, .8))
        add("rim", lathe([(.078, .085), (.074, .102), (.052, .108), (.036, .109)], 24, 30)); add("trim", lathe([(.036, .109), (.034, .113), (.0, .114)], 16, 30))
        brakes(add, .185, .035, (2.5, 3.6), "caliperK")


# ───────────────────────── BMW M3 Touring (G81) ─────────────────────────
class M3(Car):
    L, top, r = 4.801, 1.436, .339
    wheels = (1.10, 3.957); track = .806; tw = .283; rim_r = .254
    k_top, k_nose, k_tail, k_roof, k_apil, k_dpil, k_belt = .055, .045, .06, .085, .07, .07, .022
    k_nx, k_ws, k_rg = 1, .48, .88
    crown = .070

    def setup(s):
        s.arches = [(x, .368) for x in s.wheels]; s.flares = [(.046, .17), (.034, .16)]; s.y_in = .58
        zz = [.12, .25, .45, .65, .80, .95]
        s.W = Net({0: [.80, .845, .865, .865, .85, .81], .5: [.85, .885, .900, .902, .890, .845], 1.1: [.865, .890, .903, .910, .902, .86],
                   1.8: [.872, .884, .876, .892, .893, .845], 2.6: [.872, .884, .870, .886, .888, .84], 3.3: [.872, .884, .874, .888, .884, .83],
                   3.95: [.865, .885, .905, .910, .885, .82], 4.4: [.85, .87, .885, .880, .850, .77], 4.8: [.78, .81, .83, .82, .78, .70]}, zz, .16, .04)
        yy = [-.3, 0, .3, .6, .8, .92]
        s.H = Net({4.85: [.735, .735, .735, .715, .67, .62], 4.7: [.782, .782, .782, .76, .715, .67], 4.5: [.828, .828, .826, .805, .765, .72], 4.25: [.870, .872, .868, .85, .815, .77],
                   3.95: [.910, .912, .908, .892, .862, .82], 3.6: [.950, .952, .946, .922, .888, .85], 3.3: [.972, .972, .962, .934, .898, .86], 2.6: [.985, .985, .97, .944, .912, .875],
                   1.8: [.99, .99, .975, .952, .922, .885], 1.1: [1.0, 1.0, .985, .965, .936, .90], .4: [1.0, 1.0, .99, .975, .945, .90], 0: [1.0, 1.0, .99, .975, .945, .90]}, yy, .10, .085)
        s.xf = Curve([(.08, 4.68), (.13, 4.755), (.20, 4.782), (.35, 4.797), (.50, 4.801), (.62, 4.795), (.70, 4.776), (.76, 4.745), (.82, 4.69), (.9, 4.58)], .02)
        s.cf = Curve([(-.3, .012), (0, 0), (.3, .012), (.48, .036), (.62, .076), (.74, .140), (.84, .238), (.92, .36), (1.0, .54)], .03)
        s.xr = Curve([(.08, .16), (.16, .10), (.26, .045), (.36, .012), (.48, .0), (.57, .006), (.64, .030), (.74, .042), (.86, .036), (.95, .050), (1.05, .09)], .018)
        s.cr = Curve([(-.3, .008), (0, 0), (.3, .008), (.55, .034), (.7, .074), (.8, .125), (.88, .20), (.96, .33)], .03)
        s.zb = Curve([(0, .165), (.4, .14), (1.0, .13), (4, .125), (4.8, .12)], .05)
        s.z_belt = .93; s.lean = (.32, .36)
        s.G = Curve([(0, .69), (.3, .735), (.7, .768), (1.2, .787), (1.9, .797), (2.6, .790), (3.1, .765), (3.5, .715)], .12)
        s.R = Curve([(.1, 1.335), (.4, 1.362), (.8, 1.388), (1.3, 1.407), (1.8, 1.414), (2.2, 1.408), (2.5, 1.39), (2.75, 1.36), (3.0, 1.31)], .08)
        s.xw = Curve([(.85, 3.68), (.97, 3.45), (1.1, 3.205), (1.25, 2.915), (1.35, 2.70), (1.45, 2.47)], .04); s.cw = .20
        s.xg = Curve([(.85, .03), (.95, .055), (1.05, .115), (1.18, .21), (1.30, .31), (1.42, .42)], .03); s.cg = .11

        dlo = rpoly([(3.10, .958), (2.90, 1.075), (2.55, 1.262), (2.05, 1.322), (1.35, 1.318), (.80, 1.268), (.62, 1.20), (.435, 1.035), (.45, 1.00), (.60, .982), (1.8, .968)], [.01, .3, .22, .6, .6, .2, .1, .03, .03, .06, .3])
        s.dlo = dlo
        ws = rpoly([(-.4, .955), (.3, .955), (.655, .945), (.685, .975), (.525, 1.332), (.3, 1.352), (-.4, 1.358)], [0, .1, .03, .04, .05, .2, 0])
        rg = rpoly([(-.4, 1.0), (.50, 1.0), (.605, 1.02), (.62, 1.06), (.505, 1.285), (.42, 1.30), (-.4, 1.31)], [0, .1, .04, .04, .05, .05, 0])
        inner = lambda P: sdpoly(dlo, P[:, 0], P[:, 2]) + .014
        def pane(P):
            x = P[:, 0] + (P[:, 2] - .96) * .16
            return np.maximum(inner(P), np.maximum.reduce([.036 - np.abs(x - 2.09), .030 - np.abs(x - 1.13)]))
        s.pane = pane
        roof = rpoly([(.10, -.4), (2.82, -.4), (2.70, .40), (2.60, .515), (2.2, .548), (1.4, .555), (.6, .538), (.12, .50)], [0, 0, .2, .06, .3, .4, .3, .06])
        s.kid = rpoly([(.022, .735), (.19, .752), (.262, .728), (.292, .665), (.285, .545), (.235, .345), (.195, .295), (.075, .283), (.022, .30)], [.012, .05, .04, .05, .1, .05, .03, .04, .02])
        s.lamp = rpoly([(.338, .688), (.392, .640), (.60, .616), (.80, .612), (.885, .650), (.895, .712), (.80, .728), (.55, .716)], [.008, .02, .1, .06, .03, .03, .06, .1])
        s.intake = rpoly([(.40, .255), (.445, .40), (.56, .475), (.80, .50), (.865, .47), (.86, .30), (.80, .215), (.50, .20)], [.03, .05, .04, .04, .03, .05, .05, .04])
        s.covers = [s.gf(s.lamp, 4.15)]
        s.low = rpoly([(-.4, .235), (.30, .235), (.345, .205), (.33, .165), (-.4, .165)], [0, .02, .02, .02, 0])
        s.tl = rpoly([(.415, .855), (.66, .872), (.88, .885), (.90, .80), (.88, .715), (.655, .700), (.60, .762), (.42, .775)], [.02, .1, .03, .05, .03, .04, .03, .02])
        s.diff = rpoly([(-.4, .345), (.40, .345), (.47, .375), (.70, .375), (.755, .345), (.77, .28), (.84, .05), (-.4, .05)], [0, .03, .03, .03, .03, .03, 0, 0])
        s.regions = [
            ("glass", s.on_gh(lambda P: np.maximum(sdpoly(ws, P[:, 1], P[:, 2]), 2.3 - P[:, 0])), .004, 260, .004),
            ("glassdark", s.on_gh(s.gr(rg)), .004, 160, .004),
            ("glassdark", s.on_gh(lambda P: np.maximum(np.maximum(pane(P), P[:, 0] + (P[:, 2] - .96) * .16 - 2.09), .35 - P[:, 1])), .0055, 240, .001),
            ("glass", s.on_gh(lambda P: np.maximum(np.maximum(pane(P), 2.09 - P[:, 0] - (P[:, 2] - .96) * .16), .35 - P[:, 1])), .0055, 160, .001),
            ("trim", s.on_gh(lambda P: np.maximum(sdpoly(dlo, P[:, 0], P[:, 2]), .35 - P[:, 1])), .003, 300, .003),
            ("trim", lambda P: np.maximum(sdpoly(roof, P[:, 0], P[:, 1]), 1.235 - P[:, 2]), .0015, 300, .003),
            ("mesh", s.gf(s.kid), .050, 160, .012), ("lampbox", s.gf(s.lamp, 4.15), .020, 200, .010),
            ("mesh", s.gf(s.intake, 4.3), .045, 160, .012), ("mesh", s.gf(s.low), .03, 60, .008),
            ("tail", s.gr(s.tl, .62), .003, 260, .003), ("plastic", s.gr(s.diff, .55), .004, 200, .004),
            ("trim", lambda P: P[:, 2] - .182 - .02 * sstep((P[:, 0] - 1.4) / .3) * sstep((3.6 - P[:, 0]) / .3) + .025 * sstep((P[:, 0] - 4.2) / .3), .003, 260, .003)]

    def extras(s, x, y, z, t):
        roof = s.R(x) - s.crown * (y / .7) ** 2
        sp = smax(smax(z - roof - .004 - .012 * sstep((.32 - x) / .15), roof - .036 - z, .015), smax(np.maximum(.165 + .16 * y * y - x, x - .7), y - .525, .04), .015)
        return smin(t, sp, .012)

    def ridges(s, x, z):
        # линия через ручки и нижняя подштамповка дверей
        zl = .775 + .028 * (3.9 - x) / 2.8; t = z - zl
        a = .009 * np.exp(-np.sqrt(t * t + 1.5e-5) / .045) * sstep((x - .3) / .3) * sstep((4.3 - x) / .3)
        t2 = z - .30 - .03 * sstep((2.3 - x) / .9); return a + .010 * np.exp(-np.sqrt(t2 * t2 + 3e-5) / .05) * sstep((x - 1.35) / .3) * sstep((3.75 - x) / .3)

    def domes(s, x, y):
        t = y - .30 - .16 * sstep((4.6 - x) / 1.2); return .010 * np.exp(-np.sqrt(t * t + 4e-5) / .06) * sstep((x - 3.35) / .5)

    def details(s):
        ln = s.line; bead = lambda w, h: [(-w, -.004), (-w * .7, h), (w * .7, h), (w, -.004)]
        # «ноздри»: рамка и двойные горизонтальные ламели
        ln("front", s.kid, mat="trim", closed=True, prof=bead(.010, .010), step=.09)
        for z in np.arange(.325, .74, .046):
            y = np.linspace(0, .33, 200); q = y[sdpoly(s.kid, y, np.full(200, z)) < -.006]
            for dz in (0, .015):
                yy = np.linspace(q[0], q[-1], 3); P, N = s.on_front(np.stack([yy, np.full(3, z + dz)], 1))
                s.add("plastic", sweep(P - A([.012, 0, 0]), np.tile([1., 0, 0], (3, 1)), [(-.0045, -.022), (-.0035, .002), (.0035, .002), (.0045, -.022)], caps=False))
        # фара: линзы, две «скобки» ДХО, стекло
        for yy, z, R in ((.505, .667, .026), (.655, .668, .029)):
            P, N = s.on_front([(yy, z)]); s.lens(P[0] - A([.022, 0, 0]), A([.98, .2, 0]), R)
        for y0 in (.575, .755):
            P, N = s.on_front(resample([(y0, .705), (y0 - .008, .633), (y0 - .125 if y0 < .7 else y0 - .09, .637 if y0 < .7 else .630)], .03)); s.add("lightW", sweep(P - N * .010, N, bead(.0062, .004)))
        p = resample([(.39, .694), (.55, .707), (.72, .717), (.83, .717)], .04); P, N = s.on_front(p); s.add("trim", sweep(P - N * .008, N, bead(.012, .003)))
        # воздухозаборники: лопатка в цвет кузова, перемычка
        P, N = s.on_front(resample([(.475, .43), (.50, .33), (.55, .235)], .04)); s.add("trim", sweep(P - A([.012, 0, 0]), N, bead(.011, .006)))
        for z in (.30, .355, .41):
            y = np.linspace(.0, .9, 200); q = y[sdpoly(s.intake, y, np.full(200, z)) < -.006]; yy = np.linspace(q[0], q[-1], 6); P, N = s.on_front(np.stack([yy, np.full(6, z)], 1))
            s.add("plastic", sweep(P - N * .020, N, [(-.004, -.012), (-.003, .002), (.003, .002), (.004, -.012)], caps=False))
        # швы
        ln("side", [(3.445, .255), (3.42, .50), (3.415, .80), (3.40, .925)]); ln("side", [(2.13, .25), (2.112, .6), (2.10, .955)])
        ln("side", [(1.14, .965), (1.165, .87), (1.255, .775), (1.38, .69), (1.475, .57), (1.535, .42), (1.56, .255)])
        ln("side", [(3.445, .255), (2.13, .25)], step=.1); ln("side", [(2.13, .25), (1.56, .255)], step=.1)
        ln("top", [(4.715, .0), (4.71, .22), (4.675, .36), (4.60, .52), (4.50, .665), (4.35, .745), (4.0, .785), (3.62, .79), (3.46, .775)])
        ln("rear", [(0, .60), (.50, .605), (.60, .63), (.625, .69)]); ln("rear", [(.625, .872), (.625, .95), (.60, .99)])
        # жабра за передней аркой
        g = rpoly([(3.555, .60), (3.475, .575), (3.46, .70), (3.475, .755), (3.565, .765), (3.59, .70)], .012, 3)
        p, f = s.patch(g, "side"); s.add("mesh", Mesh(p[0] + p[1] * .003, f, p[1])); ln("side", g, mat="trim", closed=True, prof=bead(.005, .005), step=.06)
        ln("side", [(3.57, .725), (3.50, .705), (3.475, .66)], mat="satin", prof=bead(.006, .008))
        # ручки
        for x in (2.30, 1.40):
            P, N = s.on_side(np.stack([np.linspace(x - .10, x + .115, 9), np.linspace(.812, .806, 9) + (.012 if x < 2 else 0)], 1)); h = A([-.003, .012, .022, .026, .027, .026, .022, .012, -.003])
            s.add("paint", sweep(P + N * h[:, None], N, [(-.013, -.009), (-.010, .004), (.010, .004), (.013, -.009)]))
            ln("side", rpoly([(x - .07, .795), (x + .08, .792), (x + .08, .838), (x - .07, .838)], .02, 3), .003, closed=True, step=.12)
        # пороги-накладки и «плавники»
        P, N = s.on_side(np.stack([np.linspace(1.50, 3.56, 14), np.full(14, .205)], 1)); w = np.interp(np.arange(14), [0, 2, 11, 13], [.35, 1, 1, .35])
        s.add("trim", sweep(P, np.tile([0, 1., 0], (14, 1)), [(-.022, -.01), (-.016, .020), (-.006, .024), (.010, .004), (.012, -.01)], width=w))
        # сплиттер
        y = np.linspace(0, .80, 12); P, N = s.on_front(np.stack([y, np.full(12, .148)], 1)); n = N.copy(); n[:, 2] = 0; n /= np.linalg.norm(n, axis=1, keepdims=True)
        s.add("trim", sweep(P, n, [(-.010, -.05), (-.008, .020), (.002, .022), (.008, -.05)], side=(0, 0, 1)))
        # рейлинги, антенна
        n = 13; x = np.linspace(.62, 2.52, n); P, N = s.on_top(np.stack([x, .560 - .015 * ((x - 1.5) / 1) ** 2], 1)); P[:, 2] += .017 * np.minimum(1, np.minimum(np.arange(n), np.arange(n)[::-1]) / 2.)
        s.add("trim", sweep(P, np.tile([0, 0, 1.], (n, 1)), [(-.013, -.020), (-.010, .010), (.008, .010), (.013, -.020)]))
        q, _ = s.on_top([(.70, 0)]); fin = [(-.085, -.006), (.085, -.006), (.02, .030), (-.045, .056), (-.075, .054)]
        a, b = ([(q[0, 0] + u, sg * (.016 if w < 0 else .004), q[0, 2] + w) for u, w in fin] for sg in (1, -1)); k = len(fin)
        F = [(i, (i + 1) % k, k + (i + 1) % k) for i in range(k)] + [(i, k + (i + 1) % k, k + i) for i in range(k)] + [(0, i, i + 1) for i in range(1, k - 1)] + [(k, k + i + 1, k + i) for i in range(1, k - 1)]
        M = Mesh(a + b, F); s.add("trim", flat(outward(M), 60), full=True)
        # задние фонари: Г-образный световод
        def rear_wrap(pts, xe):
            P, N = s.on_rear(resample(pts, .04)); P2, N2 = s.on_side(np.stack([np.linspace(max(P[-1, 0] + .012, .2), xe, 5), np.full(5, pts[-1][1])], 1)); return np.vstack([P, P2]), np.vstack([N, N2])
        P, N = rear_wrap([(.44, .835), (.60, .845), (.78, .853)], .42); s.add("lightR", sweep(P + N * .0005, N, bead(.010, .003)))
        P, N = rear_wrap([(.63, .782), (.655, .735), (.78, .737)], .40); s.add("lightR", sweep(P + N * .0005, N, bead(.012, .003)))
        # диффузор: рёбра и четыре патрубка Ø100
        for y in (.10, .28): s.add("trim", box((.10, y, .215), (.13, .010, .10), .004, rotm("y", 20)))
        for y in (.505, .630):
            s.add("chrome", pipe(.050, .22, y, .250, .050, .0045)); s.add("mesh", lathe([(.046, 0), (0, 0)], 20).tf([[0, -1, 0], [1, 0, 0], [0, 0, 1]], (.105, y, .250)))
        ln("rear", [(.70, .455), (.80, .46)], mat="lightR", prof=bead(.012, .003))
        # эмблемы — простые диски
        for (O, N), R in ((s.on_top([(4.655, 0)]), .041), (s.on_rear([(0, .93)]), .041)): s.badge(O[0], N[0], R)
        s.mirror((3.02, .965, 1.045), (.13, .215, .135), (3.05, .82, .965), mat="trim")
        s.plate(False, .445, 4.815); s.plate(True, .757)
        ln("rear", [(0, .685), (.29, .685), (.31, .71), (.33, .80), (.31, .83), (0, .835)], .005)
        s.wipers([(3.42, -.02), (3.31, .25), (3.24, .56)], [(3.44, .06), (3.40, .3), (3.28, .60)])
        ln("rear", [(0, 1.324), (.15, 1.322)], mat="lightR", prof=bead(.0045, .002))
        s.seats((2.35, 1.45), .37, .47, .50, .58); s.add("cabin", box((2.92, .38, .86), (.40, .76, .18), .06), box((2.80, .20, .965), (.02, .40, .10), .008)); s.wheel_in((2.62, .37, .87), 22)

    def wheel(s, add):
        R, q, w = s.r, s.rim_r, s.tw
        add("tyre", tyre(R, q, w))
        add("rim", lathe([(q + .009, .112), (q + .005, .122), (q - .011, .118), (q - .018, .06), (q - .032, -.10)], 32, 40)); add("mesh", lathe([(q - .02, -.06), (.03, -.06)], 28))
        for i in range(5):
            a = 2 * math.pi * i / 5 + math.pi / 2
            for sg in (1, -1):   # двойные спицы, расходящиеся к ободу
                add("rim", spoke([.040, .085, .14, .20, q - .009], [.088, .092, .100, .108, .114], [.014, .0115, .0105, .0105, .013], a, [sg * v for v in (.018, .030, .040, .050, .062)], .036, .45))
        add("rim", lathe([(.076, .06), (.071, .086), (.050, .092), (.034, .092)], 24, 30)); add("trim", lathe([(.034, .092), (.032, .097), (0, .098)], 16, 30))
        for i in range(5):
            a = 2 * math.pi * (i + .5) / 5 + math.pi / 2; add("chrome", lathe([(.0075, .08), (.0065, .094), (0, .094)], 6, 30).moved((.056 * math.cos(a), 0, .056 * math.sin(a))))
        brakes(add, .188, .025, (2.4, 3.7), "caliperB")


def pipe(x0, x1, y, z, R, t):
    p = [(R - t, .06), (R - t, 0), (R - t * .5, -.003), (R, 0), (R, x1 - x0)]
    return lathe(p, 24, 50).tf([[0, 1, 0], [1, 0, 0], [0, 0, 1]], (x0, y, z))


# ───────────────────────── материалы, выгрузка, контрольный рендер ─────────────────────────
MATS = {  # цвет sRGB, шероховатость, металл, лак, непрозрачность, свечение
    "paint": None, "glass": ("#0a0d0f", .04, 0, 0, .66, 0), "glassdark": ("#07090a", .04, 0, 0, .94, 0), "clear": ("#0d1114", .03, 0, 1, .22, 0),
    "trim": ("#060708", .14, 0, 0, 1, 0), "plastic": ("#17181a", .62, 0, 0, 1, 0), "mesh": ("#08090a", .7, 0, 0, 1, 0), "gap": ("#040505", .9, 0, 0, 1, 0),
    "cabin": ("#141517", .85, 0, 0, 1, 0), "lampbox": ("#101214", .3, .3, 0, 1, 0), "tail": ("#1d0305", .10, 0, 1, 1, 0), "lightR": ("#a30a10", .2, 0, 1, 1, .5),
    "lightW": ("#f4f8ff", .2, 0, 0, 1, .9), "lens": ("#4e5a64", .05, .3, 1, 1, 0), "chrome": ("#c9ccd0", .14, 1, 0, 1, 0), "satin": ("#8d9196", .35, 1, 0, 1, 0),
    "mirror": ("#aab4ba", .03, 1, 0, 1, 0), "plate": ("#eceeec", .45, 0, 0, 1, 0), "tyre": ("#151617", .88, 0, 0, 1, 0), "rim": None, "disc": ("#7d8084", .32, 1, 0, 1, 0),
    "caliperK": ("#1b1c1e", .4, .2, 1, 1, 0), "caliperB": ("#1d3f7a", .35, .1, 1, 1, 0)}
CARS = {
    "l9": dict(cls=L9, paint=("#121417", .56, .10, .0, 1, 0), rim=("#54585d", .30, .9, 0, 1, 0)),
    "m3t": dict(cls=M3, paint=("#07301d", .32, .50, 1, 1, 0), rim=("#17181a", .24, .55, .5, 1, 0))}


def material(car, k): return MATS[k] or CARS[car][k]


def full_car(kind):
    c = CARS[kind]["cls"](); H, F, W = c.build(); G = c.place(W); out = {}
    for k, m in H.items(): out[k] = [m, m.tf(np.diag([1, -1, 1]))]
    for d in ({k: [v] for k, v in F.items()}, G):
        for k, v in d.items(): out.setdefault(k, []).extend(v)
    return c, (H, F, W), {k: join(v) for k, v in out.items()}


def oct16(N):
    N = N / (np.abs(N).sum(1, keepdims=True) + 1e-12); x, y = N[:, 0].copy(), N[:, 1].copy(); w = N[:, 2] < 0
    x[w], y[w] = (1 - np.abs(N[w, 1])) * np.where(N[w, 0] >= 0, 1, -1), (1 - np.abs(N[w, 0])) * np.where(N[w, 1] >= 0, 1, -1)
    return np.round(np.stack([x, y], 1) * 127).astype(np.int8)


def pack(m, lo, q):
    """Позиции Int16 (шаг q), нормали — октаэдр Int8, индексы Uint16; слияние совпавших вершин."""
    P = np.round((m.P - lo) / q).astype(int); n = oct16(m.N); K, inv = np.unique(np.hstack([P, n]), axis=0, return_inverse=True)
    F = inv.reshape(-1)[m.F]; a, b, c = (K[F[:, j], :3] for j in range(3)); F = F[np.abs(np.cross(b - a, c - a)).sum(1) > 0]
    u, i = np.unique(F, return_inverse=True); K = K[u]; assert len(K) < 65536 and K[:, :3].min() >= 0 and K[:, :3].max() < 32768
    e = lambda a, t: base64.b64encode(np.ascontiguousarray(a).astype(t).tobytes()).decode()
    return {"v": len(K), "t": len(i) // 3, "p": e(K[:, :3], "<i2"), "n": e(K[:, 3:], "i1"), "i": e(i, "<u2")}


def scene_mats(kind, keys):
    import bpy
    out = {}
    for k in keys:
        col, ro, me, cc, al, em = material(kind, k); m = bpy.data.materials.new(f"{kind}-{k}"); b = m.node_tree.nodes["Principled BSDF"]
        lin = [(lambda c: c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4)(int(col[i:i + 2], 16) / 255) for i in (1, 3, 5)]
        b.inputs["Base Color"].default_value = (*lin, 1); b.inputs["Roughness"].default_value = ro; b.inputs["Metallic"].default_value = me
        b.inputs["Coat Weight"].default_value = cc; b.inputs["Coat Roughness"].default_value = .04; b.inputs["Alpha"].default_value = al
        if em: b.inputs["Emission Color"].default_value = (*lin, 1); b.inputs["Emission Strength"].default_value = em * 2
        out[k] = m
    return out


def to_blender(kind, parts):
    import bpy
    M = scene_mats(kind, parts)
    for k, m in parts.items():
        me = bpy.data.meshes.new(f"{kind}-{k}"); me.from_pydata(m.P.tolist(), [], m.F.tolist()); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons)); me.materials.append(M[k]); me.update()
        if len(me.polygons) == len(m.F): me.normals_split_custom_set_from_vertices(m.N.tolist())
        bpy.context.scene.collection.objects.link(bpy.data.objects.new(f"{kind}-{k}", me))


def reset():
    import bpy
    bpy.ops.wm.read_factory_settings(use_empty=True)


def build_assets():
    import bpy
    q = 2e-4; out = {"q": q, "lo": [-.3, -1.3, -.05], "cars": {}}; lo = A(out["lo"])
    for kind in CARS:
        reset(); c, (H, F, W), full = full_car(kind)
        reset(); to_blender(kind, full); bpy.ops.export_scene.gltf(filepath=str(ASSETS / {"l9": "car-l9.glb", "m3t": "car-m3t.glb"}[kind]), export_format="GLB", export_yup=True)
        keys = list(full)
        out["cars"][kind] = {"L": c.L, "r": c.r, "wheels": c.wheels, "track": c.track, "half": {k: pack(m, lo, q) for k, m in H.items()}, "full": {k: pack(m, lo, q) for k, m in F.items()},
                             "wheel": {k: pack(m, A([-.45, -.45, -.45]), q) for k, m in W.items()}, "mats": {k: material(kind, k) for k in keys}}
        n = sum(len(m.F) for m in full.values()); b = np.vstack([m.P for k, m in full.items()])
        print(kind, "треугольников", n, "габарит", (b.max(0) - b.min(0)).round(3), {k: len(m.F) for k, m in full.items()})
    p = ASSETS / "cars.json"; p.write_text(json.dumps(out, separators=(",", ":"))); print(p, round(p.stat().st_size / 1e3), "кБ")


VIEWS = {"front34": ((9.6, 4.6, 1.55), (2.75, 0, .68), 50), "side": ((2.5, 11.5, 1.1), (2.5, 0, .72), 62), "rear34": ((-4.4, 4.8, 1.75), (2.2, 0, .68), 50),
         "front": ((13, 0, 1.0), (2.5, 0, .75), 95), "rear": ((-8, 0, 1.1), (2.5, 0, .75), 95), "top": ((2.5, .01, 14), (2.5, 0, 0), 70), "high": ((8.6, -5.2, 4.2), (2.6, 0, .6), 50),
         "wheel": ((4.6, 3.6, .7), (3.95, .8, .42), 70), "nose": ((8.2, 1.7, 1.15), (4.6, .15, .62), 70), "tail": ((-3.3, 1.8, 1.2), (.3, .15, .75), 65)}


def render(kind, views, out, clay=False, size=(800, 450), spp=40):
    import bpy
    reset(); c, _, full = full_car(kind); reset(); sc = bpy.context.scene
    if clay: full = {"satin": join(list(full.values()))}
    to_blender(kind, full)
    me = bpy.data.meshes.new("floor"); me.from_pydata([(-60, -60, 0), (60, -60, 0), (60, 60, 0), (-60, 60, 0)], [], [(0, 1, 2, 3)]); fl = bpy.data.objects.new("floor", me); sc.collection.objects.link(fl)
    m = bpy.data.materials.new("floor"); m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.30, .30, .29, 1); m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = .8; me.materials.append(m)
    w = bpy.data.worlds.new("w"); sc.world = w; nt = w.node_tree; bg = nt.nodes["Background"]
    g = nt.nodes.new("ShaderNodeValToRGB"); sp = nt.nodes.new("ShaderNodeSeparateXYZ"); tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Generated"], sp.inputs[0]); nt.links.new(sp.outputs[2], g.inputs[0]); nt.links.new(g.outputs[0], bg.inputs[0])
    e = g.color_ramp.elements; e[0].position, e[0].color = 0, (.20, .21, .20, 1); e[1].position, e[1].color = 1, (.16, .30, .62, 1)
    for t, col in ((.002, (.95, .97, 1, 1)), (.25, (.55, .70, .95, 1))): e.new(t).color = col
    bg.inputs[1].default_value = .75
    L = bpy.data.lights.new("s", "SUN"); L.energy = 3.2; L.angle = .02; lo = bpy.data.objects.new("s", L); lo.rotation_euler = (math.radians(42), 0, math.radians(35)); sc.collection.objects.link(lo)
    cam = bpy.data.objects.new("c", bpy.data.cameras.new("c")); sc.collection.objects.link(cam); sc.camera = cam
    from mathutils import Vector
    sc.render.engine = "CYCLES"; sc.cycles.samples = spp; sc.cycles.use_denoising = True; sc.cycles.device = "CPU"; sc.render.threads_mode = "FIXED"; sc.render.threads = 2
    sc.render.resolution_x, sc.render.resolution_y = size; sc.view_settings.view_transform = "AgX"; sc.view_settings.exposure = 1.15
    for v in views:
        o, t, f = VIEWS[v]; cam.location = o; cam.rotation_euler = (Vector(t) - Vector(o)).to_track_quat("-Z", "Y").to_euler(); cam.data.lens = f
        sc.render.filepath = str(pathlib.Path(out) / f"{kind}-{v}.png"); bpy.ops.render.render(write_still=True)
    print({k: len(m.F) for k, m in full.items()}, sum(len(m.F) for m in full.values()))


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] == "build": build_assets()
    else: render(a[1], a[2].split(","), a[3], "clay" in a)
