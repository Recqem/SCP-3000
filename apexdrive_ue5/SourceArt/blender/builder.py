"""Сборка машины из деталей: панели кузова с зазорами, накладки по поверхности, простые тела."""
import numpy as np
from shell import Mesh, join, poly, circle  # noqa: F401

GAP = .0022


class Node:
    def __init__(self, name, pivot=(0, 0, 0), axis=None, limit=0):
        self.name, self.pivot, self.axis, self.limit = name, np.array(pivot, float), axis, limit
        self.parts = {}  # материал -> список сеток

    def add(self, mat, *meshes):
        self.parts.setdefault(mat, []).extend(m for m in meshes if len(m.t))


class Builder:
    def __init__(self, shell):
        self.shell, self.body, self.nodes = shell, shell, {}
        self.node("Body")

    def node(self, name, *a, **k):
        if name not in self.nodes:
            self.nodes[name] = Node(name, *a, **k)
        return self.nodes[name]

    def panel(self, node, field, mat="Paint", gap=GAP, flange=.020, inner=None):
        """Отдельная панель: вырезается из кузова с зазором, край отбортован внутрь."""
        piece = self.body.cut(field(self.body) + gap / 2)
        self.body = self.body.cut(-(field(self.body) - gap / 2))
        self.node(node).add(mat, piece.solid(0, -flange, back=False))
        if inner:
            self.node(node).add(inner, Mesh(piece.v - piece.n * flange, -piece.n, piece.t[:, ::-1]))
        return piece

    def hole(self, field):
        self.body = self.body.cut(-field(self.body))

    def on(self, node, field, mat, outer=0.0, inner=-.004, base=None, back=True):
        """Накладка: кусок исходной поверхности между двумя смещениями."""
        m = base or self.shell
        m = m.cut(field(m) - .02)
        for limit in (16000, 10000):     # мелкие детали тоньше шага сетки, крупным это не нужно
            if 0 < len(m.t) < limit:
                m = m.refine()
        m = m.cut(field(m))
        self.node(node).add(mat, m.solid(outer, inner, back))
        return m

    def finish_body(self, depth=.035, mat="Paint"):
        self.nodes["Body"].add(mat, self.body.solid(0, -depth, back=False))


def both(*fields):
    """Пересечение областей."""
    return lambda m: np.maximum.reduce([f(m) for f in fields])


def any_of(*fields):
    return lambda m: np.minimum.reduce([f(m) for f in fields])


def minus(a, b):
    return lambda m: np.maximum(a(m), -b(m))


def grow(f, r):
    return lambda m: f(m) - r


def band(f, w):
    """Полоса шириной w внутрь от края области."""
    return lambda m: np.maximum(f(m), -f(m) - w)


def side(shape):
    return lambda m: np.where(np.abs(m.y) > .3, shape(m.x, m.z), .25)


def front(shape):
    """Контур в координатах (длина от оси, высота) на передней части."""
    return lambda m: np.where(m.x > .6, shape(m.u, m.z), .25)


def rear(shape):
    return lambda m: np.where(m.x < -1.0, shape(m.ur, m.z), .25)


def left(m):
    return -m.y


def right(m):
    return m.y


def flat_normals(v, t):
    """Каждому треугольнику свои вершины и нормаль."""
    p = v[t]
    n = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return Mesh(p.reshape(-1, 3), np.repeat(n, 3, 0), np.arange(len(t) * 3).reshape(-1, 3))


def smooth_mesh(v, t, angle=40):
    """Нормали по соседям в пределах угла."""
    v, t = np.asarray(v, float), np.asarray(t, int)
    p = v[t]
    fn = np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0])
    ok = np.linalg.norm(fn, axis=1) > 1e-14
    t, fn = t[ok], fn[ok]
    unit = fn / np.linalg.norm(fn, axis=1, keepdims=True)
    _, key = np.unique(np.round(v, 6), axis=0, return_inverse=True)
    key = key.reshape(-1)
    around = {}
    for f, tri in enumerate(t):
        for k in tri:
            around.setdefault(key[k], []).append(f)
    lim = np.cos(np.radians(angle))
    out = np.zeros((len(t), 3, 3))
    for f, tri in enumerate(t):
        for c, k in enumerate(tri):
            fs = around[key[k]]
            fs = [g for g in fs if unit[g] @ unit[f] > lim]
            out[f, c] = fn[fs].sum(0)
    n = out.reshape(-1, 3)
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    return Mesh(v[t].reshape(-1, 3), n, np.arange(len(t) * 3).reshape(-1, 3))


def loft(sections, closed=True, caps=True, angle=40):
    """Поверхность через сечения с одинаковым числом точек."""
    s = np.array(sections, float)
    k, n = s.shape[:2]
    v = s.reshape(-1, 3)
    t = []
    for i in range(k - 1):
        for j in range(n if closed else n - 1):
            a, b = i * n + j, i * n + (j + 1) % n
            t += [(a, b, b + n), (a, b + n, a + n)]
    if caps and closed:
        for i, flip in ((0, True), (k - 1, False)):
            c = len(v)
            v = np.vstack([v, s[i].mean(0)])
            for j in range(n):
                a, b = i * n + j, i * n + (j + 1) % n
                t.append((c, b, a) if flip else (c, a, b))
    m = smooth_mesh(v, t, angle)
    vol = np.einsum("ij,ij->i", m.v[m.t[:, 0]], np.cross(m.v[m.t[:, 1]], m.v[m.t[:, 2]])).sum()
    if closed and caps and vol < 0:
        m.t, m.n = m.t[:, ::-1], -m.n
    return m


def rounded_rect(w, h, r, k=4):
    r = min(r, w / 2 - 1e-4, h / 2 - 1e-4)
    p = []
    for cx, cy, a in ((w / 2 - r, h / 2 - r, 0), (-w / 2 + r, h / 2 - r, 90), (-w / 2 + r, -h / 2 + r, 180), (w / 2 - r, -h / 2 + r, 270)):
        for i in range(k + 1):
            q = np.radians(a + 90 * i / k)
            p.append((cx + r * np.cos(q), cy + r * np.sin(q)))
    return np.array(p)


def box(center, size, r=.01, rot=None, k=3):
    """Брусок со скруглёнными рёбрами; rot — матрица 3×3."""
    w, d, h = size
    r = min(r, min(size) / 2 - 1e-4)
    secs = []
    for a in list(np.linspace(-90, 0, k + 1)) + list(np.linspace(0, 90, k + 1)):
        q = np.radians(a)
        z = (h / 2 - r) * (1 if a > 0 or (a == 0 and len(secs) > k) else -1) + r * np.sin(q)
        g = r * (1 - np.cos(q))
        pr = rounded_rect(w - 2 * g, d - 2 * g, max(r - g, 1e-4) if r > g else 1e-4, k)
        secs.append(np.column_stack([pr, np.full(len(pr), z)]))
    m = loft(secs, angle=50)
    return place(m, center, rot)


def place(m, at=(0, 0, 0), rot=None):
    v, n = (m.v, m.n) if rot is None else (m.v @ np.asarray(rot).T, m.n @ np.asarray(rot).T)
    return Mesh(v + np.array(at, float), n, m.t)


def rot(axis, deg):
    c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
    return np.array({"x": [[1, 0, 0], [0, c, -s], [0, s, c]], "y": [[c, 0, s], [0, 1, 0], [-s, 0, c]], "z": [[c, -s, 0], [s, c, 0], [0, 0, 1]]}[axis])


def lathe(profile, n=64, axis="y", closed=False, angle=35):
    """Тело вращения: профиль из (радиус, вдоль оси)."""
    p = np.array(profile, float)
    if closed:
        p = np.vstack([p, p[:1]])
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    secs = [np.column_stack([r * np.cos(a), np.full(n, h), r * np.sin(a)]) for r, h in p]
    m = loft(secs, True, False, angle)
    # Наружу: нормаль суммарно от оси профиля.
    vol = np.einsum("ij,ij->i", m.v[m.t[:, 0]], np.cross(m.v[m.t[:, 1]], m.v[m.t[:, 2]])).sum()
    if vol < 0:
        m.t, m.n = m.t[:, ::-1], -m.n
    if axis == "x":
        return place(m, rot=rot("z", -90))
    if axis == "z":
        return place(m, rot=rot("x", 90))
    return m


def tube(path, radius, n=16, caps=True):
    """Труба вдоль ломаной; radius — число или список."""
    p = np.array(path, float)
    r = np.broadcast_to(np.asarray(radius, float), (len(p),))
    tan = np.gradient(p, axis=0)
    tan /= np.linalg.norm(tan, axis=1, keepdims=True)
    ref = np.array([0, 0, 1.0]) if abs(tan[0][2]) < .9 else np.array([1.0, 0, 0])
    u = np.cross(tan[0], ref)
    secs = []
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    for q, t, rr in zip(p, tan, r):
        u = u - t * (u @ t)
        u /= np.linalg.norm(u)
        w = np.cross(t, u)
        secs.append(q + rr * (np.cos(a)[:, None] * u + np.sin(a)[:, None] * w))
    return loft(secs, True, caps, 50)


def bezier(points, n=24):
    """Плавная линия через точки (Catmull-Rom)."""
    p = np.array(points, float)
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    out = []
    k = len(p) - 3
    for i in range(k):
        a, b, c, d = p[i:i + 4]
        for t in np.linspace(0, 1, max(2, n // k), endpoint=False):
            out.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3))
    out.append(p[-2])
    return np.array(out)


def extrude(outline, y0, y1, bevel=0.0, plane="xz"):
    """Плоский контур, выдавленный по третьей оси. Контур почти выпуклый (звёздный от центра)."""
    p = np.array(outline, float)
    c = p.mean(0)
    secs = []
    for h, g in ((y0, bevel), (y0 + np.sign(y1 - y0) * bevel, 0), (y1 - np.sign(y1 - y0) * bevel, 0), (y1, bevel)) if bevel else ((y0, 0), (y1, 0)):
        d = p - c
        q = c + d * (1 - g / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-6))
        col = np.full(len(p), h)
        secs.append(np.column_stack([q[:, 0], col, q[:, 1]] if plane == "xz" else [col, q[:, 0], q[:, 1]] if plane == "yz" else [q[:, 0], q[:, 1], col]))
    return loft(secs, angle=30)
