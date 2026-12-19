#!/usr/bin/env python3
"""SCP-3000: процедурные модели в .glb — голова, сегмент тела, виток для каньона.

Запуск из корня репозитория:
    python3 tools/model_gen/scp3000_models.py            # все модели
    python3 tools/model_gen/scp3000_models.py head       # только голова
    python3 tools/model_gen/scp3000_models.py --preview  # + PNG-превью в docs/previews/

Единицы — метры. Ось +Y — вверх, морда смотрит в +Z (в Godot это «перед» модели, Vector3.MODEL_FRONT).
Дизайн свой, по описанию из статьи SCP-3000: гигантская мурена, голова около 2,5 м,
тело до 10 м в диаметре (CC BY-SA 3.0, A Random Day, djkaktus, Joreth).
"""
import os
import sys

import numpy as np
from scipy.interpolate import PchipInterpolator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from glb import GlbBuilder, quat_axis_angle  # noqa: E402
from meshkit import Mesh, drop_degenerate, face_normals, loft, smooth_normals, tooth, uv_sphere  # noqa: E402
from noise import Perlin, smoothstep  # noqa: E402

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
OUT_DIR = os.path.join(ROOT, "assets", "models", "creature")
PREVIEW_DIR = os.path.join(ROOT, "docs", "previews")

PN = Perlin(3000)
PN2 = Perlin(909)
PN3 = Perlin(151)

# ---------------------------------------------------------------- палитра (sRGB 0..1): болотно-зелёная кожа, как у зелёных мурен
SKIN_BACK = np.array([0.15, 0.19, 0.10])
SKIN_SIDE = np.array([0.27, 0.32, 0.17])
BELLY = np.array([0.47, 0.49, 0.31])
BLOTCH = np.array([0.07, 0.09, 0.05])
MOUTH = np.array([0.25, 0.11, 0.13])
THROAT = np.array([0.05, 0.02, 0.03])
GUM = np.array([0.31, 0.23, 0.23])
SCAR = np.array([0.58, 0.60, 0.46])
EYE_RING = np.array([0.70, 0.72, 0.58])
GILL = np.array([0.04, 0.03, 0.03])
OOZE = np.array([0.14, 0.15, 0.13])
TOOTH_TIP = np.array([0.85, 0.83, 0.76])
TOOTH_BASE = np.array([0.55, 0.50, 0.40])
SEDIMENT = np.array([0.34, 0.30, 0.23])
MAT_WHITE = np.array([0.92, 0.92, 0.87])


def mix(a, b, t):
    t = np.asarray(t)[..., None]
    return a * (1.0 - t) + b * t


def pchip(zs, vs):
    zs = np.asarray(zs, dtype=np.float64)
    vs = np.asarray(vs, dtype=np.float64)
    o = np.argsort(zs)
    return PchipInterpolator(zs[o], vs[o], extrapolate=True)


def warp_theta(n, k=4, a=0.5):
    """Углы кольца, сгущённые в k направлениях (верх, низ, бока) — там резкие изгибы."""
    t = np.arange(n) / n
    return 2 * np.pi * (t - a * np.sin(2 * np.pi * k * t) / (2 * np.pi * k))


def ring_normal2d(fn, z, th, eps=1e-4):
    x1, y1 = fn(z, th + eps)
    x0, y0 = fn(z, th - eps)
    nx, ny = -(y1 - y0), (x1 - x0)
    ln = np.sqrt(nx * nx + ny * ny) + 1e-12
    return nx / ln, ny / ln


def superellipse_half(w, h, c, s, n):
    ac, as_ = np.abs(c), np.abs(s)
    return w * np.sign(s) * as_ ** (2.0 / n), h * ac ** (2.0 / n)


# ====================================================================== ГОЛОВА
# Профили головы по оси z: от кончика морды (z=3.0) к шее (z=-1.4). Ширина у шеи ~2.2 м,
# высота ~2.6 м — «около 2,5 м в диаметре», как в статье.
HZ = [3.00, 2.85, 2.60, 2.30, 1.95, 1.60, 1.20, 0.80, 0.40, 0.00, -0.50, -1.00, -1.40]
fT = pchip(HZ, [0.10, 0.24, 0.36, 0.50, 0.70, 0.92, 1.15, 1.32, 1.42, 1.46, 1.44, 1.39, 1.34])  # верх над губой
fW = pchip(HZ, [0.10, 0.22, 0.33, 0.44, 0.54, 0.65, 0.79, 0.93, 1.02, 1.06, 1.08, 1.08, 1.06])  # полуширина
fB = pchip(HZ, [0.06, 0.08, 0.10, 0.10, 0.10, 0.10, 0.10, 0.12, 0.25, 0.60, 1.00, 1.18, 1.22])  # низ под губой
fV = pchip(HZ, [0.04, 0.08, 0.14, 0.18, 0.22, 0.25, 0.27, 0.28, 0.25, 0.10, 0.00, 0.00, 0.00])  # свод нёба
Z_TIP, Z_BACK = 3.0, -1.4
Z_HINGE = 0.35
JAW_OPEN = 0.30  # рад, ~17°: пасть приоткрыта в позе по умолчанию

# нижняя челюсть
JZ = [2.92, 2.75, 2.45, 2.10, 1.70, 1.30, 0.90, 0.55, 0.25]
fJD = pchip(JZ, [0.09, 0.18, 0.29, 0.40, 0.50, 0.57, 0.61, 0.61, 0.55])  # глубина челюсти
fJF = pchip(JZ, [0.02, 0.05, 0.08, 0.10, 0.12, 0.13, 0.13, 0.12, 0.10])  # жёлоб дна пасти
JZ_TIP, JZ_BACK = 2.92, 0.25


def yc(z):
    """Высота линии губ: к углу пасти опускается — «недовольный» изгиб."""
    return -0.10 * smoothstep(1.2, 0.25, z)


def mouth_factor(z):
    return smoothstep(0.0, 0.55, z)


def upper_ring(z, th):
    T, W, B, Vt, y0, m = fT(z), fW(z), fB(z), fV(z), yc(z), mouth_factor(z)
    c, s = np.cos(th), np.sin(th)
    xt, yt = superellipse_half(W, T, c, s, 2.5)
    n_bot = 2.2 + 1.8 * m
    xb, yb = superellipse_half(W, B, c, s, n_bot)
    top = c >= 0
    x = np.where(top, xt, xb)
    y = np.where(top, y0 + yt, y0 - yb + Vt * np.abs(c) ** 4)
    # кожистый гребень, из которого дальше по телу вырастает спинной плавник
    thw = np.angle(np.exp(1j * th))
    y = y + 0.30 * smoothstep(-0.15, -1.4, z) * np.exp(-(thw / 0.09) ** 2)
    return x, y


def jaw_ring(z, th):
    Wj, D, F, y0 = 0.90 * fW(z), fJD(z), fJF(z), yc(z)
    c, s = np.cos(th), np.sin(th)
    xt, yt = superellipse_half(Wj, 0.03, c, s, 4.0)
    xb, yb = superellipse_half(Wj, D, c, s, 2.2)
    top = c >= 0
    x = np.where(top, xt, xb)
    y = np.where(top, y0 + yt - F * np.abs(c) ** 4, y0 - yb)
    y = y + 0.07 * smoothstep(2.45, 2.92, z)
    return x, y


def eye_center(side):
    z = 1.80
    y = yc(z) + 0.40
    T, W = fT(z), fW(z)
    c = ((y - yc(z)) / T) ** (2.5 / 2.0)
    s = np.sqrt(max(0.0, 1.0 - c * c))
    x = W * s ** (2.0 / 2.5)
    return np.array([side * (x - 0.09), y, z])


EYE_R = 0.12


def gill_center(side):
    z = -0.55
    return np.array([side * fW(z) * 0.96, yc(z) - 0.30, z])


def head_detail(p, upper=True):
    """Смещение поверхности по нормали (м) и маска впадин для текстуры."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    disp = 0.012 * PN.fbm(x * 3.1, y * 3.1, z * 3.1, octaves=3)
    # складки у угла пасти и на горле
    fold_mask = smoothstep(0.95, 0.35, z) * smoothstep(-1.45, -0.9, z) * smoothstep(yc(z) + 0.55, yc(z) + 0.05, y)
    r = PN2.ridged(x * 1.4, y * 1.1 + 0.3 * z, z * 7.0, octaves=2)
    disp += 0.045 * (r - 0.5) * fold_mask
    cavity = (1.0 - r) * fold_mask
    # морщины на подбородке и вдоль губ
    lipw = np.exp(-((y - yc(z)) / 0.07) ** 2) * mouth_factor(z)
    r2 = PN3.ridged(x * 2.0, y * 6.0, z * 2.5, octaves=2)
    disp += 0.012 * (r2 - 0.5) * lipw
    if upper:
        for side in (1.0, -1.0):
            ec = eye_center(side)
            d = np.linalg.norm(p - ec, axis=1)
            disp += 0.10 * np.exp(-((d - 0.21) / 0.07) ** 2) * (0.35 + 0.65 * smoothstep(ec[1] - 0.1, ec[1] + 0.15, y))
            disp += -0.03 * np.exp(-(d / 0.13) ** 2)
            gc = gill_center(side)
            q = (p - gc) * np.array([1.0, 0.6, 1.4])
            disp += -0.06 * np.exp(-(np.linalg.norm(q, axis=1) / 0.10) ** 2)
        # жевательные мышцы за глазами
        disp += 0.08 * np.exp(-((z - 0.75) / 0.45) ** 2) * np.exp(-((y - (yc(z) + 0.55)) / 0.35) ** 2)
        # губа — небольшой валик
        disp += 0.02 * np.exp(-((y - yc(z)) / 0.05) ** 2) * mouth_factor(z)
    return disp, cavity


def z_of_s_upper(s):
    return Z_TIP - (Z_TIP - Z_BACK) * np.clip(s, 0, 1) ** 1.3


def z_of_s_jaw(s):
    return JZ_TIP - (JZ_TIP - JZ_BACK) * np.clip(s, 0, 1) ** 1.2


# ---------------------------------------------------------------- UV-атлас головы
# (x0, y0, x1, y1) в долях текстуры, v=0 — верх картинки
UV_UPPER = (0.004, 0.004, 0.596, 0.996)
UV_JAW = (0.614, 0.004, 0.986, 0.616)
UV_TEETH = (0.614, 0.644, 0.786, 0.986)
UV_DARK = (0.814, 0.644, 0.986, 0.796)
UV_SKIN = (0.814, 0.824, 0.986, 0.986)


def rect_uv(rect, u, v):
    x0, y0, x1, y1 = rect
    return np.stack([x0 + (x1 - x0) * u, y0 + (y1 - y0) * v], -1)


def rect_center(rect):
    return (0.5 * (rect[0] + rect[2]), 0.5 * (rect[1] + rect[3]))


def build_surface(ring_fn, z_of_s, ns, nthe, uv_rect, upper):
    s = np.linspace(0.0, 1.0, ns)
    th = warp_theta(nthe)
    S, TH = np.meshgrid(s, th, indexing="ij")
    Z = z_of_s(S)
    x, y = ring_fn(Z, TH)
    nx, ny = ring_normal2d(ring_fn, Z, TH)
    p = np.stack([x, y, Z], -1).reshape(-1, 3)
    disp, _ = head_detail(p, upper=upper)
    disp = disp.reshape(x.shape)
    rings = np.stack([x + nx * disp, y + ny * disp, Z], -1)
    th_seam = np.concatenate([th, [2 * np.pi]])
    S2, TH2 = np.meshgrid(s, th_seam, indexing="ij")
    uvs = rect_uv(uv_rect, TH2 / (2 * np.pi), S2)
    return rings, uvs


def build_head():
    # --- череп и верхняя челюсть
    rings, uvs = build_surface(upper_ring, z_of_s_upper, 30, 48, UV_UPPER, upper=True)
    tip = np.array([0.0, yc(Z_TIP) + 0.02, Z_TIP + 0.05])
    back = np.array([0.0, rings[-1, :, 1].mean(), Z_BACK - 0.02])
    skull = loft(rings, uvs, cap_start=tip, cap_end=back,
                 cap_uv_start=(UV_UPPER[0] + 0.01, UV_UPPER[1]),
                 cap_uv_end=(UV_UPPER[0] + 0.01, UV_UPPER[3]))
    drop_degenerate(skull)
    _orient_head(skull, lambda q: np.stack([np.zeros(len(q)), yc(q[:, 2]) + 0.5 * (fT(q[:, 2]) - fB(q[:, 2])), q[:, 2]], 1))

    rnd = np.random.default_rng(3000)

    def jitter_dir(d, amount=0.15):
        return np.asarray(d, dtype=np.float64) + rnd.uniform(-amount, amount, 3)

    teeth_upper = Mesh()
    # зубы по краю верхней губы — в самой нижней точке валика; разные, кривые, редкие сзади
    for side in (1.0, -1.0):
        for z in np.linspace(2.84, 0.78, 14) + rnd.uniform(-0.03, 0.03, 14):
            ths = np.linspace(np.pi / 2 + 0.02, np.pi / 2 + 0.9, 60) if side > 0 else np.linspace(3 * np.pi / 2 - 0.9, 3 * np.pi / 2 - 0.02, 60)
            xs, ys = upper_ring(np.full_like(ths, z), ths)
            k = int(np.argmin(ys))
            base = np.array([xs[k] - side * 0.015, ys[k] + 0.02, z])
            ln = (0.07 + 0.12 * smoothstep(1.0, 2.8, z)) * rnd.uniform(0.7, 1.3)
            teeth_upper.append(tooth(base, jitter_dir((-0.18 * side, -1.0, -0.22)), (0, 0, -1), ln, 0.2 * ln,
                                     sides=4, bend=rnd.uniform(0.3, 0.6), uv_rect=UV_TEETH))
    # длинные клыки на нёбе — у мурен они растут по средней линии
    for z, ln in ((2.58, 0.30), (2.28, 0.24), (1.98, 0.18)):
        base = np.array([0.0, yc(z) - fB(z) + fV(z) + 0.02, z])
        teeth_upper.append(tooth(base, jitter_dir((0.0, -1.0, -0.35), 0.08), (0, 0, -1), ln, 0.19 * ln,
                                 sides=5, uv_rect=UV_TEETH))
    # вторая, глоточная челюсть: короткие зубы в глубине пасти
    for xg in (-0.22, -0.08, 0.08, 0.22):
        z = 0.42
        base = np.array([xg, yc(z) - fB(z) + fV(z) * 0.9 + 0.02, z])
        teeth_upper.append(tooth(base, jitter_dir((0.0, -1.0, 0.45), 0.1), (0, 0, 1), 0.09, 0.025,
                                 sides=4, uv_rect=UV_TEETH))
    skull.append(teeth_upper)

    # трубчатые ноздри на кончике морды
    for side in (1.0, -1.0):
        skull.append(_nostril(np.array([side * 0.07, yc(2.9) + 0.085, 2.9]),
                              np.array([side * 0.2, 0.75, 0.65]), 0.075, 0.03))
    smooth_normals(skull)

    # --- нижняя челюсть (в координатах головы, закрытая)
    jr, juv = build_surface(jaw_ring, z_of_s_jaw, 22, 30, UV_JAW, upper=False)
    jtip = np.array([0.0, yc(JZ_TIP) - 0.03, JZ_TIP + 0.04])
    jback = np.array([0.0, jr[-1, :, 1].mean(), JZ_BACK - 0.02])
    jaw = loft(jr, juv, cap_start=jtip, cap_end=jback,
               cap_uv_start=(rect_center(UV_JAW)[0], UV_JAW[1]),
               cap_uv_end=(rect_center(UV_JAW)[0], UV_JAW[3]))
    drop_degenerate(jaw)
    _orient_head(jaw, lambda q: np.stack([np.zeros(len(q)), yc(q[:, 2]) - 0.5 * fJD(q[:, 2]), q[:, 2]], 1))
    teeth_lower = Mesh()
    for side in (1.0, -1.0):
        for z in np.linspace(2.64, 0.82, 12) + rnd.uniform(-0.03, 0.03, 12):
            th = np.pi / 2 - 0.22 if side > 0 else 3 * np.pi / 2 + 0.22
            xs, ys = jaw_ring(np.array([z]), np.array([th]))
            base = np.array([xs[0], ys[0] - 0.02, z])
            ln = (0.065 + 0.11 * smoothstep(1.0, 2.8, z)) * rnd.uniform(0.7, 1.3)
            teeth_lower.append(tooth(base, jitter_dir((-0.2 * side, 1.0, -0.15)), (0, 0, -1), ln, 0.2 * ln,
                                     sides=4, bend=rnd.uniform(0.3, 0.6), uv_rect=UV_TEETH))
        # длинный передний клык нижней челюсти
        z = 2.80
        th = np.pi / 2 - 0.35 if side > 0 else 3 * np.pi / 2 + 0.35
        xs, ys = jaw_ring(np.array([z]), np.array([th]))
        teeth_lower.append(tooth(np.array([xs[0], ys[0] - 0.02, z]), jitter_dir((-0.1 * side, 1.0, -0.05), 0.05),
                                 (0, 0, -1), 0.25, 0.045, sides=5, bend=0.35, uv_rect=UV_TEETH))
    for xg in (-0.18, 0.0, 0.18):
        z = 0.45
        xs, ys = jaw_ring(np.array([z]), np.array([0.0]))
        base = np.array([xg, ys[0] - 0.02, z])
        teeth_lower.append(tooth(base, jitter_dir((0.0, 1.0, 0.5), 0.1), (0, 0, 1), 0.08, 0.022,
                                 sides=4, uv_rect=UV_TEETH))
    jaw.append(teeth_lower)
    smooth_normals(jaw)
    hinge = np.array([0.0, yc(Z_HINGE) - 0.05, Z_HINGE])

    # --- глаза
    eyes = Mesh()
    for side in (1.0, -1.0):
        eyes.append(uv_sphere(eye_center(side), EYE_R, seg=10, rings=7, uv=(0.5, 0.5)))
    smooth_normals(eyes, weld=False)
    return {"skull": skull, "jaw": jaw, "hinge": hinge, "eyes": eyes}


def _orient_head(mesh, center_fn):
    fn = face_normals(mesh.pos, mesh.idx)
    cent = mesh.pos[mesh.idx].mean(axis=1)
    out = cent - center_fn(cent)
    if np.sum(np.einsum("ij,ij->i", fn, out)) < 0:
        mesh.idx = mesh.idx[:, [0, 2, 1]]


def _nostril(base, direction, length, radius, sides=6):
    d = direction / np.linalg.norm(direction)
    s = np.cross(d, [0.0, 1.0, 0.0])
    if np.linalg.norm(s) < 1e-6:
        s = np.cross(d, [1.0, 0.0, 0.0])
    s /= np.linalg.norm(s)
    u = np.cross(s, d)
    ang = np.linspace(0, 2 * np.pi, sides, endpoint=False)

    def ring(c, r):
        return c + r * (np.outer(np.cos(ang), s) + np.outer(np.sin(ang), u))

    rings = np.stack([
        ring(base - d * 0.03, radius * 1.25),
        ring(base + d * length, radius),
        ring(base + d * length * 0.96, radius * 0.55),
        ring(base + d * length * 0.25, radius * 0.5),
    ])
    skin_uv = np.array(rect_center(UV_SKIN))
    dark_uv = np.array(rect_center(UV_DARK))
    uvs = np.stack([np.tile(skin_uv, (sides + 1, 1)), np.tile(skin_uv, (sides + 1, 1)),
                    np.tile(dark_uv, (sides + 1, 1)), np.tile(dark_uv, (sides + 1, 1))])
    m = loft(rings, uvs, cap_end=base + d * length * 0.2, cap_uv_end=tuple(dark_uv))
    # внешняя стенка (первая полоса) должна смотреть от оси трубки
    cent = m.pos[m.idx].mean(axis=1)
    rel = cent - base
    radial = rel - np.outer(rel @ d, d)
    fnorm = face_normals(m.pos, m.idx)
    band = np.einsum("ij,ij->i", fnorm, radial)
    # грани первой полосы — те, у которых все вершины из колец 0 и 1
    cols = sides + 1
    first_band = np.all(m.idx < 2 * cols, axis=1)
    if np.sum(band[first_band]) < 0:
        m.idx = m.idx[:, [0, 2, 1]]
    drop_degenerate(m)
    return m


# ---------------------------------------------------------------- текстура головы
def skin_color(p, cavity, region_top, interior, throat, lipband, dorsal_k, belly_spots=0.35):
    """Общий цвет кожи. dorsal_k: 0 — брюхо, 1 — спина."""
    x, y, z = p[:, 0], p[:, 1], p[:, 2]
    base = mix(mix(BELLY, SKIN_SIDE, smoothstep(0.1, 0.55, dorsal_k)), SKIN_BACK, smoothstep(0.55, 0.95, dorsal_k))
    spot_k = belly_spots + (1 - belly_spots) * smoothstep(0.2, 0.7, dorsal_k)
    # искажение координат — рваные, «живые» края рисунка
    wx = PN3.fbm(x * 0.9 + 11, y * 0.9, z * 0.9, octaves=2)
    wy = PN3.fbm(x * 0.9, y * 0.9 + 23, z * 0.9, octaves=2)
    # сетчатый рисунок мурены: светлые островки, разделённые тёмными прожилками
    rn = PN.ridged(x * 2.3 + 0.9 * wx, y * 2.3 + 0.9 * wy, z * 2.3, octaves=2)
    net = smoothstep(0.84, 0.95, rn)
    # крупные тёмные пятна
    m1 = PN.fbm(x * 1.3 + 1.3 * wx, y * 1.3 + 1.3 * wy, z * 1.3, octaves=3)
    blotch = smoothstep(0.08, 0.30, m1)
    col = mix(base, base * 0.5, 0.7 * blotch * spot_k)
    col = mix(col, BLOTCH, 0.5 * net * spot_k)
    # мелкие точки
    dots = smoothstep(0.32, 0.42, PN2.fbm(x * 9.0, y * 9.0, z * 9.0, octaves=2))
    col = mix(col, BLOTCH, 0.5 * dots * spot_k)
    # мелкие морщины кожи и зернистость
    mw = PN3.ridged(x * 22.0, y * 22.0, z * 4.0, octaves=1)
    col *= (1.0 - 0.07 * smoothstep(0.75, 0.97, mw))[:, None]
    col *= (1.0 + 0.10 * PN.fbm(x * 15, y * 15, z * 15, octaves=2))[:, None]
    # старые шрамы
    sc = PN2.ridged(x * 0.8 + 3, y * 0.8 + 7, z * 0.8 + 1, octaves=2)
    scar = smoothstep(0.93, 0.98, sc) * smoothstep(-0.05, 0.2, PN3.noise(x * 0.6, y * 0.6, z * 0.6))
    col = mix(col, SCAR, 0.75 * scar)
    # потёки Y-909 на нижней части
    drip = smoothstep(0.30, 0.62, PN.fbm(x * 6.0 + 5, y * 0.5, z * 6.0, octaves=2)) * smoothstep(0.55, 0.15, dorsal_k)
    col = mix(col, OOZE, 0.4 * drip)
    # впадины складок
    col *= (1.0 - 0.6 * np.clip(cavity, 0, 1))[:, None]
    # губа, пасть, глотка
    col = mix(col, GUM, 0.55 * lipband)
    inner = mix(MOUTH, THROAT, throat)
    inner *= (1.0 + 0.12 * PN.fbm(x * 8, y * 8, z * 8, octaves=2))[:, None]
    col = mix(col, inner, interior)
    return np.clip(col, 0, 1)


def head_texture(size=1024):
    img = np.zeros((size, size, 3), dtype=np.float64)

    def region(rect, fn, pad=6):
        x0, y0, x1, y1 = rect
        px0, px1 = int(np.floor(x0 * size)) - pad, int(np.ceil(x1 * size)) + pad
        py0, py1 = int(np.floor(y0 * size)) - pad, int(np.ceil(y1 * size)) + pad
        px0, py0 = max(px0, 0), max(py0, 0)
        px1, py1 = min(px1, size), min(py1, size)
        xs = (np.arange(px0, px1) + 0.5) / size
        ys = (np.arange(py0, py1) + 0.5) / size
        U, Vv = np.meshgrid((xs - x0) / (x1 - x0), (ys - y0) / (y1 - y0))
        col = fn(U.reshape(-1), Vv.reshape(-1))
        img[py0:py1, px0:px1] = col.reshape(U.shape + (3,))

    def upper_fn(u, v):
        th = u * 2 * np.pi
        z = z_of_s_upper(v)
        x, y = upper_ring(z, th)
        p = np.stack([x, y, z], 1)
        _, cav = head_detail(p, upper=True)
        c = np.cos(th)
        dorsal = np.clip(0.5 + 0.5 * c, 0, 1)
        m = mouth_factor(z)
        dth = np.abs(np.angle(np.exp(1j * (th - np.pi))))
        tipfade = smoothstep(3.0, 2.78, z)
        interior = (1.0 - smoothstep(np.pi / 2 - 0.55, np.pi / 2 - 0.18, dth)) * m * tipfade
        lipband = np.exp(-((dth - (np.pi / 2 - 0.25)) / 0.12) ** 2) * m * (c < 0) * tipfade
        throat = smoothstep(1.3, 0.45, z)
        col = skin_color(p, cav, c >= 0, interior, throat, lipband, dorsal)
        # кольцо вокруг глаза и глазница
        for side in (1.0, -1.0):
            ec = eye_center(side)
            d = np.linalg.norm(p - ec, axis=1)
            # тонкий бледный край века, рваный шумом — намёк, а не «мультяшное» кольцо
            lid = np.exp(-((d - 0.150) / 0.011) ** 2) * smoothstep(-0.2, 0.4, PN.noise(p[:, 0] * 30, p[:, 1] * 30, p[:, 2] * 30))
            col = mix(col, EYE_RING * 0.85, 0.45 * lid)
            col = mix(col, GILL, 0.9 * smoothstep(0.14, 0.115, d))
            # задняя ноздря — тёмная пора над глазом
            nc = ec + np.array([0.0, 0.17, 0.18])
            col = mix(col, GILL, 0.9 * smoothstep(0.035, 0.02, np.linalg.norm(p - nc, axis=1)))
            gc = gill_center(side)
            q = (p - gc) * np.array([1.0, 0.6, 1.4])
            dg = np.linalg.norm(q, axis=1)
            col = mix(col, GILL, smoothstep(0.075, 0.05, dg))
            col = mix(col, EYE_RING * 0.8, 0.4 * np.exp(-((dg - 0.085) / 0.015) ** 2))
        # поры органов чувств вдоль губ (с неровным шагом)
        pz = (z * 9.0 + 0.35 * PN.noise(z * 3.0, 0.5, 0.5)) % 1.0
        pore = np.exp(-((pz - 0.5) / 0.12) ** 2) * np.exp(-((y - yc(z) - 0.08) / 0.016) ** 2)
        pore *= smoothstep(0.95, 1.2, z) * smoothstep(2.9, 2.6, z) * (c >= 0)
        col = mix(col, GILL, 0.75 * pore)
        return col

    def jaw_fn(u, v):
        th = u * 2 * np.pi
        z = z_of_s_jaw(v)
        x, y = jaw_ring(z, th)
        p = np.stack([x, y, z], 1)
        _, cav = head_detail(p, upper=False)
        c = np.cos(th)
        dth = np.abs(np.angle(np.exp(1j * th)))
        interior = 1.0 - smoothstep(np.pi / 2 - 0.5, np.pi / 2 - 0.15, dth)
        lipband = np.exp(-((dth - (np.pi / 2 - 0.22)) / 0.12) ** 2) * (c > 0)
        throat = smoothstep(1.2, 0.35, z)
        dorsal = np.clip(0.25 + 0.25 * c, 0, 0.5) * 0.6
        col = skin_color(p, cav, c >= 0, interior, throat, lipband, dorsal, belly_spots=0.45)
        pz = (z * 9.0) % 1.0
        pore = np.exp(-((pz - 0.5) / 0.12) ** 2) * np.exp(-((y - yc(z) + 0.11) / 0.016) ** 2)
        pore *= smoothstep(0.95, 1.2, z) * smoothstep(2.85, 2.55, z) * (c < 0)
        col = mix(col, GILL, 0.75 * pore)
        return col

    def teeth_fn(u, v):
        t = np.clip(v, 0, 1)
        col = mix(TOOTH_TIP, TOOTH_BASE, t ** 1.6)
        col = mix(col, GUM, smoothstep(0.86, 1.0, t))
        col *= (1.0 + 0.05 * PN.noise(u * 40, v * 40, 0.5))[:, None]
        return col

    def dark_fn(u, v):
        return np.tile(THROAT * 0.6, (u.shape[0], 1))

    def skin_fn(u, v):
        th = 1.0 + 0.3 * u
        z = z_of_s_upper(0.05 + 0.1 * v)
        x, y = upper_ring(z, th)
        p = np.stack([x, y, z], 1)
        zero = np.zeros(len(u))
        return skin_color(p, zero, True, zero, zero, zero, np.full(len(u), 0.6))

    region(UV_UPPER, upper_fn)
    region(UV_JAW, jaw_fn)
    region(UV_TEETH, teeth_fn)
    region(UV_DARK, dark_fn)
    region(UV_SKIN, skin_fn)
    return (np.clip(img, 0, 1) * 255 + 0.5).astype(np.uint8)


def write_head(head, tex):
    g = GlbBuilder()
    t = g.add_texture_png(tex, "SCP3000_Head_Albedo", repeat=False)
    skin = g.add_material("SCP3000_Skin", roughness=0.38, base_texture=t)
    eye = g.add_material("SCP3000_Eye", base_color=(0.80, 0.83, 0.78, 1.0), roughness=0.12, emissive=(0.3, 0.3, 0.3))
    sk = head["skull"]
    m_skull = g.add_mesh("Skull", [{"pos": sk.pos, "nrm": sk.nrm, "uv": sk.uv, "idx": sk.idx, "material": skin}])
    jw = head["jaw"]
    h = head["hinge"]
    m_jaw = g.add_mesh("Jaw", [{"pos": jw.pos - h, "nrm": jw.nrm, "uv": jw.uv, "idx": jw.idx, "material": skin}])
    ey = head["eyes"]
    m_eyes = g.add_mesh("Eyes", [{"pos": ey.pos, "nrm": ey.nrm, "uv": ey.uv, "idx": ey.idx, "material": eye}])
    n_skull = g.add_node("Skull", mesh=m_skull)
    n_jaw = g.add_node("Jaw", mesh=m_jaw, translation=h, rotation=quat_axis_angle((1, 0, 0), JAW_OPEN),
                       extras={"hinge_axis": "x", "open_angle_rad": JAW_OPEN})
    n_eyes = g.add_node("Eyes", mesh=m_eyes)
    g.add_node("SCP3000_Head", children=[n_skull, n_jaw, n_eyes], root=True)
    path = os.path.join(OUT_DIR, "scp3000_head.glb")
    size = g.write(path)
    return path, size


def jaw_world(head, angle=JAW_OPEN):
    """Челюсть в координатах головы с учётом поворота — для превью."""
    jw = head["jaw"]
    h = head["hinge"]
    c, s = np.cos(angle), np.sin(angle)
    R = np.array([[1, 0, 0], [0, c, -s], [0, s, c]])
    pos = (jw.pos - h) @ R.T + h
    nrm = jw.nrm @ R.T
    return Mesh(pos, jw.uv, jw.idx, nrm)



# ====================================================================== ТЕЛО
# Сечение тела: ~6,8 м в ширину и ~9,2 м в высоту (у мурен тело сжато с боков),
# с плавниками — около 10 м, как в статье. Сегмент повторяется без швов, его можно
# ставить цепочкой (MultiMesh) и уменьшать к голове до масштаба ~0.28.
BODY_HW, BODY_HH = 3.4, 4.6
DORSAL_H, ANAL_H = 1.2, 0.8
SEG_L = 7.0
MYO = SEG_L / 4.0  # шаг мышечных сегментов (миомеров) — укладывается в сегмент ровно 4 раза
PATTERN_K = 0.30   # рисунок кожи на теле крупнее, чем на голове (тело в ~4 раза толще)


def body_ring(th, fin_wave=0.0):
    c, s = np.cos(th), np.sin(th)
    x = BODY_HW * np.sign(s) * np.abs(s) ** (2.0 / 2.2)
    y = BODY_HH * np.sign(c) * np.abs(c) ** (2.0 / 2.2)
    thw = np.angle(np.exp(1j * th))
    thb = np.angle(np.exp(1j * (th - np.pi)))
    k = 1.0 + 0.12 * fin_wave
    y = y + DORSAL_H * k * np.exp(-(thw / 0.07) ** 2) - ANAL_H * k * np.exp(-(thb / 0.07) ** 2)
    return x, y


def nfield(gen, method, X, Y, z_raw, zscale, zoff=0.0, tile=None, **kw):
    """Шум gen.method(X, Y, z*zscale+zoff); при tile=(L, z0) — бесшовно с периодом L по z."""
    f = getattr(gen, method)
    Z = z_raw * zscale + zoff
    v = f(X, Y, Z, **kw)
    if tile is not None:
        L, z0 = tile
        w = np.clip((z_raw - z0) / L, 0.0, 1.0)
        v2 = f(X, Y, Z - L * zscale, **kw)
        v = ((1 - w) * v + w * v2) / np.sqrt((1 - w) ** 2 + w ** 2)
    return v


def body_detail(x, y, a, tile=None):
    """Смещение кожи тела: шевроны миомеров, бугры, складки. a — координата вдоль тела."""
    myo = 0.12 * np.cos(2 * np.pi * (a + 0.45 * np.abs(y)) / MYO)
    bumps = 0.18 * nfield(PN, "fbm", x * 0.6, y * 0.6, a, 0.6, tile=tile, octaves=3)
    wr = nfield(PN2, "ridged", x * 0.25, y * 0.9, a, 0.25, tile=tile, octaves=2)
    folds = 0.05 * (np.clip(wr, 0, 1.2) - 0.5)
    return myo + bumps + folds


def body_skin(xl, yl, a, tile=None):
    """Цвет кожи тела в локальных координатах сечения (xl, yl) и вдоль тела (a)."""
    k = PATTERN_K
    X, Y = xl * k, yl * k
    dorsal = np.clip(0.5 + 0.5 * yl / BODY_HH, 0, 1)
    base = mix(mix(BELLY, SKIN_SIDE, smoothstep(0.1, 0.55, dorsal)), SKIN_BACK, smoothstep(0.55, 0.95, dorsal))
    spot_k = 0.35 + 0.65 * smoothstep(0.2, 0.7, dorsal)
    wx = nfield(PN3, "fbm", X * 0.9 + 11, Y * 0.9, a * k, 0.9, tile=None, octaves=2)
    wy = nfield(PN3, "fbm", X * 0.9, Y * 0.9 + 23, a * k, 0.9, tile=None, octaves=2)
    if tile is not None:
        L, z0 = tile
        wx = nfield(PN3, "fbm", X * 0.9 + 11, Y * 0.9, a, 0.9 * k, tile=tile, octaves=2)
        wy = nfield(PN3, "fbm", X * 0.9, Y * 0.9 + 23, a, 0.9 * k, tile=tile, octaves=2)
    rn = nfield(PN, "ridged", X * 2.3 + 0.9 * wx, Y * 2.3 + 0.9 * wy, a, 2.3 * k, tile=tile, octaves=2)
    net = smoothstep(0.84, 0.95, rn)
    m1 = nfield(PN, "fbm", X * 1.3 + 1.3 * wx, Y * 1.3 + 1.3 * wy, a, 1.3 * k, tile=tile, octaves=3)
    blotch = smoothstep(0.08, 0.30, m1)
    col = mix(base, base * 0.5, 0.7 * blotch * spot_k)
    col = mix(col, BLOTCH, 0.5 * net * spot_k)
    dots = smoothstep(0.32, 0.42, nfield(PN2, "fbm", X * 9.0, Y * 9.0, a, 9.0 * k, tile=tile, octaves=2))
    col = mix(col, BLOTCH, 0.5 * dots * spot_k)
    grain = nfield(PN, "fbm", xl * 4.0, yl * 4.0, a, 4.0, tile=tile, octaves=2)
    col *= (1.0 + 0.08 * grain)[:, None]
    sc = nfield(PN2, "ridged", X * 0.8 + 3, Y * 0.8 + 7, a, 0.8 * k, zoff=1.0, tile=tile, octaves=2)
    scm = nfield(PN3, "noise", X * 0.6, Y * 0.6, a, 0.6 * k, tile=tile)
    col = mix(col, SCAR, 0.75 * smoothstep(0.93, 0.98, sc) * smoothstep(-0.05, 0.2, scm))
    # миомеры чуть темнее во впадинах
    myo = np.cos(2 * np.pi * (a + 0.45 * np.abs(yl)) / MYO)
    col *= (1.0 - 0.10 * smoothstep(-0.2, -0.9, myo))[:, None]
    # плавники темнее, с бледной кромкой
    fin = smoothstep(BODY_HH * 0.97, BODY_HH + 0.3, np.abs(yl))
    col = mix(col, col * 0.62, fin)
    edge = smoothstep(BODY_HH + DORSAL_H * 0.75, BODY_HH + DORSAL_H, yl) + smoothstep(-BODY_HH - ANAL_H * 0.75, -BODY_HH - ANAL_H, yl)
    col = mix(col, SCAR * 0.85, 0.5 * np.clip(edge, 0, 1))
    return np.clip(col, 0, 1)


def _body_normals_2d(th, fin_wave):
    return ring_normal2d(lambda z, t: body_ring(t, fin_wave=fin_wave), None, th)


TILE_L = 4 * SEG_L  # 28 м: длина, на которую растягивается одна текстура тела


def body_segment_texture(w=512, h=2048):
    L = TILE_L
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h) + 0.5) / h
    U, V = np.meshgrid(u, v)
    th = U.reshape(-1) * 2 * np.pi
    z = L / 2 - V.reshape(-1) * L
    x, y = body_ring(th, fin_wave=np.sin(2 * np.pi * 2 * z / SEG_L))
    col = body_skin(x, y, z, tile=(L, -L / 2))
    return (col.reshape(h, w, 3) * 255 + 0.5).astype(np.uint8)


# ---------------------------------------------------------------- тело со скелетом
# Непрерывное тело от шеи (z=-1.2, сразу за головой) на 100 м назад. Толщина растёт
# от размера шеи (~2,6 м) до полного сечения (~9,2 м + плавники) к 45 м.
# 21 кость через каждые 5 м: в Godot тело изгибается Skeleton3D, голова ведёт первую кость.
BODY_LEN = 100.0
BONE_STEP = 5.0
NECK_Z = -0.9
NECK_Y = 0.06


def body_scale(d):
    sy = 0.265 + 0.735 * smoothstep(0.0, 45.0, d)
    sx = 0.29 + 0.71 * smoothstep(0.0, 45.0, d)
    return sx, sy


def build_body(nth=36):
    # шаг колец пропорционален толщине: у шеи частые, дальше реже
    ds = [0.0]
    while ds[-1] < BODY_LEN:
        _, sy = body_scale(ds[-1])
        ds.append(min(BODY_LEN, ds[-1] + 2.8 * sy))
    d = np.array(ds)
    # «приведённая» длина: вдоль неё рисунок и рельеф масштабируются вместе с толщиной
    _, sy_all = body_scale(d)
    a = np.concatenate([[0.0], np.cumsum(np.diff(d) / (0.5 * (sy_all[1:] + sy_all[:-1])))])
    th = warp_theta(nth, k=2, a=0.75)
    A, TH = np.meshgrid(a, th, indexing="ij")
    D, _ = np.meshgrid(d, th, indexing="ij")
    wave = np.sin(2 * np.pi * 2 * A / SEG_L)
    x, y = body_ring(TH, fin_wave=wave)
    nx, ny = _body_normals_2d(TH, wave)
    disp = body_detail(x.reshape(-1), y.reshape(-1), A.reshape(-1)).reshape(x.shape)
    x, y = x + nx * disp, y + ny * disp
    sx, sy = body_scale(D)
    X = x * sx
    Y = y * sy + NECK_Y * (1.0 - smoothstep(0.0, 12.0, D))
    Z = NECK_Z - D
    rings = np.stack([X, Y, Z], -1)
    th_seam = np.concatenate([th, [2 * np.pi]])
    A2, TH2 = np.meshgrid(a, th_seam, indexing="ij")
    uvs = np.stack([TH2 / (2 * np.pi), A2 / TILE_L], -1)
    end = np.array([0.0, 0.0, NECK_Z - BODY_LEN - 0.5])
    m = loft(rings, uvs, cap_end=end, cap_uv_end=(0.5, a[-1] / TILE_L))
    _orient_head(m, lambda q: np.stack([np.zeros(len(q)), np.zeros(len(q)), q[:, 2]], 1))
    smooth_normals(m)
    # веса костей: каждая вершина — между двумя соседними костями
    f = np.clip((NECK_Z - m.pos[:, 2]) / BONE_STEP, 0, BODY_LEN / BONE_STEP - 1e-6)
    i0 = np.floor(f).astype(np.int64)
    t = f - i0
    n_bones = int(round(BODY_LEN / BONE_STEP)) + 1
    i1 = np.minimum(i0 + 1, n_bones - 1)
    joints = np.zeros((m.pos.shape[0], 4), dtype=np.int64)
    weights = np.zeros((m.pos.shape[0], 4))
    joints[:, 0], joints[:, 1] = i0, i1
    weights[:, 0], weights[:, 1] = 1.0 - t, t
    return m, joints, weights, n_bones


def write_body(mesh, joints, weights, n_bones, tex):
    g = GlbBuilder()
    t = g.add_texture_png(tex, "SCP3000_BodySkin_Albedo", repeat=True)
    mat = g.add_material("SCP3000_BodySkin", roughness=0.4, base_texture=t)
    mi = g.add_mesh("Body", [{"pos": mesh.pos, "nrm": mesh.nrm, "uv": mesh.uv, "idx": mesh.idx,
                              "joints": joints, "weights": weights, "material": mat}])
    # кости создаём с конца, чтобы сразу указать дочернюю
    bone_nodes = [None] * n_bones
    child = None
    for i in reversed(range(n_bones)):
        tr = (0.0, NECK_Y, NECK_Z) if i == 0 else (0.0, 0.0, -BONE_STEP)
        bone_nodes[i] = g.add_node(f"Bone_{i:02d}", translation=tr, children=[child] if child is not None else None)
        child = bone_nodes[i]
    ibm = []
    for i in range(n_bones):
        mtx = np.eye(4)
        mtx[:3, 3] = [0.0, -NECK_Y, -(NECK_Z - BONE_STEP * i)]
        ibm.append(mtx)
    skin = g.add_skin("SCP3000_BodySkeleton", bone_nodes, ibm, skeleton=bone_nodes[0])
    body = g.add_node("Body", mesh=mi, skin=skin)
    g.add_node("SCP3000_Body", children=[bone_nodes[0], body], root=True,
               extras={"bone_step_m": BONE_STEP, "neck_z": NECK_Z})
    path = os.path.join(OUT_DIR, "scp3000_body.glb")
    return path, g.write(path)


def pose_body(mesh, joints, weights, n_bones, curve_fn):
    """Изгиб тела по кривой (для превью): curve_fn(дистанция от шеи) -> точка."""
    rest = np.array([[0.0, NECK_Y, NECK_Z - BONE_STEP * i] for i in range(n_bones)])
    mats = []
    for i in range(n_bones):
        p0 = curve_fn(BONE_STEP * i)
        p1 = curve_fn(BONE_STEP * i + 0.5)
        fwd = p0 - p1
        fwd /= np.linalg.norm(fwd)
        up = np.array([0.0, 1.0, 0.0]) - fwd * fwd[1]
        up /= np.linalg.norm(up)
        right = np.cross(up, fwd)
        R = np.stack([right, up, fwd], 1)
        M4 = np.eye(4)
        M4[:3, :3] = R
        M4[:3, 3] = p0 - R @ rest[i]
        mats.append(M4)
    mats = np.array(mats)
    P = np.c_[mesh.pos, np.ones(len(mesh.pos))]
    out = np.zeros_like(mesh.pos)
    nout = np.zeros_like(mesh.pos)
    for k in range(2):
        Mk = mats[joints[:, k]]
        w = weights[:, k][:, None]
        out += w * np.einsum("nij,nj->ni", Mk, P)[:, :3]
        nout += w * np.einsum("nij,nj->ni", Mk[:, :3, :3], mesh.nrm)
    nout /= np.linalg.norm(nout, axis=1, keepdims=True)
    return Mesh(out, mesh.uv, mesh.idx, nout)


# ---------------------------------------------------------------- виток для каньона
COIL_R = 22.0
COIL_SPAN = np.radians(150.0)


def coil_frame(phi):
    t = np.abs(phi) / (COIL_SPAN / 2)
    yc_ = 3.2 - 12.0 * smoothstep(0.62, 1.0, t) + 0.5 * np.sin(3.0 * phi)
    C = np.stack([COIL_R * np.cos(phi), yc_, COIL_R * np.sin(phi)], -1)
    eps = 1e-3
    t2 = np.abs(phi + eps) / (COIL_SPAN / 2)
    yc2 = 3.2 - 12.0 * smoothstep(0.62, 1.0, t2) + 0.5 * np.sin(3.0 * (phi + eps))
    C2 = np.stack([COIL_R * np.cos(phi + eps), yc2, COIL_R * np.sin(phi + eps)], -1)
    T = C2 - C
    T /= np.linalg.norm(T, axis=-1, keepdims=True)
    lat = np.stack([np.cos(phi), np.zeros_like(phi), np.sin(phi)], -1)
    lat = lat - np.sum(lat * T, axis=-1, keepdims=True) * T
    lat /= np.linalg.norm(lat, axis=-1, keepdims=True)
    up = np.cross(T, lat)
    up /= np.linalg.norm(up, axis=-1, keepdims=True)
    return C, lat, up


def coil_point(phi, th, with_disp=True):
    C, lat, up = coil_frame(phi)
    a = COIL_R * (phi + COIL_SPAN / 2)
    x, y = body_ring(th, fin_wave=np.sin(2 * np.pi * a / (SEG_L / 2)))
    if with_disp:
        nx, ny = _body_normals_2d(th, np.sin(2 * np.pi * a / (SEG_L / 2)))
        d = body_detail(x.reshape(-1), y.reshape(-1), a.reshape(-1)).reshape(x.shape)
        x, y = x + nx * d, y + ny * d
    P = C + lat * x[..., None] + up * y[..., None]
    return P, x, y, a


def build_coil(na=40, nth=40):
    phis = np.linspace(-COIL_SPAN / 2, COIL_SPAN / 2, na)
    th = warp_theta(nth, k=2, a=0.75)
    PH, TH = np.meshgrid(phis, th, indexing="ij")
    P, _, _, _ = coil_point(PH, TH)
    th_seam = np.concatenate([th, [2 * np.pi]])
    PH2, TH2 = np.meshgrid(phis, th_seam, indexing="ij")
    uvs = np.stack([TH2 / (2 * np.pi), (PH2 + COIL_SPAN / 2) / COIL_SPAN], -1)
    m = loft(P, uvs)
    C, _, _ = coil_frame(phis)

    def axis_pt(q):
        ang = np.arctan2(q[:, 2], q[:, 0])
        ang = np.clip(ang, -COIL_SPAN / 2, COIL_SPAN / 2)
        c, _, _ = coil_frame(ang)
        return c

    _orient_head(m, axis_pt)
    # грани, целиком ушедшие в грунт, не нужны
    ys = m.pos[m.idx][:, :, 1]
    m.idx = m.idx[~np.all(ys < -0.6, axis=1)]
    used = np.unique(m.idx)
    remap = -np.ones(m.pos.shape[0], dtype=np.int64)
    remap[used] = np.arange(len(used))
    m.pos, m.uv, m.idx = m.pos[used], m.uv[used], remap[m.idx]
    smooth_normals(m)
    return m


def coil_texture(w=512, h=1024):
    u = (np.arange(w) + 0.5) / w
    v = (np.arange(h) + 0.5) / h
    U, V = np.meshgrid(u, v)
    th = U.reshape(-1) * 2 * np.pi
    phi = -COIL_SPAN / 2 + V.reshape(-1) * COIL_SPAN
    P, xl, yl, a = coil_point(phi, th, with_disp=False)
    # нормаль поверхности — по разностям параметров
    P1, _, _, _ = coil_point(phi, th + 1e-3, with_disp=False)
    P2, _, _, _ = coil_point(phi + 1e-4, th, with_disp=False)
    n = np.cross(P1 - P, P2 - P)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
    C, _, _ = coil_frame(phi)
    flip = np.sum(n * (P - C), axis=1) < 0
    n[flip] *= -1
    col = body_skin(xl, yl, a)
    wy = P[:, 1]
    # ил на всём, что смотрит вверх
    sed = smoothstep(0.25, 0.8, n[:, 1]) * (0.55 + 0.45 * PN.fbm(P[:, 0] * 0.4, P[:, 1] * 0.4, P[:, 2] * 0.4, octaves=3))
    sed = np.clip(sed + 0.25 * smoothstep(0.6, 0.95, n[:, 1]), 0, 1)
    col = mix(col, SEDIMENT * (0.85 + 0.3 * PN2.noise(P[:, 0] * 2, P[:, 1] * 2, P[:, 2] * 2))[:, None], 0.92 * sed)
    # выходы Y-909 и потёки вниз от них
    seep = smoothstep(0.55, 0.7, PN.fbm(a * 0.45, th * 2.5, 3.3, octaves=2)) * smoothstep(0.5, 0.1, np.abs(n[:, 1]))
    streak = smoothstep(0.45, 0.72, PN2.fbm(P[:, 0] * 1.5, P[:, 1] * 0.12, P[:, 2] * 1.5, octaves=2)) * smoothstep(0.35, -0.1, n[:, 1])
    col = mix(col, OOZE, np.clip(0.9 * seep + 0.45 * streak, 0, 1))
    # затенение у самого грунта
    col *= (0.35 + 0.65 * smoothstep(-0.6, 2.6, wy))[:, None]
    # бактериальные маты у грунта — поверх затенения, чтобы светились в луче прожектора
    mats = smoothstep(0.0, 0.2, PN3.fbm(P[:, 0] * 0.35, P[:, 1] * 0.35, P[:, 2] * 0.35, octaves=3)) * smoothstep(2.4, 0.4, wy)
    col = mix(col, MAT_WHITE * (0.85 + 0.15 * PN.noise(P[:, 0] * 3, P[:, 1] * 3, P[:, 2] * 3))[:, None], 0.85 * mats)
    return (np.clip(col, 0, 1).reshape(h, w, 3) * 255 + 0.5).astype(np.uint8)


def write_single(name, mesh, tex, mat_name, out_name, roughness, repeat):
    g = GlbBuilder()
    t = g.add_texture_png(tex, mat_name + "_Albedo", repeat=repeat)
    mat = g.add_material(mat_name, roughness=roughness, base_texture=t)
    mi = g.add_mesh(name, [{"pos": mesh.pos, "nrm": mesh.nrm, "uv": mesh.uv, "idx": mesh.idx, "material": mat}])
    g.add_node(name, mesh=mi, root=True)
    path = os.path.join(OUT_DIR, out_name)
    return path, g.write(path)


if __name__ == "__main__":
    args = sys.argv[1:]
    which = [a for a in args if not a.startswith("--")] or ["head", "body", "coil"]
    os.makedirs(OUT_DIR, exist_ok=True)
    if "head" in which:
        head = build_head()
        print("head tris:", head["skull"].tris + head["jaw"].tris + head["eyes"].tris)
        print("wrote", *write_head(head, head_texture(1024)))
    if "body" in which:
        body, joints, weights, n_bones = build_body()
        print("body tris:", body.tris, "bones:", n_bones)
        print("wrote", *write_body(body, joints, weights, n_bones, body_segment_texture(512)))
    if "coil" in which:
        coil = build_coil()
        print("coil tris:", coil.tris)
        print("wrote", *write_single("SCP3000_Coil", coil, coil_texture(512, 1024),
                                     "SCP3000_CoilSkin", "scp3000_coil.glb", 0.6, False))
