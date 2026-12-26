"""Сетка окружения: вершины, нормали, развёртка, цвет вершин и слоты. Метры, оси Blender."""
import numpy as np


class Geo:
    def __init__(self):
        self.parts = {}  # слот -> список (v, n, uv, color, t)

    def add(self, slot, v, t, uv, n=None, color=None):
        v, t, uv = np.asarray(v, float), np.asarray(t, int), np.asarray(uv, float)
        if n is None:
            n = np.zeros_like(v)
            face = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
            for k in range(3):
                np.add.at(n, t[:, k], face)
        n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-9)
        color = np.ones((len(v), 4)) if color is None else np.asarray(color, float)
        self.parts.setdefault(slot, []).append((v, n, uv, color, t))

    def quad(self, slot, p, uv=None, size=1.0):
        """Плоская пластина по четырём углам против часовой; развёртка в метрах / size."""
        p = np.asarray(p, float)
        if uv is None:
            a = p[1] - p[0]
            la = np.linalg.norm(a)
            a = a / la
            n = np.cross(a, p[3] - p[0])
            b = np.cross(n / np.linalg.norm(n), a)
            q = p if abs(b[2]) > .3 or abs(a[2]) > .3 else p
            uv = np.stack([(q @ a), (q @ b)], 1) / size
        self.add(slot, p, [[0, 1, 2], [0, 2, 3]], uv)

    def box(self, slot, lo, hi, size=1.0, skip=()):
        (x0, y0, z0), (x1, y1, z1) = lo, hi
        faces = {"-y": [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)], "+y": [(x1, y1, z0), (x0, y1, z0), (x0, y1, z1), (x1, y1, z1)],
                 "-x": [(x0, y1, z0), (x0, y0, z0), (x0, y0, z1), (x0, y1, z1)], "+x": [(x1, y0, z0), (x1, y1, z0), (x1, y1, z1), (x1, y0, z1)],
                 "+z": [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)], "-z": [(x0, y1, z0), (x1, y1, z0), (x1, y0, z0), (x0, y0, z0)]}
        for k, p in faces.items():
            if k not in skip:
                self.quad(slot, p, size=size)

    def merged(self):
        out = {}
        for slot, items in self.parts.items():
            o = np.cumsum([0] + [len(i[0]) for i in items])
            out[slot] = tuple(np.concatenate([i[k] for i in items]) for k in range(4)) + (np.concatenate([i[4] + b for i, b in zip(items, o)]),)
        return out

    def triangles(self):
        return sum(len(i[4]) for p in self.parts.values() for i in p)
