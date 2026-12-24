#include "RoadNetwork.h"

namespace apex
{
RoadSample Road::At(double s) const
{
	const int n = static_cast<int>(samples.size());
	if (closed) { s = std::fmod(s, length); if (s < 0) s += length; }
	else s = Clamp(s, 0, length);
	const double f = s / step;
	int i = std::min(static_cast<int>(f), closed ? n - 1 : n - 2);
	const int j = closed ? (i + 1) % n : i + 1;
	const double t = Clamp(f - i, 0, 1);
	const auto &a = samples[i], &b = samples[j];
	return {Lerp(a.x, b.x, t), Lerp(a.y, b.y, t), Lerp(a.z, b.z, t), a.heading + WrapAngle(b.heading - a.heading) * t, Lerp(a.curvature, b.curvature, t), s};
}

double RoadNetwork::BaseHeight(double x, double y) const
{
	const double h = 22 * std::sin(x / 430) * std::cos(y / 520) + 9 * std::sin((x + y) / 290 + 1.3);
	return h * SmoothStep(-1750, -1350, y); // юг карты плоский: там драг-полоса
}

double RoadNetwork::TerrainHeight(double x, double y) const
{
	const double base = BaseHeight(x, y);
	const RoadHit hit = Nearest(x, y);
	const double edge = hit.road < 0 ? kSearch : std::max(0.0, hit.distance - roads[hit.road].width * 0.5 - 12) /* запас больше диагонали ячейки рельефа */;
	const double far = SmoothStep(0, 45, edge);
	if (far <= 0) return base;
	const double detail = 10 * std::sin(x / 71 + 0.4) * std::sin(y / 83) + 4 * std::sin(x / 31 + y / 37) + 1.2 * std::sin(x / 11) * std::cos(y / 13);
	const double rim = std::max(std::abs(x), std::abs(y));
	const double natural = base + far * (detail + 6 + 160 * SmoothStep(1700, 2000, rim)); // горы по краю карты
	const double r = Length2D(x - kLakeX, y - kLakeY) / kLakeRadius;
	if (r >= 1.6) return natural;
	const double level = LakeLevel();
	if (r <= 1) return level + 1 - (kLakeDepth + 1) * (1 - SmoothStep(0.55, 1.0, r)); // пологое дно, берег на метр выше воды
	return Lerp(level + 1, natural, SmoothStep(1.0, 1.6, r));
}

double RoadNetwork::WaterDepth(double x, double y, double z) const
{
	return Length2D(x - kLakeX, y - kLakeY) < kLakeRadius ? std::max(0.0, LakeLevel() - z) : 0.0;
}

double RoadNetwork::GripAt(double x, double y, double wetness) const
{
	const RoadHit hit = Nearest(x, y);
	const bool asphalt = hit.road >= 0 && hit.distance <= roads[hit.road].width * 0.5 + 0.6;
	return asphalt ? Lerp(1.0, 0.70, Clamp(wetness, 0, 1)) : Lerp(0.55, 0.40, Clamp(wetness, 0, 1));
}

int RoadNetwork::Find(const std::string& id) const
{
	for (size_t i = 0; i < roads.size(); ++i)
		if (roads[i].id == id) return static_cast<int>(i);
	return -1;
}

void RoadNetwork::Add(const char* id, bool closed, double width, const std::vector<std::array<double, 2>>& p)
{
	Road r;
	r.id = id; r.closed = closed; r.width = width;
	// Плотный Catmull-Rom, затем пересэмплирование с равным шагом по длине дуги.
	std::vector<std::array<double, 2>> dense;
	const int n = static_cast<int>(p.size()), segs = closed ? n : n - 1;
	auto at = [&](int i) { return closed ? p[(i % n + n) % n] : p[std::clamp(i, 0, n - 1)]; };
	for (int i = 0; i < segs; ++i)
		for (int k = 0; k < 200; ++k)
		{
			const double t = k / 200.0, t2 = t * t, t3 = t2 * t;
			const auto a = at(i - 1), b = at(i), c = at(i + 1), d = at(i + 2);
			std::array<double, 2> q{};
			for (int m = 0; m < 2; ++m)
				q[m] = 0.5 * (2 * b[m] + (c[m] - a[m]) * t + (2 * a[m] - 5 * b[m] + 4 * c[m] - d[m]) * t2 + (3 * b[m] - a[m] - 3 * c[m] + d[m]) * t3);
			dense.push_back(q);
		}
	dense.push_back(closed ? dense.front() : p.back());
	std::vector<double> cum{0};
	for (size_t i = 1; i < dense.size(); ++i)
		cum.push_back(cum.back() + Length2D(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1]));
	r.length = cum.back();
	const int spans = std::max(8, static_cast<int>(std::round(r.length / 2.0)));
	r.step = r.length / spans;
	const int count = closed ? spans : spans + 1;
	size_t j = 0;
	for (int i = 0; i < count; ++i)
	{
		const double s = i * r.step;
		while (j + 2 < cum.size() && cum[j + 1] < s) ++j;
		const double t = Clamp((s - cum[j]) / std::max(1e-9, cum[j + 1] - cum[j]), 0, 1);
		const double x = Lerp(dense[j][0], dense[j + 1][0], t), y = Lerp(dense[j][1], dense[j + 1][1], t);
		r.samples.push_back({x, y, BaseHeight(x, y), 0, 0, s});
	}
	auto idx = [&](int i) { return closed ? (i % count + count) % count : std::clamp(i, 0, count - 1); };
	for (int i = 0; i < count; ++i)
	{
		const auto &a = r.samples[idx(i - 1)], &b = r.samples[idx(i + 1)];
		r.samples[i].heading = std::atan2(b.y - a.y, b.x - a.x);
	}
	for (int i = 0; i < count; ++i)
	{
		const int a = idx(i - 3), b = idx(i + 3);
		const double ds = (closed ? 6 : b - a) * r.step;
		r.samples[i].curvature = WrapAngle(r.samples[b].heading - r.samples[a].heading) / ds;
	}
	const int road = static_cast<int>(roads.size());
	for (int i = 0; i < count; ++i)
	{
		const int gx = static_cast<int>((r.samples[i].x + kGrid * kCell / 2) / kCell), gy = static_cast<int>((r.samples[i].y + kGrid * kCell / 2) / kCell);
		if (gx >= 0 && gy >= 0 && gx < kGrid && gy < kGrid) grid[gy * kGrid + gx].push_back({road, i});
	}
	roads.push_back(std::move(r));
}

RoadHit RoadNetwork::Nearest(double x, double y, int only) const
{
	RoadHit best;
	int bi = -1;
	double d2 = kSearch * kSearch;
	const int cx = static_cast<int>(std::floor((x + kGrid * kCell / 2) / kCell)), cy = static_cast<int>(std::floor((y + kGrid * kCell / 2) / kCell));
	const int rad = static_cast<int>(std::ceil(kSearch / kCell));
	for (int gy = std::max(0, cy - rad); gy <= std::min(kGrid - 1, cy + rad); ++gy)
		for (int gx = std::max(0, cx - rad); gx <= std::min(kGrid - 1, cx + rad); ++gx)
			for (const auto& [road, i] : grid[gy * kGrid + gx])
			{
				if (only >= 0 && road != only) continue;
				const auto& p = roads[road].samples[i];
				const double d = (p.x - x) * (p.x - x) + (p.y - y) * (p.y - y);
				if (d < d2) { d2 = d; best.road = road; bi = i; }
			}
	if (bi < 0) return best;
	const Road& r = roads[best.road];
	const auto& p = r.samples[bi];
	const double dx = x - p.x, dy = y - p.y;
	const double along = dx * std::cos(p.heading) + dy * std::sin(p.heading);
	best.lateral = -dx * std::sin(p.heading) + dy * std::cos(p.heading);
	best.s = p.s + along;
	if (r.closed) { best.s = std::fmod(best.s + r.length, r.length); best.distance = std::abs(best.lateral); }
	else
	{
		const double over = best.s < 0 ? -best.s : std::max(0.0, best.s - r.length);
		best.s = Clamp(best.s, 0, r.length);
		best.distance = Length2D(best.lateral, over);
	}
	return best;
}

RoadNetwork::RoadNetwork()
{
	grid.resize(kGrid * kGrid);
	Add("ring", true, 16, {{1450, 0}, {1330, 640}, {900, 1200}, {250, 1480}, {-520, 1430}, {-1150, 1050}, {-1470, 380}, {-1450, -420}, {-1080, -1010}, {-420, -1290}, {380, -1300}, {1020, -1060}, {1370, -580}});
	Add("circuit", true, 13, {{350, 250}, {650, 230}, {900, 270}, {1040, 420}, {960, 600}, {780, 620}, {690, 730}, {760, 880}, {640, 1020}, {440, 960}, {380, 800}, {240, 720}, {60, 790}, {-90, 690}, {-60, 500}, {90, 400}, {180, 290}});
	Add("city", true, 14, {{-300, -150}, {-600, -150}, {-900, -140}, {-960, -210}, {-960, -400}, {-955, -640}, {-890, -700}, {-700, -705}, {-640, -640}, {-630, -500}, {-570, -440}, {-400, -440}, {-240, -430}, {-180, -360}, {-190, -220}});
	Add("drag", false, 18, {{-900, -1840}, {-450, -1840}, {0, -1840}, {450, -1840}, {900, -1840}});
	Add("touge", false, 9, {{-1150, 1050}, {-1000, 900}, {-820, 950}, {-700, 860}, {-820, 740}, {-1010, 700}, {-1050, 560}, {-900, 490}, {-720, 560}, {-560, 520}, {-540, 370}, {-700, 270}, {-900, 200}, {-880, 40}, {-780, -145}});
	Add("link_n", false, 10, {{250, 1480}, {300, 1300}, {420, 1130}, {440, 960}});
	Add("link_c", false, 12, {{-180, -300}, {40, -260}, {200, -60}, {260, 100}, {350, 250}});
	Add("link_e", false, 12, {{1040, 420}, {1160, 330}, {1300, 200}, {1435, 120}});
	Add("link_s", false, 12, {{380, -1300}, {460, -1480}, {600, -1650}, {780, -1800}, {900, -1840}});
}

RacingLine BuildRacingLine(const Road& road, double grip, double accel, double brake, double topSpeed, const std::vector<double>* cachedOffsets)
{
	const int n = static_cast<int>(road.samples.size());
	RacingLine line;
	line.offset.assign(n, 0);
	const double limit = std::max(0.0, road.width * 0.5 - 1.9);
	auto idx = [&](int i) { return road.closed ? (i % n + n) % n : std::clamp(i, 0, n - 1); };
	std::vector<double> sn(n), cs(n);
	for (int i = 0; i < n; ++i) { sn[i] = std::sin(road.samples[i].heading); cs[i] = std::cos(road.samples[i].heading); }
	auto px = [&](int i) { return road.samples[i].x - sn[i] * line.offset[i]; };
	auto py = [&](int i) { return road.samples[i].y + cs[i] * line.offset[i]; };
	const bool cached = cachedOffsets && static_cast<int>(cachedOffsets->size()) == n;
	if (cached) line.offset = *cachedOffsets;
	// Минимум кривизны: релаксация 4-й разности. Крупный шаг находит траекторию, мелкий сглаживает.
	for (int stride : {24, 12, 6, 3})
		for (int it = 0; it < 200 && !cached; ++it)
			for (int i = 0; i < n; ++i)
			{
				const int a = idx(i - stride), b = idx(i + stride), a2 = idx(i - 2 * stride), b2 = idx(i + 2 * stride);
				const auto& p = road.samples[i];
				const double mx = (4 * (px(a) + px(b)) - px(a2) - px(b2)) / 6 - p.x, my = (4 * (py(a) + py(b)) - py(a2) - py(b2)) / 6 - p.y;
				const double target = -mx * sn[i] + my * cs[i];
				line.offset[i] = Clamp(Lerp(line.offset[i], target, 0.5), -limit, limit);
			}
	line.speed.assign(n, topSpeed);
	std::vector<double> ds(n), curv(n);
	for (int i = 0; i < n; ++i)
	{
		const int a = idx(i - 5), b = idx(i + 5), j = idx(i + 1);
		const double x0 = px(a), y0 = py(a), x1 = px(i), y1 = py(i), x2 = px(b), y2 = py(b);
		const double la = Length2D(x1 - x0, y1 - y0), lb = Length2D(x2 - x1, y2 - y1), lc = Length2D(x2 - x0, y2 - y0);
		const double cross = std::abs((x1 - x0) * (y2 - y0) - (y1 - y0) * (x2 - x0));
		const double k = 2 * cross / std::max(1e-6, la * lb * lc);
		curv[i] = k;
		line.speed[i] = std::min(topSpeed, std::sqrt(grip * kGravity / std::max(k, 1e-5)));
		ds[i] = std::max(0.01, Length2D(px(j) - x1, py(j) - y1));
	}
	// Круг трения: чем больше боковая перегрузка, тем меньше остаётся на разгон и торможение.
	auto spare = [&](int i, double v) { const double lat = v * v * curv[i] / (grip * kGravity); return std::sqrt(std::max(0.03, 1 - lat * lat)); };
	const int loops = road.closed ? 2 : 1;
	for (int i = n * loops - 1; i >= 0; --i)
	{
		const int a = i % n, b = idx(a + 1);
		line.speed[a] = std::min(line.speed[a], std::sqrt(line.speed[b] * line.speed[b] + 2 * brake * spare(b, line.speed[b]) * ds[a]));
	}
	if (!road.closed) line.speed[0] = std::min(line.speed[0], 5.0);
	for (int i = 0; i < n * loops; ++i)
	{
		const int b = i % n, a = idx(b - 1);
		if (a == b) continue;
		const double avail = accel * spare(a, line.speed[a]) * (1 - std::pow(line.speed[a] / (topSpeed * 1.02), 2));
		line.speed[b] = std::min(line.speed[b], std::sqrt(line.speed[a] * line.speed[a] + 2 * std::max(0.0, avail) * ds[a]));
	}
	for (int i = 0; i < n; ++i) line.estimatedTime += ds[i] / std::max(3.0, line.speed[i]);
	return line;
}
}
