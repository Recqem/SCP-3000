"""Загородные дома, каменные ограды, изгородь и городские здания. Фасад смотрит на +X, начало координат на земле."""
import numpy as np
from env.geo import Geo


def wall(g, slot, a, b, z0, z1, holes=(), thick=.0, size=2.0, gable=None):
    """Стена от a до b (план) с проёмами [(u0, u1, z0, z1)]; наружу — вправо от направления a -> b."""
    a, b = np.array(a, float), np.array(b, float)
    L = np.linalg.norm(b - a)
    d = (b - a) / L
    us = sorted({0, L, *[u for h in holes for u in h[:2]]})
    zs = sorted({z0, z1, *[z for h in holes for z in h[2:]]})
    P = lambda u, z: (*(a + d * u), z)
    for u0, u1 in zip(us, us[1:]):
        for w0, w1 in zip(zs, zs[1:]):
            m = ((u0 + u1) / 2, (w0 + w1) / 2)
            if any(h[0] < m[0] < h[1] and h[2] < m[1] < h[3] for h in holes):
                continue
            g.add(slot, [P(u0, w0), P(u1, w0), P(u1, w1), P(u0, w1)], [[0, 1, 2], [0, 2, 3]], np.array([(u0, w0), (u1, w0), (u1, w1), (u0, w1)]) / size)
    if gable:
        g.add(slot, [P(0, z1), P(L, z1), P(L / 2, gable)], [[0, 1, 2]], np.array([(0, z1), (L, z1), (L / 2, gable)]) / size)


def opening(g, a, b, hole, depth=.22, bars=(2, 3), door=False, sill="Ashlar", frame="Trim"):
    """Окно или дверь: откосы, камень вокруг, рама с переплётом, стекло."""
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array([d[1], -d[0]])  # наружу
    u0, u1, z0, z1 = hole

    def slab(slot, ua, ub, za, zb, out, inn):
        c = [np.array([*(a + d * u + n * o), z]) for z in (za, zb) for u, o in ((ua, out), (ub, out), (ub, inn), (ua, inn))]
        for q in ((0, 1, 5, 4), (1, 2, 6, 5), (3, 0, 4, 7), (4, 5, 6, 7), (3, 2, 1, 0)):
            p = np.array([c[i] for i in q])
            e, f = np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[3] - p[0])
            g.add(slot, p, [[0, 1, 2], [0, 2, 3]], np.array([(0, 0), (e, 0), (e, f), (0, f)]) / 2 + (ua, za))
    s = .16
    slab(sill, u0 - s, u0, z0 - .02, z1 + .02, .035, -depth)
    slab(sill, u1, u1 + s, z0 - .02, z1 + .02, .035, -depth)
    slab(sill, u0 - s - .06, u1 + s + .06, z1, z1 + .22, .05, -depth)
    slab(sill, u0 - s - .05, u1 + s + .05, z0 - .12, z0, .10, -depth)
    f = .055
    if door:
        slab("Door", u0, u1, z0, z1, -depth + .06, -depth)
        for k in range(1, 5):
            u = u0 + (u1 - u0) * k / 5
            slab("Iron", u - .004, u + .004, z0 + .05, z1 - .05, -depth + .063, -depth)
        slab("Iron", u1 - .16, u1 - .12, z0 + .95, z0 + 1.07, -depth + .11, -depth)
        return
    for q in ((u0, u0 + f, z0, z1), (u1 - f, u1, z0, z1), (u0, u1, z0, z0 + f), (u0, u1, z1 - f, z1)):
        slab(frame, *q, -depth + .07, -depth)
    for k in range(1, bars[0]):
        u = u0 + (u1 - u0) * k / bars[0]
        slab(frame, u - .018, u + .018, z0, z1, -depth + .06, -depth)
    for k in range(1, bars[1]):
        z = z0 + (z1 - z0) * k / bars[1]
        slab(frame, u0, u1, z - .014, z + .014, -depth + .055, -depth)
    p = [(*(a + d * u - n * (depth - .02)), z) for u, z in ((u0, z0), (u1, z0), (u1, z1), (u0, z1))]
    g.add("Pane", p, [[0, 1, 2], [0, 2, 3]], [(0, 0), (1, 0), (1, 1), (0, 1)])


def roof(g, lo, hi, eave, ridge, along="y", slot="Slate", over=.32, thick=.14):
    """Двускатная крыша с рядами плитки ступеньками, коньком и свесом."""
    (x0, y0), (x1, y1) = lo, hi
    if along == "y":
        span, length, P = (x1 - x0) / 2, y1 - y0, lambda s, t, z, w: ((x0 + x1) / 2 + s * w, y0 + t, z)
    else:
        span, length, P = (y1 - y0) / 2, x1 - x0, lambda s, t, z, w: (x0 + t, (y0 + y1) / 2 + s * w, z)
    rise = (ridge - eave) / span
    rows = int(np.ceil((span + over) / .26))
    for s in (-1, 1):
        for r in range(rows):
            w0, w1 = (span + over) * (1 - r / rows), (span + over) * (1 - (r + 1) / rows)
            z0, z1 = ridge - w0 * rise + thick, ridge - w1 * rise + thick
            lift = .028
            q = [P(s, -over, z0 + lift, w0), P(s, length + over, z0 + lift, w0), P(s, length + over, z1, w1 - .01), P(s, -over, z1, w1 - .01)]
            drop = [P(s, -over, z0 - .012, w0), P(s, length + over, z0 - .012, w0), q[1], q[0]]
            L, h = (length + 2 * over) / 2, np.hypot(w0 - w1, z1 - z0) / 2
            v = r * h
            order = [0, 1, 2, 3] if (s > 0) == (along == "y") else [1, 0, 3, 2]
            uv = np.array([(0, v), (L, v), (L, v + h), (0, v + h)])
            g.add(slot, [q[i] for i in order], [[0, 1, 2], [0, 2, 3]], uv[order])
            g.add(slot, [drop[i] for i in order], [[0, 1, 2], [0, 2, 3]], (uv * (1, 0) + (0, v))[order])
        # торцевая доска и подшивка
        for t, sg in ((-over, -1), (length + over, 1)):
            q = [P(s, t, ridge + thick, 0), P(s, t, ridge - (span + over) * rise + thick, span + over), P(s, t, ridge - (span + over) * rise - .06, span + over), P(s, t, ridge - .06, 0)]
            g.add("Trim", q, [[0, 1, 2], [0, 2, 3]] if s * sg > 0 else [[0, 2, 1], [0, 3, 2]], np.zeros((4, 2)))
        q = [P(s, -over, ridge - (span + over) * rise, span + over), P(s, length + over, ridge - (span + over) * rise, span + over), P(s, length + over, ridge - .02, 0), P(s, -over, ridge - .02, 0)]
        g.add("Wood", q, [[0, 2, 1], [0, 3, 2]], np.array([(0, 0), (length, 0), (length, span), (0, span)]) / 2)
        a, b = P(s, -over, 0, span + over + .06), P(s, length + over, 0, span + over + .06)
        z = ridge - (span + over) * rise + .04
        pipe(g, "Iron", [(a[0], a[1], z), (b[0], b[1], z)], .06)
    pipe(g, slot, [P(1, -over, ridge + thick + .02, 0), P(1, length + over, ridge + thick + .02, 0)], .11)


def pipe(g, slot, path, r, sides=8):
    path = np.array(path, float)
    for a, b in zip(path, path[1:]):
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, (0, 0, 1.0) if abs(d[2]) < .9 else (1.0, 0, 0))
        u /= np.linalg.norm(u)
        w = np.cross(d, u)
        t = np.linspace(0, 2 * np.pi, sides + 1)
        ring = np.outer(np.cos(t), u) + np.outer(np.sin(t), w)
        v = np.concatenate([a + ring * r, b + ring * r])
        q = np.arange(sides)
        k = sides + 1
        L = np.linalg.norm(b - a)
        g.add(slot, v, np.concatenate([np.stack([q, q + 1, q + k + 1], 1), np.stack([q, q + k + 1, q + k], 1)]), np.concatenate([np.stack([t / 6.28, t * 0], 1), np.stack([t / 6.28, t * 0 + L], 1)]), np.concatenate([ring, ring]))


def chimney(g, x, y, z0, z1, slot="Stone", w=.42):
    g.box(slot, (x - w, y - w * .75, z0), (x + w, y + w * .75, z1), 2.0, skip=("-z",))
    g.box("Ashlar", (x - w - .06, y - w * .75 - .06, z1), (x + w + .06, y + w * .75 + .06, z1 + .14), 2.0)
    for s in (-1, 1):
        pipe(g, "Slate", [(x + s * .2, y, z1 + .1), (x + s * .2, y, z1 + .55)], .11, 10)


def wing(g, lo, hi, eave, ridge, along, stone, windows):
    """Крыло дома: стены с окнами, крыша. windows: сторона -> [(u, z, w, h, вид)]."""
    (x0, y0), (x1, y1) = lo, hi
    sides = {"+x": ((x1, y0), (x1, y1)), "+y": ((x1, y1), (x0, y1)), "-x": ((x0, y1), (x0, y0)), "-y": ((x0, y0), (x1, y0))}
    for k, (a, b) in sides.items():
        holes = [(u - w / 2, u + w / 2, z, z + h) for u, z, w, h, _ in windows.get(k, [])]
        wall(g, stone, a, b, -2.5, eave, holes, gable=ridge if (k[1] == "y") == (along == "y") else None)
        for hole, spec in zip(holes, windows.get(k, [])):
            opening(g, a, b, hole, door=spec[4] == "door", bars=(3 if spec[2] > 1.3 else 2, 4 if spec[3] > 1.4 else 3))
        L = np.hypot(b[0] - a[0], b[1] - a[1])
        d = np.array([b[0] - a[0], b[1] - a[1]]) / L
        for i in range(int((eave + .3) / .36)):  # угловые камни вперевязку
            q, z = .42 if i % 2 else .26, -.1 + i * .36
            for u0, u1 in ((0, q), (L - (.68 - q), L)):
                p = [(*(np.array(a) + d * u + np.array([d[1], -d[0]]) * .025), zz) for u, zz in ((u0, z), (u1, z), (u1, z + .34), (u0, z + .34))]
                g.add("Ashlar", p, [[0, 1, 2], [0, 2, 3]], np.array([(u0, z), (u1, z), (u1, z + .34), (u0, z + .34)]) / 2 + i * .37)
    roof(g, lo, hi, eave, ridge, along)


def house(variant):
    g = Geo()
    if variant == 0:    # коттедж со щипцом
        wing(g, (-3, -6), (3, 6), 4.6, 8.0, "y", "Stone", {"+x": [(2, .9, 1.4, 1.3, ""), (6.2, 0, 1.0, 2.1, "door"), (9.8, .9, 1.4, 1.3, ""), (6.2, 3.0, .9, 1.1, "")], "-x": [(3, .9, 1.2, 1.2, ""), (9, .9, 1.2, 1.2, "")], "+y": [(3, .9, 1.2, 1.2, ""), (3, 3.6, 1.0, 1.1, "")], "-y": [(3, 3.6, 1.0, 1.1, "")]})
        wing(g, (2.4, -5.6), (4.6, -2.0), 4.4, 6.6, "x", "Stone", {"+x": [(1.8, .8, 1.5, 1.4, ""), (1.8, 3.1, 1.1, 1.2, "")]})
        chimney(g, 0, -5.4, 6.8, 9.2)
        chimney(g, 0, 5.4, 6.8, 9.2)
    elif variant == 1:  # длинный фермерский дом с пристройкой
        w = [(2, .9, 1.2, 1.3, ""), (5, .9, 1.2, 1.3, ""), (7.6, 0, 1.0, 2.1, "door"), (10.4, .9, 1.2, 1.3, ""), (13, .9, 1.2, 1.3, "")] + [(u, 3.2, 1.1, 1.15, "") for u in (2, 5, 7.6, 10.4, 13)]
        wing(g, (-3.2, -7.5), (3.2, 7.5), 5.1, 8.4, "y", "StoneDark", {"+x": w, "-x": w[:2] + w[3:7], "-y": [(3.2, 3.8, 1, 1.1, "")]})
        wing(g, (-2.4, 7.5), (2.4, 11), 2.7, 5.0, "y", "StoneDark", {"+x": [(1.8, .9, 1.6, 1.1, "")]})
        for y in (-6.9, 0, 6.9):
            chimney(g, 0, y, 7.4, 9.6, "StoneDark")
    else:               # белёный дом углом
        wing(g, (-2.8, -5), (2.8, 5), 4.4, 7.4, "y", "Plaster", {"+x": [(1.6, .9, 1.2, 1.2, ""), (3.6, 0, .95, 2.05, "door"), (1.6, 2.9, 1.0, 1.05, ""), (3.6, 2.9, 1.0, 1.05, "")], "-y": [(2.8, .9, 1.2, 1.2, ""), (2.8, 3.3, 1, 1.05, "")]})
        wing(g, (2.0, 1.0), (6.4, 5.4), 4.0, 6.7, "x", "Plaster", {"+x": [(2.2, .9, 1.6, 1.3, ""), (2.2, 2.9, 1.1, 1.05, "")], "-y": [(2.6, .9, 1.2, 1.2, "")]})
        chimney(g, 0, -4.4, 6.2, 8.5, "StoneDark")
    return g


def drystone(variant):
    """Сухая кладка 4 м: камни рядами, сверху ребровые плиты."""
    g, rng = Geo(), np.random.default_rng(70 + variant)

    def stone(lo, hi):
        lo, hi = np.array(lo), np.array(hi)
        c, h = (lo + hi) / 2, (hi - lo) / 2
        n = 5
        s = np.linspace(-1, 1, n)
        verts, tris, uv = [], [], []
        shift = rng.random(2) * 3
        for ax in range(3):
            for sg in (-1, 1):
                A, B = np.meshgrid(s, s, indexing="ij")
                p = np.zeros((n, n, 3))
                p[..., ax], p[..., (ax + 1) % 3], p[..., (ax + 2) % 3] = sg, A, B
                r = np.linalg.norm(p, axis=2, keepdims=True)
                p = p * (.62 + .38 * 1.18 / r ** .9)
                p = p + .07 * np.sin(p[..., [1, 2, 0]] * 3.1 + c * 9) + .04 * np.sin(p[..., [2, 0, 1]] * 6.3 + c * 17)
                q = np.arange(n - 1)[:, None] * n + np.arange(n - 1)
                t = np.concatenate([np.stack([q, q + n, q + n + 1], -1).reshape(-1, 3), np.stack([q, q + n + 1, q + 1], -1).reshape(-1, 3)])
                base = sum(len(v) for v in verts)
                verts.append((c + p * h).reshape(-1, 3))
                tris.append((t if sg > 0 else t[:, ::-1]) + base)
                w = (c + p * h).reshape(-1, 3)
                uv.append(np.stack([w[:, (ax + 1) % 3], w[:, (ax + 2) % 3]], 1) / 1.6 + shift)
        v = np.concatenate(verts)
        g.add("StoneDark" if variant else "Stone", v, np.concatenate(tris), np.concatenate(uv), (v - c) / h ** 2)
    z = -.35
    while z < .98:
        h = rng.uniform(.10, .19)
        for side in (-1, 1):
            x = -2.0
            while x < 2.0:
                L = min(rng.uniform(.16, .46), 2.0 - x)
                if 2.0 - x - L < .1:
                    L = 2.0 - x
                d = .30 - .07 * max(z, 0)
                y0 = side * d + rng.normal(0, .012)
                stone((x, min(y0, y0 - side * .26), z), (x + L * 1.02, max(y0, y0 - side * .26), z + h * 1.04))
                x += L
        z += h
    x = -2.0
    while x < 1.98:
        L = min(rng.uniform(.07, .13), 2.0 - x)
        stone((x, -.25, z), (x + L * 1.03, .25, z + rng.uniform(.20, .30)))
        x += L
    return g


def fence():
    g, rng = Geo(), np.random.default_rng(9)
    for x in (-2, 0):
        g.box("Wood", (x - .06, -.06, -.5), (x + .06, .06, 1.22), 1.0)
    for z in (.32, .68, 1.04):
        for x0 in (-2.0, 0.0):
            a, b = rng.normal(0, .012, 2)
            v = np.array([(x0, -.10, z - .055 + a), (x0 + 2, -.10, z - .055 + b), (x0 + 2, -.06, z - .055 + b), (x0, -.06, z - .055 + a)])
            top = v + (0, 0, .11)
            for q in ((v[0], v[1], top[1], top[0]), (v[2], v[3], top[3], top[2]), (top[0], top[1], top[2], top[3]), (v[3], v[2], v[1], v[0])):
                g.add("Wood", q, [[0, 1, 2], [0, 2, 3]], np.array([(0, 0), (0, 2), (.12, 2), (.12, 0)]) + z)
    return g


def block(variant):
    """Городской дом 22 x 22 м: каменные фасады с окнами, карнизами, витринами внизу и мансардой."""
    g = Geo()
    floors, stone = ((4, "Ashlar"), (5, "Stone"), (8, "Ashlar"), (11, "Stone"))[variant]
    h0, h, R = 4.4, 3.5, 11.0
    top = h0 + floors * h
    c = [(R, -R), (R, R), (-R, R), (-R, -R)]
    for k in range(4):
        a, b = c[k], c[(k + 1) % 4]
        shop = [(1.4 + i * 3.45, 1.4 + i * 3.45 + 2.5, .5 if i != 3 else .05, 3.4) for i in range(6)]
        win = [(1.65 + i * 2.72, 1.65 + i * 2.72 + 1.25, h0 + f * h + .9, h0 + f * h + 2.95) for f in range(floors) for i in range(7)]
        wall(g, stone, a, b, -2, top, shop + win, size=2.4)
        for q in shop:
            opening(g, a, b, q, depth=.35, bars=(2, 1), sill="Trim", frame="Iron")
        for q in win:
            opening(g, a, b, q, depth=.24, bars=(2, 3), sill="Trim")
    for z, o, t in ((h0 - .35, .22, .30), (top - .1, .45, .42), (h0 + (floors - 1) * h, .14, .2)):
        g.box("Trim", (-R - o, -R - o, z), (R + o, R + o, z + t), 2)
    m = 3.0
    lo, hi = np.array(c, float), np.array(c, float) * .84
    for k in range(4):
        j = (k + 1) % 4
        p = [(*lo[k], top + .3), (*lo[j], top + .3), (*hi[j], top + m), (*hi[k], top + m)]
        g.add("Slate", p, [[0, 1, 2], [0, 2, 3]], np.array([(0, 0), (22, 0), (20, 3), (2, 3)]) / 2)
    e = R * .84
    g.quad("Slate", [(-e, -e, top + m), (e, -e, top + m), (e, e, top + m), (-e, e, top + m)], size=2)
    for x, y in ((-7, 6), (6, -7), (7, 7)):
        chimney(g, x, y, top + m - .3, top + m + 1.9, stone, .8)
    return g


def leafpile(variant, shapes):
    """Ворох листьев на обочине: сотни отдельных листьев, самые верхние приподняты."""
    g, rng = Geo(), np.random.default_rng(300 + variant)
    m = 520 if variant else 320
    r = np.abs(rng.normal(0, .55, m)) * (1.25 if variant else .8)
    a = rng.uniform(0, 6.28, m)
    at = np.stack([np.cos(a) * r * 1.9, np.sin(a) * r * .8, .004 + .035 * rng.random(m) * np.exp(-r)], 1)
    size = rng.uniform(.07, .14, m)
    yaw = rng.uniform(0, 6.28, m)
    shape, tint = rng.integers(0, len(shapes), m), rng.choice(4, m, p=(.28, .38, .30, .04))
    V, UV, T, N = [], [], [], []
    for i in range(m):
        s = shapes[shape[i]]
        p = np.array([s["base"], *[(row[j], row[2]) for row in s["rows"] for j in (0, 1)], s["tip"]])
        x, y = (p[:, 0] - .5) * .5, .5 - p[:, 1]
        curl = rng.uniform(.05, .5)
        z = curl * (x ** 2 * 3 + y ** 2 * .8)
        q = np.stack([x * np.cos(yaw[i]) - y * np.sin(yaw[i]), x * np.sin(yaw[i]) + y * np.cos(yaw[i]), z + rng.uniform(-.12, .12) * y + .02], 1) * size[i] + at[i]
        V.append(q)
        UV.append(np.stack([(p[:, 0] + shape[i]) / 8, 1 - (p[:, 1] + tint[i]) / 4], 1))
        T.append(np.array([[0, 2, 1], [1, 2, 4], [1, 4, 3], [3, 4, 6], [3, 6, 5], [5, 6, 8], [5, 8, 7], [7, 8, 9]]) + i * 10)
    n = m * 10
    g.add("Leaves", np.concatenate(V), np.concatenate(T), np.concatenate(UV), np.tile((0, 0, 1.), (n, 1)), np.tile((0, 0, 1, .95), (n, 1)))
    return g


def rail():
    """Отбойник 4 м: волнистая балка на стойках с отражателями. Балка смотрит на -Y, середина на 0,6 м."""
    g = Geo()
    prof = [(-.02, .45), (-.075, .47), (-.085, .51), (-.08, .545), (-.03, .575), (-.03, .625), (-.08, .655), (-.085, .69), (-.075, .73), (-.02, .75)]
    for (y0, z0), (y1, z1) in zip(prof, prof[1:]):
        for q in ([(-2, y0, z0), (2, y0, z0), (2, y1, z1), (-2, y1, z1)], [(2, y0 + .004, z0), (-2, y0 + .004, z0), (-2, y1 + .004, z1), (2, y1 + .004, z1)]):
            g.add("Steel", q, [[0, 1, 2], [0, 2, 3]], np.zeros((4, 2)))
    for x in (-1, 1):
        g.box("Steel", (x - .05, -.02, -.6), (x + .05, -.012, .80))
        g.box("Steel", (x - .05, .06, -.6), (x + .05, .068, .80))
        g.box("Steel", (x - .004, -.012, -.6), (x + .004, .06, .80))
        for z in (.51, .69):
            pipe(g, "Iron", [(x, -.10, z), (x, -.07, z)], .016, 6)
    g.box("Trim", (-.05, -.10, .56), (.05, -.082, .64))
    return g
