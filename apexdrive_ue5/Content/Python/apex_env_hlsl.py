"""Шейдеры дороги и земли. Один код для двух мест: узлы Custom в Unreal (create_materials.py) и OSL в Blender (SourceArt/blender/env/preview.py).

Поэтому здесь только float и float3, lerp, saturate, smoothstep, frac, floor, min, max, abs, sin. Нормали в формате DirectX (0..1 уже развёрнуты в -1..1).
K — маска T_RoadMask: r — трещины, g — заплаты, b — плавный шум (им же задаются лужи и пятна).
"""

# Разметка: U — метры от левого края, V — метры вдоль, W — ширина, Style > 0.5 — трасса без осевой линии. Возвращает долю краски.
ROAD_PAINT = """
float edge = min(U, W - U);
float side = 1.0 - smoothstep(0.060, 0.072, abs(edge - 0.32));
float lanes = max(2.0, floor(W / 3.6 + 0.5));
float lane = W / lanes;
float near = abs(U - lane * floor(U / lane + 0.5));
float dash = smoothstep(0.0, 0.02, frac(V / 9.0) - 0.02) * (1.0 - smoothstep(0.33, 0.35, frac(V / 9.0)));
float centre = (1.0 - smoothstep(0.055, 0.067, near)) * dash * smoothstep(0.8, 1.0, edge) * (1.0 - step(0.5, Style));
float worn = smoothstep(0.16, 0.50, Lum * 1.1 + (Noise - 0.5) * 1.0 + 0.24) * (1.0 - 0.9 * Crack) * (1.0 - 0.85 * Patch);
return max(side, centre) * worn;
"""

# Земля, занесённая на край полотна: 0 — чистый асфальт, 1 — гравий. Край получается рваным.
ROAD_EDGE = """
float edge = min(U, W - U);
return 1.0 - smoothstep(-0.02, 0.22, edge + (Noise - 0.62) * 0.55);
"""

# Лужи: только в мокрую погоду, в низинах маски и в колеях.
ROAD_PUDDLE = """
float lanes = max(2.0, floor(W / 3.6 + 0.5));
float across = frac(U / W * lanes);
float rut = max(1.0 - smoothstep(0.0, 0.13, abs(across - 0.27)), 1.0 - smoothstep(0.0, 0.13, abs(across - 0.73)));
return smoothstep(0.68, 0.78, Noise + 0.10 * rut) * smoothstep(0.35, 0.9, Wet) * (1.0 - Edge);
"""

ROAD_COLOR = """
float lanes = max(2.0, floor(W / 3.6 + 0.5));
float across = frac(U / W * lanes);
float rut = max(1.0 - smoothstep(0.0, 0.16, abs(across - 0.27)), 1.0 - smoothstep(0.0, 0.16, abs(across - 0.73)));
float3 c = lerp(A * float3(0.62, 0.60, 0.58), B * float3(0.50, 0.50, 0.52), K.y * 0.7);
c = c * (0.80 + 0.40 * Noise) * (1.0 - 0.16 * rut);
c = c * (1.0 - 0.34 * K.x);
c = lerp(c, float3(0.62, 0.61, 0.57) * (0.72 + 0.5 * A.x), Paint);
float dust = 1.0 - smoothstep(0.1, 1.5, min(U, W - U) + (Noise - 0.5) * 1.2);
c = lerp(c, c * 0.6 + G * float3(0.17, 0.14, 0.10), dust * 0.6);
c = lerp(c, G * float3(0.44, 0.37, 0.28), Edge);
return c * lerp(1.0, 0.45, Wet * (1.0 - 0.35 * Paint)) * lerp(1.0, 0.55, Puddle);
"""

ROAD_ROUGH = """
float r = lerp(RA, RB * 0.92, K.y);
r = lerp(r, 0.62, Paint * 0.7);
r = lerp(r, RG, Edge);
r = lerp(r, 0.30 + 0.25 * r, Wet);
return lerp(r, 0.03, Puddle);
"""

# NA — асфальт, NK — трещины и края заплат, NG — гравий, Ripple — рябь от капель и машин
ROAD_NORMAL = """
float flat_ = 1.0 - Puddle;
float3 n = lerp(NA, NG, Edge);
return normalize(float3((n.x + NK.x * 0.9 * (1.0 - Edge)) * flat_ + Ripple.x, (n.y + NK.y * 0.9 * (1.0 - Edge)) * flat_ + Ripple.y, max(n.z, 0.2)));
"""

# V — цвет вершины: гравий, листва, мощение (доля скалы — отдельно, в альфе). Возвращает резкие границы слоёв.
GROUND_WEIGHTS = """
float gravel = smoothstep(0.30, 0.62, V.x + (N1 - 0.5) * 0.9);
float litter = smoothstep(0.62, 1.00, V.y * 0.80 + (N1 - 0.5) * 1.1 + (LeafLum - 0.28) * 1.4) * (1.0 - 0.85 * gravel);
return float3(gravel, litter, smoothstep(0.45, 0.55, V.z));
"""

# Скан травы бурый: берём его рисунок, а цвет задаём зелёный.
GROUND_COLOR = """
float lum = Grass.x * 0.3 + Grass.y * 0.6 + Grass.z * 0.1;
float3 grass = lerp(lum * float3(0.42, 0.72, 0.16), Grass * float3(0.55, 0.66, 0.40), 0.35 * smoothstep(0.45, 0.85, N2)) * (0.75 + 0.5 * N1);
float3 c = lerp(grass, Leaves * float3(1.15, 0.92, 0.62), M.y);
c = lerp(c, Gravel * float3(0.44, 0.37, 0.28), M.x);
c = lerp(c, Rock, smoothstep(0.35, 0.65, RockW + (N1 - 0.5) * 0.6));
c = lerp(c, Paving, M.z);
return c * lerp(1.0, 0.55, Wet);
"""

GROUND_ROUGH = """
float r = lerp(lerp(lerp(RGrass, RLeaves, M.y), RGravel, M.x), RPaving, M.z);
return lerp(r, 0.25 + 0.3 * r, Wet);
"""

GROUND_NORMAL = """
float3 n = lerp(lerp(NGrass, NLeaves, M.y), NGravel, M.x);
n = lerp(n, NRock, smoothstep(0.35, 0.65, RockW));
n = lerp(n, NPaving, M.z);
return normalize(n);
"""

# --- только Unreal -----------------------------------------------------------------------------------------

# Ветер: ствол качается целиком, ветки со своей фазой, листья дрожат. VC: r — гибкость, g — фаза ветки, b — лист; H.x — высота точки, м.
WIND = """
float3 dir = float3(0.8, 0.6, 0.0);
float along = dot(WorldPos.xy, dir.xy);
float gust = 0.55 + 0.45 * sin(along * 0.0006 - T * 0.9) + 0.25 * sin(along * 0.0017 - T * 2.3);
float h = saturate(H.x / 15.0);
float ph = VC.y * 6.283;
float3 o = dir * h * h * 26.0 * gust * (1.0 + 0.35 * sin(T * 1.1 + along * 0.0011));
o += (dir * 0.7 + float3(0.0, 0.0, 0.5)) * VC.x * 7.0 * gust * sin(T * 1.9 + ph) * saturate(H.x);
o += float3(sin(T * 7.1 + WorldPos.x * 0.11 + ph), cos(T * 8.3 + WorldPos.y * 0.13), sin(T * 6.1 + WorldPos.x * 0.07)) * VC.z * 1.3 * gust * saturate(H.x * 2.0);
return o * Wind;
"""

# Каждое дерево чуть другого оттенка; Shade — глубина кроны.
FOLIAGE_COLOR = """
return C * Tint * lerp(0.45, 1.0, Shade) * lerp(float3(0.82, 0.96, 0.92), float3(1.14, 1.00, 0.86), Rnd);
"""

# Рябь на лужах и воде: кольца от капель дождя и до четырёх следов машин (xy — центр в см, z — сила, w — возраст в секундах).
RIPPLES = """
float2 s = 0;
for (int i = 0; i < 3; i++)
{
    float cell = 22.0 + 9.0 * i;
    float2 q = WorldPos.xy / cell + i * 17.3;
    float2 id = floor(q), f = frac(q) - 0.5;
    float h = frac(sin(dot(id, float2(12.9898, 78.233))) * 43758.5453);
    float age = frac(T * 1.4 + h);
    float2 c = f - (float2(frac(h * 7.1), frac(h * 13.7)) - 0.5) * 0.5;
    float d = length(c) + 1e-4;
    s += c / d * sin((d - age * 0.5) * 55.0) * exp(-abs(d - age * 0.5) * 22.0) * (1.0 - age) * Rain * 0.35;
}
float4 car[4] = { float4(R0.xyz, A0), float4(R1.xyz, A1), float4(R2.xyz, A2), float4(R3.xyz, A3) };
for (int j = 0; j < 4; j++)
{
    float2 c = (WorldPos.xy - car[j].xy) * 0.01;
    float d = length(c) + 1e-4, front = car[j].w * 2.2;
    s += c / d * sin((d - front) * 9.0) * exp(-abs(d - front) * 1.6) * car[j].z * saturate(1.0 - car[j].w / 2.5) * 0.45;
}
return float3(s, 0.0);
"""

# Микроцарапины лака: редкие тонкие дуги, видны только в блике. Возвращает наклон нормали.
SCRATCHES = """
float2 s = 0;
for (int i = 0; i < 3; i++)
{
    float2 q = UV * (9.0 + 7.0 * i) + i * 3.7;
    float2 id = floor(q), f = frac(q) - 0.5;
    float h = frac(sin(dot(id, float2(12.9898, 78.233))) * 43758.5453), a = h * 6.283;
    float2 n = float2(cos(a), sin(a));
    float d = dot(f, n) + 0.25 * dot(f, float2(-n.y, n.x)) * dot(f, float2(-n.y, n.x)) - (h - 0.5) * 0.4;
    s += n * (1.0 - smoothstep(0.0, 0.004, abs(d))) * step(0.55, h) * 0.05;
}
return s;
"""
