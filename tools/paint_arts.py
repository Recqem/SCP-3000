"""Paints the story illustrations for «SCP-3000: Ты здесь уже был» over staged Godot renders.

Raw frames come from godot/tools/art_capture.gd (underwater scenes in the game world) and
godot/tools/art_figures.gd (scenes with people). This script turns them into dark painterly
pages: oriented brush strokes in three passes (big to small, following the forms), crushed
blacks, a cold blue grade that keeps red emergency light and amber Y-909 warm, film grain and
a vignette. Output: godot/maps/art_01..10.webp (1280x720) and godot/maps/grain.webp.

Run: python3 tools/paint_arts.py <raw_dir>   (needs numpy and Pillow)
All scenes are original compositions made for this project.
"""
import os, sys, math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'godot', 'maps')
W, H = 1280, 720
NAMES = ['01_cell', '02_order', '03_boarding', '04_descent', '05_station',
         '06_eye', '07_extract', '08_fire', '09_memory', '10_return']


def arr(img):
    return np.asarray(img, dtype=np.float32) / 255.0


def img(a):
    return Image.fromarray((np.clip(a, 0, 1) * 255).astype(np.uint8))


def luminance(a):
    return a[..., 0] * .3 + a[..., 1] * .59 + a[..., 2] * .11


def expose(a):
    """Auto exposure: the brightest detail of a dark render sits near paper white."""
    lum = luminance(a)
    top = np.percentile(lum, 99.4)
    gain = float(np.clip(.92 / max(top, 1e-3), 1., 3.2))
    a = np.clip(a * gain, 0, 1) ** .88
    # keep the page dark: haze-filled shots must not turn milky
    mean = float(luminance(a).mean())
    if mean > .16:
        a = a ** (np.log(.16) / np.log(mean))
    return a


def grade(a, warm_keep=1.0):
    """Cold blue-green grade with deep blacks; saturated reds and ambers stay warm."""
    a = expose(a)
    lum = luminance(a)
    mx = a.max(-1); mn = a.min(-1)
    sat = (mx - mn) / (mx + 1e-4)
    warm = np.clip((a[..., 0] - a[..., 2]) * 3.0, 0, 1) * np.clip(sat * 1.6, 0, 1) * warm_keep
    cold = np.stack([lum * .62, lum * .9, lum * 1.08], -1)
    cold = cold * .75 + a * .25
    out = cold * (1 - warm[..., None]) + a * warm[..., None]
    # crush the blacks, keep the highlights
    out = np.clip((out - .03) / .97, 0, 1) ** 1.1
    return out


def paint(a, seed):
    rng = np.random.default_rng(seed)
    base = img(a)
    canvas = base.filter(ImageFilter.GaussianBlur(10))
    draw = ImageDraw.Draw(canvas)
    passes = [  # brush width, grid step, stroke length, minimum detail, source blur
        (16, 12, 34, 0.0, 7),
        (8, 7, 20, .006, 3),
        (4, 4, 10, .018, 1.2),
        (2, 3, 6, .04, .6),
    ]
    for width, step, length, need, blur in passes:
        src = arr(base.filter(ImageFilter.GaussianBlur(blur)))
        lum = luminance(src)
        gy, gx = np.gradient(lum)
        mag = np.hypot(gx, gy)
        # orientation field: along edges (perpendicular to the gradient), smoothed
        ang = np.arctan2(gy, gx) + math.pi / 2
        ys = np.arange(step // 2, H, step)
        xs = np.arange(step // 2, W, step)
        pts = [(x, y) for y in ys for x in xs]
        order = rng.permutation(len(pts))
        for k in order:
            x, y = pts[k]
            x = int(min(W - 1, max(0, x + rng.integers(-step // 2, step // 2 + 1))))
            y = int(min(H - 1, max(0, y + rng.integers(-step // 2, step // 2 + 1))))
            if mag[y, x] < need:
                continue
            c = src[y, x]
            # small hue/value jitter: visible paint
            c = np.clip(c * (1 + rng.normal(0, .06)) + rng.normal(0, .012, 3), 0, 1)
            t = ang[y, x] + rng.normal(0, .25)
            L = length * rng.uniform(.6, 1.2) * (0.6 if mag[y, x] > .08 else 1.0)
            dx, dy = math.cos(t) * L / 2, math.sin(t) * L / 2
            col = tuple(int(v * 255) for v in c)
            draw.line([(x - dx, y - dy), (x + dx, y + dy)], fill=col, width=width)
            if width >= 4:
                r = width / 2
                draw.ellipse([x - dx - r, y - dy - r, x - dx + r, y - dy + r], fill=col)
    return arr(canvas)


def vignette(a, strength=.75):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.hypot((xx - W / 2) / (W / 2), (yy - H / 2) / (H / 2))
    v = 1 - strength * np.clip(d - .35, 0, 1) ** 1.6
    return a * v[..., None]


def grain(a, rng, amount=.06):
    n = rng.normal(0, 1, (H, W)).astype(np.float32)
    n = arr(img(n[..., None].repeat(3, -1) * .5 + .5).filter(ImageFilter.GaussianBlur(.6)))[..., 0] * 2 - 1
    return np.clip(a + n[..., None] * amount * (0.4 + .6 * (1 - luminance(a)))[..., None], 0, 1)


def canvas_tooth(a, rng):
    """Faint woven canvas texture under the paint."""
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    weave = (np.sin(xx * 1.9) * np.sin(yy * 1.7)) * .5 + .5
    return a * (0.96 + .04 * weave[..., None])


def glow(a, cx, cy, radius, color, power):
    yy, xx = np.mgrid[0:H, 0:W]
    d = np.hypot(xx - cx, yy - cy) / radius
    g = np.exp(-d * d) * power
    return np.clip(a + g[..., None] * np.array(color, np.float32), 0, 1)


def accent(name, a, raw, rng):
    lum = luminance(raw)
    if name == '06_eye':
        # The eye: find the brightest green spot of the render and let it burn.
        g = raw[..., 1] - raw[..., 0] * .7
        g = arr(img(np.repeat(g[..., None], 3, -1)).filter(ImageFilter.GaussianBlur(14)))[..., 0]
        y, x = np.unravel_index(np.argmax(g), g.shape)
        a = a * .9
        a = glow(a, x, y, 150, (.1, .55, .42), .55)
        a = glow(a, x, y, 26, (.55, 1., .85), 1.1)
        a = glow(a, x, y, 7, (1., 1., 1.), 1.)
    elif name == '07_extract':
        warm = np.clip((raw[..., 0] + raw[..., 1] * .5 - raw[..., 2] * 1.6 - .25) * 3, 0, 1)
        warm = arr(img(np.repeat(warm[..., None], 3, -1)).filter(ImageFilter.GaussianBlur(9)))[..., 0]
        a = np.clip(a + warm[..., None] * np.array([.9, .52, .12]) * .7, 0, 1)
    elif name == '08_fire':
        a = np.clip(a * np.array([1.08, .92, .82]), 0, 1)
    elif name == '09_memory':
        # Memory loss: a doubled, drifting exposure and torn strips of the picture.
        ghost = np.roll(a, 46, axis=1) * .45 + np.roll(a, -22, axis=0) * .2
        a = np.clip(a * .7 + ghost * .55, 0, 1)
        for _ in range(9):
            y0 = rng.integers(60, H - 80); h = rng.integers(6, 28); s = rng.integers(-70, 70)
            a[y0:y0 + h] = np.roll(a[y0:y0 + h], s, axis=1) * rng.uniform(.6, 1.1)
        fade = np.linspace(0, 1, W)[None, :, None] ** 2
        a = a * (1 - .5 * fade) + .5 * fade * luminance(a)[..., None] * .5
    elif name == '01_cell':
        a = glow(a, W * .5, H * .3, 520, (.04, .07, .1), .5)
    elif name == '04_descent':
        a = glow(a, W * .45, H * .25, 380, (.05, .12, .14), .6)
    return a


def make_grain():
    rng = np.random.default_rng(9)
    n = rng.normal(.5, .22, (256, 256))
    # make it tile: blend with shifted copies at the seams
    n = (n + np.roll(n, 128, 0) + np.roll(n, 128, 1)) / 3
    g = Image.fromarray((np.clip(n, 0, 1) * 255).astype(np.uint8), 'L').filter(ImageFilter.GaussianBlur(.5))
    rgba = Image.merge('RGBA', [g, g, g, Image.new('L', (256, 256), 255)])
    rgba.save(os.path.join(OUT, 'grain.webp'), quality=90)


def main():
    raw_dir = sys.argv[1] if len(sys.argv) > 1 else 'art_raw'
    make_grain()
    for i, name in enumerate(NAMES):
        path = os.path.join(raw_dir, name + '.png')
        raw = arr(Image.open(path).convert('RGB').resize((W, H), Image.LANCZOS))
        rng = np.random.default_rng(3000 + i)
        a = grade(raw)
        a = paint(a, 3000 + i)
        a = accent(name, a, raw, rng)
        a = vignette(a, .6)
        a = canvas_tooth(a, rng)
        a = grain(a, rng, .07)
        out = os.path.join(OUT, 'art_%02d.webp' % (i + 1))
        img(a).save(out, quality=84, method=6)
        print('painted', name, '->', os.path.relpath(out, ROOT))


if __name__ == '__main__':
    main()
