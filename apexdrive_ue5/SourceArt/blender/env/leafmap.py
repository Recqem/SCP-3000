"""Атлас осенних листьев из скана Poly Haven (CC0, island_tree_01): восемь листьев в четырёх окрасках.

python leafmap.py <leaves_diff> <leaves_nor_gl> <папка>  ->  T_Leaves_C/N.png и leaves.json с контурами.
"""
import json
import os
import sys

import numpy as np
from PIL import Image
from scipy import ndimage

W, H, PAD = 512, 1024, 24
# оттенки: жёлтый, оранжевый, красно-бурый, зелёный с желтизной; второй цвет — у прожилок и краёв
TINTS = [((.86, .60, .09), (.56, .42, .06)), ((.82, .34, .045), (.66, .46, .08)), ((.52, .13, .045), (.62, .28, .07)), ((.42, .44, .07), (.60, .52, .10))]


def main(diff, normal, out):
    c = np.asarray(Image.open(diff).convert("RGB"), float) / 255
    n = np.asarray(Image.open(normal).convert("RGB"), float) / 255
    mask = ndimage.binary_opening(c.max(2) > .10, iterations=3)
    label, count = ndimage.label(mask)
    size = ndimage.sum(mask, label, range(1, count + 1))
    boxes = ndimage.find_objects(label)
    pick = [i for i in np.argsort(-size)[:8]]
    color, nor = np.zeros((4 * H, 8 * W, 3)), np.full((4 * H, 8 * W, 3), (.5, .5, 1.))
    shapes = []
    for k, i in enumerate(pick):
        ys, xs = boxes[i]
        m = label[ys, xs] == i + 1
        # черешок узкий: контур меряем по телу листа
        scale = min((W - 2 * PAD) / m.shape[1], (H - 2 * PAD) / m.shape[0])
        size_px = (max(1, int(m.shape[1] * scale)), max(1, int(m.shape[0] * scale)))
        fit = lambda a: np.asarray(Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8)).resize(size_px, Image.LANCZOS), float) / 255
        mm = fit(m.astype(float)) > .5
        leaf, bump = fit(c[ys, xs]), fit(n[ys, xs])
        near = ndimage.distance_transform_edt(~mm, return_indices=True)[1]
        leaf, bump = leaf[near[0], near[1]], bump[near[0], near[1]]
        lum = leaf @ (.3, .59, .11)
        lum = np.clip(lum / np.median(lum[mm]), .35, 1.9)
        soft = ndimage.gaussian_filter(lum, 30)
        edge = np.clip(1 - ndimage.distance_transform_edt(mm) / (.16 * size_px[0]), 0, 1)
        x0, y0 = k * W + (W - size_px[0]) // 2, (H - size_px[1]) // 2
        for t, (a, b) in enumerate(TINTS):
            mix = np.clip(edge * .55 + (soft - .9) * 1.2, 0, 1)[..., None]
            tile = (np.array(a) * (1 - mix) + np.array(b) * mix) * lum[..., None]
            canvas = np.zeros((H, W, 3)) + np.array(a) * .8
            canvas[y0:y0 + size_px[1], x0 - k * W:x0 - k * W + size_px[0]] = tile
            color[t * H:(t + 1) * H, k * W:(k + 1) * W] = canvas
            nor[t * H + y0:t * H + y0 + size_px[1], x0:x0 + size_px[0]] = bump
        rows = []
        for f in (.10, .32, .56, .78):  # полуширина листа снизу вверх
            row = np.flatnonzero(mm[int((1 - f) * (size_px[1] - 1))])
            rows.append([(x0 - k * W + row[0]) / W, (x0 - k * W + row[-1]) / W, (y0 + (1 - f) * size_px[1]) / H] if len(row) else None)
        ends = [np.flatnonzero(mm[j]).mean() if mm[j].any() else size_px[0] / 2 for j in (3, size_px[1] - 4)]
        shapes.append(dict(rows=rows, tip=[(x0 - k * W + ends[0]) / W, y0 / H], base=[(x0 - k * W + ends[1]) / W, (y0 + size_px[1]) / H]))
    srgb = np.clip(color, 0, 1) ** (1 / 2.2)
    nor[..., 1] = 1 - nor[..., 1]  # OpenGL -> DirectX
    for name, a in (("C", srgb), ("N", nor)):
        Image.fromarray((a * 255 + .5).astype(np.uint8)).resize((4096, 4096), Image.LANCZOS).save(os.path.join(out, f"T_Leaves_{name}.png"))
    with open(os.path.join(out, "leaves.json"), "w") as f:
        json.dump(shapes, f)


main(*sys.argv[1:4])
