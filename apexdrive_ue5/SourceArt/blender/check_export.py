"""Проверка выгрузки: python check_export.py <папка>/<id>  — читает FBX обратно и сверяет размеры, слоты и развёртку."""
import glob
import importlib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
import mats  # noqa: E402

folder = sys.argv[1].rstrip("/")
car = importlib.import_module("cars." + os.path.basename(folder)).CAR
bpy.ops.wm.read_factory_settings(use_empty=True)
bad, total = [], 0
for path in sorted(glob.glob(folder + "/*.fbx")):
    name = os.path.basename(path)[:-4]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    if len(new) != 1:
        bad.append(f"{name}: объектов {len(new)}")
        continue
    o = new[0]
    me = o.data
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    v = (np.array(o.matrix_world)[:3, :3] @ v.reshape(-1, 3).T).T + np.array(o.matrix_world)[:3, 3]
    slots = [m.name.split(".")[0] for m in me.materials]
    total += sum(len(p.vertices) - 2 for p in me.polygons)
    if len(me.uv_layers) != 2:
        bad.append(f"{name}: развёрток {len(me.uv_layers)}")
    if set(slots) - set(mats.MATS):
        bad.append(f"{name}: чужие слоты {set(slots) - set(mats.MATS)}")
    if any((s in mats.CLEAR) != name.endswith("_Glass") for s in slots):
        bad.append(f"{name}: стекло смешано с телом {slots}")
    if not np.isfinite(v).all():
        bad.append(f"{name}: не числа в вершинах")
    if name == "Body":
        size = np.ptp(v, axis=0)
        print("Body", size.round(3))
        if abs(size[0] - (car["front"] - car["rear"])) > .06 or abs(size[1] - car["width"]) > .05:
            bad.append(f"Body: размер {size.round(3)}")
    if name.startswith("Wheel_"):
        r = car["tire"][0 if name[6] == "F" else 2]
        if abs(np.ptp(v[:, 2]) / 2 - r) > .004 or abs((v[:, 2].max() + v[:, 2].min()) / 2) > .004:
            bad.append(f"{name}: радиус {np.ptp(v[:, 2]) / 2:.4f} вместо {r}")
print(os.path.basename(folder), "треугольников", total, "ошибок", len(bad), *bad, sep="\n  ")
sys.exit(bool(bad))
