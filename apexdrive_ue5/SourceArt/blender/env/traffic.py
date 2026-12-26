"""Машины трафика: готовая модель одним мешем, упрощённая, стёкла непрозрачные (Nanite не рисует прозрачность).

traffic.py <папка FBX машины> <куда>
"""
import json
import os
import sys

import bpy
from mathutils import Matrix

src, out = sys.argv[1].rstrip("/"), sys.argv[2]
car = os.path.basename(src)
SKIP = ("Pedal_", "SteeringWheel")
# за тёмным стеклом и под закрытым капотом ничего не видно
HIDDEN = ("LightGlass", "LightRed", "Carpet", "Belt", "Leather", "LeatherAccent", "LeatherSand", "Alcantara", "Fabric", "Cluster", "Screen", "Engine", "EngineCover", "EngineRed")
bpy.ops.wm.read_factory_settings(use_empty=True)
with open(os.path.join(src, "placement.json")) as f:
    spots = json.load(f)
for node, (x, y, z) in spots.items():
    if node.startswith(SKIP):
        continue
    before = set(bpy.data.objects)
    bpy.ops.wm.fbx_import(filepath=os.path.join(src, node + ".fbx"))
    o = (set(bpy.data.objects) - before).pop()
    glass = node.endswith("_Glass")
    k = 1.0 if glass else .13
    if len(o.data.polygons) > 3000 and not glass:
        m = o.modifiers.new("d", "DECIMATE")
        m.ratio = k
        bpy.context.view_layer.objects.active = o
        o.select_set(True)
        bpy.ops.object.modifier_apply(modifier="d")
        o.select_set(False)
    o.data.transform(Matrix.Translation((x / 100, -y / 100, z / 100)) @ o.matrix_world.to_3x3().to_4x4())
    o.matrix_world = Matrix()
    for i, m in enumerate(o.data.materials):
        name = m.name.split(".")[0]
        if name in ("Glass", "GlassDark"):
            name = "Pane"
        elif name in HIDDEN:
            name = "Drop"
        o.data.materials[i] = bpy.data.materials.get("_" + name) or bpy.data.materials.new("_" + name)
bpy.ops.object.select_all(action="SELECT")
body = next(o for o in bpy.data.objects if o.type == "MESH")
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
me = body.data
import bmesh  # noqa: E402

bm = bmesh.new()
bm.from_mesh(me)
drop = {i for i, m in enumerate(me.materials) if m.name == "_Drop"}
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in drop], context="FACES")
bm.to_mesh(me)
bm.free()
bpy.ops.object.material_slot_remove_unused()
for m in me.materials:
    old = bpy.data.materials.get(m.name[1:])
    if old:
        old.name = "x" + old.name
    m.name = m.name[1:]
body.name = f"SM_Traffic_{car}"
xs = [v.co for v in me.vertices]
lo, hi = ([f(c[i] for c in xs) for i in range(3)] for f in (min, max))
hull = bpy.data.meshes.new("h")
bm = bmesh.new()
bmesh.ops.create_cube(bm, size=1)
bm.to_mesh(hull)
bm.free()
hull.transform(Matrix.Translation([(a + b) / 2 for a, b in zip(lo, hi)]) @ Matrix.Diagonal([(b - a) * .96 for a, b in zip(lo, hi)] + [1]))
h = bpy.data.objects.new(f"UCX_SM_Traffic_{car}_00", hull)
bpy.context.scene.collection.objects.link(h)
for o in (body, h):
    o.data.transform(Matrix.Scale(100, 4))
    o.select_set(True)
bpy.context.scene.unit_settings.scale_length = .01
path = os.path.join(out, f"SM_Traffic_{car}.fbx")
bpy.ops.export_scene.fbx(filepath=path, use_selection=True, mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL")
print(car, len(me.polygons), "tris", [m.name for m in me.materials], [round(b - a, 2) for a, b in zip(lo, hi)], round(lo[2], 3), f"{os.path.getsize(path) / 1e6:.1f} MB")
