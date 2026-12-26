"""Рендер куска игрового мира в Blender (Cycles): те же дороги, расстановка, модели и шейдеры, что идут в Unreal. Это не снимок игры.

scene.py <slice.json> <папка leaves.json> <папка сканов Poly Haven> <небо.hdr> <кадр.png> [ключ=значение …]
sunfrom — солнце относительно машины (0 — спереди, 90 — слева). Камера от машины: cx, cy, cz и tx, ty, tz (метры, X вперёд, Y влево). Погода и ночь: lamps (фонари, Вт), beams (фары, Вт), rain (капли), snow (0..1).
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
O = dict(along=-14, side=-1.8, up=1.25, look=30, aim=1.6, lens=30, w=1280, h=720, samples=32, wet=0, sunaz=25, sunel=22, sun=6, sky=1, exposure=.35, car="", at=0, lane=1.8, haze=0, paint="", yaw=0, cx=0, cy=0, cz=0, tx=0, ty=0, tz=.6, lamps=0, beams=0, rain=0, snow=0, seed=1, focus=0, fstop=0, shiftx=0, shifty=0, sunfrom=0, sunr=1, sung=.80, sunb=.56)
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


def ground_z(p):
    """Высота дороги под точкой: у полотна есть поперечный уклон, осевая линия его не знает."""
    best = None
    for o in bpy.data.objects:
        if o.name.split(".")[0] in ("Road", "Verge"):
            ok, hit, _, _ = o.ray_cast((p[0], p[1], p[2] + 3), (0, 0, -1), distance=8)
            if ok and (best is None or hit[2] > best):
                best = hit[2]
    return p[2] if best is None else best


def car(folder, d, side, turn=0.0):
    import materials
    with open(os.path.join(folder, "placement.json")) as f:
        spots = json.load(f)
    at, yaw = path(d, side)
    bpy.context.view_layer.update()
    c, s = math.cos(yaw + turn), math.sin(yaw + turn)
    z = [ground_z(at + (x * c - y * s, x * s + y * c, 0)) for x, y in ((1.45, .8), (1.45, -.8), (-1.45, .8), (-1.45, -.8))]  # четыре колеса
    pitch, roll = math.atan2(z[2] + z[3] - z[0] - z[1], 5.8), math.atan2(z[0] + z[2] - z[1] - z[3], 3.2)
    at[2] = sum(z) / 4
    e = bpy.data.objects.new("Car", None)
    e.location, e.rotation_euler = at, (roll, pitch, yaw + turn)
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
if O["sunfrom"]:
    O["sunaz"] = math.degrees(path(O["at"], O["lane"])[1]) + O["sunfrom"]
P.sky(hdr, 144 - O["sunaz"], O["sky"], (O["sunaz"], O["sunel"], O["sun"]) if O["sun"] else None)
if O["sun"]:
    bpy.data.lights["Sun"].color = (O["sunr"], O["sung"], O["sunb"])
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


def winter(k):
    """Снег ложится сверху: белит цвет там, где поверхность смотрит в небо, крупный шум оставляет проталины."""
    for m in bpy.data.materials:
        if not m.use_nodes or m.name.split(".")[0] in CAR_MATS:
            continue
        t, road = m.node_tree, m is ROAD
        geo, sep = t.nodes.new("ShaderNodeNewGeometry"), t.nodes.new("ShaderNodeSeparateXYZ")
        t.links.new(geo.outputs["Normal"], sep.inputs[0])
        up, noise, mul = t.nodes.new("ShaderNodeMapRange"), t.nodes.new("ShaderNodeTexNoise"), t.nodes.new("ShaderNodeMath")
        up.inputs["From Min"].default_value, up.inputs["From Max"].default_value = (-.6, .5) if "eaf" in m.name or "ern" in m.name or "rass" in m.name else (.15, .6)
        up.inputs["To Max"].default_value = k * (.75 if road else 1)
        noise.inputs["Scale"].default_value, noise.inputs["Detail"].default_value = (.45 if road else .8), 6
        t.links.new(geo.outputs["Position"], noise.inputs["Vector"])
        ramp = t.nodes.new("ShaderNodeMapRange")
        ramp.inputs["From Min"].default_value, ramp.inputs["From Max"].default_value = (.40, .62) if road else (.22, .40)
        t.links.new(noise.outputs[0], ramp.inputs[0])
        t.links.new(sep.outputs[2], up.inputs[0])
        mul.operation = "MULTIPLY"
        t.links.new(up.outputs[0], mul.inputs[0])
        t.links.new(ramp.outputs[0], mul.inputs[1])
        for n in list(t.nodes):
            sock = n.inputs.get("Base Color") or (n.inputs.get("Color") if n.type in ("BSDF_DIFFUSE", "BSDF_TRANSLUCENT") else None)
            if n.type not in ("BSDF_PRINCIPLED", "BSDF_DIFFUSE", "BSDF_TRANSLUCENT") or sock is None:
                continue
            mix = t.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.inputs[7].default_value = (.86, .90, .96, 1)
            if sock.links:
                t.links.new(sock.links[0].from_socket, mix.inputs[6])
            else:
                mix.inputs[6].default_value = sock.default_value
            t.links.new(mul.outputs[0], mix.inputs[0])
            t.links.new(mix.outputs[2], sock)


def glow(name, color, power):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes.clear()
    e, end = m.node_tree.nodes.new("ShaderNodeEmission"), m.node_tree.nodes.new("ShaderNodeOutputMaterial")
    e.inputs[0].default_value, e.inputs[1].default_value = (*color, 1), power
    m.node_tree.links.new(e.outputs[0], end.inputs[0])
    return m


def light(kind, at, look, energy, color, size=.3, angle=0):
    from mathutils import Vector
    l = bpy.data.lights.new(kind, kind)
    l.energy, l.color = energy, color
    if kind == "SPOT":
        l.spot_size, l.spot_blend, l.shadow_soft_size = math.radians(angle), .6, size
    else:
        l.shape, l.size, l.size_y = "RECTANGLE", size, size * .4
    o = bpy.data.objects.new(kind, l)
    o.location, o.rotation_euler = at, (Vector(look) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)


def drops(n, eye, aim, seed):
    """Капли с хвостом за время выдержки, только в кадре."""
    rng = np.random.default_rng(int(seed))
    f = (aim - eye) / np.linalg.norm(aim - eye)
    right = np.cross(f, (0, 0, 1))
    dist = 1.5 + 26 * rng.random(int(n)) ** .7
    p = eye + f * dist[:, None] + right * ((rng.random(int(n)) - .5) * dist * 1.9)[:, None] + np.array((0, 0, 1.0)) * ((rng.random(int(n)) - .45) * dist * 1.1)[:, None]
    tail, w = np.array((.03, .05, .30)), right * .0011
    v = np.concatenate([p - w, p + w, p + w + tail, p - w + tail])
    k, me = len(p), bpy.data.meshes.new("Rain")
    me.from_pydata(v.tolist(), [], [(i, i + k, i + 2 * k, i + 3 * k) for i in range(k)])
    me.materials.append(glow("Drop", (.72, .82, 1), O["rainglow"] if "rainglow" in O else .5))
    bpy.context.scene.collection.objects.link(bpy.data.objects.new("Rain", me))


CAR_MATS = {m.name.split(".")[0] for o in bpy.data.objects if o.parent for m in getattr(o.data, "materials", []) if m} if O["car"] else set()
base, yaw = path(O["at"], O["lane"])
base[2] = bpy.data.objects["Car"].location.z if O["car"] else base[2]
yaw += O["yaw"]
c, s_ = math.cos(yaw), math.sin(yaw)


def local(x, y, z):
    return base + (x * c - y * s_, x * s_ + y * c, z)


if O["snow"]:
    winter(O["snow"])
if O["lamps"]:
    pole, head = bpy.data.materials.new("Pole"), glow("LampHead", (1, .74, .46), 60)
    pole.diffuse_color = (.05, .05, .05, 1)
    for i, d in enumerate(range(-96, 108, 24)):
        side = D["width"] / 2 + 1.6
        for sgn in (-1, 1):
            foot, _ = path(d + (12 if sgn > 0 else 0), side * sgn)
            top, _ = path(d + (12 if sgn > 0 else 0), (side - 2.2) * sgn)
            bpy.ops.mesh.primitive_cylinder_add(radius=.07, depth=8, location=foot + (0, 0, 4), vertices=12)
            bpy.context.object.data.materials.append(pole)
            bpy.ops.mesh.primitive_cube_add(size=1, location=top + (0, 0, 8.02))
            bpy.context.object.scale = (.7, .3, .06)
            bpy.context.object.data.materials.append(head)
            light("AREA", top + (0, 0, 7.95), top, O["lamps"], (1, .74, .46), .8)
if O["beams"]:
    for y in (-.72, .72):
        light("SPOT", local(2.42, y, .68), local(22, y * 1.3, -.1), O["beams"], (.86, .93, 1), .05, 62)
if O["cx"] or O["cy"]:
    pos, aim = local(O["cx"], O["cy"], O["cz"]), local(O["tx"], O["ty"], O["tz"])
else:
    pos, _ = path(O["along"], O["side"])
    aim, _ = path(O["along"] + O["look"], O["side"] * .3)
    pos[2] += O["up"]
    aim[2] += O["aim"]
if O["rain"]:
    drops(O["rain"], pos, aim, O["seed"])
P.shot(target, pos, aim, O["lens"], (int(O["w"]), int(O["h"])), int(O["samples"]), exposure=O["exposure"], focus=O["focus"], fstop=O["fstop"], shift=(O["shiftx"], O["shifty"]))
