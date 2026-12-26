"""Код узлов Custom. Без import unreal: Tests/shaders/preview.js рисует эти же строки в WebGL, чтобы увидеть результат без движка.

Поэтому здесь только общее подмножество HLSL и GLSL: без массивов, методов и неявных приведений int к float.
"""

# Капли: xy — наклон нормали, z — маска. UV в метрах.
DROPS = """
float3 o = float3(0.0, 0.0, 0.0);
for (int i = 0; i < 3; i++)
{
    float layer = float(i);
    float2 q = UV * (45.0 + 40.0 * layer) + float2(layer * 7.3, layer * 3.1);
    float2 c = floor(q);
    float h = frac(sin(dot(c, float2(12.9898, 78.233))) * 43758.5453);
    float h2 = frac(h * 57.31);
    float life = frac(h * 13.7 + T * (0.03 + 0.05 * h2));
    float r = (0.14 + 0.22 * h2) * saturate(4.0 * (1.0 - life));
    float2 d = q - c - 0.5 - (float2(h, h2) - 0.5) * 0.4;
    float k = step(frac(h * 91.7), Wet * 0.6) * saturate(1.0 - dot(d, d) / max(r * r, 0.0001));
    o += float3(d / max(r, 0.01) * step(0.001, k) * 0.9, k);
}
return float3(o.xy, saturate(o.z * 3.0));
"""

# Щиток приборов. UV: 0..1, v вниз. Digits рисуются семисегментными.
CLUSTER = """
float2 p = float2(UV.x * 2.65, UV.y);
float3 accent = Style < 0.5 ? float3(0.10, 0.45, 1.0) : Style < 1.5 ? float3(1.0, 0.06, 0.04) : float3(1.0, 0.62, 0.05);
float3 ink = float3(0.85, 0.9, 1.0);
float3 col = lerp(float3(0.004, 0.006, 0.010), accent * 0.035, saturate(1.0 - 2.2 * length(p - float2(1.325, 0.5))));
float rev = saturate(Rpm / (Redline * 1.12));
float go = saturate(Speed / MaxSpeed);
for (int k = 0; k < 2; k++)
{
    float right = float(k);
    float value = right > 0.5 ? rev : go;
    float2 c = float2(right > 0.5 ? 2.13 : 0.52, 0.52);
    float R = 0.43;
    if (Style > 0.5 && Style < 1.5) { c = float2(right > 0.5 ? 1.325 : 0.40, right > 0.5 ? 0.53 : 0.60); R = right > 0.5 ? 0.46 : 0.30; }
    float2 d = p - c;
    float r = Style < 0.5 ? max(abs(d.x) * 0.92 + abs(d.y) * 0.42, abs(d.y) * 1.02) : length(d);
    float a = atan2(d.x * (Style < 0.5 && right > 0.5 ? -1.0 : 1.0), -d.y) / 6.2831853;
    float t = (a + 0.36) / 0.72;
    float inside = step(0.0, t) * step(t, 1.0);
    float ring = smoothstep(0.012, 0.004, abs(r - R * 0.95));
    float red = right > 0.5 ? step(1.0 / 1.12, t) : 0.0;
    col += inside * ring * lerp(ink * 0.35, float3(1.0, 0.03, 0.02), red);
    float marks = right > 0.5 ? Redline * 1.12 / 1000.0 : MaxSpeed / 20.0;
    float f = abs(frac(t * marks + 0.5) - 0.5) / marks;
    float tick = smoothstep(0.0060, 0.0025, f * R * 4.5) * step(R * 0.83, r) * step(r, R * 0.94);
    col += inside * tick * lerp(ink * 0.8, float3(1.0, 0.05, 0.03), red);
    float band = step(R * 0.70, r) * step(r, R * 0.80) * step(t, value) * inside;
    col += band * lerp(accent * (0.15 + 0.6 * t), float3(1.0, 0.04, 0.02), red);
    float needle = smoothstep(0.010, 0.003, abs(t - value) * R * 4.5) * step(R * 0.50, r) * step(r, R * 0.92) * inside;
    col += needle * float3(1.0, 0.9, 0.85) * 1.6;
}
bool wide = Style > 0.5 && Style < 1.5;
for (int n = 0; n < 4; n++)
{
    float slot = float(n);
    float show = 1.0;
    float digit = 0.0;
    float H = 0.13;
    float2 at = float2(0.0, 0.0);
    float kmh = floor(Speed + 0.5);
    if (n < 3)
    {
        float unit = n == 0 ? 100.0 : n == 1 ? 10.0 : 1.0;
        digit = fmod(floor(kmh / unit), 10.0);
        show = kmh >= unit || n == 2 ? 1.0 : 0.0;
        at = float2((wide ? 1.325 : 0.52) + (slot - 1.0) * 0.115, 0.52);
    }
    else
    {
        digit = Gear < 0.0 ? 10.0 : Gear < 0.5 ? 11.0 : Gear;
        H = 0.20;
        at = wide ? float2(2.25, 0.55) : float2(1.325, 0.55);
    }
    float mask = digit < 0.5 ? 63.0 : digit < 1.5 ? 6.0 : digit < 2.5 ? 91.0 : digit < 3.5 ? 79.0 : digit < 4.5 ? 102.0 : digit < 5.5 ? 109.0 : digit < 6.5 ? 125.0 : digit < 7.5 ? 7.0 : digit < 8.5 ? 127.0 : digit < 9.5 ? 111.0 : digit < 10.5 ? 80.0 : 84.0;
    float2 g = (p - at) / H;
    g.x += g.y * 0.10;
    float lit = 0.0;
    for (int s = 0; s < 7; s++)
    {
        float on = fmod(floor(mask / exp2(float(s))), 2.0);
        float2 m = s == 0 ? float2(0.0, -0.5) : s == 1 ? float2(0.28, -0.25) : s == 2 ? float2(0.28, 0.25) : s == 3 ? float2(0.0, 0.5) : s == 4 ? float2(-0.28, 0.25) : s == 5 ? float2(-0.28, -0.25) : float2(0.0, 0.0);
        bool across = s == 0 || s == 3 || s == 6;
        float2 e = abs(g - m) - (across ? float2(0.21, 0.0) : float2(0.0, 0.18));
        lit = max(lit, on * smoothstep(0.075, 0.045, length(max(e, float2(0.0, 0.0)))));
    }
    col += show * lit * (n == 3 ? (Rpm > Redline * 0.95 ? float3(1.0, 0.05, 0.03) : accent * 1.4) : ink);
}
return col * Glow;
"""

# Центральный экран: схема дорог и плитки меню.
SCREEN = """
float2 p = UV * float2(2.4, 1.0);
float3 col = float3(0.010, 0.016, 0.026);
float2 m = p * 3.0 + float2(T * 0.03, T * 0.01);
float roads = min(abs(frac(m.x + 0.25 * sin(m.y * 1.7)) - 0.5), abs(frac(m.y * 1.3 + 0.2 * sin(m.x * 2.1)) - 0.5));
float map = step(p.x, 1.55);
col += map * smoothstep(0.035, 0.015, roads) * float3(0.10, 0.14, 0.20);
col += map * smoothstep(0.018, 0.008, abs(p.y - 0.5 - 0.18 * sin(p.x * 4.0))) * float3(0.05, 0.45, 1.0);
float2 q = float2((p.x - 1.62) / 0.70, frac(p.y * 3.0));
float tile = step(0.0, q.x) * step(q.x, 1.0) * step(0.08, q.y) * step(q.y, 0.92);
float line2 = step(0.12, q.x) * step(q.x, 0.55 + 0.3 * frac(floor(p.y * 3.0) * 0.37)) * step(0.42, q.y) * step(q.y, 0.56);
col += tile * (float3(0.018, 0.026, 0.040) + line2 * float3(0.45, 0.5, 0.6));
return col * Glow;
"""

# Полосы, грязь на кузове.
PAINT_COLOR = """
float side = abs(UV.y - 0.5);
float stripes = step(0.03, side) * step(side, 0.12);
float diagonal = step(0.5, frac((UV.x + UV.y) * 4.0));
float twoTone = step(UV.x, 0.45);
float mask = Livery < 0.5 ? 0.0 : Livery < 1.5 ? stripes : Livery < 2.5 ? diagonal * 0.8 : twoTone;
float3 c = lerp(Color.rgb, dot(Color.rgb, float3(0.3, 0.6, 0.1)) > 0.35 ? float3(0.02, 0.02, 0.025) : float3(0.8, 0.8, 0.78), mask);
return lerp(c, float3(0.16, 0.12, 0.08), DirtMask);
"""
DIRT = """
float n = 0.0;
float2 q = UV * 14.0;
float w = 0.5;
for (int i = 0; i < 4; i++)
{
    float2 c = floor(q);
    float2 f = q - c;
    f = f * f * (3.0 - 2.0 * f);
    float a = frac(sin(dot(c, float2(12.9898, 78.233))) * 43758.5453);
    float b = frac(sin(dot(c + float2(1.0, 0.0), float2(12.9898, 78.233))) * 43758.5453);
    float d = frac(sin(dot(c + float2(0.0, 1.0), float2(12.9898, 78.233))) * 43758.5453);
    float e = frac(sin(dot(c + float2(1.0, 1.0), float2(12.9898, 78.233))) * 43758.5453);
    n += w * lerp(lerp(a, b, f.x), lerp(d, e, f.x), f.y);
    q = q * 2.7 + 3.1;
    w *= 0.5;
}
return saturate(smoothstep(1.0 - 1.1 * Dirt, 1.35 - 1.1 * Dirt, n) * 0.9) * step(0.001, Dirt);
"""
