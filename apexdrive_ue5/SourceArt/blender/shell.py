"""Оболочка кузова: гладкая поверхность из линий конкретной машины и точные вырезы по контурам.

Метры. X вперёд, Y влево, Z вверх, начало координат на земле посередине между осями.
"""
import numpy as np


def curve(points):
    """Гладкая кривая через точки (x, значение), без выбросов (PCHIP)."""
    p = np.array(sorted(points), float)
    x, y = p[:, 0], p[:, 1]
    h, d = np.diff(x), np.diff(y) / np.diff(x)
    m = np.zeros(len(x))
    m[0], m[-1] = d[0], d[-1]
    for i in range(1, len(x) - 1):
        if d[i - 1] * d[i] > 0:
            a, b = 2 * h[i] + h[i - 1], h[i] + 2 * h[i - 1]
            m[i] = (a + b) / (a / d[i - 1] + b / d[i])

    def f(q):
        q = np.asarray(q, float)
        i = np.clip(np.searchsorted(x, q) - 1, 0, len(h) - 1)
        t = (q - x[i]) / h[i]
        inside = ((1 + 2 * t) * (1 - t) ** 2 * y[i] + t * (1 - t) ** 2 * h[i] * m[i]
                  + t * t * (3 - 2 * t) * y[i + 1] + t * t * (t - 1) * h[i] * m[i + 1])
        return np.where(q < x[0], y[0] + (q - x[0]) * m[0], np.where(q > x[-1], y[-1] + (q - x[-1]) * m[-1], inside))
    return f


def soft(f, r):
    """Сглаживание кривой окном r: убирает изломы кривизны, которые видны в отражениях."""
    k = np.linspace(-1, 1, 9)
    w = (1 - k * k) ** 2
    w /= w.sum()
    return lambda q: sum(wi * f(np.asarray(q, float) + ki * r) for ki, wi in zip(k, w))


def smin(a, b, k):
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def smax(a, b, k):
    return -smin(-a, -b, k)


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


class Mesh:
    """Треугольники с атрибутами вершин: позиция и гладкая нормаль исходной поверхности."""

    def __init__(self, v, n, t, a=None):
        self.v, self.n, self.t = v, n, t
        self.a = np.zeros((len(v), 0)) if a is None else a  # u, ur, e, hd, xp — см. build_shell

    @property
    def x(self): return self.v[:, 0]
    @property
    def y(self): return self.v[:, 1]
    @property
    def z(self): return self.v[:, 2]
    # Координаты на поверхности: длина по контуру от оси спереди и сзади, крыша(+)/боковина(-), высота над поясом, x по дуге стекла.
    @property
    def u(self): return self.a[:, 0]
    @property
    def ur(self): return self.a[:, 1]
    @property
    def e(self): return self.a[:, 2]
    @property
    def hd(self): return self.a[:, 3]
    @property
    def xp(self): return self.a[:, 4]

    def compact(self):
        used, inv = np.unique(self.t, return_inverse=True)
        return Mesh(self.v[used], self.n[used], inv.reshape(-1, 3), self.a[used])

    def cut(self, d):
        """Часть сетки, где d < 0; край проходит точно по нулю d."""
        t, inside = self.t, d < 0
        c = inside[t].sum(1)
        keep = t[c == 3]
        one, two = t[c == 1], t[c == 2]

        def roll(tri, flag):  # особая вершина — первой
            k = np.argmax(inside[tri] == flag, axis=1)
            r = np.arange(len(tri))
            return tri[r, k], tri[r, (k + 1) % 3], tri[r, (k + 2) % 3]
        a1, b1, c1 = roll(one, True)
        a2, b2, c2 = roll(two, False)
        pairs = np.concatenate([np.stack(p, 1) for p in ((a1, b1), (a1, c1), (a2, b2), (a2, c2))]) if len(one) + len(two) else np.zeros((0, 2), int)
        lo = np.sort(pairs, 1)
        uniq, inv = np.unique(lo, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        i, j = uniq[:, 0], uniq[:, 1]
        w = (d[i] / np.where(np.abs(d[i] - d[j]) < 1e-12, 1e-12, d[i] - d[j]))[:, None]
        w = np.clip(w, 0, 1)
        v = np.vstack([self.v, self.v[i] * (1 - w) + self.v[j] * w])
        nn = self.n[i] * (1 - w) + self.n[j] * w
        n = np.vstack([self.n, nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)])
        e = inv + len(self.v)
        n1, n2 = len(one), len(two)
        ab1, ac1, ab2, ac2 = e[:n1], e[n1:2 * n1], e[2 * n1:2 * n1 + n2], e[2 * n1 + n2:]
        tris = [keep, np.stack([a1, ab1, ac1], 1), np.stack([ab2, b2, c2], 1), np.stack([ab2, c2, ac2], 1)]
        m = Mesh(v, n, np.concatenate(tris), np.vstack([self.a, self.a[i] * (1 - w) + self.a[j] * w]))
        area = np.linalg.norm(np.cross(m.v[m.t[:, 1]] - m.v[m.t[:, 0]], m.v[m.t[:, 2]] - m.v[m.t[:, 0]]), axis=1)
        m.t = m.t[area > 1e-12]
        return m.compact() if len(m.t) else Mesh(np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3), int), np.zeros((0, self.a.shape[1])))

    def refine(self):
        """Каждый треугольник на четыре; форма та же, а тонкие вырезы получаются ровными."""
        t, n = self.t, len(self.v)
        e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
        uniq, inv = np.unique(e, axis=0, return_inverse=True)
        ab, bc, ca = (inv.reshape(-1) + n).reshape(3, -1)
        i, j = uniq[:, 0], uniq[:, 1]
        nn = self.n[i] + self.n[j]
        a, b, c = t.T
        return Mesh(np.vstack([self.v, (self.v[i] + self.v[j]) / 2]), np.vstack([self.n, nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-9)]),
                    np.concatenate([np.stack(q, 1) for q in ((a, ab, ca), (ab, b, bc), (ca, bc, c), (ab, bc, ca))]), np.vstack([self.a, (self.a[i] + self.a[j]) / 2]))

    def boundary(self):
        """Направленные рёбра, у которых только один треугольник."""
        e = np.concatenate([self.t[:, [0, 1]], self.t[:, [1, 2]], self.t[:, [2, 0]]])
        key = np.sort(e, 1) @ np.array([len(self.v), 1])
        _, idx, cnt = np.unique(key, return_index=True, return_counts=True)
        return e[idx[cnt == 1]]

    def offset(self, d):
        return Mesh(self.v + self.n * d, self.n, self.t, self.a)

    def solid(self, outer=0.0, inner=-0.003, back=True):
        """Тело между двумя смещениями поверхности. back=False — только лицо и отбортовка."""
        a, b, e = self.v + self.n * outer, self.v + self.n * inner, self.boundary()
        k = len(self.v)
        rim = np.concatenate([a[e[:, 0]], a[e[:, 1]], b[e[:, 1]], b[e[:, 0]]])
        m = len(e)
        r = np.arange(m)
        side = np.cross(a[e[:, 1]] - a[e[:, 0]], b[e[:, 0]] - a[e[:, 0]])
        side = -side / np.maximum(np.linalg.norm(side, axis=1, keepdims=True), 1e-12)
        verts, norms, tris = [a, rim], [self.n, np.tile(side, (4, 1))], [self.t, np.concatenate([np.stack([r, r + 2 * m, r + m], 1), np.stack([r, r + 3 * m, r + 2 * m], 1)]) + k]
        if back:
            verts.append(b); norms.append(-self.n); tris.append(self.t[:, ::-1] + k + 4 * m)
        return Mesh(np.vstack(verts), np.vstack(norms), np.concatenate(tris))

    def mirrored(self):
        s = np.array([1, -1, 1])
        return Mesh(self.v * s, self.n * s, self.t[:, ::-1])


def join(meshes):
    meshes = [m for m in meshes if len(m.t)]
    o = np.cumsum([0] + [len(m.v) for m in meshes])
    same = len({m.a.shape[1] for m in meshes}) == 1
    return Mesh(np.vstack([m.v for m in meshes]), np.vstack([m.n for m in meshes]), np.concatenate([m.t + k for m, k in zip(meshes, o)]), np.vstack([m.a for m in meshes]) if same else None)


def poly(points, r=0.0, smooth=False):
    """Знаковое расстояние до контура (минус внутри). r скругляет углы, smooth ведёт плавную линию через точки."""
    p = np.array(points, float)
    if smooth:
        q, n = [], len(p)
        for i in range(n):
            a, b, c, d = p[i - 1], p[i], p[(i + 1) % n], p[(i + 2) % n]
            for t in np.linspace(0, 1, 8, endpoint=False):
                q.append(0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
        p = np.array(q)
    if r:
        # Внутренний контур для скругления: сдвиг рёбер внутрь на r и пересечение соседних.
        if np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]) < 0:
            p = p[::-1]
        e = np.roll(p, -1, 0) - p
        nrm = np.stack([-e[:, 1], e[:, 0]], 1) / np.linalg.norm(e, axis=1, keepdims=True)
        q = []
        for i in range(len(p)):
            n0, n1 = nrm[i - 1], nrm[i]
            q.append(p[i] + (n0 + n1) * r / max(0.15, 1 + n0 @ n1))
        p = np.array(q)
    a, b = p, np.roll(p, -1, 0)
    lo, hi = p.min(0) - 0.25, p.max(0) + 0.25

    def f(u, v):
        u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
        out = np.full(u.shape, 0.25)
        near = (u > lo[0]) & (u < hi[0]) & (v > lo[1]) & (v < hi[1])
        if near.any():
            s = np.stack([u[near], v[near]], 1)
            best, cross = np.full(len(s), 1e9), np.zeros(len(s), bool)
            for pa, pb in zip(a, b):
                ab, ap = pb - pa, s - pa
                t = np.clip(ap @ ab / max(ab @ ab, 1e-12), 0, 1)
                best = np.minimum(best, np.sum((ap - t[:, None] * ab) ** 2, 1))
                hit = (pa[1] > s[:, 1]) != (pb[1] > s[:, 1])
                cross ^= hit & (s[:, 0] < (pb[0] - pa[0]) * (s[:, 1] - pa[1]) / (pb[1] - pa[1] if pb[1] != pa[1] else 1e-12) + pa[0])
            out[near] = np.where(cross, -1, 1) * np.sqrt(best) - r
        return out
    return f


def circle(cx, cy, r):
    return lambda u, v: np.hypot(np.asarray(u) - cx, np.asarray(v) - cy) - r


def build_shell(c, step=0.014):
    """c — описание машины (см. cars/*.py). Возвращает полную сетку, обе стороны сшиты по оси."""
    width, shoulder, sill = soft(curve(c["half_width"]), .08), soft(curve(c["shoulder"]), .08), soft(curve(c["sill"]), .05)
    side = soft(curve(c["side_profile"]), .02)
    nose, tail = soft(curve(c["nose"]), .02), soft(curve(c["tail"]), .02)
    deck, roof = soft(curve(c["deck"]), .05), soft(curve(c["roof"]), c.get("roof_soft", .06))
    belt, belt_in = soft(curve(c["belt"]), .08), soft(curve(c["belt_inset"]), .08)
    xf, xr = c["corner"]
    nf, nr = c.get("corner_power", (2.6, 2.6))
    k1, k2 = c["tumble"]
    wb = c["wheelbase"] / 2

    def ring(s):
        """Контур кузова в плане на относительной высоте s."""
        zf, zr = sill(c["front"]) * (1 - s) + shoulder(c["front"]) * s, sill(c["rear"]) * (1 - s) + shoulder(c["rear"]) * s
        F, R = float(nose(zf)), float(tail(zr))
        th = np.linspace(0, np.pi / 2, 400)
        fx, fy = xf + (F - xf) * np.cos(th) ** (2 / nf), np.sin(th) ** (2 / nf)
        rx, ry = xr + (R - xr) * np.cos(th) ** (2 / nr), np.sin(th) ** (2 / nr)

        def spread(px, py, n):
            l = np.concatenate([[0], np.cumsum(np.hypot(np.diff(px), .93 * np.diff(py)))])
            q = np.linspace(0, l[-1], n)
            return np.interp(q, l, px), np.interp(q, l, py)
        nfront, nrear, nmid = int(1.35 / step), int(1.35 / step), int((xf - xr) / step)
        ax, ay = spread(fx, fy, nfront)
        bx, by = spread(rx, ry, nrear)
        x = np.concatenate([ax, np.linspace(xf, xr, nmid + 2)[1:-1], bx[::-1]])
        cap = np.concatenate([ay, np.ones(nmid), by[::-1]])
        z = sill(x) * (1 - s) + shoulder(x) * s
        y = width(x) + side(s)
        for ax_, amp in ((wb, c["flare"][0]), (-wb, c["flare"][1])):
            r = np.hypot(x - ax_, z - c.get("flare_z", .35))
            y = y + amp * np.exp(-((r - .40) / .13) ** 2) * sstep(0.02, .2, s)
        for line in c.get("creases", []):  # характерные линии боковины
            zl = curve(line["z"])(x)
            on = sstep(line["x"][0] - .15, line["x"][0] + .15, x) * (1 - sstep(line["x"][1] - .15, line["x"][1] + .15, x))
            dz = z - zl
            y = y + on * line["depth"] * np.where(dz > 0, np.exp(-(dz / line["above"]) ** 2), np.exp(-(dz / line["below"]) ** 2))
        return x, np.maximum(y, 0) * cap, z

    ns = int(.80 / step)
    ss = np.linspace(0, 1, ns)
    rings = [np.stack(ring(s), 1) for s in ss]
    base = np.array(rings)                       # ns × nu × 3
    excess = base[:, :, 1].max() - c.get("shell_width", c["width"]) / 2   # заводская ширина соблюдается точно
    if abs(excess) > 1e-6:
        plain = width
        width = lambda x: plain(x) - excess
        base = np.array([np.stack(ring(s), 1) for s in ss])
    top = base[-1]
    xr_, yr_, zr_ = top[:, 0], top[:, 1], top[:, 2]
    # Ось, к которой сходятся поперечные линии верха: на носу и корме чуть внутри контура.
    xs = np.clip(xr_, xr + (xr_.min() - xr) * .93, xf + (xr_.max() - xf) * .93)
    nf_, nd = 260, 700
    q = 1 - np.linspace(0, 1, nd)
    X = xs[:, None] + (xr_ - xs)[:, None] * q[None]
    Y = yr_[:, None] * q[None]
    p = c.get("deck_power", 2.6)
    zs = zr_[:, None]
    dk = zs + (deck(X) - zs) * np.sqrt(np.clip(1 - q[None] ** p, 0, 1))
    dk = dk + c["deck_detail"](X, Y) if "deck_detail" in c else dk
    bow_f, bow_r, crown = c["bow"]
    split = sstep(-.9, .3, X)
    xp = X + Y ** 2 * (bow_f * split - bow_r * (1 - split))
    top_z = roof(xp) - crown * Y ** 2
    yb = (width(X) + side(1.0)) - belt_in(X)
    yin = yb - Y
    h = np.where(yin > 0, (-k1 + np.sqrt(k1 * k1 + 4 * k2 * np.maximum(yin, 0))) / (2 * k2), yin / k1)
    green = smin(top_z, belt(X) + h, c.get("rail_radius", .07))
    kk = .012 + (c.get("c_pillar_blend", .10) - .012) * (1 - sstep(*c.get("c_pillar", (-2.0, -1.4)), X)) * sstep(.35, .6, Y)
    H = np.where(green > dk - .3, smax(dk, green, kk), dk)
    # Равномерный шаг вдоль каждой поперечной линии.
    l = np.concatenate([np.zeros((len(X), 1)), np.cumsum(np.sqrt(np.diff(X, axis=1) ** 2 + np.diff(Y, axis=1) ** 2 + np.diff(H, axis=1) ** 2), 1)], 1)
    nt = int(1.35 / step)
    P = np.zeros((nt, len(X), 6))
    E, HD = belt(X) + h - top_z, green - dk
    for i in range(len(X)):
        g = np.linspace(0, l[i, -1], nt)
        for k, A in enumerate((X, Y, H, E, HD, xp)):
            P[:, i, k] = np.interp(g, l[i], A[i])
    extra = np.zeros(base.shape[:2] + (3,))
    extra[..., 0] = extra[..., 1] = -1
    extra[..., 2] = base[..., 0]
    grid = np.vstack([np.concatenate([base, extra], 2), P[1:]])
    ref = base[int(ns * .6)]
    arc = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ref[:, 0]), np.diff(ref[:, 1])))])
    grid = np.concatenate([grid[..., :3], np.broadcast_to(arc[None, :, None], grid.shape[:2] + (1,)), np.broadcast_to(arc[-1] - arc[None, :, None], grid.shape[:2] + (1,)), grid[..., 3:]], 2)
    nv, nu = grid.shape[:2]
    grid[:, 0, 1] = grid[:, -1, 1] = 0
    grid[-1, :, 1] = 0
    v, attr = grid[..., :3].reshape(-1, 3), grid[..., 3:].reshape(-1, 5)
    i = np.arange(nv * nu).reshape(nv, nu)
    a, b, d, e = i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()
    t = np.concatenate([np.stack([a, b, d], 1), np.stack([a, d, e], 1)])
    # Сшивка с зеркальной половиной по точкам на оси.
    n = len(v)
    mid = np.abs(v[:, 1]) < 1e-9
    other = np.where(mid, np.arange(n), np.arange(n) + n)
    v, attr = np.vstack([v, v * [1, -1, 1]]), np.vstack([attr, attr])
    t = np.concatenate([t, other[t][:, ::-1]])
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    t = t[np.linalg.norm(fn, axis=1) > 1e-12]
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    nn = np.zeros_like(v)
    for k in range(3):
        np.add.at(nn, t[:, k], fn)
    nn /= np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
    m = Mesh(v, nn, t, attr).compact()
    if m.n[np.argmax(m.v[:, 1])][1] < 0:
        m.t, m.n = m.t[:, ::-1], -m.n
    if "sculpt" in c:  # рельеф бамперов и кромок поверх базовой формы
        m.v = m.v + m.n * c["sculpt"](m)[:, None]
        m.v[:, 1] = np.where(np.abs(m.v[:, 1]) < 1e-7, 0, m.v[:, 1])
        fn = np.cross(m.v[m.t[:, 1]] - m.v[m.t[:, 0]], m.v[m.t[:, 2]] - m.v[m.t[:, 0]])
        nn = np.zeros_like(m.v)
        for k in range(3):
            np.add.at(nn, m.t[:, k], fn)
        m.n = nn / np.maximum(np.linalg.norm(nn, axis=1, keepdims=True), 1e-12)
    return m
