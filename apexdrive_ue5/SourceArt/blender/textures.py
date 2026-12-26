"""Тайловые PBR-текстуры, целиком вычисленные: python textures.py <папка> [размер=4096]

T_<имя>_N.png — нормаль (DirectX, зелёный вниз), T_<имя>_ORM.png — затенение, шероховатость, металл, T_<имя>_C.png — цвет, где он нужен.
"""
import os
import sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, zoom
from scipy.spatial import cKDTree


def save(path, a):
    Image.fromarray((np.clip(a, 0, 1) * 255 + .5).astype(np.uint8)).save(path, compress_level=6)


def normal(h, strength):
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * strength
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * strength
    l = np.sqrt(gx * gx + gy * gy + 1)
    return np.dstack([.5 - .5 * gx / l, .5 - .5 * gy / l, .5 + .5 / l])


def cells(n, count, seed, work=2048):
    """Бесшовный рисунок Вороного: расстояние до границы ячейки."""
    p = np.random.default_rng(seed).random((count, 2))
    g = (np.arange(work) + .5) / work
    d, _ = cKDTree(p, boxsize=1).query(np.column_stack([np.repeat(g, work), np.tile(g, work)]), 2)
    e = ((d[:, 1] - d[:, 0]) * np.sqrt(count)).reshape(work, work)
    k = n // work
    return e if k <= 1 else gaussian_filter(np.kron(e, np.ones((k, k))), k * .6, mode="wrap")


def noise(n, scales, seed):
    r = np.random.default_rng(seed)
    out = np.zeros((n, n))
    for s, a in scales:
        f = gaussian_filter(r.standard_normal((min(n, 2048),) * 2), s * min(n, 2048) / 2048, mode="wrap")
        f = f / f.std() * a
        out += f if n <= 2048 else np.kron(f, np.ones((n // 2048,) * 2))
    return out


def make(job):
    name, folder, n = job
    base = os.path.join(folder, "T_" + name)
    if name == "Leather":        # 0,5 м на плитку
        e = np.minimum(cells(n, 52000, 1), 1)
        h = np.clip(e * 2.2, 0, 1) ** .6 + noise(n, [(30, .10), (2, .05)], 2)
        ao, rough = .75 + .25 * np.clip(e * 2, 0, 1), .50 + .10 * (1 - np.clip(e * 2, 0, 1)) + noise(n, [(60, .03)], 3)
        save(base + "_N.png", normal(h, 1.6)); save(base + "_ORM.png", np.dstack([ao, rough, np.zeros_like(ao)]))
    elif name == "Carbon":       # саржа 2/2, 64 нити на плитку
        k = 64
        y, x = np.mgrid[0:n, 0:n] * (k / n)
        ix, iy, fx, fy = np.floor(x), np.floor(y), x % 1, y % 1
        warp = ((ix + iy) % 4) < 2
        fib = np.where(warp, np.sin(fx * np.pi), np.sin(fy * np.pi))
        strand = .5 + .5 * np.sin(np.where(warp, fx, fy) * 2 * np.pi * 12)
        run = np.where(warp, (y + ix) % 4, (x + iy + 2) % 4) / 2
        arch = np.sin(np.clip(run, 0, 1) * np.pi) ** .5
        h = fib * .7 + strand * .05 + arch * .4
        shade = np.where(warp, .030, .014) * (.7 + .3 * fib) + .004 * strand
        save(base + "_C.png", np.dstack([shade ** (1 / 2.2)] * 3)); save(base + "_N.png", normal(h, n / k / 14))
        save(base + "_ORM.png", np.dstack([.7 + .3 * fib, .32 + .08 * strand, np.zeros_like(fib)]))
    elif name == "Brushed":
        r = np.random.default_rng(5)
        line = gaussian_filter(r.standard_normal((n, n)), (.6, n / 22), mode="wrap")
        line /= line.std()
        save(base + "_N.png", normal(line, .10)); save(base + "_ORM.png", np.dstack([np.ones((n, n)), .30 + .05 * line, np.ones((n, n))]))
    elif name == "Suede":
        h = noise(n, [(1.2, .5), (5, .5), (40, .4)], 7)
        save(base + "_N.png", normal(h, .9)); save(base + "_ORM.png", np.dstack([np.clip(.85 + .08 * h, 0, 1), np.clip(.92 + .03 * h, 0, 1), np.zeros((n, n))]))
    elif name == "Grain":        # пластик и резина
        e = np.clip(cells(n, 90000, 9), 0, 1)
        save(base + "_N.png", normal(e ** .5, 1.0)); save(base + "_ORM.png", np.dstack([.85 + .15 * e, .72 + .1 * (1 - e), np.zeros_like(e)]))
    elif name == "Flakes":       # металлик: наклон каждой чешуйки
        r = np.random.default_rng(11)
        g = r.normal(0, .16, (n // 2, n // 2, 2)).repeat(2, 0).repeat(2, 1)
        l = np.sqrt((g ** 2).sum(2) + 1)
        save(base + "_N.png", np.dstack([.5 + .5 * g[..., 0] / l, .5 + .5 * g[..., 1] / l, .5 + .5 / l]))
    return name


if __name__ == "__main__":
    out, size = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 4096
    os.makedirs(out, exist_ok=True)
    with ProcessPoolExecutor(3) as ex:
        print(*ex.map(make, [(k, out, size) for k in ("Leather", "Grain", "Carbon", "Brushed", "Suede", "Flakes")]))
