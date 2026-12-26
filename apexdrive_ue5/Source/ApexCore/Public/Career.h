#pragma once
#include "CarState.h"
#include "RoadNetwork.h"

namespace apex
{
enum class EventKind : uint8_t { FreeRoam, Race, Drag, Drift, Benchmark, TestDrive };

struct EventSetup
{
	EventKind kind = EventKind::FreeRoam;
	std::string road = "city";
	int laps = 2, opponents = 5;
	double skill = 0.9;
	double hour = -1, rain = -1; // -1 — оставить как есть
	double seconds = 0, target = 0; // дрифт: сколько длится и сколько очков на три звезды
	int career = -1;             // номер события карьеры
	std::string car;             // тест-драйв: машина, которую ещё не купили
};

struct CareerEvent { const char* id; EventSetup setup; int stars; int bonus; }; // stars — сколько звёзд нужно для допуска, bonus — за первые три звезды
APEXCORE_API const std::vector<CareerEvent>& CareerEvents();

struct CareerState
{
	std::vector<int> stars; // лучшие звёзды по событиям, 0..3
	int Total() const { int n = 0; for (int s : stars) n += s; return n; }
	int Stars(int event) const { return event >= 0 && event < static_cast<int>(stars.size()) ? stars[static_cast<size_t>(event)] : 0; }
};
APEXCORE_API bool Unlocked(const CareerState& c, int event);
APEXCORE_API int NextEvent(const CareerState& c); // первое открытое событие без трёх звёзд, -1 — карьера пройдена
APEXCORE_API int StarsForPlace(int place, int racers);
APEXCORE_API int StarsForScore(double score, double target);
// Записывает результат и возвращает премию: она платится один раз, когда впервые взяты три звезды.
APEXCORE_API int Award(CareerState& c, int event, int stars);

// Характеристики для карточек. Разгон и максимальная скорость — оценка по мощности, массе, сцеплению и сопротивлению.
struct CarFacts { double hp = 0, nm = 0, kg = 0, to100 = 0, vmax = 0, grip = 0; };
APEXCORE_API CarFacts Facts(const CarSpec& car);
enum class CarClass : uint8_t { D, C, B, A, S, X, Count };
APEXCORE_API CarClass ClassOf(const CarSpec& car);
APEXCORE_API std::string BrandOf(const CarSpec& car); // "BMW", "Audi", "Mercedes", ... по названию

// Кратчайший путь по дорогам для GPS.
class APEXCORE_API RoutePlanner
{
public:
	explicit RoutePlanner(const RoadNetwork& net);
	// Точки пути от машины до цели, пусто — пути нет.
	std::vector<Vec3> Plan(double x, double y, double goalX, double goalY) const;
	static double LengthOf(const std::vector<Vec3>& path);
	// Убирает пройденное начало. false — машина ушла с маршрута дальше 45 м, нужен новый.
	static bool Trim(std::vector<Vec3>& path, double x, double y);
private:
	int Closest(double x, double y) const;
	std::vector<Vec3> nodes;
	std::vector<std::vector<std::pair<int, double>>> links;
};
}
