#pragma once
#include "ApexMath.h"

namespace apex
{
enum class Quality : uint8_t { VeryLow, Low, Medium, High, Ultra, Extreme, ExtremeRTX, Count };
enum class Upscaler : uint8_t { TSR, DLSS, FSR, XeSS, Count };
enum class UpscaleMode : uint8_t { Native, Quality, Balanced, Performance, UltraPerformance, Count };

// Каждый параметр меняется отдельно; профиль лишь задаёт начальные значения.
struct GraphicsSettings
{
	int textures = 3;    // 0..5 (5 = 8K машин, 4K окружения)
	int shadows = 3;     // 0..5
	int reflections = 3; // 0..5
	int foliage = 3;     // 0..5
	int viewDistance = 3;// 0..5
	int effects = 3;     // 0..5
	int globalIllumination = 3; // 0 выкл .. 5 Lumen максимум
	int rayTracing = 0;  // 0 выкл, 1 отражения, 2 + тени, 3 всё + hit lighting
	Upscaler upscaler = Upscaler::TSR;
	UpscaleMode upscaleMode = UpscaleMode::Native;
	bool frameGeneration = false;
	bool vsync = false;
	bool hdr = false;
	int hdrNits = 1000;
	int fpsLimit = 0;    // 0 — без ограничения
	bool operator==(const GraphicsSettings&) const = default;
};

struct GpuCaps { bool hardwareRayTracing = false, dlss = false, dlssFrameGen = false, fsr = false, fsrFrameGen = false, xess = false, xessFrameGen = false, hdrDisplay = false; int vramMb = 8192; };

using CVarList = std::vector<std::pair<std::string, std::string>>;

APEXCORE_API const char* QualityName(Quality q);
APEXCORE_API GraphicsSettings MakeProfile(Quality q);
// Убирает то, чего нет на этом железе, и снижает текстуры под объём видеопамяти. Причины — ключами в notes.
APEXCORE_API GraphicsSettings Validate(GraphicsSettings s, const GpuCaps& caps, std::vector<std::string>* notes = nullptr);
APEXCORE_API double ScreenPercentage(UpscaleMode m);
APEXCORE_API int TexturePoolMb(int textures);
// Штатные CVar движка. Переменные апскейлеров ставит слой UE: они есть только при установленных плагинах.
APEXCORE_API CVarList ToCVars(const GraphicsSettings& s);
}
