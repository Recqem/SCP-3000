"""Рендер куска игрового мира в Blender (Cycles): те же дороги, расстановка, модели и шейдеры, что идут в Unreal. Это не снимок игры.

scene.py <slice.json> <папка leaves.json> <папка сканов Poly Haven> <небо.hdr> <кадр.png> [ключ=значение …]
Ключи: along, side, up, look, aim, lens, w, h, samples, wet, sunaz, sunel, sun, sky, exposure, car=<папка FBX>, at, lane, haze
"""
import json
import math
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import library, preview as P  # noqa: E402
from env.envmats import SCANS  # noqa: E402

slice_, leaves, scans, hdr, target = sys.argv[1:6]
O = dict(along=-14, side=-1.8, up=1.25, look=30, aim=1.6, lens=30, w=1280, h=720, samples=32, wet=0, sunaz=25, sunel=22, sun=6, sky=1, exposure=.35, car="", at=0, lane=1.8, haze=0, paint="", yaw=0)
O.update((k, v if k in ("car", "paint") else float(v)) for k, v in (a.split("=", 1) for a in sys.argv[6:]))
bpy.ops.wm.read_factory_settings(use_empty=True)
with open(slice_) as f:
    D = json.load(f)
C = np.array(D["center"][:3])


def ground(m):
    me = bpy.data.meshes.new(m["name"])
    v = (np.array(m["v"]) - C) * (1, -1, 1)  # Unreal -> Blender
    t = np.array(m["t"]).reshape(-1, 3)      # отражение по Y уже превращает левый обход в правый
    me.from_pydata(v.tolist(), [], t.tolist())
    uv = np.array(m["uv"])[t.ravel()]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", (uv * (1, -1)).astype(np.float32).ravel())
    c = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    c.data.foreach_set("color", np.array(m["c"], np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(t), bool))
    me.materials.append(ROAD if m["name"] == "Road" else GROUND)
    bpy.context.scene.collection.objects.link(bpy.data.objects.new(m["name"], me))


ROAD, GROUND = P.road(O["wet"]), P.ground(O["wet"])
for m in D["meshes"]:
    if "v" in m:
        ground(m)
make, meshes = library.makers(leaves), {}
used = {f"{i[0]}_{i[1]}" for i in D["items"]}
for name in SCANS:
    if used & set(SCANS[name]["parts"]):
        meshes.update(P.scan(name, scans))
for n in used - set(meshes):
    meshes[n] = P.to_mesh(n, make[n]())
for prop, var, x, y, z, yaw, pitch, s, h in D["items"]:
    o = bpy.data.objects.new(prop, meshes[f"{prop}_{var}"])
    o.location = (x - C[0], -(y - C[1]), z - C[2])
    o.rotation_euler = (0, -pitch, -yaw)
    o.scale = (s, 1, 1) if prop in ("Wall", "Fence") else (s, s, s * h)
    bpy.context.scene.collection.objects.link(o)


def path(d, side):
    """Точка на дороге: d метров от центра куска, side метров вправо."""
    i = min(max((d + 120) / 2, 0), 119.99)
    a, b = np.array(D["path"][int(i)]), np.array(D["path"][int(i) + 1])
    p = a + (b - a) * (i - int(i))
    x, y = p[0] - math.sin(p[3]) * side - C[0], p[1] + math.cos(p[3]) * side - C[1]
    return np.array([x, -y, p[2] - C[2]]), -p[3]


def car(folder, d, side, turn=0.0):
    import materials
    with open(os.path.join(folder, "placement.json")) as f:
        spots = json.load(f)
    at, yaw = path(d, side)
    front = path(d + 1.5, side)[0] - path(d - 1.5, side)[0]
    e = bpy.data.objects.new("Car", None)
    e.location, e.rotation_euler = at, (0, -math.atan2(front[2], math.hypot(front[0], front[1])), yaw + turn)
    bpy.context.scene.collection.objects.link(e)
    if O["paint"]:
        materials.get("Paint", tuple(float(k) for k in O["paint"].split(",")))
    for node, (x, y, z) in spots.items():
        before = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=os.path.join(folder, node + ".fbx"))
        o = (set(bpy.data.objects) - before).pop()
        o.parent, o.location = e, (x / 100, -y / 100, z / 100)
        for i, m in enumerate(o.data.materials):
            o.data.materials[i] = materials.get(m.name.split(".")[0], None)


if O["car"]:
    car(O["car"], O["at"], O["lane"], O["yaw"])
P.sky(hdr, 144 - O["sunaz"], O["sky"], (O["sunaz"], O["sunel"], O["sun"]) if O["sun"] else None)
if O["haze"]:  # дымка: тонкий объём над землёй
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 25))
    b = bpy.context.object
    b.scale = (900, 900, 90)
    m = bpy.data.materials.new("Haze")
    m.use_nodes = True
    m.node_tree.nodes.clear()
    v, end = m.node_tree.nodes.new("ShaderNodeVolumeScatter"), m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    v.inputs["Density"].default_value, v.inputs["Anisotropy"].default_value = O["haze"], .55
    m.node_tree.links.new(v.outputs[0], end.inputs["Volume"])
    b.data.materials.append(m)
    bpy.context.scene.cycles.volume_bounces = 0
pos, _ = path(O["along"], O["side"])
aim, _ = path(O["along"] + O["look"], O["side"] * .3)
pos[2] += O["up"]
aim[2] += O["aim"]
P.shot(target, pos, aim, O["lens"], (int(O["w"]), int(O["h"])), int(O["samples"]), exposure=O["exposure"])
