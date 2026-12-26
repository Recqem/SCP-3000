#include "Surface.h"

namespace apex
{
static double Hash(int x, int y, int k)
{
	uint32_t h = static_cast<uint32_t>(x) * 374761393u + static_cast<uint32_t>(y) * 668265263u + static_cast<uint32_t>(k) * 2246822519u;
	h = (h ^ (h >> 13)) * 1274126177u;
	return (h ^ (h >> 16)) / 4294967296.0;
}

static GrassField::Key CellOf(double x, double y)
{
	return {static_cast<int>(std::floor(x / GrassField::kCell)), static_cast<int>(std::floor(y / GrassField::kCell))};
}

void GrassField::Press(double x, double y, double heading, double now, double width)
{
	// Поперёк колеса, чтобы полоса не рвалась на границах ячеек.
	for (double side : {-width * 0.5, 0.0, width * 0.5})
	{
		const double px = x - std::sin(heading) * side, py = y + std::cos(heading) * side;
		const auto it = marks.find(CellOf(px, py));
		const bool fresh = it != marks.end() && now - it->second.time < 1.0;
		marks[CellOf(px, py)] = {now, heading};
		if (fresh) continue; // уже лежит, перестраивать плитку незачем
		const Key tile = TileOf(px, py);
		if (std::find(dirty.begin(), dirty.end(), tile) == dirty.end()) dirty.push_back(tile);
	}
}

double GrassField::Pressed(double x, double y, double now) const
{
	const auto it = marks.find(CellOf(x, y));
	return it == marks.end() ? 0 : 1 - SmoothStep(kRecovery * 0.3, kRecovery, now - it->second.time);
}

std::vector<GrassField::Key> GrassField::TakeDirty()
{
	std::vector<Key> out;
	out.swap(dirty);
	return out;
}

void GrassField::Forget(double now)
{
	for (auto it = marks.begin(); it != marks.end();)
		it = now - it->second.time > kRecovery ? marks.erase(it) : std::next(it);
}

SurfaceMesh GrassField::BuildTile(const RoadNetwork& net, Key tile, double density, double now) const
{
	constexpr int kSide = 26; // шаг около 0.6 м
	SurfaceMesh m;
	for (int gy = 0; gy < kSide; ++gy)
		for (int gx = 0; gx < kSide; ++gx)
		{
			const int hx = tile.x * kSide + gx, hy = tile.y * kSide + gy;
			if (Hash(hx, hy, 0) >= density) continue;
			const double x = (tile.x + (gx + Hash(hx, hy, 1)) / kSide) * kTile, y = (tile.y + (gy + Hash(hx, hy, 2)) / kSide) * kTile;
			const RoadHit hit = net.Nearest(x, y);
			if (hit.road >= 0 && hit.distance < net.Roads()[hit.road].width * 0.5 + 0.8) continue;
			const double z = net.TerrainHeight(x, y);
			if (Length2D(x - net.kLakeX, y - net.kLakeY) < net.kLakeRadius && z < net.LakeLevel() + 0.15) continue;
			const double press = Pressed(x, y, now);
			const auto mark = marks.find(CellOf(x, y));
			const double heading = mark == marks.end() ? 0 : mark->second.heading;
			for (int b = 0; b < 3; ++b)
			{
				const double yaw = 2 * kPi * (b / 3.0 + Hash(hx, hy, 3 + b)), h = kBlade * (0.7 + 0.6 * Hash(hx, hy, 6 + b));
				const double cx = std::cos(yaw), cy = std::sin(yaw), w = 0.035;
				// Прижатая травинка ложится по ходу колеса, длина сохраняется.
				const double angle = Lerp(0.25, 1.45, press);
				const double dx = Lerp(-cy, std::cos(heading), press), dy = Lerp(cx, std::sin(heading), press);
				const double dl = std::max(1e-6, Length2D(dx, dy)), out = std::sin(angle) * h / dl;
				const Vec3 root{x + cx * 0.07, y + cy * 0.07, z - 0.02};
				const int base = static_cast<int>(m.vertices.size());
				m.vertices.push_back(root + Vec3{cx * w, cy * w, 0});
				m.vertices.push_back(root - Vec3{cx * w, cy * w, 0});
				m.vertices.push_back(root + Vec3{dx * out, dy * out, std::cos(angle) * h});
				for (int k = 0; k < 3; ++k) { m.normals.push_back({0, 0, 1}); m.alpha.push_back(k == 2 ? 1 : 0); } // нормаль вверх: трава освещена как земля
				for (int k : {0, 1, 2}) m.triangles.push_back(base + k);
			}
		}
	return m;
}

void SkidMarks::Add(int wheel, const Vec3& pos, const Vec3& normal, double width, double intensity)
{
	Trail& t = trails[wheel];
	intensity = Clamp(intensity, 0, 1);
	if (intensity < 0.05) { t.active = false; return; }
	const Vec3 p = pos + normal * 0.02;
	const Vec3 d = p - t.last;
	const double len = Length(d);
	if (!t.active || len > 5) // начало следа или телепорт
	{
		t.active = true; t.last = p; t.lastAlpha = 0; t.chunk = 0;
		t.lastLeft = t.lastRight = p;
		return;
	}
	if (len < 0.25) return;
	const Vec3 side = Cross(normal, d * (1 / len)) * (width * 0.5);
	const Vec3 left = p - side, right = p + side;
	if (t.lastAlpha == 0) { t.lastLeft = t.last - side; t.lastRight = t.last + side; }

	auto it = std::find_if(chunks.begin(), chunks.end(), [&](const Chunk& c) { return c.id == t.chunk; });
	if (t.chunk == 0 || it == chunks.end() || static_cast<int>(it->mesh.vertices.size()) >= kChunk * 4)
	{
		chunks.push_back({nextId, {}, true});
		t.chunk = nextId++;
		if (static_cast<int>(chunks.size()) > kMaxChunks) chunks.pop_front();
		it = chunks.end() - 1;
	}
	SurfaceMesh& m = it->mesh;
	const int b = static_cast<int>(m.vertices.size());
	for (const Vec3& v : {t.lastLeft, t.lastRight, left, right}) { m.vertices.push_back(v); m.normals.push_back(normal); }
	for (double a : {t.lastAlpha, t.lastAlpha, intensity, intensity}) m.alpha.push_back(a);
	for (int k : {0, 1, 2, 2, 1, 3}) m.triangles.push_back(b + k);
	it->dirty = true;
	t.last = p; t.lastLeft = left; t.lastRight = right; t.lastAlpha = intensity;
}

SurfaceMesh BuildRain(double time, const Vec3& cam, const Vec3& camVel, double rain, int maxDrops)
{
	constexpr double kBox = 14, kFall = 9, kExposure = 0.022; // сторона облака, скорость капли, «выдержка» штриха
	SurfaceMesh m;
	const int count = static_cast<int>(maxDrops * Clamp(rain, 0, 1));
	auto wrap = [](double v, double c) { return c + v - c - kBox * std::floor((v - c) / kBox + 0.5); }; // в [c-7, c+7)
	const Vec3 rel = Vec3{0.8, 0.3, -kFall} - camVel;
	const double speed = std::max(1.0, Length(rel));
	const Vec3 streak = rel * (std::min(kExposure, 1.2 / speed)); // не длиннее 1.2 м
	for (int i = 0; i < count; ++i)
	{
		const Vec3 p{wrap(Hash(i, 0, 11) * kBox + 0.8 * time, cam.x), wrap(Hash(i, 0, 12) * kBox + 0.3 * time, cam.y), wrap(Hash(i, 0, 13) * kBox - kFall * (0.9 + 0.2 * Hash(i, 0, 14)) * time, cam.z)};
		const Vec3 view = p - cam;
		const double dist = Length(view);
		if (dist < 0.7) continue; // не рисуем каплю прямо в объективе
		Vec3 side = Cross(streak, view);
		const double sl = Length(side);
		if (sl < 1e-6) continue;
		side = side * (0.0035 / sl);
		const int b = static_cast<int>(m.vertices.size());
		for (const Vec3& v : {p - side, p + side, p + streak - side, p + streak + side}) { m.vertices.push_back(v); m.normals.push_back({0, 0, 1}); }
		const double a = 1 - SmoothStep(4, 7, dist);
		for (int k = 0; k < 4; ++k) m.alpha.push_back(a);
		for (int k : {0, 1, 2, 2, 1, 3}) m.triangles.push_back(b + k);
	}
	return m;
}

double SprayField::Random()
{
	seed ^= seed << 13; seed ^= seed >> 7; seed ^= seed << 17;
	return static_cast<double>(seed >> 11) / 9007199254740992.0;
}

void SprayField::Emit(Kind kind, int source, const Vec3& contact, const Vec3& velocity, double amount, double dt)
{
	static const double rate[Kinds] = {150, 45, 16}; // частиц в секунду на колесо при amount = 1
	const double speed = Length2D(velocity.x, velocity.y);
	if (amount <= 0 || speed < 3 || dt <= 0) return;
	double& debt = owed[source * Kinds + kind];
	debt += rate[kind] * Clamp(amount, 0, 1) * std::min(dt, 0.1);
	const double fx = velocity.x / speed, fy = velocity.y / speed;
	for (; debt >= 1; debt -= 1)
	{
		if (particles[kind].size() >= static_cast<size_t>(kMax)) particles[kind].erase(particles[kind].begin(), particles[kind].begin() + kMax / 10);
		const double side = Random() * 2 - 1, up = Random(), back = Random();
		Particle p{};
		p.floor = contact.z;
		p.turn = Random() * 2 * kPi;
		p.pos = contact + Vec3{-fx * 0.3 * back - fy * side * 0.14, -fy * 0.3 * back + fx * side * 0.14, 0.04};
		if (kind == Water) // веер за колесом: часть скорости машины плюс разлёт вбок и вверх
		{
			p.vel = velocity * (0.35 + 0.35 * back) + Vec3{-fy * side, fx * side, 0} * (0.06 * speed + 0.6) + Vec3{0, 0, 0.7 + up * std::min(4.2, speed * 0.13)};
			p.life = 0.45 + 0.55 * Random();
			p.size = 0.07 + 0.10 * Random();
		}
		else if (kind == Dust)
		{
			p.vel = velocity * 0.22 + Vec3{-fy * side, fx * side, 0} * 0.9 + Vec3{0, 0, 0.5 + up * 1.1};
			p.life = 1.1 + 1.3 * Random();
			p.size = 0.16 + 0.12 * Random();
		}
		else // листья подхватывает воздух за машиной
		{
			p.vel = velocity * (0.30 + 0.35 * back) + Vec3{-fy * side, fx * side, 0} * (0.8 + 0.05 * speed) + Vec3{0, 0, 0.8 + up * std::min(3.4, speed * 0.10)};
			p.life = 1.6 + 1.6 * Random();
			p.size = 0.045 + 0.035 * Random();
		}
		particles[kind].push_back(p);
	}
}

void SprayField::Step(double dt)
{
	dt = Clamp(dt, 0, 0.1);
	static const double drag[Kinds] = {1.6, 2.2, 1.5}, gravity[Kinds] = {8.0, -0.15, 3.2};
	for (int kind = 0; kind < Kinds; ++kind)
	{
		auto& list = particles[kind];
		for (Particle& p : list)
		{
			p.age += dt;
			p.vel = p.vel * std::exp(-drag[kind] * dt);
			p.vel.z -= gravity[kind] * dt;
			if (kind == Leaf) { p.vel.x += std::sin(p.age * 7 + p.turn) * 2.2 * dt; p.vel.y += std::cos(p.age * 6 + p.turn) * 2.2 * dt; }
			p.pos = p.pos + p.vel * dt;
			if (p.pos.z < p.floor + 0.01)
			{
				p.pos.z = p.floor + 0.01;
				if (kind == Water) p.age = p.life; // капля упала
				else p.vel = p.vel * std::exp(-6 * dt);
			}
		}
		list.erase(std::remove_if(list.begin(), list.end(), [](const Particle& p) { return p.age >= p.life; }), list.end());
	}
}

SurfaceMesh SprayField::Build(Kind kind, const Vec3& camera) const
{
	SurfaceMesh m;
	for (const Particle& p : particles[kind])
	{
		const int base = static_cast<int>(m.vertices.size());
		const double t = p.age / p.life;
		if (kind == Leaf)
		{
			const double a = p.turn + p.age * 5, tilt = p.pos.z > p.floor + 0.03 ? std::sin(p.age * 9 + p.turn) : 0.1;
			const Vec3 along = Vec3{std::cos(a), std::sin(a), tilt} * p.size, across = Vec3{-std::sin(a), std::cos(a), tilt * 0.4} * (p.size * 0.45), lift{0, 0, p.size * 0.25};
			for (const Vec3& v : {p.pos - along, p.pos + across + lift, p.pos + along, p.pos - across + lift}) { m.vertices.push_back(v); m.normals.push_back({0, 0, 1}); m.alpha.push_back(std::fmod(p.turn * 3.7, 1.0)); }
			for (int k : {0, 1, 2, 0, 2, 3}) m.triangles.push_back(base + k);
			continue;
		}
		Vec3 view = camera - p.pos;
		const double distance = Length(view);
		if (distance < 0.4) continue; // не залеплять камеру
		view = view * (1 / distance);
		Vec3 right = Cross({0, 0, 1}, view);
		const double rl = Length(right);
		right = rl > 1e-3 ? right * (1 / rl) : Vec3{1, 0, 0};
		const Vec3 up = Cross(view, right);
		const double size = p.size * (kind == Water ? 1 + 3.2 * t : 1 + 5.0 * t);
		// Капли вытянуты вдоль полёта, вблизи камеры пятно гаснет.
		const double fade = (kind == Water ? 0.55 * (1 - t) : 0.32 * (1 - t) * std::min(1.0, t * 8)) * Clamp((distance - 0.4) / 1.5, 0, 1);
		m.vertices.push_back(p.pos); m.normals.push_back({0, 0, 1}); m.alpha.push_back(fade);
		constexpr int kRim = 8;
		for (int k = 0; k < kRim; ++k)
		{
			const double a = 2 * kPi * k / kRim, r = size * (0.8 + 0.35 * std::sin(p.turn * 5 + k * 2.4));
			m.vertices.push_back(p.pos + right * (std::cos(a) * r) + up * (std::sin(a) * r)); m.normals.push_back({0, 0, 1}); m.alpha.push_back(0);
			for (int q : {0, k + 1, (k + 1) % kRim + 1}) m.triangles.push_back(base + q);
		}
	}
	return m;
}
}
