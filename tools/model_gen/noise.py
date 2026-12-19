"""Векторизованный шум Перлина (3D) на numpy для процедурных моделей и текстур."""
import numpy as np

_GRAD = np.array([
    [1, 1, 0], [-1, 1, 0], [1, -1, 0], [-1, -1, 0],
    [1, 0, 1], [-1, 0, 1], [1, 0, -1], [-1, 0, -1],
    [0, 1, 1], [0, -1, 1], [0, 1, -1], [0, -1, -1],
], dtype=np.float64)


def _fade(t):
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


class Perlin:
    def __init__(self, seed=0):
        rng = np.random.default_rng(seed)
        p = rng.permutation(256)
        self.perm = np.concatenate([p, p]).astype(np.int64)

    def noise(self, x, y, z):
        """Значения примерно в [-1, 1]."""
        x = np.asarray(x, dtype=np.float64)
        y = np.asarray(y, dtype=np.float64)
        z = np.asarray(z, dtype=np.float64)
        xi0 = np.floor(x).astype(np.int64)
        yi0 = np.floor(y).astype(np.int64)
        zi0 = np.floor(z).astype(np.int64)
        xf, yf, zf = x - xi0, y - yi0, z - zi0
        xi, yi, zi = xi0 & 255, yi0 & 255, zi0 & 255
        u, v, w = _fade(xf), _fade(yf), _fade(zf)
        p = self.perm

        def grad(ix, iy, iz, dx, dy, dz):
            h = p[p[p[ix] + iy] + iz] % 12
            g = _GRAD[h]
            return g[..., 0] * dx + g[..., 1] * dy + g[..., 2] * dz

        n000 = grad(xi, yi, zi, xf, yf, zf)
        n100 = grad(xi + 1, yi, zi, xf - 1, yf, zf)
        n010 = grad(xi, yi + 1, zi, xf, yf - 1, zf)
        n110 = grad(xi + 1, yi + 1, zi, xf - 1, yf - 1, zf)
        n001 = grad(xi, yi, zi + 1, xf, yf, zf - 1)
        n101 = grad(xi + 1, yi, zi + 1, xf - 1, yf, zf - 1)
        n011 = grad(xi, yi + 1, zi + 1, xf, yf - 1, zf - 1)
        n111 = grad(xi + 1, yi + 1, zi + 1, xf - 1, yf - 1, zf - 1)
        x00 = n000 + u * (n100 - n000)
        x10 = n010 + u * (n110 - n010)
        x01 = n001 + u * (n101 - n001)
        x11 = n011 + u * (n111 - n011)
        y0 = x00 + v * (x10 - x00)
        y1 = x01 + v * (x11 - x01)
        return y0 + w * (y1 - y0)

    def fbm(self, x, y, z, octaves=4, lacunarity=2.0, gain=0.5):
        total = 0.0
        amp = 1.0
        freq = 1.0
        norm = 0.0
        for i in range(octaves):
            # сдвиг каждой октавы, чтобы не было повторяющихся узлов решётки
            o = 17.31 * i
            total = total + amp * self.noise(x * freq + o, y * freq - o, z * freq + 0.5 * o)
            norm += amp
            amp *= gain
            freq *= lacunarity
        return total / norm

    def ridged(self, x, y, z, octaves=3):
        """Гребневый шум в [0, 1]: тонкие складки и шрамы."""
        total = 0.0
        amp = 1.0
        freq = 1.0
        norm = 0.0
        for i in range(octaves):
            o = 31.7 * i
            n = 1.0 - np.abs(self.noise(x * freq + o, y * freq + o, z * freq - o))
            total = total + amp * n * n
            norm += amp
            amp *= 0.5
            freq *= 2.0
        return total / norm


def smoothstep(e0, e1, x):
    t = np.clip((np.asarray(x, dtype=np.float64) - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)
