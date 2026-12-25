"""Материалы для рендера и для слотов FBX. В Unreal слоты с этими именами получают материалы проекта."""
import os
import bpy
from mats import MATS, TILES

TEXTURES = os.environ.get("APEX_TEXTURES", "")


def tile(m, name):
    """Текстуры для рендера в Blender; карты хранятся в формате DirectX, поэтому зелёный канал переворачивается."""
    tex, size, power = TILES[name]
    t, link = m.node_tree, m.node_tree.links.new
    b = t.nodes["Principled BSDF"]
    uv, scale = t.nodes.new("ShaderNodeUVMap"), t.nodes.new("ShaderNodeMapping")
    scale.inputs["Scale"].default_value = (1 / size,) * 3
    link(uv.outputs[0], scale.inputs[0])

    def image(kind, color):
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(os.path.join(TEXTURES, f"T_{tex}_{kind}.png"), check_existing=True)
        n.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
        link(scale.outputs[0], n.inputs[0])
        return n
    curve = t.nodes.new("ShaderNodeRGBCurve")
    curve.mapping.curves[1].points[0].location, curve.mapping.curves[1].points[1].location = (0, 1), (1, 0)
    nm = t.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = power
    link(image("N", False).outputs[0], curve.inputs["Color"])
    link(curve.outputs[0], nm.inputs["Color"])
    link(nm.outputs[0], b.inputs["Normal"])
    if tex != "Carbon":
        sep = t.nodes.new("ShaderNodeSeparateColor")
        link(image("ORM", False).outputs[0], sep.inputs[0])
        if name not in ("Dark", "BlackMatte"):
            link(sep.outputs[1], b.inputs["Roughness"])
    else:
        link(image("C", True).outputs[0], b.inputs["Base Color"])


def get(name, paint=None):
    if name in bpy.data.materials:
        return bpy.data.materials[name]
    color, metal, rough, extra = MATS[name]
    if name == "Paint" and paint:
        color = paint
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.diffuse_color = (*color, 1)
    b = m.node_tree.nodes["Principled BSDF"].inputs
    b["Base Color"].default_value = (*color, 1)
    b["Metallic"].default_value = metal
    b["Roughness"].default_value = rough
    if "coat" in extra:
        b["Coat Weight"].default_value = extra["coat"]
        b["Coat Roughness"].default_value = .03
    if "alpha" in extra:
        b["Alpha"].default_value = extra["alpha"]
        b["Specular IOR Level"].default_value = 1.0
    if "emit" in extra:
        b["Emission Color"].default_value = (*color, 1)
        b["Emission Strength"].default_value = extra["emit"]
    if TEXTURES and name in TILES:
        tile(m, name)
    return m
