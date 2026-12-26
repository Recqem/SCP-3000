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

// Брызги, пыль и опавшая листва из-под колёс. Число частиц не зависит от частоты кадров.
class APEXCORE_API SprayField
{
public:
	enum Kind { Water, Dust, Leaf, Kinds };
	static constexpr int kMax = 700; // на каждый вид
	struct Particle { Vec3 pos, vel; double age, life, size, floor, turn; };
	// amount 0..1; velocity — скорость машины, м/с. source — устойчивый номер колеса.
	void Emit(Kind kind, int source, const Vec3& contact, const Vec3& velocity, double amount, double dt);
	void Step(double dt);
	// Мягкие пятна лицом к камере (alpha 0 по краю); листья — согнутые пластинки, alpha задаёт окраску.
	SurfaceMesh Build(Kind kind, const Vec3& camera) const;
	size_t Count(Kind kind) const { return particles[kind].size(); }
	const std::vector<Particle>& Get(Kind kind) const { return particles[kind]; }
private:
	double Random();
	std::vector<Particle> particles[Kinds];
	std::map<int, double> owed; // доли частиц, накопленные колесом
	uint64_t seed = 0x2545F4914F6CDD1Dull;
};
}
