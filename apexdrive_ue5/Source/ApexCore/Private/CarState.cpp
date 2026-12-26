#include "CarState.h"
#include "CarRig.h"
#include <numeric>

namespace apex
{
void RecomputeNormals(BodyMesh& m)
{
	m.normals.assign(m.vertices.size(), {});
	for (size_t i = 0; i + 2 < m.triangles.size(); i += 3)
	{
		const int a = m.triangles[i], b = m.triangles[i + 1], c = m.triangles[i + 2];
		// UE: лицевая сторона по часовой стрелке в левой системе.
		const Vec3 n = Cross(m.vertices[c] - m.vertices[a], m.vertices[b] - m.vertices[a]);
		m.normals[a] += n; m.normals[b] += n; m.normals[c] += n;
	}
	for (auto& n : m.normals) { const double l = Length(n); n = l > 1e-12 ? n * (1 / l) : Vec3{0, 0, 1}; }
}

BodyMesh BuildBody(const CarSpec& car)
{
	constexpr int kStations = 41, kRing = 24;
	const double H = car.height;
	// Профили сзади (0) вперёд (1), доли высоты.
	const bool mid = H < 1.2;
	auto curve = [](const std::vector<std::array<double, 2>>& c, double f)
	{
		for (size_t i = 1; i < c.size(); ++i)
			if (f <= c[i][0]) return Lerp(c[i - 1][1], c[i][1], SmoothStep(c[i - 1][0], c[i][0], f));
		return c.back()[1];
	};
	const std::vector<std::array<double, 2>> top = mid
		? std::vector<std::array<double, 2>>{{0, .74}, {.12, .87}, {.3, .95}, {.45, 1}, {.52, .99}, {.68, .75}, {.88, .6}, {1, .42}}
		: std::vector<std::array<double, 2>>{{0, .62}, {.08, .77}, {.18, .8}, {.36, .99}, {.5, 1}, {.58, .97}, {.68, .76}, {.9, .66}, {1, .46}};
	const std::vector<std::array<double, 2>> belt = {{0, .6}, {.08, .72}, {.3, .72}, {.66, .71}, {.9, .62}, {1, .42}};

	BodyMesh m;
	for (int i = 0; i < kStations; ++i)
	{
		const double f = i / double(kStations - 1), x = (f - 0.5) * car.length;
		const double round = std::pow(std::abs(2 * f - 1), 7);
		const double half = car.width * 0.5 * (1 - 0.22 * round);
		const double zt = curve(top, f) * H, zb = std::min(zt, curve(belt, f) * H), low = 0.14 + 0.1 * round;
		const double cabin = Clamp((zt - zb) / (0.2 * H), 0, 1);
		for (int k = 0; k < kRing; ++k)
		{
			// Полусечение: днище -> борт -> плечо -> крыша; зеркалится.
			const int h = k < kRing / 2 ? k : kRing - 1 - k;
			const double side = k < kRing / 2 ? 1 : -1, u = h / double(kRing / 2 - 1);
			double y, z;
			if (u < 0.2) { y = half * Lerp(0.0, 0.92, u / 0.2); z = low; }
			else if (u < 0.6) { const double t = (u - 0.2) / 0.4; y = half * (0.92 + 0.08 * std::sin(kPi * t)); z = Lerp(low, zb, t); }
			else { const double t = (u - 0.6) / 0.4; y = half * Lerp(0.92, 0, Lerp(t, t * t * t, cabin * 0.6)); z = Lerp(zb, zt, std::sin(kPi / 2 * t)); }
			m.vertices.push_back({x, side * y, z - car.cgHeight});
		}
	}
	for (int i = 0; i + 1 < kStations; ++i)
		for (int k = 0; k < kRing; ++k)
		{
			const int a = i * kRing + k, b = i * kRing + (k + 1) % kRing, c = a + kRing, d = b + kRing;
			for (int v : {a, c, b, b, c, d}) m.triangles.push_back(v);
		}
	for (int end : {0, kStations - 1}) // торцы
	{
		const int base = end * kRing;
		Vec3 centre;
		for (int k = 0; k < kRing; ++k) centre += m.vertices[base + k] * (1.0 / kRing);
		const int c = static_cast<int>(m.vertices.size());
		m.vertices.push_back(centre);
		for (int k = 0; k < kRing; ++k)
		{
			const int a = base + k, b = base + (k + 1) % kRing;
			if (end == 0) for (int v : {a, b, c}) m.triangles.push_back(v);
			else for (int v : {a, c, b}) m.triangles.push_back(v);
		}
	}
	RecomputeNormals(m);
	return m;
}

int DamageModel::Impact(BodyMesh& mesh, const BodyMesh& pristine, const Vec3& point, const Vec3& dir, double dv)
{
	if (dv < 1.5 || Length(dir) < 1e-6) return 0; // лёгкие касания не мнут металл
	const Vec3 d = dir * (1 / Length(dir));
	const double depth = std::min(kMaxDent, 0.022 * dv), radius = 0.35 + 0.045 * std::min(dv, 15.0);
	int moved = 0;
	for (size_t i = 0; i < mesh.vertices.size(); ++i)
	{
		const double r = Length(pristine.vertices[i] - point);
		if (r > radius) continue;
		const double fall = std::pow(1 - r / radius, 1.5);
		const double crumple = 0.75 + 0.25 * std::sin(i * 12.9898); // неровная складка, детерминированная
		Vec3 offset = mesh.vertices[i] + d * (depth * fall * crumple) - pristine.vertices[i];
		const double len = Length(offset);
		if (len > kMaxDent) offset = offset * (kMaxDent / len);
		mesh.vertices[i] = pristine.vertices[i] + offset;
		++moved;
	}
	if (moved) RecomputeNormals(mesh);
	total = Clamp(total + dv * 0.012, 0, 1);
	return moved;
}

void ReplayTrack::Record(const ReplayFrame& f)
{
	if (!frames.empty() && f.time - frames.back().time < interval * 0.999) return;
	frames.push_back(f);
	while (frames.back().time - frames.front().time > keepSeconds) frames.pop_front();
}

bool ReplayTrack::Sample(double time, ReplayFrame& out) const
{
	if (frames.empty()) return false;
	auto it = std::lower_bound(frames.begin(), frames.end(), time, [](const ReplayFrame& f, double t) { return f.time < t; });
	if (it == frames.begin()) { out = frames.front(); return true; }
	if (it == frames.end()) { out = frames.back(); return true; }
	const auto &a = *(it - 1), &b = *it;
	const double t = (time - a.time) / (b.time - a.time);
	out = a;
	out.time = time;
	out.pos = a.pos + (b.pos - a.pos) * t;
	double dot = 0, len = 0;
	for (int i = 0; i < 4; ++i) dot += a.q[i] * b.q[i];
	for (int i = 0; i < 4; ++i) { out.q[i] = Lerp(a.q[i], dot < 0 ? -b.q[i] : b.q[i], t); len += out.q[i] * out.q[i]; }
	for (double& q : out.q) q /= std::sqrt(len);
	out.steer = static_cast<float>(Lerp(a.steer, b.steer, t));
	out.throttle = static_cast<float>(Lerp(a.throttle, b.throttle, t));
	out.brake = static_cast<float>(Lerp(a.brake, b.brake, t));
	return true;
}

bool BuyCar(Profile& p, const std::string& id)
{
	const CarSpec* c = FindCar(id);
	if (!c || p.cars.count(id) || p.money < c->price) return false;
	p.money -= c->price;
	p.cars[id] = {};
	return true;
}

bool Upgrade(Profile& p, int Tuning::*part)
{
	const CarSpec* c = FindCar(p.current);
	auto it = p.cars.find(p.current);
	if (!c || it == p.cars.end()) return false;
	int& level = it->second.tuning.*part;
	const int cost = UpgradePrice(*c, level + 1);
	if (level >= 3 || p.money < cost) return false;
	p.money -= cost;
	++level;
	return true;
}

bool FitWheels(Profile& p, const std::string& set)
{
	auto it = p.cars.find(p.current);
	if (it == p.cars.end() || it->second.wheels == set) return false;
	if (!set.empty() && set != p.current)
	{
		if (!FindRig(set) || p.money < kWheelPrice) return false;
		p.money -= kWheelPrice;
	}
	it->second.wheels = set == p.current ? std::string() : set;
	return true;
}

int RaceReward(int position, int racers, double km, double difficulty)
{
	const double place = racers > 1 ? 1.0 - 0.75 * (position - 1.0) / (racers - 1.0) : 1.0;
	return static_cast<int>(std::round((1500 + 450 * km) * place * difficulty / 50) * 50);
}

BenchResult Summarize(std::vector<double> ms)
{
	BenchResult r;
	if (ms.empty()) return r;
	std::sort(ms.begin(), ms.end(), std::greater<>());
	r.frames = static_cast<int>(ms.size());
	const double sum = std::accumulate(ms.begin(), ms.end(), 0.0);
	r.avgFps = 1000.0 * ms.size() / sum;
	r.maxMs = ms.front();
	auto low = [&](double share)
	{
		const size_t n = std::max<size_t>(1, static_cast<size_t>(ms.size() * share));
		return 1000.0 * n / std::accumulate(ms.begin(), ms.begin() + n, 0.0);
	};
	r.low1 = low(0.01); r.low01 = low(0.001);
	r.p99Ms = ms[static_cast<size_t>(ms.size() * 0.01)];
	return r;
}
}
