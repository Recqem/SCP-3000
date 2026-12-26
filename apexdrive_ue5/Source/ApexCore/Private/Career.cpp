#include "Career.h"
#include <queue>

namespace apex
{
static EventSetup Ev(EventKind kind, const char* road, int laps, int opponents, double skill, double hour, double rain, double seconds = 0, double target = 0)
{
	EventSetup e;
	e.kind = kind; e.road = road; e.laps = laps; e.opponents = opponents; e.skill = skill; e.hour = hour; e.rain = rain; e.seconds = seconds; e.target = target;
	return e;
}

const std::vector<CareerEvent>& CareerEvents()
{
	using K = EventKind;
	static const std::vector<CareerEvent> events = [] {
		std::vector<CareerEvent> v = {
			{"rookie_cup", Ev(K::Race, "circuit", 1, 3, .78, 11, 0), 0, 4000},
			{"first_quarter", Ev(K::Drag, "drag", 1, 1, .80, 17, 0), 0, 3000},
			{"city_sprint", Ev(K::Race, "city", 2, 4, .82, 19.2, 0), 2, 6000},
			{"touge_slide", Ev(K::Drift, "touge", 1, 0, .9, 9, 0, 120, 6000), 3, 7000},
			{"wet_ring", Ev(K::Race, "circuit", 2, 5, .85, 15, .8), 5, 9000},
			{"mountain_run", Ev(K::Race, "touge", 1, 5, .87, 7.4, 0), 8, 11000},
			{"night_highway", Ev(K::Race, "ring", 1, 6, .88, 22.5, 0), 11, 14000},
			{"drag_masters", Ev(K::Drag, "drag", 1, 1, .95, 21, 0), 14, 12000},
			{"rain_drift", Ev(K::Drift, "circuit", 1, 0, .9, 18.6, .9, 120, 9000), 17, 15000},
			{"midnight_city", Ev(K::Race, "city", 3, 8, .92, 23.5, .5), 20, 22000},
			{"grand_prix", Ev(K::Race, "circuit", 5, 9, .95, 14, 0), 24, 35000},
			{"apex_final", Ev(K::Race, "ring", 2, 11, .98, 19, .4), 28, 80000}};
		for (size_t i = 0; i < v.size(); ++i) v[i].setup.career = static_cast<int>(i);
		return v;
	}();
	return events;
}

bool Unlocked(const CareerState& c, int event)
{
	const auto& all = CareerEvents();
	return event >= 0 && event < static_cast<int>(all.size()) && c.Total() >= all[static_cast<size_t>(event)].stars;
}

int NextEvent(const CareerState& c)
{
	for (int i = 0; i < static_cast<int>(CareerEvents().size()); ++i)
		if (Unlocked(c, i) && c.Stars(i) < 3) return i;
	return -1;
}

int StarsForPlace(int place, int racers)
{
	if (racers <= 2) return place == 1 ? 3 : 1; // драг: участие тоже даёт звезду, иначе карьеру можно запереть
	return place == 1 ? 3 : place == 2 ? 2 : place <= std::max(3, racers / 2) ? 1 : 0;
}

int StarsForScore(double score, double target) { return score >= target ? 3 : score >= target * .6 ? 2 : score >= target * .25 ? 1 : 0; }

int Award(CareerState& c, int event, int stars)
{
	const auto& all = CareerEvents();
	if (event < 0 || event >= static_cast<int>(all.size())) return 0;
	c.stars.resize(all.size(), 0);
	int& best = c.stars[static_cast<size_t>(event)];
	const bool first = best < 3 && stars >= 3;
	best = std::max(best, std::clamp(stars, 0, 3));
	return first ? all[static_cast<size_t>(event)].bonus : 0;
}

CarFacts Facts(const CarSpec& c)
{
	CarFacts f;
	f.hp = c.powerW / 735.5; f.nm = c.torqueNm; f.kg = c.mass; f.grip = c.grip;
	const double top = c.gears.empty() ? 99 : c.redlineRpm * 2 * kPi / 60 / (c.gears.back() * c.finalDrive) * c.wheelRadius;
	const double limit = c.limiterKmh > 0 ? c.limiterKmh / 3.6 : 1e9;
	// Разгон переносит вес назад на долю ускорения * высота центра масс / база.
	const double shift = c.grip * c.cgHeight / c.wheelbase;
	const double share = c.drive == DriveType::AWD ? .93 : c.drive == DriveType::RWD ? (1 - c.frontWeight) / (1 - shift) * 1.04 : c.frontWeight / (1 + shift);
	double v = .5, t = .12;
	for (int i = 0; i < 40000; ++i)
	{
		const double drag = .5 * 1.2 * c.dragArea * v * v + .013 * c.mass * kGravity;
		const double pull = std::min(c.grip * share * c.mass * kGravity, c.powerW * c.efficiency * .90 / v);
		const double a = (pull - drag) / (c.mass * 1.05);
		if (v >= std::min(top, limit) || a < .004) break;
		v += a * .01;
		t += .01;
		if (f.to100 == 0 && v >= 100 / 3.6) f.to100 = t;
	}
	f.vmax = v * 3.6;
	return f;
}

CarClass ClassOf(const CarSpec& c)
{
	const double r = c.powerW / 735.5 / (c.mass / 1000) * (c.grip / 1.05); // л.с. на тонну с поправкой на шины
	return r > 480 ? CarClass::X : r > 345 ? CarClass::S : r > 285 ? CarClass::A : r > 215 ? CarClass::B : r > 150 ? CarClass::C : CarClass::D;
}

std::string BrandOf(const CarSpec& c)
{
	const std::string word = c.name.substr(0, c.name.find_first_of(" -"));
	for (const char* b : {"BMW", "Audi", "Mercedes", "Porsche", "Nissan", "Toyota", "Lamborghini", "Dodge"}) if (word == b) return b;
	return "Apex"; // вымышленные машины
}

RoutePlanner::RoutePlanner(const RoadNetwork& net)
{
	std::vector<std::pair<int, double>> owner; // дорога и половина ширины
	for (int r = 0; r < static_cast<int>(net.Roads().size()); ++r)
	{
		const Road& road = net.Roads()[static_cast<size_t>(r)];
		const int start = static_cast<int>(nodes.size()), n = static_cast<int>(road.samples.size());
		for (int i = 0; i < n; i += i + 5 < n || i == n - 1 ? 5 : n - 1 - i)
		{
			const RoadSample& s = road.samples[static_cast<size_t>(i)];
			nodes.push_back({s.x, s.y, s.z});
			owner.push_back({r, road.width * .5});
		}
		links.resize(nodes.size());
		auto join = [&](int a, int b) { const double d = Length(nodes[static_cast<size_t>(a)] - nodes[static_cast<size_t>(b)]); links[static_cast<size_t>(a)].push_back({b, d}); links[static_cast<size_t>(b)].push_back({a, d}); };
		const int end = static_cast<int>(nodes.size());
		for (int i = start + 1; i < end; ++i) join(i - 1, i);
		if (road.closed && end - start > 2) join(end - 1, start);
	}
	const int n = static_cast<int>(nodes.size());
	for (int a = 0; a < n; ++a)
		for (int b = a + 1; b < n; ++b)
		{
			const auto& [ra, wa] = owner[static_cast<size_t>(a)];
			const auto& [rb, wb] = owner[static_cast<size_t>(b)];
			if (ra == rb) continue;
			const Vec3 d = nodes[static_cast<size_t>(a)] - nodes[static_cast<size_t>(b)];
			if (std::abs(d.x) > 20 || std::abs(d.y) > 20 || std::abs(d.z) > 3) continue;
			const double l = Length(d);
			if (l < wa + wb + 2) { links[static_cast<size_t>(a)].push_back({b, l}); links[static_cast<size_t>(b)].push_back({a, l}); }
		}
}

int RoutePlanner::Closest(double x, double y) const
{
	int best = -1;
	double d = 1e18;
	for (int i = 0; i < static_cast<int>(nodes.size()); ++i)
	{
		const double q = Length2D(nodes[static_cast<size_t>(i)].x - x, nodes[static_cast<size_t>(i)].y - y);
		if (q < d) { d = q; best = i; }
	}
	return best;
}

std::vector<Vec3> RoutePlanner::Plan(double x, double y, double goalX, double goalY) const
{
	const int from = Closest(x, y), to = Closest(goalX, goalY);
	if (from < 0 || to < 0) return {};
	std::vector<double> cost(nodes.size(), 1e18);
	std::vector<int> prev(nodes.size(), -1);
	using Item = std::pair<double, int>;
	std::priority_queue<Item, std::vector<Item>, std::greater<Item>> open;
	cost[static_cast<size_t>(from)] = 0;
	open.push({0, from});
	while (!open.empty())
	{
		const auto [d, i] = open.top();
		open.pop();
		if (i == to) break;
		if (d > cost[static_cast<size_t>(i)]) continue;
		for (const auto& [j, l] : links[static_cast<size_t>(i)])
			if (d + l < cost[static_cast<size_t>(j)]) { cost[static_cast<size_t>(j)] = d + l; prev[static_cast<size_t>(j)] = i; open.push({d + l, j}); }
	}
	if (cost[static_cast<size_t>(to)] > 1e17) return {};
	std::vector<Vec3> path;
	for (int i = to; i >= 0; i = prev[static_cast<size_t>(i)]) path.push_back(nodes[static_cast<size_t>(i)]);
	std::reverse(path.begin(), path.end());
	return path;
}

double RoutePlanner::LengthOf(const std::vector<Vec3>& p)
{
	double l = 0;
	for (size_t i = 1; i < p.size(); ++i) l += Length(p[i] - p[i - 1]);
	return l;
}

bool RoutePlanner::Trim(std::vector<Vec3>& p, double x, double y)
{
	double d = 1e18;
	size_t at = 0;
	for (size_t i = 0; i < std::min<size_t>(p.size(), 40); ++i) // только ближайшее: маршрут может пересекать сам себя
	{
		const double q = Length2D(p[i].x - x, p[i].y - y);
		if (q < d) { d = q; at = i; }
	}
	p.erase(p.begin(), p.begin() + static_cast<std::ptrdiff_t>(at));
	return d < 45;
}
}
