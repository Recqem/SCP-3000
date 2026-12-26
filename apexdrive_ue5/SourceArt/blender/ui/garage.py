"""Рендеры гаража и портретов машин для интерфейса. Это Blender (Cycles), не снимок игры.

garage.py <stage.json из Tests/dump_stage> <ракурс> <папка FBX машины> <кадр.png> [ключ=значение …]
Ракурс — имя из stage.json, "card" — машина на прозрачном фоне для карточки. Ключи: w, h, samples, open (двери, капот, багажник), paint=r,g,b, exposure, fstop, inside=x,y,z; для карточки fov и lift (для высоких машин: fov=36 lift=.2)
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import materials  # noqa: E402

stage, view, folder, target = sys.argv[1:5]
O = dict(w=1280, h=720, samples=32, open=0, paint="", exposure=0, fstop=0, inside="", beams=0, fov=33, lift=0)
O.update((k, v if k in ("paint", "inside") else float(v)) for k, v in (a.split("=", 1) for a in sys.argv[5:]))
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
S.render.engine, S.cycles.device = "CYCLES", "CPU"
S.world = bpy.data.worlds.new("World")
S.world.use_nodes = True
back = S.world.node_tree.nodes["Background"]
with open(stage) as f:
    D = json.load(f)


def flip(p):  # Unreal (Y вправо) -> Blender (Y влево)
    return Vector((p[0], -p[1], p[2]))


def surface(color, rough, metal, glow):
    m = bpy.data.materials.new("Stage")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value, b.inputs["Metallic"].default_value = rough, metal
    if glow:
        b.inputs["Emission Color"].default_value, b.inputs["Emission Strength"].default_value = (*color, 1), glow
    return m


def area(at, look, size, watts, color):
    l = bpy.data.lights.new("Area", "AREA")
    l.shape, l.size, l.size_y, l.energy, l.color = "RECTANGLE", size[0], size[1], watts, color
    o = bpy.data.objects.new("Area", l)
    o.location, o.rotation_euler = at, (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    S.collection.objects.link(o)


def room():
    for p in D["parts"]:
        if p["cylinder"]:
            bpy.ops.mesh.primitive_cylinder_add(radius=.5, depth=1, vertices=40)
        else:
            bpy.ops.mesh.primitive_cube_add(size=1)
        o = bpy.context.object
        o.location, o.scale = flip(p["pos"]), p["size"]
        o.rotation_euler = (0, -math.radians(p["pitch"]), -math.radians(p["yaw"]))
        o.data.materials.append(surface(p["color"], p["rough"], p["metal"], p["glow"]))
        if not p["glow"] and min(p["size"]) > .03:
            b = o.modifiers.new("Bevel", "BEVEL")
            b.width, b.segments = min(.012, min(p["size"]) * .2), 2
    for l in D["lamps"]:  # 683 лм/Вт только у зелёного, для белого источника Cycles хватает грубой доли
        at = flip(l["pos"])
        area(at, at + Vector((0, 0, -1)) if l["down"] else Vector((0, 0, .7)), (l["w"], l["h"]), l["lumens"] / 55, l["color"])
    back.inputs[1].default_value = 0


def car():
    with open(os.path.join(folder, "placement.json")) as f:
        spots = json.load(f)
    if O["paint"]:
        materials.get("Paint", tuple(float(k) for k in O["paint"].split(",")))
    for node, (x, y, z) in spots.items():
        before = set(bpy.data.objects)
        bpy.ops.wm.fbx_import(filepath=os.path.join(folder, node + ".fbx"))
        o = (set(bpy.data.objects) - before).pop()
        o.location = (x / 100, -y / 100, z / 100)
        if O["open"]:
            side = 1 if "_FL" in node or "_RL" in node else -1
            if node.startswith("Door"):
                o.rotation_euler = (0, 0, -side * math.radians(62 if "_F" in node else 58))
            elif node.startswith("Hood"):
                o.rotation_euler = (0, -math.radians(52), 0)
            elif node.startswith("Trunk"):
                o.rotation_euler = (0, math.radians(62), 0)
        for i, m in enumerate(o.data.materials):
            o.data.materials[i] = materials.get(m.name.split(".")[0], None)


car()
if view == "card":
    S.render.film_transparent = True
    back.inputs[0].default_value, back.inputs[1].default_value = (.55, .62, .72, 1), .35
    # Вытянутые софтбоксы дают длинные блики по кузову.
    area((1.5, 1.5, 5), (0, 0, .5), (6, 1.4), 520, (1, 1, 1))
    area((6, 4, 1.8), (0, 0, .7), (3.5, 1.0), 300, (.92, .96, 1))
    area((-5, 5, 2.6), (0, 0, .6), (4, 1.0), 260, (.55, .85, 1))
    area((0, -6, 2.5), (0, 0, .7), (6, 1.0), 220, (1, .62, .35))
    pose = dict(eye=[7.9, -5.0, 1.55], target=[0, 0, .62 + O["lift"]], fov=O["fov"], shift=0)
else:
    room()
    pose = D["poses"][view]
    if O["inside"]:
        k = [float(q) for q in O["inside"].split(",")]
        d = [a - b for a, b in zip(pose["target"], pose["eye"])]
        pose = dict(pose, eye=k, target=[a + b for a, b in zip(k, d)])
    if view == "interior":  # плафон: в игре его ставит AApexHUD::Aim
        area(flip(pose["eye"]) + Vector((.1, -.35, .12)), flip(pose["eye"]) + Vector((.9, -.35, -.6)), (.5, .5), 7, (1, .95, .88))
S.view_settings.view_transform, S.view_settings.look, S.view_settings.exposure = "AgX", "AgX - Medium High Contrast", O["exposure"]
cam = bpy.data.cameras.new("Cam")
cam.sensor_width, cam.lens, cam.clip_start, cam.shift_x = 36, 18 / math.tan(math.radians(pose["fov"] / 2)), .03, -pose["shift"]
if O["fstop"]:
    cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, pose["focus"], O["fstop"]
o = bpy.data.objects.new("Cam", cam)
o.location, o.rotation_euler = flip(pose["eye"]), (flip(pose["target"]) - flip(pose["eye"])).to_track_quat("-Z", "Y").to_euler()
S.collection.objects.link(o)
S.camera = o
S.render.resolution_x, S.render.resolution_y = int(O["w"]), int(O["h"])
S.cycles.samples, S.cycles.use_denoising, S.cycles.max_bounces = int(O["samples"]), True, 6
S.render.filepath = target
bpy.ops.render.render(write_still=True)
