"""Читает FBX окружения обратно: размеры, две развёртки, цвет вершин, оболочки столкновений, слоты. check_env.py <папка> [имена]"""
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env.envmats import ENV, SCANS  # noqa: E402
from mats import MATS  # noqa: E402

folder, *only = sys.argv[1:]
HEIGHT = {"Tree": (8, 19), "Sapling": (3, 6), "Bush": (.7, 3), "House": (9, 14), "Wall": (1, 1.9), "Fence": (1.2, 2), "Rail": (1, 1.6), "Block": (18, 55), "Grass": (.1, .6), "Fern": (.1, .6), "Traffic": (1.3, 1.6), "LeafPile": (.03, .2), "Slice": (1, 60)}
SOLID = ("Tree", "House", "Wall", "Fence", "Rail", "Block", "Rock", "Log", "Traffic")
errors = 0
for name in sorted(f[:-4] for f in os.listdir(folder) if f.endswith(".fbx")):
    if only and name not in only:
        continue
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.wm.fbx_import(filepath=os.path.join(folder, name + ".fbx"), import_colors="LINEAR")
    obs = [o for o in bpy.data.objects if o.type == "MESH"]
    main, hulls = [o for o in obs if o.name == name], [o for o in obs if o.name.startswith("UCX_" + name)]
    kind, bad = name.split("_")[1], []
    if len(main) != 1 or len(main) + len(hulls) != len(obs):
        bad.append(f"объекты {[o.name for o in obs]}")
    else:
        me = main[0].data
        v = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", v)
        v = v.reshape(-1, 3) * np.array(main[0].matrix_world.to_scale())
        size = np.ptp(v, 0)
        lo, hi = HEIGHT.get(kind, (.05, 5))
        if not np.isfinite(v).all() or not lo <= size[2] <= hi:
            bad.append(f"высота {size[2]:.2f} м")
        unknown = {m.name for m in me.materials} - set(ENV) - set(SCANS) - set(MATS) - {"Road", "Ground"}
        if unknown:
            bad.append(f"слоты {unknown}")
        if kind not in ("Traffic", "Slice"):
            if len(me.uv_layers) != 2:
                bad.append(f"развёрток {len(me.uv_layers)}")
            if not me.color_attributes:
                bad.append("нет цвета вершин")
            else:
                a = me.color_attributes[0]
                c = np.empty(len(a.data) * 4, np.float32)
                a.data.foreach_get("color", c)
                c = c.reshape(-1, 4)
                if kind in ("Tree", "Bush", "Sapling", "Grass", "Fern") and np.ptp(c[:, 0]) < .3:
                    bad.append("ветру нечего качать")
        if bool(hulls) != (kind in SOLID):
            bad.append(f"оболочек {len(hulls)}")
        if any(len(h.data.vertices) > 255 for h in hulls):
            bad.append("оболочка сложнее 255 вершин")
        print(f"{name}: {len(me.polygons)} тр., {[round(float(k), 2) for k in size]} м, {[m.name for m in me.materials]}, оболочек {len(hulls)}", "ОШИБКИ " + "; ".join(bad) if bad else "")
    if len(main) != 1:
        print(name, bad)
    errors += len(bad)
print("ошибок:", errors)
sys.exit(errors > 0)
