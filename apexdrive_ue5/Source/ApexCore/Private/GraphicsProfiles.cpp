#include "GraphicsProfiles.h"

namespace apex
{
const char* QualityName(Quality q)
{
	static const char* names[] = {"Very Low", "Low", "Medium", "High", "Ultra", "Extreme", "Extreme RTX"};
	return names[std::min<int>(static_cast<int>(q), 6)];
}

GraphicsSettings MakeProfile(Quality q)
{
	GraphicsSettings s;
	const int l = std::min(static_cast<int>(q), 5);
	s.textures = s.shadows = s.reflections = s.foliage = s.viewDistance = s.effects = s.globalIllumination = l;
	s.rayTracing = q == Quality::ExtremeRTX ? 3 : 0;
	s.upscaleMode = l <= 1 ? UpscaleMode::Performance : l == 2 ? UpscaleMode::Balanced : l <= 4 ? UpscaleMode::Quality : UpscaleMode::Native;
	if (q == Quality::ExtremeRTX) s.upscaleMode = UpscaleMode::Quality;
	return s;
}

int TexturePoolMb(int t)
{
	static const int pool[] = {600, 1000, 2000, 3500, 6000, 10000};
	return pool[std::clamp(t, 0, 5)];
}

GraphicsSettings Validate(GraphicsSettings s, const GpuCaps& caps, std::vector<std::string>* notes)
{
	auto note = [&](const std::string& t) { if (notes) notes->push_back(t); };
	for (int* v : {&s.textures, &s.shadows, &s.reflections, &s.foliage, &s.viewDistance, &s.effects, &s.globalIllumination}) *v = std::clamp(*v, 0, 5);
	s.rayTracing = std::clamp(s.rayTracing, 0, 3);
	s.hdrNits = std::clamp(s.hdrNits, 400, 4000);
	s.fpsLimit = s.fpsLimit <= 0 ? 0 : std::max(30, s.fpsLimit);
	if (s.rayTracing && !caps.hardwareRayTracing) { s.rayTracing = 0; note("rt_unsupported"); }
	const bool have = s.upscaler == Upscaler::TSR || (s.upscaler == Upscaler::DLSS && caps.dlss) || (s.upscaler == Upscaler::FSR && caps.fsr) || (s.upscaler == Upscaler::XeSS && caps.xess);
	if (!have) { s.upscaler = Upscaler::TSR; note("upscaler_unavailable"); }
	const bool fg = (s.upscaler == Upscaler::DLSS && caps.dlssFrameGen) || (s.upscaler == Upscaler::FSR && caps.fsrFrameGen) || (s.upscaler == Upscaler::XeSS && caps.xessFrameGen);
	if (s.frameGeneration && !fg) { s.frameGeneration = false; note("framegen_unavailable"); }
	if (s.hdr && !caps.hdrDisplay) { s.hdr = false; note("hdr_unavailable"); }
	const int before = s.textures;
	while (s.textures > 0 && TexturePoolMb(s.textures) > caps.vramMb * 0.6) --s.textures;
	if (s.textures != before) note("textures_reduced");
	return s;
}

double ScreenPercentage(UpscaleMode m)
{
	static const double v[] = {100, 66.7, 58.8, 50, 33.3};
	return v[std::min<int>(static_cast<int>(m), 4)];
}

CVarList ToCVars(const GraphicsSettings& s)
{
	CVarList c;
	auto set = [&](const char* k, double v)
	{
		std::string t = std::to_string(v);
		t.erase(t.find_last_not_of('0') + 1);
		if (t.back() == '.') t.pop_back();
		c.emplace_back(k, t);
	};
	auto pick = [](int i, std::array<double, 6> v) { return v[i]; };
	// Группы масштабирования UE: 0..3 обычные, 4 — Cinematic.
	auto sg = [](int l) { return std::min(l, 4); };
	set("sg.ViewDistanceQuality", sg(s.viewDistance));
	set("sg.ShadowQuality", sg(s.shadows));
	set("sg.GlobalIlluminationQuality", sg(s.globalIllumination));
	set("sg.ReflectionQuality", sg(s.reflections));
	set("sg.TextureQuality", sg(s.textures));
	set("sg.EffectsQuality", sg(s.effects));
	set("sg.PostProcessQuality", sg(s.effects));
	set("sg.FoliageQuality", sg(s.foliage));
	set("sg.ShadingQuality", sg(s.effects));
	set("sg.AntiAliasingQuality", sg(std::max(2, s.effects)));

	// Предел 8K/4K задаётся самим текстурам при импорте (Content/Python/import_cars.py), здесь — пул и мипы.
	set("r.Streaming.PoolSize", TexturePoolMb(s.textures));
	set("r.MaxAnisotropy", pick(s.textures, {2, 4, 8, 16, 16, 16}));
	set("r.Streaming.MipBias", pick(s.textures, {2, 1, 0, 0, 0, 0}));

	// Lumen: 0/1 — выключен (SSGI/SSR), 2+ — включён.
	set("r.DynamicGlobalIlluminationMethod", s.globalIllumination >= 2 ? 1 : 0);
	set("r.ReflectionMethod", s.reflections >= 2 ? 1 : 2);
	set("r.SSR.Quality", pick(s.reflections, {0, 1, 2, 3, 3, 4}));
	set("r.Lumen.ScreenProbeGather.DownsampleFactor", pick(s.globalIllumination, {32, 32, 32, 16, 16, 8}));
	set("r.Lumen.Reflections.DownsampleFactor", s.reflections >= 4 ? 1 : 2);

	// Nanite и виртуальные тени.
	set("r.Nanite.MaxPixelsPerEdge", pick(s.viewDistance, {4, 2, 1.5, 1, 1, .75}));
	set("r.Shadow.Virtual.Enable", s.shadows >= 2 ? 1 : 0);
	set("r.Shadow.Virtual.ResolutionLodBiasDirectional", pick(s.shadows, {1, .5, 0, -.5, -1, -1.5}));
	set("r.ViewDistanceScale", pick(s.viewDistance, {.4, .6, .8, 1, 1.5, 2.5}));
	set("r.MotionBlurQuality", pick(s.shadows, {0, 2, 3, 4, 4, 4}));
	set("r.Shadow.Virtual.SMRT.RayCountDirectional", pick(s.shadows, {4, 4, 6, 8, 12, 16}));
	set("r.VolumetricFog.GridPixelSize", pick(s.shadows, {16, 16, 12, 8, 8, 6}));
	set("foliage.DensityScale", pick(s.foliage, {.15, .3, .55, .8, 1, 1}));
	set("grass.DensityScale", pick(s.foliage, {0, .25, .5, .8, 1, 1}));

	// Трассировка. r.RayTracing.Enable работает на лету при r.RayTracing.EnableOnDemand=1.
	set("r.RayTracing.Enable", s.rayTracing > 0 ? 1 : 0);
	set("r.Lumen.HardwareRayTracing", s.rayTracing > 0 ? 1 : 0);
	set("r.Lumen.HardwareRayTracing.LightingMode", s.rayTracing >= 3 ? 2 : 0);
	set("r.RayTracing.Shadows", s.rayTracing >= 2 ? 1 : 0);
	set("r.Lumen.Reflections.MaxRoughnessToTrace", s.rayTracing >= 3 ? .6 : .4);

	set("r.ScreenPercentage", ScreenPercentage(s.upscaleMode));
	set("r.VSync", s.vsync ? 1 : 0);
	set("t.MaxFPS", s.fpsLimit);
	return c;
}
}
