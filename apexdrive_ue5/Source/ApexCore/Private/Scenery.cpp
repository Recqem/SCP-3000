#include "Scenery.h"
#include <unordered_map>

namespace apex
{
namespace
{
struct Random
{
	uint64_t s;
	double operator()() { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return static_cast<double>(s >> 11) / 9007199254740992.0; }
	double In(double a, double b) { return a + (b - a) * (*this)(); }
	int Pick(int n) { return std::min(n - 1, static_cast<int>((*this)() * n)); }
};

// Занятые места: не даёт стволам, камням и домам пересекаться.
class Occupied
{
public:
	bool Free(double x, double y, double r) const
	{
		const int cx = Cell(x), cy = Cell(y);
		for (int gy = cy - 2; gy <= cy + 2; ++gy)
			for (int gx = cx - 2; gx <= cx + 2; ++gx)
			{
				const auto it = cells.find(Key(gx, gy));
				if (it == cells.end()) continue;
				for (const auto& p : it->second) if (Length2D(p[0] - x, p[1] - y) < p[2] + r) return false;
			}
		return true;
	}
	void Add(double x, double y, double r) { cells[Key(Cell(x), Cell(y))].push_back({x, y, r}); }
private:
	static constexpr double kSize = 12; // радиус объекта до 12 м: соседей в двух клетках достаточно
	static int Cell(double v) { return static_cast<int>(std::floor(v / kSize)); }
	static int64_t Key(int x, int y) { return static_cast<int64_t>(x) * 100003 + y; }
	std::unordered_map<int64_t, std::vector<std::array<double, 3>>> cells;
};

double Clearance(const RoadNetwork& net, double x, double y)
{
	const RoadHit hit = net.Nearest(x, y);
	return hit.road < 0 ? RoadNetwork::kSearch : hit.distance - net.Roads()[hit.road].width * 0.5;
}

bool Dry(const RoadNetwork& net, double x, double y, double margin)
{
	return Length2D(x - net.kLakeX, y - net.kLakeY) > net.kLakeRadius + margin;
}

bool Rural(const Road& r) { return r.id == "touge" || r.id == "ring" || r.id.compare(0, 5, "link_") == 0; }
double Wave(double s, double seed) { return std::sin(s / 47 + seed * 1.7) + 0.6 * std::sin(s / 19 + seed * 4.1); }
}

const char* PropName(Prop p)
{
	static const char* names[kProps] = {"Tree", "Sapling", "Bush", "Fern", "Grass", "Rock", "Stone", "Log", "House", "Wall", "Fence", "LeafPile", "Block"};
	return names[static_cast<int>(p)];
}

int PropVariants(Prop p)
{
	static const int count[kProps] = {6, 1, 4, 4, 5, 6, 7, 2, 3, 2, 1, 2, 4};
	return count[static_cast<int>(p)];
}

bool InCity(double x, double y) { return x > -1160 && x < -50 && y > -890 && y < 0; }

double ForestDensity(double x, double y)
{
	return SmoothStep(-0.35, 0.75, std::sin(x / 190) * std::cos(y / 230) + 0.35 * std::sin((x - y) / 90) + 0.15 * std::sin(x / 23) * std::sin(y / 29));
}

std::vector<SceneryItem> BuildScenery(const RoadNetwork& net)
{
	std::vector<SceneryItem> out;
	Random rng{0x9E3779B97F4A7C15ull};
	Occupied used;
	auto put = [&](Prop p, int variant, double x, double y, double yaw, double scale, double height = 1, double sink = 0, double pitch = 0)
	{
		out.push_back({p, variant, x, y, net.TerrainHeight(x, y) - sink, yaw, pitch, scale, height});
	};
	auto tree = [&](double x, double y)
	{
		// Берёзы держатся группами, вяз с редкой листвой встречается реже.
		const double grove = std::sin(x / 41) + std::sin(y / 37);
		const int v = grove > 0.9 ? 3 + rng.Pick(2) : rng() < 0.08 ? 5 : rng.Pick(3);
		put(Prop::Tree, v, x, y, rng.In(-kPi, kPi), rng.In(0.78, 1.25), rng.In(0.92, 1.12), 0.05);
	};

	// Город: кварталы вокруг городской петли.
	for (double x = -1130; x < -80; x += 34)
		for (double y = -860; y < -20; y += 34)
		{
			if (Clearance(net, x, y) < 17.5) continue;
			const double centre = 1 - Clamp(Length2D(x + 600, y + 420) / 520, 0, 1);
			const int variant = centre > 0.55 ? 2 + rng.Pick(2) : rng.Pick(2);
			const double yaw = kPi / 2 * rng.Pick(4), z = net.TerrainHeight(x, y);
			double lo = z, hi = z; // цоколь уходит в землю на 2 м: на склоне дом опускается до нижнего угла, на крутом не ставится
			for (int k = 0; k < 4; ++k) { const double g = net.TerrainHeight(x + (k & 1 ? 11 : -11), y + (k & 2 ? 11 : -11)); lo = std::min(lo, g); hi = std::max(hi, g); }
			if (hi - lo > 4.5) continue;
			put(Prop::Block, variant, x, y, yaw, 1, 1, std::max(0.3, z - lo - 1.8));
			used.Add(x, y, 12);
		}

	// Дома, стены и изгороди вдоль загородных дорог.
	for (int r = 0; r < static_cast<int>(net.Roads().size()); ++r)
	{
		const Road& road = net.Roads()[r];
		if (!Rural(road)) continue;
		const double half = road.width * 0.5;
		auto at = [&](double s, double lateral)
		{
			const RoadSample p = road.At(s);
			return std::array<double, 3>{p.x - std::sin(p.heading) * lateral, p.y + std::cos(p.heading) * lateral, p.heading};
		};
		int side = 1;
		for (double s = 40; s < road.length - 40; s += rng.In(70, 170))
		{
			side = -side;
			const auto p = at(s, side * (half + rng.In(15, 24)));
			if (InCity(p[0], p[1]) || !Dry(net, p[0], p[1], 14) || Clearance(net, p[0], p[1]) < 13 || !used.Free(p[0], p[1], 12)) continue;
			double lo = 1e9, hi = -1e9;
			for (double dx : {-7.0, 7.0}) for (double dy : {-7.0, 7.0}) { const double z = net.TerrainHeight(p[0] + dx, p[1] + dy); lo = std::min(lo, z); hi = std::max(hi, z); }
			if (hi - lo > 2.2) continue; // фундамент уходит в землю на 2.5 м
			const double front = p[2] + (side > 0 ? -kPi / 2 : kPi / 2); // фасадом (+X) к дороге
			out.push_back({Prop::House, rng.Pick(PropVariants(Prop::House)), p[0], p[1], (lo + hi) / 2, WrapAngle(front + rng.In(-0.08, 0.08)), 0, 1, 1});
			used.Add(p[0], p[1], 11);
		}
		for (int lr : {-1, 1})
			for (double s = 6; s + 4 < road.length - 6; s += 4)
			{
				const double w = Wave(s, r + lr * 0.5);
				if (std::abs(w) < 0.55) continue; // проёмы
				const auto a = at(s, lr * (half + 3.7)), b = at(s + 4, lr * (half + 3.7));
				const double mx = (a[0] + b[0]) / 2, my = (a[1] + b[1]) / 2;
				if (InCity(mx, my) || !Dry(net, mx, my, 3) || Clearance(net, a[0], a[1]) < 3.3 || Clearance(net, b[0], b[1]) < 3.3 || Clearance(net, mx, my) < 3.3 || !used.Free(mx, my, 0.5)) continue;
				const double za = net.TerrainHeight(a[0], a[1]), zb = net.TerrainHeight(b[0], b[1]), len = Length2D(b[0] - a[0], b[1] - a[1]);
				const Prop p = w > 0 ? Prop::Wall : Prop::Fence;
				out.push_back({p, p == Prop::Wall ? (r + static_cast<int>(s / 420)) % 2 : 0, mx, my, (za + zb) / 2 - 0.08, std::atan2(b[1] - a[1], b[0] - a[0]), std::atan2(zb - za, len), len / 4, 1});
			}
	}

	// Полоса у дороги: здесь машина едет, поэтому растительность гуще.
	for (int r = 0; r < static_cast<int>(net.Roads().size()); ++r)
	{
		const Road& road = net.Roads()[r];
		const double half = road.width * 0.5;
		const bool rural = Rural(road);
		for (double s = 0; s < road.length; s += 2)
		{
			const RoadSample p = road.At(s);
			for (int lr : {-1, 1})
			{
				auto spot = [&](double from, double to) { const double l = lr * (half + rng.In(from, to)); return std::array<double, 2>{p.x - std::sin(p.heading) * l + rng.In(-1, 1) * std::cos(p.heading), p.y + std::cos(p.heading) * l + rng.In(-1, 1) * std::sin(p.heading)}; };
				auto good = [&](const std::array<double, 2>& q, double clear) { return !InCity(q[0], q[1]) && Dry(net, q[0], q[1], 2) && Clearance(net, q[0], q[1]) >= clear; };
				const auto t = spot(5.5, 10);
				const double wood = ForestDensity(t[0], t[1]);
				if (rng() < (rural ? 0.14 + 0.20 * wood : 0.02 + 0.1 * wood) && good(t, rural ? 5.2 : 9) && used.Free(t[0], t[1], 2.4)) { tree(t[0], t[1]); used.Add(t[0], t[1], 2.4); }
				const auto b = spot(4.4, 16);
				if (rng() < 0.20 + 0.25 * wood && good(b, 4.3) && used.Free(b[0], b[1], 0.8)) { put(Prop::Bush, rng.Pick(4), b[0], b[1], rng.In(-kPi, kPi), rng.In(0.7, 1.35), 1, 0.05); used.Add(b[0], b[1], 0.8); }
				for (int k = 0; k < 2; ++k)
				{
					const auto f = spot(4.2, 20);
					if (rng() < 0.15 + 0.6 * wood && good(f, 4.1) && used.Free(f[0], f[1], 0.1)) put(Prop::Fern, rng.Pick(4), f[0], f[1], rng.In(-kPi, kPi), rng.In(0.8, 1.6), 1, 0.02);
				}
				for (int k = 0; k < 22; ++k)
				{
					// Кочки дёрна гуще у кромки, дальше 8 м их заменяет текстура.
					const double u = rng();
					const auto g = spot(0.75 + 9 * u * u, 0.75 + 9 * u * u + 0.01);
					if (!good(g, 0.7) || !used.Free(g[0], g[1], 0.05)) continue;
					const double kind = rng();
					put(Prop::Grass, kind < 0.42 ? 0 : kind < 0.76 ? 1 : kind < 0.94 ? 2 : 3 + rng.Pick(2), g[0], g[1], rng.In(-kPi, kPi), rng.In(0.8, 1.5), rng.In(0.8, 1.2), 0.02);
				}
				const auto e = spot(-0.3, 1.8);
				if (rng() < 0.10 + 0.5 * wood && !InCity(e[0], e[1]) && Clearance(net, e[0], e[1]) > -0.4) out.push_back({Prop::LeafPile, rng.Pick(2), e[0], e[1], net.BaseHeight(e[0], e[1]) + 0.055, rng.In(-kPi, kPi), 0, rng.In(0.7, 1.3), 1});
				const auto q = spot(2.4, 14);
				if (rng() < 0.035 && good(q, 2.4) && used.Free(q[0], q[1], 0.7)) { put(Prop::Stone, rng.Pick(7), q[0], q[1], rng.In(-kPi, kPi), rng.In(0.25, 0.7), 1, 0.08); used.Add(q[0], q[1], 0.7); }
			}
		}
	}

	// Леса, валуны и валежник по всей карте.
	for (int i = 0; i < 52000; ++i)
	{
		const double x = rng.In(-1960, 1960), y = rng.In(-1960, 1960), wood = ForestDensity(x, y), pick = rng();
		if (wood < rng() || InCity(x, y) || !Dry(net, x, y, 5) || Clearance(net, x, y) < 9) continue;
		if (pick < 0.80) { if (used.Free(x, y, 2.2)) { tree(x, y); used.Add(x, y, 2.2); } }
		else if (pick < 0.88) { if (used.Free(x, y, 1)) { put(Prop::Sapling, 0, x, y, rng.In(-kPi, kPi), rng.In(0.7, 1.4)); used.Add(x, y, 1); } }
		else if (pick < 0.95) { if (used.Free(x, y, 1)) { put(Prop::Bush, rng.Pick(4), x, y, rng.In(-kPi, kPi), rng.In(0.8, 1.5), 1, 0.05); used.Add(x, y, 1); } }
		else if (pick < 0.985) { if (used.Free(x, y, 2)) { put(Prop::Rock, rng.Pick(6), x, y, rng.In(-kPi, kPi), rng.In(0.5, 1.5), 1, 0.25); used.Add(x, y, 2); } }
		else if (used.Free(x, y, 1.6)) { put(Prop::Log, rng.Pick(2), x, y, rng.In(-kPi, kPi), rng.In(0.8, 1.3), 1, 0.05); used.Add(x, y, 1.6); }
	}
	return out;
}

std::array<double, 4> GroundLayers(const RoadNetwork& net, double x, double y)
{
	const double edge = Clearance(net, x, y), ragged = 0.35 * std::sin(x * 1.9 + y * 0.7) + 0.25 * std::sin(y * 2.7 - x * 1.1);
	const bool city = InCity(x, y);
	const double paving = city ? 1 - SmoothStep(14, 20, edge) : 0;
	const double gravel = (1 - paving) * (1 - SmoothStep(0.1, 0.9 + ragged, edge));
	const double leaves = city ? 0 : Clamp(0.15 + 1.1 * ForestDensity(x, y) + 0.25 * ragged, 0, 1) * (1 - 0.75 * gravel);
	const double slope = Length2D(net.TerrainHeight(x + 2, y) - net.TerrainHeight(x - 2, y), net.TerrainHeight(x, y + 2) - net.TerrainHeight(x, y - 2)) / 4;
	return {gravel, leaves, paving, SmoothStep(0.55, 0.95, slope)};
}

static void Quads(GroundMesh& m, int row, int columns)
{
	for (int c = 0; c + 1 < columns; ++c)
	{
		const int a = row * columns + c, b = a + 1, d = a + columns, e = d + 1; // слева направо, лицом вверх в левой системе UE
		for (int k : {a, b, d, d, b, e}) m.triangles.push_back(k);
	}
}

GroundMesh BuildRoadMesh(const RoadNetwork& net, int index)
{
	constexpr int kColumns = 9;
	const Road& road = net.Roads()[index];
	const int n = static_cast<int>(road.samples.size()), spans = road.closed ? n : n - 1;
	const double sport = road.id == "circuit" || road.id == "drag";
	GroundMesh m;
	for (int i = 0; i <= spans; ++i)
	{
		const RoadSample& p = road.samples[i % n];
		for (int c = 0; c < kColumns; ++c)
		{
			const double f = static_cast<double>(c) / (kColumns - 1), l = (f - 0.5) * road.width;
			const double x = p.x - std::sin(p.heading) * l, y = p.y + std::cos(p.heading) * l;
			m.vertices.push_back({x, y, net.BaseHeight(x, y) + RoadLift(index)});
			m.normals.push_back({0, 0, 1});
			m.uv.push_back({f * road.width, i * road.step});
			m.color.push_back({f, road.width / 25.5, sport, 1});
		}
		if (i < spans) Quads(m, i, kColumns);
	}
	return m;
}

GroundMesh BuildVergeMesh(const RoadNetwork& net, int index, int side)
{
	static const double offsets[] = {-0.3, 0.0, 0.45, 0.9, 1.5, 2.3, 3.4, 4.6, kVerge};
	constexpr int kColumns = 9;
	const Road& road = net.Roads()[index];
	const int n = static_cast<int>(road.samples.size()), spans = road.closed ? n : n - 1;
	GroundMesh m;
	std::vector<char> hidden;
	for (int i = 0; i <= spans; ++i)
	{
		const RoadSample& p = road.samples[i % n];
		for (int c = 0; c < kColumns; ++c)
		{
			const double o = offsets[side > 0 ? c : kColumns - 1 - c], l = side * (road.width * 0.5 + o);
			const double x = p.x - std::sin(p.heading) * l, y = p.y + std::cos(p.heading) * l;
			bool other = false; // обочина не должна лежать поперёк чужой дороги
			for (int r = 0; r < static_cast<int>(net.Roads().size()) && !other; ++r)
			{
				if (r == index) continue;
				const RoadHit hit = net.Nearest(x, y, r);
				other = hit.road >= 0 && hit.distance < net.Roads()[r].width * 0.5 - 0.3;
			}
			hidden.push_back(other);
			// Небольшой валик и неровность, у кромки ниже асфальта, снаружи ниже рельефа.
			const double lump = o <= 0 ? 0 : 0.035 * std::sin(x * 2.3) * std::sin(y * 1.9) * SmoothStep(0, 1.5, o);
			const double lift = o <= 0 ? 0.03 : 0.03 + 0.05 * std::sin(kPi * o / kVerge) + lump;
			m.vertices.push_back({x, y, net.TerrainHeight(x, y) + (o >= kVerge ? -0.12 : lift)});
			m.normals.push_back({0, 0, 1});
			m.uv.push_back({x, y});
			m.color.push_back(GroundLayers(net, x, y));
		}
		if (i == 0) continue;
		GroundMesh row;
		Quads(row, i - 1, kColumns);
		for (size_t t = 0; t < row.triangles.size(); t += 3)
			if (!hidden[row.triangles[t]] && !hidden[row.triangles[t + 1]] && !hidden[row.triangles[t + 2]]) m.triangles.insert(m.triangles.end(), row.triangles.begin() + t, row.triangles.begin() + t + 3);
	}
	return m;
}
}
