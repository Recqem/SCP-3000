#pragma once
#include "ApexMath.h"

namespace apex
{
struct RoadSample { double x, y, z, heading, curvature, s; };

struct APEXCORE_API Road
{
	std::string id;
	bool closed = true;
	double width = 12, length = 0, step = 2;
	std::vector<RoadSample> samples;
	RoadSample At(double s) const; // s зацикливается для замкнутых дорог
};

struct RoadHit { int road = -1; double s = 0, lateral = 0, distance = 1e9; }; // lateral > 0 — справа

// Открытый мир 4x4 км: кольцо-хайвей, гоночная трасса, город, драг-полоса, горный серпантин.
class APEXCORE_API RoadNetwork
{
public:
	RoadNetwork();
	const std::vector<Road>& Roads() const { return roads; }
	int Find(const std::string& id) const;
	double BaseHeight(double x, double y) const;    // профиль, на котором лежат все дороги
	double TerrainHeight(double x, double y) const; // с рельефом в стороне от дорог
	double WaterDepth(double x, double y, double z) const; // глубина точки под водой, 0 на суше
	double GripAt(double x, double y, double wetness) const;
	RoadHit Nearest(double x, double y, int onlyRoad = -1) const; // в радиусе kSearch, иначе road = -1

	// Озеро в свободной от дорог части карты.
	static constexpr double kLakeX = 720, kLakeY = -440, kLakeRadius = 220, kLakeDepth = 7;
	double LakeLevel() const { return BaseHeight(kLakeX, kLakeY) - 4; }
	static constexpr double kHalfSize = 2000;
	static constexpr double kSearch = 60;

private:
	void Add(const char* id, bool closed, double width, const std::vector<std::array<double, 2>>& pts);
	std::vector<Road> roads;
	static constexpr double kCell = 30;
	static constexpr int kGrid = 150;
	std::vector<std::vector<std::pair<int, int>>> grid;
};

struct RacingLine
{
	std::vector<double> offset, speed; // по сэмплам дороги: смещение вправо (м) и целевая скорость (м/с)
	double estimatedTime = 0;
};
// Линия минимальной кривизны + профиль скорости с проходами вперёд (разгон) и назад (торможение).
APEXCORE_API RacingLine BuildRacingLine(const Road& road, double grip, double accel, double brake, double topSpeed,
	const std::vector<double>* cachedOffsets = nullptr); // траектория не зависит от машины — её можно передать готовой
}
