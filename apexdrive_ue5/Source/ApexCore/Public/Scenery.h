#pragma once
#include "RoadNetwork.h"

namespace apex
{
// Что стоит в мире. Порядок и число вариантов совпадают с SourceArt/blender/env/build_env.py.
enum class Prop : int { Tree, Sapling, Bush, Fern, Grass, Rock, Stone, Log, House, Wall, Fence, LeafPile, Block, Count };
constexpr int kProps = static_cast<int>(Prop::Count);
APEXCORE_API const char* PropName(Prop p);  // имя меша без номера варианта
APEXCORE_API int PropVariants(Prop p);

struct SceneryItem
{
	Prop prop = Prop::Tree;
	int variant = 0;
	double x = 0, y = 0, z = 0, yaw = 0, pitch = 0; // метры, радианы; pitch > 0 — нос вверх
	double scale = 1, height = 1;                   // height — отдельный множитель по Z
};

// Одинаковая при каждом запуске расстановка. Ничего не стоит на дорогах и в озере.
APEXCORE_API std::vector<SceneryItem> BuildScenery(const RoadNetwork& net);
// Те же рощи, по которым ставятся деревья: 0 — поляна, 1 — чаща. По ним же стелется опавшая листва.
APEXCORE_API double ForestDensity(double x, double y);
APEXCORE_API bool InCity(double x, double y);

struct GroundMesh
{
	std::vector<Vec3> vertices, normals;
	std::vector<std::array<double, 2>> uv;
	std::vector<std::array<double, 4>> color; // доли: гравий, опавшая листва, мощение, скала; остальное — трава
	std::vector<int> triangles;
};
APEXCORE_API std::array<double, 4> GroundLayers(const RoadNetwork& net, double x, double y);
// Полотно: u — метры от левого края, v — метры вдоль; color.r — доля ширины 0..1, color.g — ширина / 25.5, color.b — 1 у трасс без осевой линии.
APEXCORE_API GroundMesh BuildRoadMesh(const RoadNetwork& net, int road);
// Обочина от кромки до kVerge метров: гравий у асфальта, дальше листва и трава; внешний край уходит под рельеф.
constexpr double kVerge = 6;
APEXCORE_API GroundMesh BuildVergeMesh(const RoadNetwork& net, int road, int side); // side: -1 слева, 1 справа
inline double RoadLift(int road) { return 0.04 + road * 0.004; }                       // слои не мерцают на перекрёстках
}
