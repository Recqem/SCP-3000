"""Построение мешей: лофт по сечениям, нормали, простые примитивы."""
import numpy as np


class Mesh:
    def __init__(self, pos=None, uv=None, idx=None, nrm=None):
        self.pos = np.zeros((0, 3)) if pos is None else np.asarray(pos, dtype=np.float64)
        self.uv = np.zeros((0, 2)) if uv is None else np.asarray(uv, dtype=np.float64)
        self.idx = np.zeros((0, 3), dtype=np.int64) if idx is None else np.asarray(idx, dtype=np.int64).reshape(-1, 3)
        self.nrm = None if nrm is None else np.asarray(nrm, dtype=np.float64)

    @property
    def tris(self):
        return int(self.idx.shape[0])

    def append(self, other):
        base = self.pos.shape[0]
        self.pos = np.vstack([self.pos, other.pos])
        self.uv = np.vstack([self.uv, other.uv])
        self.idx = np.vstack([self.idx, other.idx + base])
        if self.nrm is not None and other.nrm is not None and self.nrm.shape[0] == base:
            self.nrm = np.vstack([self.nrm, other.nrm])
        else:
            self.nrm = None
        return self

    def transformed(self, mat3=None, offset=None):
        pos = self.pos.copy()
        nrm = None if self.nrm is None else self.nrm.copy()
        if mat3 is not None:
            pos = pos @ np.asarray(mat3).T
            if nrm is not None:
                inv_t = np.linalg.inv(np.asarray(mat3)).T
                nrm = nrm @ inv_t.T
                nrm /= np.linalg.norm(nrm, axis=1, keepdims=True) + 1e-12
        if offset is not None:
            pos = pos + np.asarray(offset)
        return Mesh(pos, self.uv.copy(), self.idx.copy(), nrm)

    def flip(self):
        self.idx = self.idx[:, [0, 2, 1]]
        if self.nrm is not None:
            self.nrm = -self.nrm
        return self


def face_normals(pos, idx):
    a, b, c = pos[idx[:, 0]], pos[idx[:, 1]], pos[idx[:, 2]]
    return np.cross(b - a, c - a)


def smooth_normals(mesh, weld=True, decimals=5):
    """Нормали вершин по площадям граней; одинаковые позиции (шов UV) сглаживаются вместе."""
    fn = face_normals(mesh.pos, mesh.idx)
    acc = np.zeros_like(mesh.pos)
    for k in range(3):
        np.add.at(acc, mesh.idx[:, k], fn)
    if weld:
        key = np.round(mesh.pos, decimals)
        _, inv = np.unique(key, axis=0, return_inverse=True)
        inv = inv.reshape(-1)
        summed = np.zeros((inv.max() + 1, 3))
        np.add.at(summed, inv, acc)
        acc = summed[inv]
    n = np.linalg.norm(acc, axis=1, keepdims=True)
    bad = n[:, 0] < 1e-12
    acc[bad] = [0.0, 1.0, 0.0]
    n[bad] = 1.0
    mesh.nrm = acc / n
    return mesh


def drop_degenerate(mesh, eps=1e-10):
    area = np.linalg.norm(face_normals(mesh.pos, mesh.idx), axis=1)
    mesh.idx = mesh.idx[area > eps]
    return mesh


def loft(rings, uvs, cap_start=None, cap_end=None, cap_uv_start=None, cap_uv_end=None):
    """rings: (R, P, 3) — кольца без дубликата шва; uvs: (R, P+1, 2) — со швом.

    cap_start / cap_end: точка-вершина для закрытия первого / последнего кольца веером.
    Обход граней такой, что при кольцах против часовой стрелки (если смотреть с конца лофта)
    нормали смотрят наружу. Направление потом проверяется и при нужде переворачивается.
    """
    R, P, _ = rings.shape
    ring_pos = np.concatenate([rings, rings[:, :1, :]], axis=1)  # P+1 точек со швом
    pos = ring_pos.reshape(-1, 3)
    uv = uvs.reshape(-1, 2)
    cols = P + 1
    ii, jj = np.meshgrid(np.arange(R - 1), np.arange(P), indexing="ij")
    a = (ii * cols + jj).reshape(-1)
    b = (ii * cols + jj + 1).reshape(-1)
    c = ((ii + 1) * cols + jj + 1).reshape(-1)
    d = ((ii + 1) * cols + jj).reshape(-1)
    idx = np.concatenate([np.stack([a, b, c], 1), np.stack([a, c, d], 1)])
    mesh = Mesh(pos, uv, idx)
    if cap_start is not None:
        t = mesh.pos.shape[0]
        mesh.pos = np.vstack([mesh.pos, [cap_start]])
        mesh.uv = np.vstack([mesh.uv, [cap_uv_start if cap_uv_start is not None else uv[0]]])
        j = np.arange(P)
        fan = np.stack([np.full(P, t), j + 1, j], 1)
        mesh.idx = np.vstack([mesh.idx, fan])
    if cap_end is not None:
        t = mesh.pos.shape[0]
        mesh.pos = np.vstack([mesh.pos, [cap_end]])
        mesh.uv = np.vstack([mesh.uv, [cap_uv_end if cap_uv_end is not None else uv[-1]]])
        j = np.arange(P) + (R - 1) * cols
        fan = np.stack([np.full(P, t), j, j + 1], 1)
        mesh.idx = np.vstack([mesh.idx, fan])
    return mesh


def orient_outward(mesh, center_fn):
    """Переворачивает обход, если большинство граней смотрит внутрь относительно center_fn(точки)."""
    fn = face_normals(mesh.pos, mesh.idx)
    cent = mesh.pos[mesh.idx].mean(axis=1)
    out = cent - center_fn(cent)
    score = np.sum(np.einsum("ij,ij->i", fn, out))
    if score < 0:
        mesh.idx = mesh.idx[:, [0, 2, 1]]
    return mesh


def uv_sphere(center, radius, seg=10, rings=7, uv=(0.5, 0.5), scale=(1, 1, 1)):
    th = np.linspace(0, np.pi, rings + 1)
    ph = np.linspace(0, 2 * np.pi, seg + 1)
    T, Ph = np.meshgrid(th, ph, indexing="ij")
    p = np.stack([np.sin(T) * np.cos(Ph), np.cos(T), np.sin(T) * np.sin(Ph)], -1)
    pos = (p * np.asarray(scale) * radius + np.asarray(center)).reshape(-1, 3)
    cols = seg + 1
    ii, jj = np.meshgrid(np.arange(rings), np.arange(seg), indexing="ij")
    a = (ii * cols + jj).reshape(-1)
    b = (ii * cols + jj + 1).reshape(-1)
    c = ((ii + 1) * cols + jj + 1).reshape(-1)
    d = ((ii + 1) * cols + jj).reshape(-1)
    idx = np.concatenate([np.stack([a, c, b], 1), np.stack([a, d, c], 1)])
    m = Mesh(pos, np.tile(np.asarray(uv, dtype=np.float64), (pos.shape[0], 1)), idx)
    drop_degenerate(m)
    orient_outward(m, lambda q: np.asarray(center))
    return m


def _frame(direction, hint):
    d = np.asarray(direction, dtype=np.float64)
    d = d / np.linalg.norm(d)
    h = np.asarray(hint, dtype=np.float64)
    s = np.cross(d, h)
    if np.linalg.norm(s) < 1e-6:
        s = np.cross(d, [0.0, 0.0, 1.0])
    s /= np.linalg.norm(s)
    u = np.cross(s, d)
    return d, s, u


def tooth(base, direction, back, length, radius, sides=6, bands=2, bend=0.45,
          uv_rect=(0.0, 0.0, 1.0, 1.0)):
    """Изогнутый конический клык. direction — куда растёт, back — куда загибается кончик."""
    d, s, u = _frame(direction, back)
    back = np.asarray(back, dtype=np.float64)
    back = back - d * np.dot(back, d)
    nb = np.linalg.norm(back)
    back = back / nb if nb > 1e-9 else u
    rings = []
    ts = np.linspace(0.0, 0.9, bands + 1)
    ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)
    for t in ts:
        c = np.asarray(base) + d * (length * t) + back * (bend * length * t * t)
        r = radius * (1.0 - t) ** 0.9
        # касательная к изогнутой оси
        tan = d * length + back * (2 * bend * length * t)
        tan /= np.linalg.norm(tan)
        _, s2, u2 = _frame(tan, s)
        ring = c + r * (np.outer(np.cos(ang), s2) + np.outer(np.sin(ang), u2))
        rings.append(ring)
    rings = np.asarray(rings)
    tip = np.asarray(base) + d * length + back * (bend * length)
    x0, y0, x1, y1 = uv_rect
    R = rings.shape[0]
    us = np.linspace(x0, x1, sides + 1)
    vs = np.linspace(y1, y0 + (y1 - y0) * 0.1, R)
    uvs = np.stack(np.meshgrid(vs, us, indexing="ij")[::-1], -1)
    m = loft(rings, uvs, cap_end=tip, cap_uv_end=(0.5 * (x0 + x1), y0))
    drop_degenerate(m)
    axis_pts = lambda q: np.asarray(base) + np.outer(np.clip(((q - np.asarray(base)) @ d) / length, 0, 1), d) * length
    orient_outward(m, axis_pts)
    return m
