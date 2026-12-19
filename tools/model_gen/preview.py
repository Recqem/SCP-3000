"""Превью моделей программным рендером (render.c) — для проверки формы без Blender и GPU."""
import os
import struct
import subprocess

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(os.path.expanduser("~"), ".cache", "scp3000_model_gen")
RENDER_BIN = os.path.join(BUILD, "render")


def _ensure_renderer():
    src = os.path.join(HERE, "render.c")
    if os.path.exists(RENDER_BIN) and os.path.getmtime(RENDER_BIN) >= os.path.getmtime(src):
        return
    os.makedirs(BUILD, exist_ok=True)
    subprocess.run(["gcc", "-O3", "-march=native", "-ffast-math", "-o", RENDER_BIN, src, "-lm"], check=True)


def render(parts, out_png, size=(900, 600), cam=(6, 2, 6), target=(0, 0, 0), up=(0, 1, 0), fov=35.0,
           bg_top=(0.02, 0.05, 0.07), bg_bot=(0.0, 0.01, 0.015), fog=(30.0, 120.0, (0.01, 0.03, 0.04)),
           ambient=0.06, headlamp=(1.6, 12.0), key_dir=(0.3, 1.0, 0.4), key_color=(0.35, 0.42, 0.45)):
    """parts: список словарей pos, nrm, uv, idx, tex (HxWx3 uint8 | None), base, spec, power, emis."""
    _ensure_renderer()
    os.makedirs(BUILD, exist_ok=True)
    scene = os.path.join(BUILD, "scene.bin")
    with open(scene, "wb") as f:
        f.write(struct.pack("<ii", size[0], size[1]))
        f.write(struct.pack("<3f3f3ff", *cam, *target, *up, fov))
        f.write(struct.pack("<3f3f", *bg_top, *bg_bot))
        f.write(struct.pack("<ff3f", fog[0], fog[1], *fog[2]))
        f.write(struct.pack("<fff", ambient, headlamp[0], headlamp[1]))
        f.write(struct.pack("<3f3f", *key_dir, *key_color))
        f.write(struct.pack("<i", len(parts)))
        for p in parts:
            pos = np.asarray(p["pos"], dtype=np.float32)
            nrm = np.asarray(p["nrm"], dtype=np.float32)
            uv = np.asarray(p["uv"] if p.get("uv") is not None else np.zeros((pos.shape[0], 2)), dtype=np.float32)
            idx = np.asarray(p["idx"], dtype=np.int32).reshape(-1, 3)
            tex = p.get("tex")
            th, tw = (tex.shape[0], tex.shape[1]) if tex is not None else (0, 0)
            f.write(struct.pack("<iiii", pos.shape[0], idx.shape[0], tw, th))
            f.write(struct.pack("<3fff3f", *p.get("base", (1, 1, 1)), p.get("spec", 0.3), p.get("power", 30.0),
                                *p.get("emis", (0, 0, 0))))
            f.write(pos.tobytes())
            f.write(nrm.tobytes())
            f.write(uv.tobytes())
            f.write(idx.tobytes())
            if tex is not None:
                f.write(np.ascontiguousarray(tex, dtype=np.uint8).tobytes())
    ppm = os.path.join(BUILD, "out.ppm")
    subprocess.run([RENDER_BIN, scene, ppm], check=True)
    Image.open(ppm).save(out_png)
    return out_png


def contact_sheet(paths, out_png, cols=2):
    ims = [Image.open(p) for p in paths]
    w, h = ims[0].size
    rows = (len(ims) + cols - 1) // cols
    sheet = Image.new("RGB", (w * cols, h * rows))
    for i, im in enumerate(ims):
        sheet.paste(im, ((i % cols) * w, (i // cols) * h))
    sheet.save(out_png)
    return out_png
