#pragma once
#include "RoadNetwork.h"
#include <deque>
#include <map>

namespace apex
{
struct SurfaceMesh { std::vector<Vec3> vertices, normals; std::vector<double> alpha; std::vector<int> triangles; };

// Трава плитками вокруг камеры. Колёса кладут её по ходу движения, затем она медленно поднимается.
class APEXCORE_API GrassField
{
public:
	static constexpr double kTile = 16, kCell = 0.5, kBlade = 0.32, kRecovery = 90; // м, м, м, с
	struct Key { int x, y; bool operator<(const Key& o) const { return x != o.x ? x < o.x : y < o.y; } bool operator==(const Key&) const = default; };
	static Key TileOf(double x, double y) { return {static_cast<int>(std::floor(x / kTile)), static_cast<int>(std::floor(y / kTile))}; }

	void Press(double x, double y, double heading, double now, double width = 0.26);
	double Pressed(double x, double y, double now) const; // 0..1
	// density 0..1 — доля кустиков; вершины одинаковы при каждом вызове, меняется только наклон.
	SurfaceMesh BuildTile(const RoadNetwork& net, Key tile, double density, double now) const;
	std::vector<Key> TakeDirty();   // плитки, которые примяли с прошлого вызова
	void Forget(double now);        // выбросить полностью поднявшиеся следы
	size_t Marks() const { return marks.size(); }
private:
	struct Mark { double time, heading; };
	std::map<Key, Mark> marks;      // по ячейкам kCell
	std::vector<Key> dirty;
};

// Следы шин: лента на колесо, разбитая на куски; старые куски уходят.
class APEXCORE_API SkidMarks
{
public:
	static constexpr int kChunk = 48, kMaxChunks = 80;
	struct Chunk { uint32_t id; SurfaceMesh mesh; bool dirty; };
	// intensity 0 — колесо не скользит, лента прерывается.
	void Add(int wheel, const Vec3& pos, const Vec3& normal, double width, double intensity);
	std::deque<Chunk> chunks;
private:
	struct Trail { bool active = false; Vec3 last; double lastAlpha = 0; Vec3 lastLeft, lastRight; uint32_t chunk = 0; };
	std::map<int, Trail> trails;
	uint32_t nextId = 1;
};

// Капли вокруг камеры: вытянуты вдоль скорости относительно наблюдателя, облако бесшовно следует за ним.
APEXCORE_API SurfaceMesh BuildRain(double time, const Vec3& camera, const Vec3& cameraVelocity, double rain, int maxDrops);
}
