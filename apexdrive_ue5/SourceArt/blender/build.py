"""Сборка машин: python build.py <id> [--render виды] [--step 0.014] [--export папка [--glb]] [--rig файл] [--open]

Нужен модуль bpy (pip install bpy) или Blender: blender -b -P build.py -- <id> ...
"""
import argparse
import importlib
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix  # noqa: E402
from scipy.sparse import coo_matrix  # noqa: E402
from scipy.sparse.csgraph import connected_components  # noqa: E402
import common  # noqa: E402
import materials  # noqa: E402
import mats  # noqa: E402
import parts  # noqa: E402
from builder import Builder  # noqa: E402
from shell import build_shell, join  # noqa: E402


def snapshot(B):
    return {(n, k): len(q) for n, node in B.nodes.items() for k, q in node.parts.items()}


def outside(B, old, limit=.012):
    """Детали салона, мотора и днища, которые вышли наружу сквозь кузов: (узел, материал) -> метры и место."""
    from scipy.spatial import cKDTree
    s, bad = B.shell, {}
    tree = cKDTree(s.v)
    low = s.z.min() + .03
    for n, node in B.nodes.items():
        if n.startswith(("Wheel", "Caliper")):
            continue
        for k, q in node.parts.items():
            v = [m.v for m in q[old.get((n, k), 0):] if len(m.v)]
            if not v:
                continue
            v = np.vstack(v)
            v = v[v[:, 2] > low + .06]
            if not len(v):
                continue
            d, i = tree.query(v)
            h = np.einsum("ij,ij->i", v - s.v[i], s.n[i])
            h[d > 2.5 * np.abs(h) + .02] = 0      # ближайшая точка сбоку, а не напротив
            j = h.argmax()
            if h[j] > limit:
                bad[n, k] = (round(float(h[j]), 3), v[j].round(2).tolist())
    return bad


def make(car, step):
    c = importlib.import_module("cars." + car).CAR
    B = Builder(build_shell(c, step))
    common.hinges(B, c)
    c["exterior"](B, c)
    old = snapshot(B)
    if "cabin" in c:
        parts.wheels(B, c)
        parts.interior(B, c)
        parts.liner(B, c, c["glass_fields"])
        parts.engine_bay(B, c)
        parts.underbody(B, c)
        for key, value in outside(B, old).items():
            print("OUTSIDE", car, *key, *value)
    B.finish_body()
    return c, B


def face_uv(m):
    """0..1 на каждую отдельную пластину; u вправо для водителя, v вверх."""
    ids = np.unique(np.round(m.v, 5), axis=0, return_inverse=True)[1].ravel()
    e = np.concatenate([m.t[:, :2], m.t[:, 1:]])
    n = ids.max() + 1
    part = connected_components(coo_matrix((np.ones(len(e)), (ids[e[:, 0]], ids[e[:, 1]])), (n, n)), False)[1][ids]
    uv = np.zeros((len(m.v), 2))
    for k in np.unique(part):
        i = part == k
        p = m.v[i][:, 1:]
        lo, size = p.min(0), np.maximum(np.ptp(p, axis=0), 1e-6)
        uv[i] = (p - lo) / size
        uv[i, 0] = 1 - uv[i, 0]
    return uv


def split(B):
    """Узлы на экспорт: прозрачные слоты отделяются в <узел>_Glass, потому что Nanite их не рисует."""
    for node in B.nodes.values():
        solid = {k: v for k, v in node.parts.items() if k not in mats.CLEAR}
        clear = {k: v for k, v in node.parts.items() if k in mats.CLEAR}
        if solid:
            yield node.name, node, solid
        if clear:
            yield node.name + "_Glass", node, clear


def to_blender(B, c):
    objects, paint = {}, c.get("paint")
    size = (c["front"] - c["rear"], c["width"])
    for title, node, slots in split(B):
        names = list(slots)
        meshes = [join(slots[k]) for k in names if slots[k]]
        names = [k for k in names if slots[k]]
        if not meshes:
            continue
        m = join(meshes)
        me = bpy.data.meshes.new(title)
        me.vertices.add(len(m.v))
        me.vertices.foreach_set("co", (m.v - node.pivot).astype(np.float32).ravel())
        k = len(m.t)
        me.loops.add(k * 3)
        me.loops.foreach_set("vertex_index", m.t.astype(np.int32).ravel())
        me.polygons.add(k)
        me.polygons.foreach_set("loop_start", np.arange(k, dtype=np.int32) * 3)
        me.polygons.foreach_set("material_index", np.repeat(np.arange(len(meshes)), [len(x.t) for x in meshes]).astype(np.int32))
        for name in names:
            me.materials.append(materials.get(name, paint))
        uv = me.uv_layers.new(name="UVMap")
        # Развёртка: проекция по преобладающей оси нормали, 1 единица = 1 м (текстуры тайлятся).
        n, p = np.abs(m.n[m.t].mean(1)), m.v[m.t]
        ax = n.argmax(1)
        pick = np.array([[1, 2], [0, 2], [0, 1]])[ax]
        co = np.take_along_axis(p, pick[:, None, :].repeat(3, 1), 2)
        first = 0
        for name, x in zip(names, meshes):
            if name in mats.FACE:
                co[first:first + len(x.t)] = face_uv(x)[x.t]
            first += len(x.t)
        uv.data.foreach_set("uv", co.astype(np.float32).ravel())
        plan = me.uv_layers.new(name="Livery")  # вид сверху на всю машину: полосы и винил
        plan.data.foreach_set("uv", np.dstack([(p[..., 0] - c["rear"]) / size[0], .5 - p[..., 1] / size[1]]).astype(np.float32).ravel())
        me.update(calc_edges=True)
        me.normals_split_custom_set_from_vertices(m.n.astype(np.float32).tolist())
        o = bpy.data.objects.new(title, me)
        o.location = node.pivot
        bpy.context.scene.collection.objects.link(o)
        objects[title] = o
    return objects


def export(car, objects, folder, glb):
    """Каждый узел — отдельный FBX с началом координат на своей оси; по --glb ещё и вся машина одним файлом."""
    out = os.path.join(folder, car)
    os.makedirs(out, exist_ok=True)
    if glb:
        bpy.ops.object.select_all(action="SELECT")
        bpy.ops.export_scene.gltf(filepath=os.path.join(out, f"{car}.glb"), use_selection=True, export_format="GLB")
    # Вершины пишем сразу в сантиметрах: обычный импортёр Unreal единицы файла не пересчитывает.
    units = bpy.context.scene.unit_settings
    metre, units.scale_length = units.scale_length, .01
    for name, o in objects.items():
        bpy.ops.object.select_all(action="DESELECT")
        o.data.transform(Matrix.Scale(100, 4))
        keep, o.location = o.location.copy(), (0, 0, 0)
        bpy.context.view_layer.update()
        o.select_set(True)
        bpy.ops.export_scene.fbx(filepath=os.path.join(out, f"{name}.fbx"), use_selection=True, mesh_smooth_type="FACE", use_mesh_modifiers=False, add_leaf_bones=False, bake_anim=False, apply_scale_options="FBX_SCALE_ALL")
        o.data.transform(Matrix.Scale(.01, 4))
        o.location = keep
    units.scale_length = metre
    # Где стоит каждый узел, в координатах Unreal (Y вправо, сантиметры): по этому файлу машина собирается в редакторе.
    with open(os.path.join(out, "placement.json"), "w") as f:
        json.dump({name: [round(k * 100, 3) for k in (o.location.x, -o.location.y, o.location.z)] for name, o in objects.items()}, f, indent=1)


def rig_row(c, B):
    """Строка таблицы CarRig.inl: оси в координатах UE (Y вправо), метры."""
    def p(v):
        return "{%.4f, %.4f, %.4f}" % (v[0], -v[1] + 0.0, v[2])
    k = c["cabin"]
    order = ["Door_FL", "Door_FR", "Door_RL", "Door_RR", "Hood", "Trunk", "SteeringWheel", "Pedal_Throttle", "Pedal_Brake"]
    # У двухдверной машины задних дверей нет: узел пустой, ось берётся от передней двери.
    fields = [p(B.nodes[n if n in B.nodes else n.replace("Door_R", "Door_F")].pivot) for n in order]
    dx, dz = k.get("shift", (0, 0))
    eye = (k["front_seat"][0] - .07 + dx, .37, k["front_seat"][1] + .70 + dz)
    mir = c["mirror"]
    return '{"%s", %.4f, {{%s}}, %.0f, %s, %s, %s, %.1f, %d, %d},' % (c["id"], c["wheelbase"], ", ".join(fields), c["hinges"].get("trunk_angle", 70), p(eye), p((mir[0], mir[1], mir[2])), p((k["inner_mirror"][0] + dx, 0, k["inner_mirror"][1] + dz)), c["style"].get("wheel_tilt", 24), c["style"].get("cluster", 0), {"gull": 1, "butterfly": 2}.get(c.get("door_kind"), 0))


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    a = argparse.ArgumentParser()
    a.add_argument("car")
    a.add_argument("--render", default="")
    a.add_argument("--out", default=".")
    a.add_argument("--step", type=float, default=.014)
    a.add_argument("--size", default="1280x720")
    a.add_argument("--samples", type=int, default=48)
    a.add_argument("--export", default="")
    a.add_argument("--glb", action="store_true")
    a.add_argument("--rig", default="", help="куда записать строку таблицы узлов")
    a.add_argument("--open", action="store_true")
    a = a.parse_args(argv)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c, B = make(a.car, a.step)
    objects = to_blender(B, c)
    print(a.car, "triangles:", sum(len(o.data.polygons) for o in objects.values()), "nodes:", ", ".join(objects))
    if a.rig:
        with open(a.rig, "w") as f:
            f.write(rig_row(c, B) + "\n")
    if a.export:
        export(a.car, objects, a.export, a.glb)
    if a.open:
        for name, o in objects.items():
            node = B.nodes[name.replace("_Glass", "")]
            if node.axis:
                if isinstance(node.axis, str):
                    o.rotation_euler["xyz".index(node.axis)] = np.radians(node.limit)
                else:
                    o.rotation_mode = "AXIS_ANGLE"
                    o.rotation_axis_angle = (np.radians(node.limit), *node.axis)
    if a.render:
        import render
        render.studio()
        for view in a.render.split(","):
            render.shot(os.path.abspath(os.path.join(a.out, f"{a.car}_{view}.png")), view, tuple(map(int, a.size.split("x"))), a.samples, c["cabin"].get("shift", (0, 0)))


if __name__ == "__main__":
    main()
