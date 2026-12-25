"""Создаёт материалы Apex Drive. Запуск: UnrealEditor-Cmd ApexDrive.uproject -run=pythonscript -script=<этот файл>

Имена параметров (Color, Roughness, Metallic, Wetness, Dirt, Livery, Damage) использует код в Source/ApexGame.
"""
import os
import sys

import unreal

# APEX_ROOT задаёт import_all.py: там скрипты могут лежать вне открытого проекта
ROOT = os.environ.get("APEX_ROOT") or unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
sys.path[:0] = [os.path.join(ROOT, "Content", "Python"), os.path.join(ROOT, "SourceArt", "blender")]
from apex_hlsl import CLUSTER, DIRT, DROPS, PAINT_COLOR, SCREEN  # noqa: E402
from mats import CLEAR, MATS, TILES  # noqa: E402

MEL = unreal.MaterialEditingLibrary
FOLDER = "/Game/Materials"

ROAD_NOISE = """
float2 g = floor(WorldPos.xy * 0.6);
float grain = frac(sin(dot(g, float2(12.9898, 78.233))) * 43758.5453);
float2 q = WorldPos.xy * 0.0012;
float puddle = 0.5 + 0.5 * sin(q.x * 2.1 + sin(q.y * 3.3)) * cos(q.y * 1.7 + sin(q.x * 2.9));
return float2(grain, smoothstep(0.62, 0.8, puddle));
"""


class Graph:
    def __init__(self, name):
        path = f"{FOLDER}/{name}"
        if unreal.EditorAssetLibrary.does_asset_exist(path):
            unreal.EditorAssetLibrary.delete_asset(path)
        tools = unreal.AssetToolsHelpers.get_asset_tools()
        self.path = path
        self.mat = tools.create_asset(name, FOLDER, unreal.Material, unreal.MaterialFactoryNew())
        if not self.mat:
            raise RuntimeError(f"cannot create {path}")
        self.y = 0

    def node(self, cls, **props):
        self.y += 140
        node = MEL.create_material_expression(self.mat, cls, -900, self.y)
        for key, value in props.items():
            node.set_editor_property(key, value)
        return node

    def scalar(self, name, value):
        return self.node(unreal.MaterialExpressionScalarParameter, parameter_name=name, default_value=value)

    def vector(self, name, value):
        return self.node(unreal.MaterialExpressionVectorParameter, parameter_name=name, default_value=unreal.LinearColor(*value))

    def custom(self, code, output, inputs):
        pins = []
        for name in inputs:
            pin = unreal.CustomInput()
            pin.set_editor_property("input_name", name)
            pins.append(pin)
        node = self.node(unreal.MaterialExpressionCustom, code=code, output_type=output, inputs=pins)
        for name, source in inputs.items():
            source, pin_out = source if isinstance(source, tuple) else (source, "")
            if not MEL.connect_material_expressions(source, pin_out, node, name):
                raise RuntimeError(f"{self.path}: pin {name} was not connected")
        return node

    def out(self, node, prop):
        if not MEL.connect_material_property(node, "", prop):
            raise RuntimeError(f"{self.path}: output {prop} was not connected")

    def finish(self, nanite=True):
        self.mat.set_editor_property("used_with_instanced_static_meshes", True)
        self.mat.set_editor_property("used_with_nanite", nanite)
        MEL.recompile_material(self.mat)
        unreal.EditorAssetLibrary.save_asset(self.path)
        unreal.log(f"Created {self.path}")


WATER_NORMAL = """
float2 p = WorldPos.xy * 0.01;
float2 s = 0;
float2 d[4] = { float2(0.8, 0.6), float2(-0.5, 0.86), float2(0.2, -0.98), float2(-0.95, -0.3) };
for (int i = 0; i < 4; i++)
{
    float k = 0.6 * pow(1.9, i);
    s += d[i] * cos(dot(p, d[i]) * k + T * sqrt(9.81 * k)) * 0.05;
}
return normalize(float3(-s * (1.0 + Rain * 1.5), 1.0));
"""

F1 = unreal.CustomMaterialOutputType.CMOT_FLOAT1
F2 = unreal.CustomMaterialOutputType.CMOT_FLOAT2
F3 = unreal.CustomMaterialOutputType.CMOT_FLOAT3
MP = unreal.MaterialProperty


def coat(g, node, index):
    """Слой лака (0) и его шероховатость (1). В Python эти выходы скрыты: если движок их не отдаёт,
    остаются значения по умолчанию — лак полный, шероховатость 0,1, грязь и повреждения его не гасят."""
    try:
        done = MEL.connect_material_property(node, "", MP.cast(16 + index))
    except Exception:  # движок бросает разные типы
        done = False
    if not done:
        unreal.log_warning(f"{g.path}: clear coat input {index} is not scriptable, using the engine default")


def surface():
    g = Graph("M_ApexSurface")
    color, rough, metal, wet = g.vector("Color", (0.5, 0.5, 0.5, 1)), g.scalar("Roughness", 0.8), g.scalar("Metallic", 0.0), g.scalar("Wetness", 0.0)
    g.out(g.custom("return Color.rgb * lerp(1.0, 0.55, Wet);", F3, {"Color": color, "Wet": wet}), MP.MP_BASE_COLOR)
    g.out(g.custom("return lerp(Rough, Rough * 0.35, Wet);", F1, {"Rough": rough, "Wet": wet}), MP.MP_ROUGHNESS)
    g.out(metal, MP.MP_METALLIC)
    g.finish()


def road():
    g = Graph("M_ApexRoad")
    color, rough, wet = g.vector("Color", (0.03, 0.03, 0.03, 1)), g.scalar("Roughness", 0.82), g.scalar("Wetness", 0.0)
    noise = g.custom(ROAD_NOISE, F2, {"WorldPos": g.node(unreal.MaterialExpressionWorldPosition)})
    g.out(g.custom("return Color.rgb * (0.75 + 0.5 * N.x) * lerp(1.0, 0.45, Wet);", F3, {"Color": color, "N": noise, "Wet": wet}), MP.MP_BASE_COLOR)
    # Мокрый асфальт блестит, лужи почти зеркальны — их отражения считают Lumen или RTX.
    g.out(g.custom("return lerp(Rough, lerp(0.32, 0.03, N.y), Wet);", F1, {"Rough": rough, "N": noise, "Wet": wet}), MP.MP_ROUGHNESS)
    g.finish()


def bump(g, drops, base=None):
    """Капли поверх собственной нормали материала."""
    inputs = {"D": drops}
    if base:
        inputs["N"] = base
    g.out(g.custom("return normalize(float3(" + ("N.xy * (1.0 - D.z)" if base else "float2(0.0, 0.0)") + " + D.xy, 1.0));", F3, inputs), MP.MP_NORMAL)


def drops_and_dirt(g):
    """Общие для лака и стёкол капли и грязь; узор привязан к развёртке и не плывёт при движении."""
    uv, wet, dirt = g.node(unreal.MaterialExpressionTextureCoordinate), g.scalar("Wetness", 0.0), g.scalar("Dirt", 0.0)
    return (g.custom(DROPS, F3, {"UV": uv, "Wet": wet, "T": g.node(unreal.MaterialExpressionTime)}),
            g.custom(DIRT, F1, {"UV": uv, "Dirt": dirt}), wet)


def paint():
    g = Graph("M_ApexPaint")
    g.mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    color, rough, metal = g.vector("Color", (0.6, 0.02, 0.02, 1)), g.scalar("Roughness", 0.25), g.scalar("Metallic", 0.6)
    damage, livery, imported = g.scalar("Damage", 0.0), g.scalar("Livery", 0.0), g.scalar("Imported", 0.0)
    drops, mask, wet = drops_and_dirt(g)
    # У импортированных машин вид сверху для винила лежит во второй развёртке, у заготовки — в первой.
    plan = g.custom("return lerp(A, B, K);", F2, {"A": g.node(unreal.MaterialExpressionTextureCoordinate), "B": g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1), "K": imported})
    g.out(g.custom(PAINT_COLOR, F3, {"UV": plan, "Color": color, "Livery": livery, "DirtMask": mask}), MP.MP_BASE_COLOR)
    g.out(g.custom("return Metal * (1.0 - D);", F1, {"Metal": metal, "D": mask}), MP.MP_METALLIC)
    g.out(g.custom("return lerp(Rough, 0.9, D);", F1, {"Rough": rough, "D": mask}), MP.MP_ROUGHNESS)
    coat(g, g.custom("return saturate(1.0 - D - 0.5 * Damage);", F1, {"D": mask, "Damage": damage}), 0)
    coat(g, g.custom("return lerp(0.06 + 0.4 * Damage, 0.02, Wet);", F1, {"Damage": damage, "Wet": wet}), 1)
    flakes = texture("Flakes", "N")
    bump(g, drops, sample(g, flakes, "N", 0.05) if flakes else None)
    g.finish()


def texture(name, kind):
    """Карта 4K из SourceArt/textures, если её уже импортировал import_cars.py."""
    path = f"/Game/Cars/Textures/T_{name}_{kind}"
    return unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None


def sample(g, asset, kind, size):
    kinds = {"N": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, "ORM": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, "C": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR}
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, u_tiling=1.0 / size, v_tiling=1.0 / size)
    node = g.node(unreal.MaterialExpressionTextureSample, texture=asset, sampler_type=kinds[kind])
    if not MEL.connect_material_expressions(uv, "", node, ""):
        raise RuntimeError(f"{g.path}: UV was not connected")
    return node


def car_slot(name):
    """Материал слота модели: цвет и числа берутся из mats.py, тех же, что в Blender."""
    color, metal, rough, extra = MATS[name]
    g = Graph(f"M_Car_{name}")
    base = g.vector("Color", (*color, 1))
    if name in CLEAR:
        g.mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
        g.mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING)
        g.mat.set_editor_property("two_sided", True)
        drops, mask, _ = drops_and_dirt(g)
        g.out(g.custom("return lerp(Color.rgb, float3(0.16, 0.12, 0.08), D);", F3, {"Color": base, "D": mask}), MP.MP_BASE_COLOR)
        g.out(g.custom("return lerp(0.02, 0.8, D);", F1, {"D": mask}), MP.MP_ROUGHNESS)
        g.out(g.custom(f"return saturate({extra['alpha']} + 0.10 * W.z + 0.6 * D);", F1, {"W": drops, "D": mask}), MP.MP_OPACITY)
        g.out(g.scalar("Specular", 1.0), MP.MP_SPECULAR)
        bump(g, drops)
        g.finish(nanite=False)
        return
    g.out(g.scalar("Metallic", metal), MP.MP_METALLIC)
    if extra.get("coat"):
        g.mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
        coat(g, g.scalar("Coat", extra["coat"]), 0)
        coat(g, g.scalar("CoatRoughness", 0.03), 1)
    if name in ("Cluster", "Screen"):
        uv, glow = g.node(unreal.MaterialExpressionTextureCoordinate), g.scalar("Glow", 1.0)
        inputs = {"UV": uv, "Glow": glow}
        if name == "Cluster":
            inputs.update({"Speed": g.scalar("Speed", 0), "Rpm": g.scalar("Rpm", 0), "Redline": g.scalar("Redline", 7000), "Gear": g.scalar("Gear", 0), "MaxSpeed": g.scalar("MaxSpeed", 330), "Style": g.scalar("Style", 0)})
        else:
            inputs["T"] = g.node(unreal.MaterialExpressionTime)
        g.out(g.custom(CLUSTER if name == "Cluster" else SCREEN, F3, inputs), MP.MP_EMISSIVE_COLOR)
    elif "emit" in extra:
        g.out(g.custom("return Color.rgb * Glow;", F3, {"Color": base, "Glow": g.scalar("Glow", extra["emit"])}), MP.MP_EMISSIVE_COLOR)
    tile, size, power = TILES.get(name, (None, 1, 0))
    normal, orm, tint = (texture(tile, k) if tile else None for k in ("N", "ORM", "C"))
    if normal:
        g.out(g.custom(f"return normalize(float3(N.xy * {power}, N.z));", F3, {"N": sample(g, normal, "N", size)}), MP.MP_NORMAL)
    if orm:
        maps = sample(g, orm, "ORM", size)
        g.out(g.custom("return M.r;", F1, {"M": maps}), MP.MP_AMBIENT_OCCLUSION)
        g.out(g.custom("return M.g;", F1, {"M": maps}), MP.MP_ROUGHNESS)
    else:
        g.out(g.scalar("Roughness", rough), MP.MP_ROUGHNESS)
    g.out(g.custom("return C.rgb;", F3, {"C": sample(g, tint, "C", size)}) if tint else base, MP.MP_BASE_COLOR)
    g.finish()


def mirror():
    g = Graph("M_ApexMirror")
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    flip = g.custom("return float2(1.0 - UV.x, UV.y);", F2, {"UV": uv})  # камера смотрит назад, зеркало меняет лево и право
    image = g.node(unreal.MaterialExpressionTextureSampleParameter2D, parameter_name="Reflection")
    if not MEL.connect_material_expressions(flip, "", image, ""):
        raise RuntimeError("mirror UV was not connected")
    g.out(g.custom("return P.rgb * 0.9;", F3, {"P": image}), MP.MP_EMISSIVE_COLOR)
    g.out(g.scalar("Metallic", 0.0), MP.MP_METALLIC)
    g.out(g.scalar("Roughness", 0.05), MP.MP_ROUGHNESS)
    g.out(g.vector("Color", (0, 0, 0, 1)), MP.MP_BASE_COLOR)
    g.finish()


def grass():
    g = Graph("M_ApexGrass")
    g.mat.set_editor_property("two_sided", True)
    g.mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    color = g.vector("Color", (0.07, 0.13, 0.025, 1))
    height = (g.node(unreal.MaterialExpressionVertexColor), "A")  # 0 у корня, 1 на кончике
    g.out(g.custom("return Color.rgb * lerp(0.35, 1.25, H);", F3, {"Color": color, "H": height}), MP.MP_BASE_COLOR)
    g.out(g.custom("return Color.rgb * H * 0.6;", F3, {"Color": color, "H": height}), MP.MP_SUBSURFACE_COLOR)
    g.out(g.scalar("Roughness", 0.8), MP.MP_ROUGHNESS)
    g.finish()


def translucent(name, color, roughness, opacity):
    """Прозрачность из альфы вершин: следы шин и капли."""
    g = Graph(name)
    g.mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    g.mat.set_editor_property("two_sided", True)
    alpha = (g.node(unreal.MaterialExpressionVertexColor), "A")
    g.out(g.vector("Color", color), MP.MP_BASE_COLOR)
    g.out(g.scalar("Roughness", roughness), MP.MP_ROUGHNESS)
    g.out(g.custom(f"return A * {opacity};", F1, {"A": alpha}), MP.MP_OPACITY)
    g.finish(nanite=False)


def water():
    # Непрозрачная гладкая поверхность: отражения полностью считают Lumen или RTX.
    g = Graph("M_ApexWater")
    g.mat.set_editor_property("tangent_space_normal", False)
    g.out(g.vector("Color", (0.008, 0.035, 0.045, 1)), MP.MP_BASE_COLOR)
    g.out(g.scalar("Roughness", 0.04), MP.MP_ROUGHNESS)
    g.out(g.custom(WATER_NORMAL, F3, {"WorldPos": g.node(unreal.MaterialExpressionWorldPosition), "T": g.node(unreal.MaterialExpressionTime), "Rain": g.scalar("Wetness", 0.0)}), MP.MP_NORMAL)
    g.finish()


surface()
road()
paint()
grass()
translucent("M_ApexSkid", (0.006, 0.006, 0.007, 1), 0.75, 0.8)
translucent("M_ApexRain", (0.75, 0.82, 0.9, 1), 0.1, 0.22)
water()
mirror()
for slot in MATS:
    if slot != "Paint":
        car_slot(slot)
