"""Рендер модели в Cycles для проверки: свет студии, ракурс по имени."""
import math
import bpy
from mathutils import Vector

VIEWS = {"front": ((6.0, 3.6, 1.55), (.1, 0, .62), 50), "rear": ((-6.0, 3.6, 1.55), (-.1, 0, .66), 50), "side": ((0, 11, .75), (-.12, 0, .72), 72),
         "nose": ((11, 0, .8), (0, 0, .7), 135), "tail": ((-11, 0, .9), (0, 0, .75), 135), "cockpit": ((-.22, .37, 1.17), (.9, .12, .92), 17), "cabin": ((.42, .0, 1.22), (-1, 0, .62), 14), "bay": ((2.7, 1.0, 2.0), (1.45, 0, .7), 45), "wheel": ((1.9, 2.6, .5), (1.49, .8, .36), 60),
         "open": ((5.2, 5.0, 2.6), (.0, 0, .65), 45), "under": ((1.2, 2.2, -2.6), (-.1, 0, .2), 24), "top": ((.6, 0, 11), (-.1, 0, 0), 70)}


def studio():
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    s.cycles.device = "CPU"
    s.view_settings.view_transform = "AgX"
    w = bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.55, .6, .68, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = .55
    bpy.ops.mesh.primitive_plane_add(size=80)
    g = bpy.data.materials.new("Ground")
    g.use_nodes = True
    b = g.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (.10, .10, .105, 1)
    b.inputs["Roughness"].default_value = .35
    bpy.context.object.data.materials.append(g)
    for loc, size, power in (((0, 0, 6), (7, 2.2), 650), ((5, 6, 3), (4, 1.2), 420), ((-6, 5, 3), (4, 1.2), 420), ((0, -7, 3), (8, 1.5), 300)):
        l = bpy.data.lights.new("a", "AREA")
        l.shape, l.size, l.size_y, l.energy = "RECTANGLE", size[0], size[1], power
        o = bpy.data.objects.new("a", l)
        o.location = loc
        o.rotation_euler = (Vector((0, 0, .5)) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
        s.collection.objects.link(o)


def shot(path, view, size=(1280, 720), samples=48, shift=(0, 0)):
    s = bpy.context.scene
    bpy.data.objects["Plane"].hide_render = view == "under"
    pos, at, lens = VIEWS[view] if isinstance(view, str) else view
    if view in ("cockpit", "cabin"):   # салон сдвинут относительно базовой посадки
        pos, at = ((p[0] + shift[0], p[1], p[2] + shift[1]) for p in (pos, at))
    cam = bpy.data.cameras.new("c")
    cam.lens, cam.clip_start = lens, .02
    o = bpy.data.objects.new("c", cam)
    o.location = pos
    d = Vector(at) - Vector(pos)
    o.rotation_euler = d.to_track_quat("-Z", "Y").to_euler() if abs(d.normalized().z) < .98 else (0, 0, math.radians(-90))
    s.collection.objects.link(o)
    s.camera = o
    s.render.resolution_x, s.render.resolution_y = size
    s.cycles.samples, s.cycles.use_denoising = samples, True
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
