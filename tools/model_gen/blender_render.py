"""Превью-рендер моделей SCP-3000 в Cycles (без интерфейса):

    blender -b --python tools/model_gen/blender_render.py -- head out.png [--volume] [--active] [--hd]

Кадры: head — голова крупно, coil — виток на дне. --active — активная форма: глаза светятся.
Сцену не сохраняет.
"""
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
BLEND = os.path.abspath(os.path.join(HERE, "..", "..", "assets", "models", "creature", "source", "scp3000.blend"))
args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
shot = args[0] if args else "head"
out = args[1] if len(args) > 1 else "/tmp/scp3000_render.png"
volume = "--volume" in args
active = "--active" in args
hd = "--hd" in args

bpy.ops.wm.open_mainfile(filepath=BLEND)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.cycles.samples = 64 if hd else 32
scene.cycles.use_denoising = True
scene.render.resolution_x, scene.render.resolution_y = (1600, 900) if hd else (960, 540)
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
try:
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium High Contrast"
except TypeError:
    pass

world = bpy.data.worlds.new("Abyss")
scene.world = world
try:
    world.use_nodes = True
except AttributeError:
    pass
bg = world.node_tree.nodes.get("Background") or world.node_tree.nodes.new("ShaderNodeBackground")
bg.inputs["Color"].default_value = (0.004, 0.018, 0.022, 1.0)
bg.inputs["Strength"].default_value = 1.0
out_node = next((n for n in world.node_tree.nodes if n.type == "OUTPUT_WORLD"), None) or world.node_tree.nodes.new("ShaderNodeOutputWorld")
world.node_tree.links.new(bg.outputs["Background"], out_node.inputs["Surface"])


def show(coll_name, flag):
    for o in bpy.data.collections[coll_name].all_objects:
        o.hide_render = not flag


def add_light(kind, loc, target, energy, color, size=None, spot=None):
    data = bpy.data.lights.new(kind.lower(), kind)
    data.energy = energy
    data.color = color
    if size is not None:
        data.size = size
    if spot is not None:
        data.spot_size, data.spot_blend = spot
    obj = bpy.data.objects.new(kind.lower(), data)
    scene.collection.objects.link(obj)
    obj.location = loc
    direction = Vector(target) - Vector(loc)
    obj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return obj


def camera(loc, target, lens=50):
    cam = bpy.data.cameras.new("cam")
    cam.lens = lens
    obj = bpy.data.objects.new("cam", cam)
    scene.collection.objects.link(obj)
    obj.location = loc
    obj.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    scene.camera = obj


def water_volume(center, size, density):
    bpy.ops.mesh.primitive_cube_add(size=1, location=center)
    cube = bpy.context.active_object
    cube.scale = (size, size, size)
    mat = bpy.data.materials.new("Water")
    nt = mat.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    vol = nt.nodes.new("ShaderNodeVolumePrincipled")
    vol.inputs["Color"].default_value = (0.45, 0.75, 0.78, 1)
    vol.inputs["Density"].default_value = density
    vol.inputs["Anisotropy"].default_value = 0.55
    outn = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    nt.links.new(vol.outputs["Volume"], outn.inputs["Volume"])
    cube.data.materials.append(mat)
    scene.cycles.volume_step_rate = 4.0


if active:
    # активная форма: глаза горят белым и подсвечивают морду
    eb = next(n for n in bpy.data.materials["SCP3000_Eye"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    eb.inputs["Emission Strength"].default_value = 14.0
    eyes = bpy.data.objects["Eyes"]
    for sx in (1.0, -1.0):
        mesh_pts = [v.co for v in eyes.data.vertices if v.co.x * sx > 0]
        c = sum(mesh_pts, Vector()) / len(mesh_pts)
        r = max((v - c).length for v in mesh_pts)
        lamp = bpy.data.lights.new("eye_glow", "POINT")
        lamp.energy, lamp.color, lamp.shadow_soft_size = 40.0, (0.92, 0.96, 1.0), 0.05
        lo = bpy.data.objects.new("eye_glow", lamp)
        scene.collection.objects.link(lo)
        lo.location = eyes.matrix_world @ (c + Vector((sx * (r + 0.07), 0.0, 0.0)))

if shot == "head":
    show("SCP3000_Coil", False)
    target = (0.0, -0.9, 0.05)
    camera((3.0, -6.3, 1.1), target, lens=45)
    # в активной форме прожектор слабее, чтобы было видно свечение глаз
    add_light("SPOT", (1.6, -4.8, 2.4), target, 350 if active else 900, (1.0, 0.93, 0.84), spot=(math.radians(55), 0.6))
    add_light("AREA", (-3.0, 1.5, 3.5), (0, -1.0, 0), 500, (0.55, 0.82, 0.92), size=3.0)
    add_light("AREA", (2.5, -1.0, -3.0), (0, -1.0, 0), 120, (0.3, 0.55, 0.6), size=4.0)
    if volume:
        water_volume((0, -2, 0), 30, 0.03)
else:
    show("SCP3000_Head", False)
    show("SCP3000_Body", False)
    bpy.ops.mesh.primitive_plane_add(size=300, location=(0, 0, 0))
    ground = bpy.context.active_object
    gm = bpy.data.materials.new("Seabed")
    gb = next(n for n in gm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    gb.inputs["Base Color"].default_value = (0.05, 0.045, 0.035, 1)
    gb.inputs["Roughness"].default_value = 1.0
    ground.data.materials.append(gm)
    target = (14.0, 0.0, 3.0)
    camera((44.0, -26.0, 9.0), target, lens=32)
    add_light("SPOT", (38.0, -20.0, 12.0), target, 60000, (1.0, 0.93, 0.84), spot=(math.radians(45), 0.7))
    add_light("AREA", (0.0, 20.0, 30.0), target, 6000, (0.45, 0.75, 0.85), size=20.0)
    if volume:
        water_volume((15, 0, 10), 120, 0.012)

bpy.ops.render.render(write_still=False)
bpy.data.images["Render Result"].save_render(filepath=out)
print("[scp] rendered", out, flush=True)
