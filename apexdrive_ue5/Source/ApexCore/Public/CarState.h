#pragma once
#include "CarCatalog.h"
#include <deque>
#include <map>

namespace apex
{
// Кузов-заготовка: лофт по продольному профилю. Заменяется импортированной моделью (см. Content/README.md).
struct BodyMesh { std::vector<Vec3> vertices, normals; std::vector<int> triangles; };
APEXCORE_API BodyMesh BuildBody(const CarSpec& car);
APEXCORE_API void RecomputeNormals(BodyMesh& m);

class APEXCORE_API DamageModel
{
public:
	// Мнёт вершины вокруг точки удара. Возвращает число сдвинутых вершин.
	int Impact(BodyMesh& mesh, const BodyMesh& pristine, const Vec3& point, const Vec3& direction, double impulsePerMass);
	void Repair() { total = 0; }
	double EnginePower() const { return Lerp(1.0, 0.55, total); }
	double total = 0; // 0..1
	static constexpr double kMaxDent = 0.32;
};

struct DirtModel
{
	double dirt = 0, wet = 0;
	void Update(double dt, double speed, bool offroad, double rain)
	{
		if (offroad) dirt += dt * std::min(speed, 30.0) * (0.0012 + 0.002 * rain);
		else dirt += dt * std::min(speed, 60.0) * 0.00002;
		dirt = Clamp(dirt - dt * rain * (offroad ? 0 : 0.012), 0, 1);
		wet = Clamp(wet + dt * (rain > 0.05 ? rain * 0.2 : -0.03 - speed * 0.001), 0, 1);
	}
};

struct ReplayFrame { double time; Vec3 pos; double q[4]; float steer, throttle, brake; };

// Кольцевой буфер последних N секунд, запись 30 Гц, воспроизведение с интерполяцией.
class APEXCORE_API ReplayTrack
{
public:
	double keepSeconds = 180, interval = 1.0 / 30;
	void Record(const ReplayFrame& f);
	bool Sample(double time, ReplayFrame& out) const;
	double Start() const { return frames.empty() ? 0 : frames.front().time; }
	double End() const { return frames.empty() ? 0 : frames.back().time; }
	size_t Count() const { return frames.size(); }
	void Clear() { frames.clear(); }
private:
	std::deque<ReplayFrame> frames;
};

struct OwnedCar { Tuning tuning; float color[3] = {.6f, .02f, .02f}; float metallic = .35f, roughness = .42f; int livery = 0; std::string wheels; }; // wheels: id машины, чьи диски стоят; пусто — свои

struct Profile
{
	int money = 15000, xp = 0;
	std::string current = "vulpe";
	std::map<std::string, OwnedCar> cars{{"vulpe", {}}};
	int Level() const { return 1 + static_cast<int>(std::sqrt(xp / 400.0)); }
};
APEXCORE_API bool BuyCar(Profile& p, const std::string& id);
APEXCORE_API bool Upgrade(Profile& p, int Tuning::*part); // текущая машина, +1 уровень
constexpr int kWheelPrice = 2500;
APEXCORE_API bool FitWheels(Profile& p, const std::string& set); // пусто — вернуть заводские, бесплатно
APEXCORE_API int RaceReward(int position, int racers, double km, double difficulty);

struct BenchResult { int frames = 0; double avgFps = 0, low1 = 0, low01 = 0, maxMs = 0, p99Ms = 0; };
APEXCORE_API BenchResult Summarize(std::vector<double> frameMs);
}
