"""Доводка моделей SCP-3000 в Blender 5.3 (запускать без интерфейса):

    blender -b --factory-startup --python tools/model_gen/blender_finish.py

1. Импортирует GLB, собранные scp3000_models.py.
2. Добавляет к коже процедурный рельеф (поры, складки, морщины) и запекает его
   в карту нормалей Cycles'ом, а мягкие тени (AO) — прямо в цвет.
3. Экспортирует GLB обратно (с картами нормалей и касательными) для Godot
   и сохраняет исходник source/scp3000.blend со всеми текстурами внутри.
"""
import math
import os
import sys

import bpy
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.abspath(os.path.join(HERE, "..", ".."))
CRE = os.path.join(REPO, "assets", "models", "creature")
SRC = os.path.join(CRE, "source")
os.makedirs(SRC, exist_ok=True)


def log(*a):
    print("[scp]", *a, flush=True)


def setin(node, name, value):
    if name in node.inputs:
        node.inputs[name].default_value = value


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.render.engine = "CYCLES"
scene.cycles.device = "CPU"
scene.render.bake.margin = 16


def import_glb(name, coll_name):
    coll = bpy.data.collections.new(coll_name)
    scene.collection.children.link(coll)
    bpy.context.view_layer.active_layer_collection = bpy.context.view_layer.layer_collection.children[coll_name]
    bpy.ops.import_scene.gltf(filepath=os.path.join(CRE, name))
    return coll


head_coll = import_glb("scp3000_head.glb", "SCP3000_Head")
body_coll = import_glb("scp3000_body.glb", "SCP3000_Body")
coil_coll = import_glb("scp3000_coil.glb", "SCP3000_Coil")
# служебная фигурка костей от импортёра не нужна
for o in list(bpy.data.objects):
    if o.name.startswith("Icosphere"):
        bpy.data.objects.remove(o, do_unlink=True)

O = bpy.data.objects
skull, jaw, eyes, head_root = O["Skull"], O["Jaw"], O["Eyes"], O["SCP3000_Head"]
body, arm, coil = O["Body"], O["SCP3000_Body"], O["SCP3000_Coil"]


# ---------------------------------------------------------------- процедурный рельеф кожи
def build_relief(mat, scale, wrinkle_mask_fn=None, teeth_mask=False, distance=0.004):
    """Высота рельефа из узлов шума -> Bump -> нормаль BSDF. Узлы помечены scp_proc."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    made = []

    def node(kind, **kw):
        n = nt.nodes.new(kind)
        n["scp_proc"] = True
        for k, v in kw.items():
            setattr(n, k, v)
        made.append(n)
        return n

    def math_op(op, a, b):
        m = node("ShaderNodeMath", operation=op)
        for i, v in enumerate((a, b)):
            if isinstance(v, (int, float)):
                m.inputs[i].default_value = v
            else:
                nt.links.new(v, m.inputs[i])
        return m.outputs[0]

    def map_range(val, fmin, fmax, tmin, tmax):
        mr = node("ShaderNodeMapRange", interpolation_type="SMOOTHSTEP")
        nt.links.new(val, mr.inputs["Value"])
        mr.inputs["From Min"].default_value = fmin
        mr.inputs["From Max"].default_value = fmax
        mr.inputs["To Min"].default_value = tmin
        mr.inputs["To Max"].default_value = tmax
        return mr.outputs["Result"]

    tc = node("ShaderNodeTexCoord")
    co = tc.outputs["Object"]
    # мелкие бугорки
    nz = node("ShaderNodeTexNoise")
    nt.links.new(co, nz.inputs["Vector"])
    setin(nz, "Scale", 40.0 / scale)
    setin(nz, "Detail", 8.0)
    setin(nz, "Roughness", 0.55)
    # сеть морщинок кожи: края ячеек Вороного
    vor = node("ShaderNodeTexVoronoi", feature="DISTANCE_TO_EDGE")
    nt.links.new(co, vor.inputs["Vector"])
    setin(vor, "Scale", 26.0 / scale)
    setin(vor, "Randomness", 0.9)
    crease = map_range(vor.outputs["Distance"], 0.0, 0.035, 1.0, 0.0)
    # поры — маленькие ямки
    vor2 = node("ShaderNodeTexVoronoi", feature="F1")
    nt.links.new(co, vor2.inputs["Vector"])
    setin(vor2, "Scale", 95.0 / scale)
    pores = map_range(vor2.outputs["Distance"], 0.0, 0.18, 1.0, 0.0)
    # поперечные складки (горло, шея)
    wave = node("ShaderNodeTexWave", wave_type="BANDS", bands_direction="Y")
    nt.links.new(co, wave.inputs["Vector"])
    setin(wave, "Scale", 7.0 / scale)
    setin(wave, "Distortion", 7.0)
    setin(wave, "Detail", 4.0)
    setin(wave, "Detail Scale", 1.5)

    # продольные микроморщины по всей коже: шум, растянутый вдоль тела
    mp = node("ShaderNodeMapping")
    nt.links.new(co, mp.inputs["Vector"])
    mp.inputs["Scale"].default_value = (1.0, 0.18, 1.0)
    mw = node("ShaderNodeTexNoise")
    nt.links.new(mp.outputs["Vector"], mw.inputs["Vector"])
    setin(mw, "Scale", 60.0 / scale)
    setin(mw, "Detail", 4.0)
    micro = map_range(mw.outputs["Fac"], 0.35, 0.65, 0.0, 1.0)
    h = math_op("MULTIPLY", nz.outputs["Fac"], 0.35)
    h = math_op("SUBTRACT", h, math_op("MULTIPLY", crease, 0.14))
    h = math_op("SUBTRACT", h, math_op("MULTIPLY", pores, 0.12))
    h = math_op("ADD", h, math_op("MULTIPLY", micro, 0.22))
    if wrinkle_mask_fn is not None:
        sep = node("ShaderNodeSeparateXYZ")
        nt.links.new(co, sep.inputs["Vector"])
        mask = wrinkle_mask_fn(sep, map_range, math_op)
        h = math_op("ADD", h, math_op("MULTIPLY", math_op("MULTIPLY", wave.outputs["Fac"], 0.9), mask))
    if teeth_mask:
        uv = node("ShaderNodeUVMap")
        su = node("ShaderNodeSeparateXYZ")
        nt.links.new(uv.outputs["UV"], su.inputs["Vector"])
        # зубы в атласе: U > 0.6, V < 0.37 (в Blender ось V перевёрнута относительно glTF)
        is_teeth = math_op("MULTIPLY", math_op("GREATER_THAN", su.outputs["X"], 0.6), math_op("LESS_THAN", su.outputs["Y"], 0.37))
        h = math_op("MULTIPLY", h, math_op("SUBTRACT", 1.0, is_teeth))
    bump = node("ShaderNodeBump")
    setin(bump, "Strength", 1.0)
    setin(bump, "Distance", distance)
    nt.links.new(h, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return bump


def head_wrinkle_mask(sep, map_range, math_op):
    # складки на горле и у угла пасти: Blender Y = -z(glTF), Z = y(glTF)
    along = map_range(sep.outputs["Y"], -0.95, -0.35, 0.0, 1.0)
    lower = map_range(sep.outputs["Z"], 0.55, 0.05, 0.0, 1.0)
    return math_op("MULTIPLY", along, lower)


head_mat = bpy.data.materials["SCP3000_Skin"]
coil_mat = bpy.data.materials["SCP3000_CoilSkin"]
build_relief(head_mat, scale=1.0, wrinkle_mask_fn=head_wrinkle_mask, teeth_mask=True, distance=0.006)
build_relief(coil_mat, scale=3.5, wrinkle_mask_fn=None, distance=0.035)


# ---------------------------------------------------------------- запекание
def select_only(objs):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_render = False
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def bake(objs, mat, img_name, w, h, kind, samples):
    img = bpy.data.images.new(img_name, w, h, alpha=False)
    img.colorspace_settings.name = "Non-Color"
    nt = mat.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = img
    tex.name = img_name
    nt.nodes.active = tex
    select_only(objs)
    scene.cycles.samples = samples
    t0 = __import__("time").time()
    if kind == "NORMAL":
        bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=16, use_clear=True)
    else:
        bpy.ops.object.bake(type=kind, margin=16, use_clear=True)
    log(f"baked {img_name} ({kind}) in {__import__('time').time() - t0:.1f}s")
    return img, tex


def pixels(img):
    a = np.empty(img.size[0] * img.size[1] * 4, dtype=np.float32)
    img.pixels.foreach_get(a)
    return a.reshape(img.size[1], img.size[0], 4)


def set_pixels(img, arr):
    img.pixels.foreach_set(arr.astype(np.float32).ravel())
    img.update()


def apply_ao(albedo_img, ao_img, strength=0.55):
    """Мягкие тени в цвет: albedo * (1 - strength * (1 - ao))."""
    alb = pixels(albedo_img)
    ao = pixels(ao_img)
    if ao.shape[:2] != alb.shape[:2]:
        ao_img.scale(albedo_img.size[0], albedo_img.size[1])
        ao = pixels(ao_img)
    k = 1.0 - strength * (1.0 - ao[..., :1])
    alb[..., :3] *= k
    set_pixels(albedo_img, alb)


def neutralize(img, rects_gltf):
    """Ровная нормаль (0.5, 0.5, 1) в служебных областях атласа, куда кладутся вырожденные UV
    (ноздри, крышки). rects_gltf — (x0, y0, x1, y1) в UV glTF, где v=0 — верх картинки."""
    px = pixels(img)
    h, w = px.shape[:2]
    for x0, y0, x1, y1 in rects_gltf:
        r0, r1 = int((1.0 - y1) * h), int(np.ceil((1.0 - y0) * h))
        c0, c1 = int(x0 * w), int(np.ceil(x1 * w))
        px[r0:r1, c0:c1, 0] = 0.5
        px[r0:r1, c0:c1, 1] = 0.5
        px[r0:r1, c0:c1, 2] = 1.0
    set_pixels(img, px)


def use_normal_map(mat, tex):
    """Подключает запечённую карту нормалей вместо процедурного Bump (узлы рельефа остаются для пересборки)."""
    nt = mat.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    for l in list(bsdf.inputs["Normal"].links):
        nt.links.remove(l)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.space = "TANGENT"
    nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])


# голова: нормали и AO общего атласа черепа и челюсти
head_n_img, head_n_tex = bake([skull, jaw], head_mat, "SCP3000_Head_Normal", 1024, 1024, "NORMAL", 4)
neutralize(head_n_img, [(0.80, 0.640, 1.0, 1.0), (0.60, 0.617, 1.0, 0.643)])
head_ao_img, head_ao_tex = bake([skull, jaw], head_mat, "SCP3000_Head_AO", 512, 512, "AO", 48)
head_alb = bpy.data.images["SCP3000_Head_Albedo"]
apply_ao(head_alb, head_ao_img, 0.6)
head_mat.node_tree.nodes.remove(head_ao_tex)
use_normal_map(head_mat, head_n_tex)

# виток
coil_n_img, coil_n_tex = bake([coil], coil_mat, "SCP3000_Coil_Normal", 512, 1024, "NORMAL", 4)
coil_ao_img, coil_ao_tex = bake([coil], coil_mat, "SCP3000_Coil_AO", 256, 512, "AO", 48)
coil_alb = bpy.data.images["SCP3000_CoilSkin_Albedo"]
apply_ao(coil_alb, coil_ao_img, 0.5)
coil_mat.node_tree.nodes.remove(coil_ao_tex)
use_normal_map(coil_mat, coil_n_tex)
for im in (head_ao_img, coil_ao_img):
    bpy.data.images.remove(im)

# глаза — белые, влажные, слабо светятся сами; в активной форме Godot поднимает свечение
eye_mat = bpy.data.materials["SCP3000_Eye"]
eb = next(n for n in eye_mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
setin(eb, "Base Color", (0.80, 0.83, 0.78, 1.0))
setin(eb, "Roughness", 0.12)
setin(eb, "Coat Weight", 1.0)
setin(eb, "Coat Roughness", 0.03)
setin(eb, "Emission Color", (1.0, 1.0, 1.0, 1.0))
setin(eb, "Emission Strength", 0.3)


# ---------------------------------------------------------------- экспорт и исходник
def export(objs, path, skins):
    select_only(objs)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", use_selection=True, export_tangents=True,
                              export_animations=False, export_skins=skins, export_image_format="AUTO",
                              export_yup=True, export_apply=False, export_extras=True)
    log("exported", path, os.path.getsize(path))


export([head_root, skull, jaw, eyes], os.path.join(CRE, "scp3000_head.glb"), False)
export([arm, body], os.path.join(CRE, "scp3000_body.glb"), True)
export([coil], os.path.join(CRE, "scp3000_coil.glb"), False)

for im in bpy.data.images:
    if im.has_data and not im.packed_file:
        im.pack()
bpy.context.preferences.filepaths.save_version = 0  # без резервной копии .blend1
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(SRC, "scp3000.blend"), compress=True)
log("saved", os.path.join(SRC, "scp3000.blend"), os.path.getsize(os.path.join(SRC, "scp3000.blend")))
