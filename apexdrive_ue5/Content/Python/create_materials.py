"""Создаёт материалы Apex Drive. Запуск: UnrealEditor-Cmd ApexDrive.uproject -run=pythonscript -script=<этот файл>

Имена параметров (Color, Roughness, Metallic, Wetness, Dirt, Livery, Damage) использует код в Source/ApexGame.
"""
import unreal

MEL = unreal.MaterialEditingLibrary
FOLDER = "/Game/Materials"

# Полосы по UV кузова (U вдоль, V поперёк), грязь снизу и сзади, износ лака от повреждений.
PAINT_COLOR = """
float side = abs(UV.y - 0.5);
float stripes = step(0.03, side) * step(side, 0.12);
float diagonal = step(0.5, frac((UV.x + UV.y) * 4.0));
float twoTone = step(UV.x, 0.45);
float mask = Livery < 0.5 ? 0.0 : Livery < 1.5 ? stripes : Livery < 2.5 ? diagonal * 0.8 : twoTone;
float3 c = lerp(Color.rgb, dot(Color.rgb, float3(0.3, 0.6, 0.1)) > 0.35 ? float3(0.02, 0.02, 0.025) : float3(0.8, 0.8, 0.78), mask);
return lerp(c, float3(0.16, 0.12, 0.08), DirtMask);
"""
PAINT_DIRT = """
float3 p = WorldPos * 0.05;
float n = frac(sin(dot(floor(p), float3(12.9898, 78.233, 37.719))) * 43758.5453);
return saturate(Dirt * (0.55 + 0.45 * n) * 1.2);
"""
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


def paint():
    g = Graph("M_ApexPaint")
    g.mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_CLEAR_COAT)
    color, rough, metal = g.vector("Color", (0.6, 0.02, 0.02, 1)), g.scalar("Roughness", 0.25), g.scalar("Metallic", 0.6)
    dirt, wet, damage, livery = g.scalar("Dirt", 0.0), g.scalar("Wetness", 0.0), g.scalar("Damage", 0.0), g.scalar("Livery", 0.0)
    mask = g.custom(PAINT_DIRT, F1, {"WorldPos": g.node(unreal.MaterialExpressionWorldPosition), "Dirt": dirt})
    uv = g.node(unreal.MaterialExpressionTextureCoordinate)
    g.out(g.custom(PAINT_COLOR, F3, {"UV": uv, "Color": color, "Livery": livery, "DirtMask": mask}), MP.MP_BASE_COLOR)
    g.out(g.custom("return Metal * (1.0 - D);", F1, {"Metal": metal, "D": mask}), MP.MP_METALLIC)
    g.out(g.custom("return lerp(Rough, 0.9, D);", F1, {"Rough": rough, "D": mask}), MP.MP_ROUGHNESS)
    g.out(g.custom("return saturate(1.0 - D - 0.5 * Damage);", F1, {"D": mask, "Damage": damage}), MP.MP_CUSTOM_DATA_0)
    g.out(g.custom("return lerp(0.06 + 0.4 * Damage, 0.02, Wet);", F1, {"Damage": damage, "Wet": wet}), MP.MP_CUSTOM_DATA_1)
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
