"""Те же материалы окружения для рендера в Blender: проверка до импорта в Unreal."""
import glob
import math
import os
import re
import sys

import bpy
import numpy as np
from env.envmats import ENV, GROUND, MASK, ROAD, SCANS

sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), *[".."] * 3, "Content", "Python"))
import apex_env_hlsl as H  # noqa: E402

TEX = os.environ.get("APEX_ENV_TEXTURES", "")


def find(name, kind):
    f = glob.glob(os.path.join(TEX, f"T_{name}_{kind}.*"))
    return f[0] if f else None


class Nodes:
    def __init__(self, name):
        self.m = bpy.data.materials.new(name)
        self.m.use_nodes = True
        self.t = self.m.node_tree
        self.b = self.t.nodes["Principled BSDF"]
        self.link = self.t.links.new

    def add(self, kind, **inputs):
        n = self.t.nodes.new("ShaderNode" + kind)
        for k, v in inputs.items():
            if isinstance(v, bpy.types.NodeSocket):
                self.link(v, n.inputs[int(k[1:]) if k[0] == "_" else k])
            else:
                n.inputs[int(k[1:]) if k[0] == "_" else k].default_value = v
        return n

    def math(self, op, a, b=0.0, c=0.0, clamp=False):
        n = self.add("Math", _0=a, _1=b, _2=c)
        n.operation, n.use_clamp = op, clamp
        return n.outputs[0]

    def mix(self, a, b, f, mode="MIX"):
        n = self.t.nodes.new("ShaderNodeMix")
        n.data_type, n.blend_type = "RGBA", mode
        for i, v in ((0, f), (6, a), (7, b)):
            if isinstance(v, bpy.types.NodeSocket):
                self.link(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v if i == 0 else (*v[:3], 1)
        return n.outputs[2]

    def image(self, path, uv, color, scale=1.0):
        n = self.t.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path, check_existing=True)
        n.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        m = self.add("Mapping", _0=uv)
        m.inputs["Scale"].default_value = (scale,) * 3
        self.link(m.outputs[0], n.inputs[0])
        return n.outputs[0]

    def pbr(self, tex, uv, scale=1.0):
        """Цвет, нормаль (DirectX) и ORM одного набора."""
        c = self.image(find(tex, "C"), uv, True, scale)
        n = self.image(find(tex, "N"), uv, False, scale) if find(tex, "N") else None
        o = self.image(find(tex, "ORM"), uv, False, scale) if find(tex, "ORM") else None
        return c, n, o

    def normal(self, n, power=1.0, flip=True):
        if flip:
            c = self.t.nodes.new("ShaderNodeRGBCurve")
            c.mapping.curves[1].points[0].location, c.mapping.curves[1].points[1].location = (0, 1), (1, 0)
            self.link(n, c.inputs["Color"])
            n = c.outputs[0]
        k = self.add("NormalMap", Strength=power, Color=n)
        self.link(k.outputs[0], self.b.inputs["Normal"])


class Expr:
    """Значение в графе узлов: число, вектор или сокет. Операторы создают узлы Math и Vector Math."""

    def __init__(self, g, v, vec):
        self.g, self.v, self.vec = g, v, vec

    def op(self, name, *others):
        args = [self] + [o if isinstance(o, Expr) else Expr(self.g, float(o), False) for o in others]
        vec = any(a.vec for a in args)
        n = self.g.t.nodes.new("ShaderNodeVectorMath" if vec else "ShaderNodeMath")
        n.operation = name
        for i, a in enumerate(args):
            if isinstance(a.v, bpy.types.NodeSocket):
                self.g.link(a.v, n.inputs[i])
            else:
                n.inputs[i].default_value = (a.v,) * 3 if vec and not a.vec else a.v
        return Expr(self.g, n.outputs[0], vec)

    def __add__(self, o): return self.op("ADD", o)
    def __sub__(self, o): return self.op("SUBTRACT", o)
    def __mul__(self, o): return self.op("MULTIPLY", o)
    def __truediv__(self, o): return self.op("DIVIDE", o)
    def __neg__(self): return self.op("MULTIPLY", -1.0)
    __radd__, __rmul__ = __add__, __mul__
    def __rsub__(self, o): return Expr(self.g, float(o), False).op("SUBTRACT", self)

    def part(self, i):
        if not isinstance(self.v, bpy.types.NodeSocket):
            return Expr(self.g, self.v[i], False)
        n = self.g.t.nodes.new("ShaderNodeSeparateXYZ")
        self.g.link(self.v, n.inputs[0])
        return Expr(self.g, n.outputs[i], False)
    x, y, z = property(lambda s: s.part(0)), property(lambda s: s.part(1)), property(lambda s: s.part(2))


def hlsl(g, code, **pins):
    """Код из apex_env_hlsl, переведённый в узлы: выражения этого подмножества HLSL — законный Python. Имя с «3» в конце — вектор."""
    E = lambda v, vec=False: v if isinstance(v, Expr) else Expr(g, v, vec)

    def float3(*k):
        n = g.t.nodes.new("ShaderNodeCombineXYZ")
        for i, v in enumerate(k):
            v = E(v).v
            if isinstance(v, bpy.types.NodeSocket):
                g.link(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return Expr(g, n.outputs[0], True)
    lo = lambda a, b: E(a).op("MINIMUM", b)
    hi = lambda a, b: E(a).op("MAXIMUM", b)
    sat = lambda a: hi(lo(E(a), 1.0), 0.0)

    def smooth(a, b, v):
        k = sat((E(v) - a) / (E(b) - a))
        return k * k * (3.0 - k * 2.0)
    env = {"float3": float3, "min": lo, "max": hi, "saturate": sat, "smoothstep": smooth, "lerp": lambda a, b, k: E(a) + (E(b) - a) * k,
           "abs": lambda a: a.op("ABSOLUTE"), "floor": lambda a: a.op("FLOOR"), "sin": lambda a: a.op("SINE"), "frac": lambda a: a - a.op("FLOOR"),
           "step": lambda e, v: 1.0 - E(e).op("GREATER_THAN", v), "normalize": lambda a: a.op("NORMALIZE")}
    env.update((k.rstrip("3"), Expr(g, v, k.endswith("3"))) for k, v in pins.items())
    for line in filter(None, (q.strip() for q in code.split(";"))):
        line = re.sub(r"^(float3?|return) (?=[\w(])", lambda k: "Out = " if k[1] == "return" else "", line)
        exec(line, env)
    return env["Out"].v


def channels(g, socket):
    return g.add("SeparateColor", _0=socket).outputs


def signed(g, socket):
    n = g.add("VectorMath", _0=socket, _1=(2, 2, 2), _2=(-1, -1, -1))
    n.operation = "MULTIPLY_ADD"
    return n.outputs[0]


def packed(g, n, power=1.0):
    k = g.add("VectorMath", _0=n, _1=(.5, .5, .5), _2=(.5, .5, .5))
    k.operation = "MULTIPLY_ADD"
    g.normal(k.outputs[0], power)


def road(wet=0.0):
    g = Nodes("Road")
    uv = g.add("UVMap").outputs[0]
    p = g.add("SeparateXYZ", _0=uv).outputs
    vc = g.t.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Color"
    v = channels(g, vc.outputs[0])
    W = g.math("MULTIPLY", v[1], 25.5)
    k = g.image(find("RoadMask", "C"), uv, False, 1 / MASK)
    kn = g.image(find("RoadMask", "N"), uv, False, 1 / MASK)
    K = channels(g, k)
    s = {n: g.pbr(t, uv, 1 / size) for n, (t, size) in ROAD.items()}
    noise = K[2]
    lum = channels(g, s["A"][0])[1]
    edge = hlsl(g, H.ROAD_EDGE, U=p[0], W=W, Noise=noise)
    paint = hlsl(g, H.ROAD_PAINT, U=p[0], V=p[1], W=W, Style=v[2], Lum=lum, Noise=noise, Crack=K[0], Patch=K[1])
    puddle = hlsl(g, H.ROAD_PUDDLE, U=p[0], W=W, Noise=noise, Wet=wet, Edge=edge)
    g.link(hlsl(g, H.ROAD_COLOR, A3=s["A"][0], B3=s["B"][0], G3=s["G"][0], K3=k, U=p[0], W=W, Noise=noise, Paint=paint, Edge=edge, Wet=wet, Puddle=puddle), g.b.inputs["Base Color"])
    r = [channels(g, s[n][2])[1] for n in "ABG"]
    g.link(hlsl(g, H.ROAD_ROUGH, RA=r[0], RB=r[1], RG=r[2], K3=k, Paint=paint, Edge=edge, Wet=wet, Puddle=puddle), g.b.inputs["Roughness"])
    packed(g, hlsl(g, H.ROAD_NORMAL, NA3=signed(g, s["A"][1]), NK3=signed(g, kn), NG3=signed(g, s["G"][1]), Ripple3=(0, 0, 0), Edge=edge, Puddle=puddle))
    return g.m


def ground(wet=0.0):
    g = Nodes("Ground")
    uv = g.add("UVMap").outputs[0]
    vc = g.t.nodes.new("ShaderNodeVertexColor")
    vc.layer_name = "Color"
    s = {n: g.pbr(t, uv, 1 / size) for n, (t, size) in GROUND.items()}
    n1, n2 = (channels(g, g.image(find("RoadMask", "C"), uv, False, 1 / size))[2] for size in (7.3, 61))
    lum = channels(g, s["Leaves"][0])[0]
    m = hlsl(g, H.GROUND_WEIGHTS, V3=vc.outputs[0], N1=n1, LeafLum=lum)
    g.link(hlsl(g, H.GROUND_COLOR, **{k + "3": s[k][0] for k in s}, M3=m, N1=n1, N2=n2, RockW=vc.outputs[1], Wet=wet), g.b.inputs["Base Color"])
    g.link(hlsl(g, H.GROUND_ROUGH, **{"R" + k: channels(g, s[k][2])[1] for k in s}, M3=m, Wet=wet), g.b.inputs["Roughness"])
    packed(g, hlsl(g, H.GROUND_NORMAL, **{"N" + k + "3": signed(g, s[k][1]) for k in s}, M3=m, RockW=vc.outputs[1]), 1.3)
    return g.m


def scan(name, folder):
    """Скан Poly Haven: части раскладываются по мешам игры, начало координат у земли."""
    e = SCANS[name]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=os.path.join(folder, name, name + ".gltf"))
    new = [o for o in set(bpy.data.objects) - before]
    out = {}
    for o in new:
        if o.type != "MESH":
            continue
        o.data.transform(o.matrix_world)
        stem = re.sub(r"\.\d+$", "", o.name)
        for part, ends in e["parts"].items():
            if any(stem.endswith(k) for k in ends):
                v = np.empty(len(o.data.vertices) * 3, np.float32)
                o.data.vertices.foreach_get("co", v)
                v = v.reshape(-1, 3)
                c = (v.min(0) + v.max(0)) / 2
                low = 0 if e["kind"] == "mask" else v[:, 2].min()
                v -= (c[0], c[1], low)
                o.data.vertices.foreach_set("co", v.ravel())
                out[part] = o.data
    for m in {m for me in out.values() for m in me.materials}:
        b = m.node_tree.nodes["Principled BSDF"].inputs
        src = b["Base Color"].links[0].from_socket
        g = Nodes.__new__(Nodes)
        g.m, g.t, g.b, g.link = m, m.node_tree, m.node_tree.nodes["Principled BSDF"], m.node_tree.links.new
        col = g.mix(src, e["tint"], 1.0, "MULTIPLY")
        g.link(col, b["Base Color"])
        if e["kind"] == "mask":
            tr = g.add("BsdfTranslucent", Color=col)
            end = g.t.nodes["Material Output"].inputs[0]
            keep = g.add("MixShader", _0=.35, _1=g.b.outputs[0], _2=tr.outputs[0])
            clear = g.t.nodes.new("ShaderNodeBsdfTransparent")
            a = b["Alpha"].links[0].from_socket
            cut = g.math("GREATER_THAN", a, .4)
            b["Alpha"].links[0].from_node  # альфа переходит в маску
            g.t.links.remove(b["Alpha"].links[0])
            g.link(g.add("MixShader", _0=cut, _1=clear.outputs[0], _2=keep.outputs[0]).outputs[0], end)
    for o in new:
        bpy.data.objects.remove(o)
    return out


def material(slot):
    if slot in bpy.data.materials:
        return bpy.data.materials[slot]
    e = ENV[slot]
    g = Nodes(slot)
    b = g.b.inputs
    if e["kind"] == "flat":
        b["Base Color"].default_value = (*e["color"], 1)
        b["Roughness"].default_value = e["rough"]
        b["Metallic"].default_value = e.get("metal", 0)
        return g.m
    if e["kind"] == "turf":
        vc = g.t.nodes.new("ShaderNodeVertexColor")
        vc.layer_name = "Color"
        col = g.mix(g.mix(e["color"], e["dry"], channels(g, vc.outputs[0])[2]), vc.outputs[1], 1.0, "MULTIPLY")
        g.link(col, b["Base Color"])
        b["Roughness"].default_value = e["rough"]
        tr = g.add("BsdfTranslucent", Color=col)
        g.link(g.add("MixShader", _0=.4, _1=g.b.outputs[0], _2=tr.outputs[0]).outputs[0], g.t.nodes["Material Output"].inputs[0])
        return g.m
    uv = g.add("UVMap").outputs[0]
    c, n, o = g.pbr(e["tex"], uv, e["tile"])
    col = g.mix(c, e["tint"], 1.0, "MULTIPLY")
    if e["kind"] == "leaf":
        a = g.t.nodes.new("ShaderNodeVertexColor")
        a.layer_name = "Color"
        deep = g.add("MapRange", _0=a.outputs[1], _3=.45)
        col = g.mix(col, deep.outputs[0], 1.0, "MULTIPLY")
        b["Roughness"].default_value = e["rough"]
        g.link(col, b["Base Color"])
        g.normal(n, .6)
        tr = g.add("BsdfTranslucent", Color=g.mix(col, (1.25, 1.05, .8), 1.0, "MULTIPLY"))
        mix = g.add("MixShader", _0=.45, _1=g.b.outputs[0], _2=tr.outputs[0])
        g.link(mix.outputs[0], g.t.nodes["Material Output"].inputs[0])
        return g.m
    g.link(col, b["Base Color"])
    if o:
        s = g.add("SeparateColor", _0=o)
        g.link(s.outputs[1], b["Roughness"])
    if n:
        g.normal(n, 1.2 if e["kind"] == "bark" else 1.0)
    return g.m


def to_mesh(name, geo):
    me = bpy.data.meshes.new(name)
    parts = geo.merged()
    v = np.concatenate([p[0] for p in parts.values()])
    o = np.cumsum([0] + [len(p[0]) for p in parts.values()])
    t = np.concatenate([p[4] + b for p, b in zip(parts.values(), o)])
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.astype(np.float32).ravel())
    me.loops.add(len(t) * 3)
    me.loops.foreach_set("vertex_index", t.astype(np.int32).ravel())
    me.polygons.add(len(t))
    me.polygons.foreach_set("loop_start", np.arange(len(t), dtype=np.int32) * 3)
    me.polygons.foreach_set("material_index", np.repeat(np.arange(len(parts)), [len(p[4]) for p in parts.values()]).astype(np.int32))
    for slot in parts:
        me.materials.append(material(slot))
    uv = np.concatenate([p[2] for p in parts.values()])[t]
    me.uv_layers.new(name="UVMap").data.foreach_set("uv", uv.astype(np.float32).ravel())
    col = me.color_attributes.new("Color", "FLOAT_COLOR", "POINT")
    col.data.foreach_set("color", np.concatenate([p[3] for p in parts.values()]).astype(np.float32).ravel())
    me.update(calc_edges=True)
    me.normals_split_custom_set_from_vertices(np.concatenate([p[1] for p in parts.values()]).astype(np.float32).tolist())
    return me


def place(mesh, at=(0, 0, 0), yaw=0.0, scale=1.0, pitch=0.0):
    o = bpy.data.objects.new(mesh.name, mesh)
    o.location, o.rotation_euler, o.scale = at, (0, pitch, yaw), (scale,) * 3
    bpy.context.scene.collection.objects.link(o)
    return o


def sky(path, turn=0.0, strength=1.0, sun=None):
    """HDRI с облаками плюс солнце: азимут, высота (градусы), сила."""
    s = bpy.context.scene
    s.render.engine, s.cycles.device = "CYCLES", "CPU"
    w = bpy.data.worlds.new("Sky")
    s.world = w
    w.use_nodes = True
    t = w.node_tree
    e = t.nodes.new("ShaderNodeTexEnvironment")
    e.image = bpy.data.images.load(path)
    m = t.nodes.new("ShaderNodeMapping")
    m.inputs["Rotation"].default_value[2] = math.radians(turn)
    c = t.nodes.new("ShaderNodeTexCoord")
    t.links.new(c.outputs["Generated"], m.inputs[0])
    t.links.new(m.outputs[0], e.inputs[0])
    t.links.new(e.outputs[0], t.nodes["Background"].inputs[0])
    t.nodes["Background"].inputs[1].default_value = strength
    if sun:
        l = bpy.data.lights.new("Sun", "SUN")
        l.energy, l.angle, l.color = sun[2], math.radians(.6), (1, .80, .56)
        o = bpy.data.objects.new("Sun", l)
        o.rotation_euler = (math.radians(90 - sun[1]), 0, math.radians(sun[0] + 90))
        s.collection.objects.link(o)


def shot(path, pos, at, lens, size, samples, blur=0.0, exposure=0.0, look="AgX - Medium High Contrast", focus=0, fstop=0, shift=(0, 0)):
    from mathutils import Vector
    s = bpy.context.scene
    s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure = "AgX", look, exposure
    cam = bpy.data.cameras.new("Cam")
    cam.lens, cam.clip_start, cam.clip_end = lens, .05, 5000
    cam.shift_x, cam.shift_y = shift
    if fstop:
        cam.dof.use_dof, cam.dof.focus_distance, cam.dof.aperture_fstop = True, focus or (Vector(at) - Vector(pos)).length, fstop
    o = bpy.data.objects.new("Cam", cam)
    o.location, o.rotation_euler = pos, (Vector(at) - Vector(pos)).to_track_quat("-Z", "Y").to_euler()
    s.collection.objects.link(o)
    s.camera = o
    s.render.resolution_x, s.render.resolution_y = size
    s.cycles.samples, s.cycles.use_denoising, s.cycles.max_bounces, s.cycles.transparent_max_bounces = samples, True, 6, 16
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return o
