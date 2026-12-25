"""T_RoadMask: трещины, заплаты и шум на бесшовном квадрате 12 x 12 м. masks.py <папка> [размер]"""
import os
import sys

import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter
from scipy.spatial import cKDTree

out, N = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 2048
rng = np.random.default_rng(12)


def noise(octaves):
    a = np.zeros((N, N))
    for sigma, k in octaves:
        g = gaussian_filter(rng.standard_normal((N, N)), sigma * N, mode="wrap")
        a += g / g.std() * k
    r = np.argsort(np.argsort(a.ravel())).reshape(N, N) / N ** 2  # ровная гистограмма: пороги в шейдере легко выбирать
    return r


y, x = np.mgrid[0:N, 0:N] / N
wx, wy = (noise(((.03, 1), (.008, .4), (.002, .12))) - .5 for _ in range(2))


def cracks(cells, width, warp):
    p = rng.random((cells, 2))
    t = np.concatenate([p + (i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)])
    q = np.stack([x + wx * warp, y + wy * warp], -1).reshape(-1, 2)
    d, _ = cKDTree(t).query(q, k=2, workers=4)
    e = (d[:, 1] - d[:, 0]).reshape(N, N) * 12  # метры до границы ячеек
    return np.clip(1 - e / width, 0, 1)


where, fine = noise(((.06, 1), (.02, .4))), noise(((.05, 1), (.015, .5)))
wide = .006 + .010 * noise(((.01, 1),))
crack = cracks(14, wide * .55, .16) * np.clip((where - .52) * 7, 0, 1)                         # длинные трещины
crack = np.maximum(crack, cracks(420, wide * .6, .035) * np.clip((fine - .83) * 14, 0, 1))  # «крокодиловая кожа»
im = Image.new("L", (N, N))
d = ImageDraw.Draw(im)
for cx, cy, w, h in ((.23, .30, .045, .030), (.71, .62, .028, .085), (.52, .91, .060, .022), (.88, .15, .024, .034)):
    d.rectangle([(cx - w) * N, (cy - h) * N, (cx + w) * N, (cy + h) * N], fill=255)
ragged = np.asarray(im)[(np.arange(N)[:, None] + (wy * 14).astype(int)) % N, (np.arange(N)[None] + (wx * 14).astype(int)) % N] / 255.
patch = gaussian_filter(ragged, .8, mode="wrap")
seam = np.clip(1 - np.abs(gaussian_filter(ragged, 3.0, mode="wrap") - .5) * 3.2, 0, 1)   # битум по шву
crack = np.maximum(crack * (1 - patch), seam * .75)
soft = noise(((.055, 1), (.02, .55), (.007, .28), (.0022, .12)))
Image.fromarray((np.stack([crack, patch, soft], -1) * 255).astype(np.uint8)).save(os.path.join(out, "T_RoadMask_C.png"))
height = -gaussian_filter(crack, .8, mode="wrap") * .010 + patch * .004 + soft * .010      # метры
gy, gx = (np.roll(height, -1, a) - np.roll(height, 1, a) for a in (0, 1))
k = N / 24
n = np.stack([-gx * k, -gy * k, np.ones_like(gx)], -1)  # DirectX: зелёный вниз по картинке
n /= np.linalg.norm(n, axis=2, keepdims=True)
Image.fromarray(((n * .5 + .5) * 255).round().astype(np.uint8)).save(os.path.join(out, "T_RoadMask_N.png"))
