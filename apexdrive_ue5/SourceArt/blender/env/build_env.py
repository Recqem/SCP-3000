"""Модели окружения -> FBX в сантиметрах для Content/Python/import_env.py.

build_env.py <папка leaves.json> <папка сканов Poly Haven> <куда> [имена ...]; без имён строит всё
"""
import os
import sys

import bpy
import numpy as np
from mathutils import Matrix

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from env import library, preview as P  # noqa: E402
from env.envmats import SCANS  # noqa: E402

leaves, scans, out, *only = sys.argv[1:]


def convex(name, points):
    """Выпуклая оболочка столкновений: Unreal узнаёт её по имени UCX_<меш>_NN."""
    import bmesh
    bm = bmesh.new()
    for p in points:
        bm.verts.new(p)
    r = bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=list({g for g in r["geom_interior"] + r["geom_unused"] if isinstance(g, bmesh.types.BMVert)}), context="VERTS")
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    return o


def box(lo, hi):
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def hulls(name, v):
    """Во что врезается машина: ствол, а не крона; у домов — стены без свесов."""
    kind = name.split("_")[0]
    lo, hi = v.min(0), v.max(0)
    if kind == "Tree":
        k = v[(v[:, 2] > .8) & (v[:, 2] < 1.6)]
        r = np.linalg.norm(k[:, :2] - np.median(k[:, :2], 0), axis=1)
        r, c = max(.12, np.percentile(r, 60)), np.median(k[:, :2], 0)
        return [[(c[0] + np.cos(a) * r, c[1] + np.sin(a) * r, z) for a in np.linspace(0, 2 * np.pi, 8, False) for z in (-.3, 3.0)]]
    if kind == "House":
        return {"0": [box((-3, -6, -2.5), (3, 6, 4.6)), box((3, -5.6, -2.5), (4.6, -2, 4.4))], "1": [box((-3.2, -7.5, -2.5), (3.2, 7.5, 5.1)), box((-2.4, 7.5, -2.5), (2.4, 11, 2.7))],
                "2": [box((-2.8, -5, -2.5), (2.8, 5, 4.4)), box((2.8, 1, -2.5), (6.4, 5.4, 4))]}[name[-1]]
    if kind == "Block":
        return [box((-11, -11, -2), (11, 11, hi[2] - 3))]
    if kind == "Wall":
        return [box((-2, -.32, -.35), (2, .32, 1.25))]
    if kind in ("Fence", "Rail"):
        return [box((-2, -.10, -.5), (2, .08, 1.2 if kind == "Fence" else .8))]
    if kind in ("Rock", "Log"):
        return [v[np.linspace(0, len(v) - 1, 400).astype(int)].tolist()]
    return []


def finish(me, leafy_scan):
    """Вторая развёртка — высота точки над землёй (м), по ней ветер качает растения; сканам нужен и цвет вершин."""
    n, loops = len(me.vertices), len(me.loops)
    v = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    idx = np.empty(loops, np.int32)
    me.loops.foreach_get("vertex_index", idx)
    uv = np.zeros((loops, 2), np.float32)
    uv[:, 0] = v[idx, 2]
    while len(me.uv_layers) > 1:
        me.uv_layers.remove(me.uv_layers[-1])
    keep = np.empty(loops * 2, np.float32)
    me.uv_layers[0].uv.foreach_get("vector", keep)
    me.uv_layers.new(name="Height").uv.foreach_set("vector", uv.ravel())
    me.uv_layers[0].uv.foreach_set("vector", keep)
    if "Color" not in me.color_attributes:
        for a in list(me.color_attributes):
            me.color_attributes.remove(a)
        c = np.ones((n, 4), np.float32)
        h = np.clip(v[:, 2] / max(v[:, 2].max(), .01), 0, 1)
        c[:, 0], c[:, 1], c[:, 2], c[:, 3] = h * leafy_scan, .5, .5 * h * leafy_scan, .35 + .65 * h if leafy_scan else 1
        me.color_attributes.new("Color", "FLOAT_COLOR", "POINT").data.foreach_set("color", c.ravel())
    me.color_attributes.active_color = me.color_attributes["Color"]
    return v


def export(name, me, leafy_scan=False):
    v = finish(me, leafy_scan)
    o = bpy.data.objects.new("SM_" + name, me)
    bpy.context.scene.collection.objects.link(o)
    group = [o] + [convex(f"UCX_SM_{name}_{i:02d}", h) for i, h in enumerate(hulls(name, v))]
    for m in me.materials:
        m.name = m.name.split(".")[0]
    bpy.ops.object.select_all(action="DESELECT")
    for k in group:
        k.data.transform(Matrix.Scale(100, 4))
        k.select_set(True)
    bpy.context.view_layer.objects.active = o
    bpy.context.scene.unit_settings.scale_length = .01
    path = os.path.join(out, f"SM_{name}.fbx")
    # colors_type LINEAR: в цвете вершин числа, а не цвет
    bpy.ops.export_scene.fbx(filepath=path, use_selection=True, mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL", colors_type="LINEAR")
    print(f"{name}: {len(me.polygons)} tris, {os.path.getsize(path) / 1e6:.1f} MB")
    bpy.context.scene.unit_settings.scale_length = 1  # иначе импортёр glTF увеличит следующий скан в 100 раз
    for k in group:
        bpy.data.objects.remove(k)


os.makedirs(out, exist_ok=True)
bpy.ops.wm.read_factory_settings(use_empty=True)
make = library.makers(leaves)
for n, f in make.items():
    if not only or n in only:
        export(n, P.to_mesh(n, f()))
for s, e in SCANS.items():
    if not only or set(only) & set(e["parts"]):
        for n, me in P.scan(s, scans).items():
            if not only or n in only:
                me.materials[0].name = s
                export(n, me, e["kind"] == "mask")
