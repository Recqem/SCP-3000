"""Осенние деревья: ветви растут к точкам света (space colonization), каждый лист — отдельная геометрия по контуру скана.

Цвет вершин: R — порывы (0 у ствола, 1 на листе), G — фаза ветки, B — просвечивание; по нему материал качает крону.
"""
import json
import os

import numpy as np
from scipy.spatial import cKDTree
from env.geo import Geo

# высота, начало кроны, полуширина, радиус ствола, листьев, размер листа, доли окрасок (жёлтый, оранжевый, бурый, зелёный), кора
KINDS = {
    "BeechA": dict(h=15.5, base=2.6, r=6.0, trunk=.36, leaves=112000, leaf=.20, tint=(.22, .55, .19, .04), bark="BarkOak", seed=3, lobes=9),
    "BeechB": dict(h=12.5, base=2.0, r=5.2, trunk=.28, leaves=84000, leaf=.19, tint=(.55, .34, .05, .06), bark="BarkOak", seed=11, lobes=8),
    "OakA": dict(h=13.0, base=2.4, r=7.0, trunk=.46, leaves=112000, leaf=.21, tint=(.08, .38, .50, .04), bark="BarkOak", seed=21, lobes=8, gnarl=.55),
    "BirchA": dict(h=13.5, base=3.0, r=3.2, trunk=.16, leaves=62000, leaf=.135, tint=(.86, .10, .0, .04), bark="BarkBirch", seed=5, lobes=6),
    "BirchB": dict(h=10.0, base=2.2, r=2.6, trunk=.12, leaves=40000, leaf=.13, tint=(.72, .08, .0, .20), bark="BarkBirch", seed=8, lobes=5),
    "ElmSparse": dict(h=14.0, base=3.4, r=6.0, trunk=.33, leaves=30000, leaf=.19, tint=(.40, .48, .12, .0), bark="BarkOak", seed=31, lobes=7, gnarl=.4),
    "Sapling": dict(h=4.6, base=.7, r=1.5, trunk=.045, leaves=9000, leaf=.13, tint=(.45, .40, .10, .05), bark="BarkOak", seed=41, lobes=4),
    "BushA": dict(h=2.1, base=.08, r=1.5, trunk=.035, leaves=13000, leaf=.10, tint=(.30, .18, .22, .30), bark="BarkOak", seed=51, lobes=5, stems=5),
    "BushB": dict(h=1.35, base=.05, r=1.1, trunk=.025, leaves=9000, leaf=.085, tint=(.12, .10, .30, .48), bark="BarkOak", seed=61, lobes=4, stems=5),
}


def crown(k, rng, count):
    """Точки внутри кроны из перекрывающихся шаров: силуэт с просветами, а не эллипсоид."""
    h, b, r = k["h"], k["base"], k["r"]
    c, rad = [], []
    for i in range(k["lobes"]):
        a = i * 2.4 + rng.uniform(-.4, .4)
        f = (i + .5) / k["lobes"]
        wide = np.sin(np.pi * (.18 + .75 * f)) ** .8
        c.append((np.cos(a) * r * .52 * wide, np.sin(a) * r * .52 * wide, b + (h - b) * (.16 + .70 * f)))
        rad.append(r * (.36 + .22 * wide) * rng.uniform(.85, 1.12))
    c.append((0, 0, h - r * .38))
    rad.append(r * .38)
    c, rad = np.array(c), np.array(rad)
    p = []
    while len(p) < count:
        q = rng.uniform((-r, -r, b), (r, r, h), (count * 4, 3))
        d = np.linalg.norm(q[:, None] - c, axis=2) / rad
        ok = (d.min(1) < 1) & (rng.random(len(q)) < .25 + .75 * np.clip(d.min(1), 0, 1) ** 1.5)
        p.extend(q[ok])
    return np.array(p[:count])


def grow(k, rng):
    size = k["h"]
    step, kill, reach = size * .021, size * .047, size * .24
    pts = crown(k, rng, 2600 if size > 6 else 1100)
    pos, parent = [], []
    for s in range(k.get("stems", 1)):
        a = rng.uniform(0, 6.28)
        p = np.array([np.cos(a), np.sin(a), 0]) * (.10 * k["r"] if k.get("stems") else 0)
        lean = rng.normal(0, .05, 2) if not k.get("stems") else np.array([np.cos(a), np.sin(a)]) * .5
        prev = -1
        for i in range(max(2, int(k["base"] * 1.25 / step))):
            pos.append(p.copy())
            parent.append(prev)
            prev = len(pos) - 1
            wob = rng.normal(0, .16 * (.4 + k.get("gnarl", .2)), 2)
            d = np.array([lean[0] + wob[0], lean[1] + wob[1], 1.0])
            p = p + d / np.linalg.norm(d) * step
    pos, parent = list(pos), list(parent)
    alive = np.ones(len(pts), bool)
    for _ in range(220):
        P = np.array(pos)
        a = np.flatnonzero(alive)
        if not len(a):
            break
        dist, near = cKDTree(P).query(pts[a])
        alive[a[dist < kill]] = False
        use = (dist >= kill) & (dist < reach)
        if not use.any():
            break
        pull = np.zeros_like(P)
        v = pts[a[use]] - P[near[use]]
        np.add.at(pull, near[use], v / np.linalg.norm(v, axis=1, keepdims=True))
        born = 0
        for i in np.unique(near[use]):
            d = pull[i] + rng.normal(0, .22 + k.get("gnarl", .15), 3) + (0, 0, .12)
            back = P[i] - P[parent[i]] if parent[i] >= 0 else np.array([0, 0, step])
            d = d / (np.linalg.norm(d) + 1e-9) + back / step * .45
            q = P[i] + d / np.linalg.norm(d) * step
            pos.append(q)
            parent.append(int(i))
            born += 1
        if born == 0 or len(pos) > 9000:
            break
    return np.array(pos), np.array(parent)


def build(name, shapes):
    k = KINDS[name]
    rng = np.random.default_rng(k["seed"])
    P, parent = grow(k, rng)
    n = len(P)
    kids = [[] for _ in range(n)]
    for i in range(n):
        if parent[i] >= 0:
            kids[parent[i]].append(i)
    tip = .004 + .0006 * k["h"] / 10
    area = np.zeros(n)
    for i in range(n - 1, -1, -1):  # потомки всегда позже родителя
        area[i] = max(tip ** 2.35, sum(area[j] for j in kids[i]))
    rad = area ** (1 / 2.35)
    rad = np.maximum(tip, rad * (k["trunk"] / rad[0]) ** np.clip(rad / rad[0] * 1.5, 0, 1))
    # сглаживаем изломы
    for _ in range(3):
        Q = P.copy()
        for i in range(n):
            if parent[i] >= 0 and kids[i]:
                j = max(kids[i], key=lambda q: area[q])
                Q[i] = P[i] * .5 + (P[parent[i]] + P[j]) * .25
        P = Q
    g = Geo()
    depth = np.zeros(n)
    for i in range(n):
        if parent[i] >= 0:
            depth[i] = depth[parent[i]] + np.linalg.norm(P[i] - P[parent[i]])
    phase = rng.random(n)
    for i in range(n):
        if parent[i] >= 0 and phase[parent[i]] >= 0 and rad[parent[i]] < k["trunk"] * .3:
            phase[i] = phase[parent[i]]

    def tube(ids, radii):
        c = P[ids]
        sides = int(np.clip(5 + radii.max() * 60, 4, 22))
        t = np.gradient(c, axis=0)
        t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
        ref = np.array([1., 0, 0]) if abs(t[0][0]) < .8 else np.array([0, 1., 0])
        rings, uv = [], []
        a = np.linspace(0, 2 * np.pi, sides + 1)
        v0 = depth[ids]
        for j in range(len(c)):
            ref = ref - t[j] * (ref @ t[j])
            ref /= np.linalg.norm(ref)
            o = np.cross(t[j], ref)
            r = radii[j] * np.ones(sides + 1)
            if c[j][2] < 1.3 and radii[j] > .08:  # корневые наплывы
                flare = max(0., 1 - max(c[j][2], 0) / 1.3) ** 2.4
                r = r * (1 + flare * (.28 + .30 * np.cos(a * 5 + k["seed"]) + .12 * np.cos(a * 3)))
            elif radii[j] > .05:
                r = r * (1 + .05 * np.sin(a * 3 + v0[j] * 2.1))
            rings.append(c[j] + np.outer(np.cos(a) * r, ref) + np.outer(np.sin(a) * r, o))
            turns = max(1, round(2 * np.pi * radii.max() / .9))
            uv.append(np.stack([a / (2 * np.pi) * turns, np.full(sides + 1, v0[j] / .9)], 1))
        m, s = len(c), sides + 1
        q = np.arange(m - 1)[:, None] * s + np.arange(sides)
        tri = np.concatenate([np.stack([q, q + 1, q + s + 1], -1).reshape(-1, 3), np.stack([q, q + s + 1, q + s], -1).reshape(-1, 3)])
        flex = np.repeat(np.clip(1 - radii / k["trunk"], 0, 1) ** 2 * .7, s)
        col = np.stack([flex, np.repeat(phase[ids], s), np.zeros(m * s), np.ones(m * s)], 1)
        ring = np.array(rings)
        nor = (ring - c[:, None]).reshape(-1, 3)
        g.add(k["bark"], ring.reshape(-1, 3), tri, np.concatenate(uv), nor, col)

    todo = [i for i in range(n) if parent[i] < 0]
    while todo:
        i = todo.pop()
        ids = [parent[i]] if parent[i] >= 0 else []
        r = [min(rad[parent[i]], rad[i] * 1.15)] if ids else []
        while True:
            ids.append(i)
            r.append(rad[i])
            if not kids[i]:
                break
            order = sorted(kids[i], key=lambda q: -area[q])
            todo += order[1:]
            i = order[0]
        if len(ids) > 1:
            tube(np.array(ids), np.array(r))

    # веточки и листья на тонких побегах
    thin = np.flatnonzero((rad < max(tip * 2.6, k["trunk"] * .06)) & (parent >= 0))
    per = 7
    twigs = max(1, k["leaves"] // per)
    host = rng.choice(thin, twigs)
    start = P[host] + (P[parent[host]] - P[host]) * rng.random((twigs, 1))
    along = P[host] - P[parent[host]]
    along /= np.maximum(np.linalg.norm(along, axis=1, keepdims=True), 1e-9)
    d = along * .7 + rng.normal(0, .75, (twigs, 3)) + (0, 0, -.06)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    length = k["leaf"] * rng.uniform(2.4, 5.4, twigs)
    end = start + d * length[:, None] + np.stack([np.zeros(twigs), np.zeros(twigs), -.10 * length], 1)
    # веточка: трёхгранная призма
    side = np.cross(d, (0, 0, 1.0))
    side /= np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-9)
    up = np.cross(side, d)
    w = .0022 + .00012 * k["h"]
    v = np.concatenate([np.stack([s0 + side * w, s0 - side * w * .5 + up * w * .87, s0 - side * w * .5 - up * w * .87], 1) for s0 in (start, end)], 1)
    b = np.arange(twigs)[:, None] * 6
    tri = np.concatenate([b + np.array(q) for q in ([0, 1, 4], [0, 4, 3], [1, 2, 5], [1, 5, 4], [2, 0, 3], [2, 3, 5])])
    ph = phase[host]
    col = np.stack([np.tile([.8] * 3 + [1.] * 3, twigs), np.repeat(ph, 6), np.zeros(twigs * 6), np.ones(twigs * 6)], 1)
    g.add(k["bark"], v.reshape(-1, 3), tri, np.tile([[0, 0], [.02, 0], [.04, 0], [0, .3], [.02, .3], [.04, .3]], (twigs, 1)), None, col)

    m = twigs * per
    f = np.tile((np.arange(per) + .6) / per, twigs)[:, None]
    tw = np.repeat(np.arange(twigs), per)
    root = start[tw] + (end[tw] - start[tw]) * f
    sgn = np.tile(np.where(np.arange(per) % 2, 1., -1.), twigs)[:, None]
    ld = d[tw] * .55 + side[tw] * sgn * .8 + rng.normal(0, .32, (m, 3)) + (0, 0, -.35)
    ld /= np.linalg.norm(ld, axis=1, keepdims=True)
    lw = np.cross(ld, rng.normal(0, .5, (m, 3)) + (0, 0, 1.0))
    lw /= np.maximum(np.linalg.norm(lw, axis=1, keepdims=True), 1e-9)
    ln = np.cross(lw, ld)
    size = k["leaf"] * rng.uniform(.55, 1.2, (m, 1))
    shape = rng.integers(0, len(shapes), m)
    # окраска меняется ветками, а не каждым листом: крона пятнами, как у живого дерева
    zone = np.sin(root[:, 0] * .9 + k["seed"]) * np.cos(root[:, 1] * .8) + .5 * np.sin(root[:, 2] * 1.1) + rng.normal(0, .55, m)
    rank = np.argsort(np.argsort(zone)) / m
    order = np.array([3, 0, 1, 2])
    tint = order[np.clip(np.searchsorted(np.cumsum(np.array(k["tint"])[order]), rank), 0, 3)]
    # 10 вершин: черешок, четыре ряда по две, кончик
    table = np.zeros((len(shapes), 10, 2))
    for j, s in enumerate(shapes):
        table[j, 0], table[j, 9] = s["base"], s["tip"]
        for q, row in enumerate(s["rows"]):
            table[j, 1 + 2 * q], table[j, 2 + 2 * q] = (row[0], row[2]), (row[1], row[2])
    uv = table[shape]
    x = (uv[..., 0] - .5) * .5  # клетка атласа 1:2
    y = 1 - uv[..., 1]
    bend = rng.uniform(.05, .5, (m, 1))
    fold = rng.uniform(.10, .55, (m, 1))
    z = -bend * y ** 2 + fold * np.abs(x)
    V = root[:, None] + size[:, None] * (ld[:, None] * y[..., None] + lw[:, None] * x[..., None] + ln[:, None] * z[..., None])
    tri = np.array([[0, 2, 1], [1, 2, 4], [1, 4, 3], [3, 4, 6], [3, 6, 5], [5, 6, 8], [5, 8, 7], [7, 8, 9]])
    T = (np.arange(m)[:, None, None] * 10 + tri).reshape(-1, 3)
    heart = np.array([0, 0, k["base"] + (k["h"] - k["base"]) * .45])
    soft = V - heart
    soft /= np.maximum(np.linalg.norm(soft, axis=2, keepdims=True), 1e-9)
    nor = ln[:, None] * np.sign((ln * soft[:, 0]).sum(1))[:, None, None] * .55 + soft * .65
    UV = np.stack([(uv[..., 0] + shape[:, None]) / 8, 1 - (uv[..., 1] + tint[:, None]) / 4], -1)
    shade = np.clip(np.linalg.norm((V - heart) / (k["r"], k["r"], (k["h"] - k["base"]) / 2), axis=2), 0, 1)  # глубина кроны темнее
    C = np.stack([np.full((m, 10), .85) + .15 * y, np.repeat(phase[host][tw][:, None], 10, 1), np.ones((m, 10)), .45 + .55 * shade], -1)
    g.add("Leaves", V.reshape(-1, 3), T, UV.reshape(-1, 2), nor.reshape(-1, 3), C.reshape(-1, 4))
    return g


def turf(variant):
    """Кочка травы радиусом около полуметра: изогнутые травинки разной длины, часть сухих (цвет вершин B)."""
    g, rng = Geo(), np.random.default_rng(500 + variant)
    m = (900, 700, 420)[variant]
    r, a = .72 * np.sqrt(rng.random(m)), rng.uniform(0, 6.283, m)
    root = np.stack([np.cos(a) * r, np.sin(a) * r, np.full(m, -.03)], 1)
    h = (.13, .19, .30)[variant] * rng.uniform(.5, 1.3, m) * (1.12 - .8 * r)
    yaw = rng.uniform(0, 6.283, m)
    lean = np.stack([np.cos(yaw), np.sin(yaw), np.zeros(m)], 1) + root * (.6, .6, 0)
    side = np.stack([-np.sin(yaw), np.cos(yaw), np.zeros(m)], 1)
    bow, w = rng.uniform(.15, .75, m), rng.uniform(.0035, .0068, m)
    V, C = [], []
    dry = (rng.random(m) < (.06, .14, .35)[variant]) * rng.uniform(.4, 1, m)
    for f, k in ((0, 1), (.38, .95), (.72, .62), (1, 0)):
        c = root + lean * (bow * h * f ** 1.8)[:, None] + np.outer(h * (f - .25 * bow * f ** 2), (0, 0, 1))
        for s in ((-1, 1) if k else (0,)):
            V.append(c + side * (w * k * s)[:, None])
            C.append(np.stack([np.full(m, f * .5), rng.random(m) * 0 + a / 6.283, dry, np.full(m, .30 + .70 * f)], 1))
    V, C = np.stack(V, 1), np.stack(C, 1)
    T = np.array([[0, 1, 3], [0, 3, 2], [2, 3, 5], [2, 5, 4], [4, 5, 6]])
    T = (np.arange(m)[:, None, None] * 7 + T).reshape(-1, 3)
    n = np.repeat(np.cross(side, (0, 0, 1.))[:, None] * .25 + (0, 0, 1.), 7, 1)
    g.add("Turf", V.reshape(-1, 3), T, np.zeros((m * 7, 2)), n.reshape(-1, 3), C.reshape(-1, 4))
    return g


def shapes(folder):
    with open(os.path.join(folder, "leaves.json")) as f:
        return json.load(f)
