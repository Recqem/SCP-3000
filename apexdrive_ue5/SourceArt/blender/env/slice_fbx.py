"""Кусок игрового мира (Tests/dump_slice) -> SM_Slice_Road/Verge/Terrain.fbx и slice.json для карты ApexAutumnRoad.

slice_fbx.py <slice.json> <куда>
"""
import json
import os
import sys

import bpy
import numpy as np

src, out = sys.argv[1:3]
with open(src) as f:
    D = json.load(f)
C = np.array(D["center"][:3])
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.scene.unit_settings.scale_length = .01
for kind in ("Road", "Verge", "Terrain"):
    parts = [m for m in D["meshes"] if m["name"] == kind]
    base = np.cumsum([0] + [len(m["v"]) for m in parts])
    v = (np.concatenate([np.array(m["v"]) for m in parts]) - C) * (100, -100, 100)
    t = np.concatenate([np.array(m["t"]).reshape(-1, 3) + b for m, b in zip(parts, base)])
    uv = np.concatenate([np.array(m["uv"]) for m in parts])[t.ravel()] * (1, -1)  # импорт в Unreal перевернёт V обратно
    me = bpy.data.meshes.new(f"SM_Slice_{kind}")
    me.from_pydata(v.tolist(), [], t.tolist())
    me.uv_layers.new(name="UVMap").uv.foreach_set("vector", uv.astype(np.float32).ravel())
    me.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", np.concatenate([np.array(m["c"], np.float32) for m in parts]).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    me.materials.append(bpy.data.materials.get("Road" if kind == "Road" else "Ground") or bpy.data.materials.new("Road" if kind == "Road" else "Ground"))
    assert all(p.normal.z > 0 for p in me.polygons if p.area > 1), f"{kind}: перевёрнут"
    o = bpy.data.objects.new(me.name, me)
    bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(out, me.name + ".fbx"), use_selection=True, mesh_smooth_type="FACE", use_mesh_modifiers=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", colors_type="LINEAR")
    print(me.name, len(t))
items = {}
for prop, var, x, y, z, yaw, pitch, s, h in D["items"]:
    run = prop in ("Wall", "Fence")
    at = ((np.array((x, y, z)) - C) * 100).round(1).tolist()
    items.setdefault(f"{prop}_{var}", []).append(at + [round(np.degrees(yaw), 2), round(np.degrees(pitch), 2), s, 1 if run else s, 1 if run else round(s * h, 3)])
path = [((np.array(p[:3]) - C) * 100).round(1).tolist() + [round(np.degrees(p[3]), 2)] for p in D["path"]]
with open(os.path.join(out, "slice.json"), "w") as f:
    json.dump({"path": path, "items": items}, f, separators=(",", ":"))
