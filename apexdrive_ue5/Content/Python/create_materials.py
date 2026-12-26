"""Создаёт материалы Apex Drive. Запуск: UnrealEditor-Cmd ApexDrive.uproject -run=pythonscript -script=<этот файл>

Имена параметров (Color, Roughness, Metallic, Wetness, Dirt, Livery, Damage) использует код в Source/ApexGame.
"""
import os
import sys

import unreal

# APEX_ROOT задаёт import_all.py: там скрипты могут лежать вне открытого проекта
ROOT = os.environ.get("APEX_ROOT") or unreal.Paths.convert_relative_path_to_full(unreal.Paths.project_dir())
sys.path[:0] = [os.path.join(ROOT, "Content", "Python"), os.path.join(ROOT, "SourceArt", "blender")]
import apex_env_hlsl as H  # noqa: E402
from apex_hlsl import CLUSTER, DIRT, DROPS, PAINT_COLOR, SCREEN  # noqa: E402
from env.envmats import ENV, GROUND, MASK, ROAD, SCANS  # noqa: E402
from mats import CLEAR, MATS, TILES  # noqa: E402

MEL = unreal.MaterialEditingLibrary
FOLDER = "/Game/Materials"
ENVTEX = "/Game/Env/Textures"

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
for (int j = 0; j < 4; j++) // мелкая рябь пятнами ветра
{
    float2 e = float2(cos(j * 2.4 + 0.3), sin(j * 2.4 + 0.3));
    float k = 9.0 * pow(1.7, j);
    s += e * cos(dot(p, e) * k + T * sqrt(9.81 * k) + 2.0 * sin(dot(p, d[j]) * 0.21)) * 0.018 * (0.6 + 0.4 * sin(dot(p, d[j]) * 0.07 + T * 0.2));
}
return normalize(float3(-s * (1.0 + Rain * 1.5) + R.xy, 1.0));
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


def ripples(g):
    """Круги от капель и колёс; параметры R0..R3 и Rain пишет ApexSurface."""
    inputs = {"WorldPos": g.node(unreal.MaterialExpressionWorldPosition), "T": g.node(unreal.MaterialExpressionTime), "Rain": g.scalar("Rain", 0.0)}
    for i in range(4):
        ring = g.vector(f"R{i}", (0, 0, 0, 0))
        inputs.update({f"R{i}": ring, f"A{i}": (ring, "A")})
    return g.custom(H.RIPPLES, F3, inputs)


def surface():
    g = Graph("M_ApexSurface")
    color, rough, metal, wet = g.vector("Color", (0.5, 0.5, 0.5, 1)), g.scalar("Roughness", 0.8), g.scalar("Metallic", 0.0), g.scalar("Wetness", 0.0)
    g.out(g.custom("return Color.rgb * lerp(1.0, 0.55, Wet);", F3, {"Color": color, "Wet": wet}), MP.MP_BASE_COLOR)
    g.out(g.custom("return lerp(Rough, Rough * 0.35, Wet);", F1, {"Rough": rough, "Wet": wet}), MP.MP_ROUGHNESS)
    g.out(metal, MP.MP_METALLIC)
    g.finish()


def glow():
    """Светящиеся панели гаража: Glow в кд/м2."""
    g = Graph("M_ApexGlow")
    g.out(g.custom("return Color.rgb * Glow;", F3, {"Color": g.vector("Color", (1, 1, 1, 1)), "Glow": g.scalar("Glow", 500.0)}), MP.MP_EMISSIVE_COLOR)
    g.out(g.vector("Base", (0, 0, 0, 1)), MP.MP_BASE_COLOR)
    g.out(g.scalar("Roughness", 0.5), MP.MP_ROUGHNESS)
    g.finish()


def layers(g, table):
    """Наборы C/N/ORM для слоёв; семплеры общие, иначе их не хватит (предел 16)."""
    return {k: {kind: sample(g, texture(name, kind, ENVTEX), kind, size, shared=True) for kind in ("C", "N", "ORM")} for k, (name, size) in table.items()}


def road():
    """Асфальт со сканов, трещины и заплаты из T_RoadMask, стёртая разметка, занесённый край, лужи с рябью.
    Развёртка в метрах; цвет вершин: g — ширина / 25,5, b — трасса без осевой (ApexCore, BuildRoadMesh)."""
    g = Graph("M_ApexRoad")
    wet = g.scalar("Wetness", 0.0)
    if not texture("RoadMask", "C", ENVTEX):  # моделей окружения нет: простой асфальт с пятнами
        color, rough = g.vector("Color", (0.03, 0.03, 0.03, 1)), g.scalar("Roughness", 0.82)
        noise = g.custom(ROAD_NOISE, F2, {"WorldPos": g.node(unreal.MaterialExpressionWorldPosition)})
        g.out(g.custom("return Color.rgb * (0.75 + 0.5 * N.x) * lerp(1.0, 0.45, Wet);", F3, {"Color": color, "N": noise, "Wet": wet}), MP.MP_BASE_COLOR)
        g.out(g.custom("return lerp(Rough, lerp(0.32, 0.03, N.y), Wet);", F1, {"Rough": rough, "N": noise, "Wet": wet}), MP.MP_ROUGHNESS)
        g.finish()
        return
    s = layers(g, ROAD)
    mask, seams = sample(g, texture("RoadMask", "C", ENVTEX), "ORM", MASK, shared=True), sample(g, texture("RoadMask", "N", ENVTEX), "N", MASK, shared=True)
    base = {"UV": g.node(unreal.MaterialExpressionTextureCoordinate), "VC": g.node(unreal.MaterialExpressionVertexColor), "K": mask}
    head = "float U = UV.x, V = UV.y, W = VC.y * 25.5, Style = VC.z, Noise = K.z, Crack = K.x, Patch = K.y;"

    def part(code, kind, **more):
        return g.custom(head + code, kind, {**base, **more})
    edge = part(H.ROAD_EDGE, F1)
    paint_ = part("float Lum = A.y;" + H.ROAD_PAINT, F1, A=s["A"]["C"])
    puddle = part(H.ROAD_PUDDLE, F1, Wet=wet, Edge=edge)
    g.out(part(H.ROAD_COLOR, F3, A=s["A"]["C"], B=s["B"]["C"], G=s["G"]["C"], Paint=paint_, Edge=edge, Wet=wet, Puddle=puddle), MP.MP_BASE_COLOR)
    g.out(part("float RA = MA.y, RB = MB.y, RG = MG.y;" + H.ROAD_ROUGH, F1, MA=s["A"]["ORM"], MB=s["B"]["ORM"], MG=s["G"]["ORM"], Paint=paint_, Edge=edge, Wet=wet, Puddle=puddle), MP.MP_ROUGHNESS)
    g.out(part("float3 Ripple = Rings * Puddle;" + H.ROAD_NORMAL, F3, NA=s["A"]["N"], NG=s["G"]["N"], NK=seams, Rings=ripples(g), Edge=edge, Puddle=puddle), MP.MP_NORMAL)
    g.out(g.custom("return lerp(M.x, 1.0, Puddle);", F1, {"M": s["A"]["ORM"], "Puddle": puddle}), MP.MP_AMBIENT_OCCLUSION)
    g.finish()


def ground():
    """Трава, опавшая листва, гравий, мощение и скала; доли слоёв в цвете вершин (ApexCore, GroundLayers)."""
    g = Graph("M_ApexGround")
    wet = g.scalar("Wetness", 0.0)
    if not texture("RoadMask", "C", ENVTEX):
        color = g.vector("Color", (0.055, 0.095, 0.025, 1))
        g.out(g.custom("return Color.rgb * lerp(1.0, 0.55, Wet);", F3, {"Color": color, "Wet": wet}), MP.MP_BASE_COLOR)
        g.out(g.custom("return lerp(0.95, 0.4, Wet);", F1, {"Wet": wet}), MP.MP_ROUGHNESS)
        g.finish()
        return
    s, vc = layers(g, GROUND), g.node(unreal.MaterialExpressionVertexColor)
    small, large = (sample(g, texture("RoadMask", "C", ENVTEX), "ORM", size, shared=True) for size in (7.3, 61))
    noise = {"K1": small, "K2": large}
    head = "float N1 = K1.z, N2 = K2.z;"
    rock = (vc, "A")
    m = g.custom(head + "float LeafLum = Leaf.x;" + H.GROUND_WEIGHTS, F3, {**noise, "V": vc, "Leaf": s["Leaves"]["C"]})
    g.out(g.custom(head + H.GROUND_COLOR, F3, {**noise, **{k: s[k]["C"] for k in s}, "M": m, "RockW": rock, "Wet": wet}), MP.MP_BASE_COLOR)
    g.out(g.custom("".join(f"float R{k} = O{k}.y;" for k in s) + H.GROUND_ROUGH, F1, {**{"O" + k: s[k]["ORM"] for k in s}, "M": m, "Wet": wet}), MP.MP_ROUGHNESS)
    g.out(g.custom(H.GROUND_NORMAL, F3, {**{"N" + k: s[k]["N"] for k in s}, "M": m, "RockW": rock}), MP.MP_NORMAL)
    g.finish()


def wind(g, strength=1.0):
    uv1 = g.node(unreal.MaterialExpressionTextureCoordinate, coordinate_index=1)
    inputs = {"WorldPos": g.node(unreal.MaterialExpressionWorldPosition), "T": g.node(unreal.MaterialExpressionTime), "VC": g.node(unreal.MaterialExpressionVertexColor), "H": uv1, "Wind": g.scalar("Wind", strength)}
    g.out(g.custom(H.WIND, F3, inputs), MP.MP_WORLD_POSITION_OFFSET)
    g.mat.set_editor_property("max_world_position_offset_displacement", 60.0)  # Nanite и тени иначе отсекают края крон


def foliage(g, color, shade):
    """Листва пропускает свет: цвет просвета теплее и ярче отражённого."""
    g.mat.set_editor_property("two_sided", True)
    g.mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    base = g.custom("float Shade = " + shade[1] + ";" + H.FOLIAGE_COLOR, F3, {**color, "VA": shade[0], "Rnd": g.node(unreal.MaterialExpressionPerInstanceRandom)})
    g.out(base, MP.MP_BASE_COLOR)
    g.out(g.custom("return C * float3(1.0, 0.84, 0.60);", F3, {"C": base}), MP.MP_SUBSURFACE_COLOR)
    wind(g)


def env_slot(slot):
    e, g = ENV[slot], Graph(f"M_Env_{slot}")
    alpha = (g.node(unreal.MaterialExpressionVertexColor), "A")
    if e["kind"] == "flat":
        g.out(g.vector("Color", (*e["color"], 1)), MP.MP_BASE_COLOR)
        g.out(g.scalar("Roughness", e["rough"]), MP.MP_ROUGHNESS)
        g.out(g.scalar("Metallic", e.get("metal", 0.0)), MP.MP_METALLIC)
        g.finish()
        return
    if e["kind"] == "turf":
        green, dry = g.vector("Color", (*e["color"], 1)), g.vector("Dry", (*e["dry"], 1))
        blade = g.custom("return lerp(A.rgb, B.rgb, V.z);", F3, {"A": green, "B": dry, "V": g.node(unreal.MaterialExpressionVertexColor)})
        foliage(g, {"C": blade, "Tint": g.custom("return float3(1.0, 1.0, 1.0);", F3, {})}, (alpha, "VA * 1.5 - 0.5"))
        g.out(g.scalar("Roughness", e["rough"]), MP.MP_ROUGHNESS)
        g.finish()
        return
    maps = {k: texture(e["tex"], k, ENVTEX) for k in ("C", "N", "ORM")}
    colour, tint = sample(g, maps["C"], "C", 1.0 / e["tile"]), g.vector("Color", (*e["tint"], 1))
    g.out(sample(g, maps["N"], "N", 1.0 / e["tile"]), MP.MP_NORMAL)
    if e["kind"] == "leaf":
        foliage(g, {"C": colour, "Tint": g.custom("return C.rgb;", F3, {"C": tint})}, (alpha, "VA"))
        g.out(g.scalar("Roughness", e["rough"]), MP.MP_ROUGHNESS)
    else:
        g.out(g.custom("return saturate(C * T.rgb);", F3, {"C": colour, "T": tint}), MP.MP_BASE_COLOR)
        orm = sample(g, maps["ORM"], "ORM", 1.0 / e["tile"])
        g.out(g.custom("return M.x;", F1, {"M": orm}), MP.MP_AMBIENT_OCCLUSION)
        g.out(g.custom("return M.y;", F1, {"M": orm}), MP.MP_ROUGHNESS)
        if e["kind"] == "bark":
            wind(g)
    g.finish()


def scan(name):
    e, g = SCANS[name], Graph(f"M_Env_{name}")
    colour, tint = sample(g, texture(name, "C", ENVTEX), "C", 1.0), g.vector("Color", (*e["tint"], 1))
    g.out(sample(g, texture(name, "N", ENVTEX), "N", 1.0), MP.MP_NORMAL)
    orm = sample(g, texture(name, "ORM", ENVTEX), "ORM", 1.0)
    g.out(g.custom("return M.y;", F1, {"M": orm}), MP.MP_ROUGHNESS)
    if e["kind"] == "mask":
        g.mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_MASKED)
        g.mat.set_editor_property("opacity_mask_clip_value", 0.4)
        foliage(g, {"C": colour, "Tint": g.custom("return C.rgb;", F3, {"C": tint})}, ((g.node(unreal.MaterialExpressionVertexColor), "A"), "VA"))
        g.out(g.custom("return A;", F1, {"A": (colour, "A")}), MP.MP_OPACITY_MASK)
    else:
        g.out(g.custom("return saturate(C * T.rgb);", F3, {"C": colour, "T": tint}), MP.MP_BASE_COLOR)
        g.out(g.custom("return M.x;", F1, {"M": orm}), MP.MP_AMBIENT_OCCLUSION)
    g.finish()


def mist(name, color, opacity):
    """Брызги и пыль: мягкие пятна, освещённые объёмно, без резкой кромки у земли."""
    g = Graph(name)
    g.mat.set_editor_property("blend_mode", unreal.BlendMode.BLEND_TRANSLUCENT)
    g.mat.set_editor_property("two_sided", True)
    g.mat.set_editor_property("translucency_lighting_mode", unreal.TranslucencyLightingMode.TLM_VOLUMETRIC_NON_DIRECTIONAL)
    g.out(g.vector("Color", color), MP.MP_BASE_COLOR)
    g.out(g.scalar("Roughness", 1.0), MP.MP_ROUGHNESS)
    fade = g.node(unreal.MaterialExpressionDepthFade, fade_distance_default=25.0)
    soft = g.custom(f"return A * {opacity};", F1, {"A": (g.node(unreal.MaterialExpressionVertexColor), "A")})
    if not MEL.connect_material_expressions(soft, "", fade, "Opacity"):
        raise RuntimeError(f"{name}: depth fade was not connected")
    g.out(fade, MP.MP_OPACITY)
    g.finish(nanite=False)


def fallen_leaf():
    g = Graph("M_ApexFallenLeaf")
    g.mat.set_editor_property("two_sided", True)
    g.mat.set_editor_property("shading_model", unreal.MaterialShadingModel.MSM_TWO_SIDED_FOLIAGE)
    hue = g.custom("return lerp(float3(0.55, 0.33, 0.04), lerp(float3(0.42, 0.13, 0.02), float3(0.16, 0.06, 0.025), saturate(A * 2.0 - 1.0)), saturate(A * 2.0));", F3, {"A": (g.node(unreal.MaterialExpressionVertexColor), "A")})
    g.out(hue, MP.MP_BASE_COLOR)
    g.out(hue, MP.MP_SUBSURFACE_COLOR)
    g.out(g.scalar("Roughness", 0.7), MP.MP_ROUGHNESS)
    g.finish(nanite=False)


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
    color, rough, metal = g.vector("Color", (0.6, 0.02, 0.02, 1)), g.scalar("Roughness", 0.42), g.scalar("Metallic", 0.35)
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
    flake = sample(g, flakes, "N", 0.05) if flakes else g.custom("return float3(0.0, 0.0, 1.0);", F3, {})
    scratch = g.custom(H.SCRATCHES, F2, {"UV": g.node(unreal.MaterialExpressionTextureCoordinate)})
    bump(g, drops, g.custom("return normalize(float3(N.xy + S, N.z));", F3, {"N": flake, "S": scratch}))
    g.finish()


def texture(name, kind, folder="/Game/Cars/Textures"):
    """Карта, если её уже импортировали import_cars.py или import_env.py."""
    path = f"{folder}/T_{name}_{kind}"
    return unreal.load_asset(path) if unreal.EditorAssetLibrary.does_asset_exist(path) else None


def sample(g, asset, kind, size, shared=False):
    if not asset:
        raise RuntimeError(f"{g.path}: texture {kind} is missing")
    kinds = {"N": unreal.MaterialSamplerType.SAMPLERTYPE_NORMAL, "ORM": unreal.MaterialSamplerType.SAMPLERTYPE_MASKS, "C": unreal.MaterialSamplerType.SAMPLERTYPE_COLOR}
    uv = g.node(unreal.MaterialExpressionTextureCoordinate, u_tiling=1.0 / size, v_tiling=1.0 / size)
    node = g.node(unreal.MaterialExpressionTextureSample, texture=asset, sampler_type=kinds[kind])
    if shared:
        node.set_editor_property("sampler_source", unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS)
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
        # Стекло тонкое: прямой взгляд почти не смещается, а капли и изгиб преломляют фон.
        g.mat.set_editor_property("refraction_method", unreal.RefractionMode.RM_PIXEL_NORMAL_OFFSET)
        g.out(g.scalar("Refraction", 1.06), MP.MP_REFRACTION)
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
    g.out(g.custom(WATER_NORMAL, F3, {"WorldPos": g.node(unreal.MaterialExpressionWorldPosition), "T": g.node(unreal.MaterialExpressionTime), "Rain": g.scalar("Rain", 0.0), "R": ripples(g)}), MP.MP_NORMAL)
    g.finish()


surface()
glow()
road()
ground()
mist("M_ApexSpray", (0.72, 0.76, 0.80, 1), 0.8)
mist("M_ApexDust", (0.30, 0.24, 0.17, 1), 0.7)
fallen_leaf()
paint()
grass()
translucent("M_ApexSkid", (0.006, 0.006, 0.007, 1), 0.75, 0.8)
translucent("M_ApexRain", (0.75, 0.82, 0.9, 1), 0.1, 0.22)
water()
mirror()
for slot in MATS:
    if slot != "Paint":
        car_slot(slot)
if texture("RoadMask", "C", ENVTEX):
    for slot in ENV:
        env_slot(slot)
    for name in SCANS:
        scan(name)
