#include "Racing.h"
#include <random>

namespace apex
{
static constexpr double kPassGap = 2.7; // между осями машин при обгоне, м

DriverInput AIDriver::Drive(double dt, const Road& road, const RacingLine& line, const RoadHit& where, const Pose& self,
	const VehicleSim& car, const std::vector<Pose>& others, double gripScale)
{
	DriverInput in;
	const int n = static_cast<int>(road.samples.size());
	auto sampleAt = [&](double s) { int i = static_cast<int>(s / road.step); return road.closed ? (i % n + n) % n : std::clamp(i, 0, n - 1); };
	const double c = std::cos(self.heading), sn = std::sin(self.heading);

	double follow = 1e9;
	const double limit = road.width * 0.5 - 1.4;
	const double baseOffset = line.offset[sampleAt(where.s)];
	double want = baseOffset;
	for (const auto& o : others)
	{
		const double dx = o.x - self.x, dy = o.y - self.y;
		const double ahead = dx * c + dy * sn, side = -dx * sn + dy * c;
		const double gap = ahead - 4.8, closing = self.speed - o.speed;
		if (ahead < -5.5 || gap > 6 + std::max(0.0, closing) * 2.5 || std::abs(side) > 7) continue;
		// Полоса соперника занята: держимся сбоку. Сторона — где уже едем, иначе где просторнее.
		const double lane = where.lateral + side;
		if (std::abs(want - lane) < kPassGap)
		{
			double dir = std::abs(side) > 1.0 ? (side > 0 ? -1 : 1) : (lane > 0 ? -1 : 1);
			if (ahead > 5 && std::abs(lane + dir * kPassGap) > limit) dir = -dir; // у края не протиснуться
			want = lane + dir * kPassGap;
		}
		// Пока бокового зазора нет, не догоняем вплотную.
		if (ahead > 0 && std::abs(side) < 2.1) follow = std::min(follow, std::max(2.0, o.speed + (gap - 1.5) * 0.7));
	}
	avoid += Clamp(Clamp(want, -limit, limit) - baseOffset - avoid, -5 * dt, 5 * dt);

	const double look = 5 + self.speed * 0.30;
	const int li = sampleAt(where.s + look);
	const auto p = road.At(where.s + look);
	const double off = Clamp(line.offset[li] + avoid, -limit, limit);
	const double tx = p.x - std::sin(p.heading) * off - self.x, ty = p.y + std::cos(p.heading) * off - self.y;
	const double fx = tx * c + ty * sn, fy = -tx * sn + ty * c;
	const double dist2 = std::max(1.0, fx * fx + fy * fy);
	const double curvature = 2 * fy / dist2;
	in.steer = Clamp((std::atan(curvature * car.car.wheelbase) * (1 + self.speed * self.speed / 6000) + self.drift * 0.9) / car.car.maxSteer, -1, 1);
	// Обратная связь по боковой ошибке: чистое преследование срезает апекс.
	const double offNow = Clamp(baseOffset + avoid, -limit, limit);
	in.steer = Clamp(in.steer + 0.35 * std::atan((offNow - where.lateral) / (3 + self.speed * 0.6)) / car.car.maxSteer, -1, 1);
	if (fx < 0) in.steer = fy > 0 ? 1 : -1;

	const double g = std::sqrt(Clamp(gripScale, 0.2, 1.2));
	double target = line.speed[sampleAt(where.s + self.speed * 0.12)] * skill * g;
	target *= 1 - 0.25 * Clamp((std::abs(where.lateral - baseOffset - avoid) - 2.5) / 5, 0, 1); // ушёл с траектории — сбавь
	target = std::min(target, follow);
	const double err = target - self.speed;
	in.throttle = Clamp(0.25 + err * 0.5, 0, 1) * (1 - 0.5 * std::abs(in.steer));
	in.brake = Clamp(-err * 0.3 - 0.15, 0, 1);
	if (in.brake > 0) in.throttle = 0;

	// Застрял у препятствия — сдать назад.
	if (reversing > 0)
	{
		reversing -= dt;
		in.reverse = true; in.throttle = 0.6; in.brake = 0; in.steer = -in.steer;
	}
	else
	{
		stuck = std::abs(self.speed) < 1 && target > 4 ? stuck + dt : 0;
		if (stuck > 2.5) { reversing = 1.6; stuck = 0; }
	}
	return in;
}

void RaceTracker::Setup(double roadLength, bool isClosed, int lapCount, int count, double cd)
{
	length = roadLength; closed = isClosed; laps = closed ? std::max(1, lapCount) : 1;
	racers.assign(count, Racer{});
	state = RaceState::Countdown; countdown = cd; clock = 0;
}

void RaceTracker::Update(double dt)
{
	if (state == RaceState::Countdown)
	{
		countdown -= dt;
		if (countdown <= 0) { clock = -countdown; countdown = 0; state = RaceState::Running; }
	}
	else if (state == RaceState::Running)
	{
		clock += dt;
		if (!racers.empty() && std::all_of(racers.begin(), racers.end(), [](const Racer& r) { return r.finished; })) state = RaceState::Finished;
	}
}

void RaceTracker::Report(int id, double s, double along)
{
	auto& r = racers[id];
	if (r.finished) return;
	if (!r.started)
	{
		// Решётка стоит перед линией: прогресс до старта отрицательный.
		r.started = true;
		r.lastS = s;
		r.progress = closed && s > length / 2 ? s - length : s;
		r.nextSector = 1;
		return;
	}
	double ds = s - r.lastS;
	if (closed) { if (ds > length / 2) ds -= length; else if (ds < -length / 2) ds += length; }
	r.wrongWay = along < -3;
	if (state != RaceState::Running) return;
	// Большой скачок — срез или телепорт. Точка отсчёта не сдвигается: нужно вернуться туда, где съехал.
	if (std::abs(ds) > kMaxJump) return;
	const double next = (r.laps * kSectors + r.nextSector) * (length / kSectors);
	r.lastS = s;
	r.progress += ds;
	if (r.progress < next && !(!closed && r.nextSector == kSectors && r.progress >= length - 3)) return;
	if (++r.nextSector > kSectors)
	{
		const double lap = clock - r.lapStart;
		r.best = r.best > 0 ? std::min(r.best, lap) : lap;
		r.lapStart = clock;
		r.nextSector = 1;
		if (++r.laps >= laps) { r.finished = true; r.time = clock; }
	}
}

int RaceTracker::Position(int id) const
{
	int pos = 1;
	const auto& me = racers[id];
	for (int i = 0; i < static_cast<int>(racers.size()); ++i)
	{
		if (i == id) continue;
		const auto& o = racers[i];
		if (o.finished && me.finished ? o.time < me.time : (o.finished != me.finished ? o.finished : o.progress > me.progress)) ++pos;
	}
	return pos;
}

void DragTimer::Update(double dt, double d, double speed)
{
	if (state == State::Finished || state == State::FalseStart) return;
	if (state == State::Staged)
	{
		green -= dt;
		if (d > 0.3) { state = State::FalseStart; return; }
		if (green > 0) { last = d; return; }
		state = State::Green; clock = -green;
	}
	else clock += dt;
	// Время пересечения интерполируется внутри кадра, поэтому не зависит от FPS.
	auto cross = [&](double mark, double& t) { if (t == 0 && d >= mark) t = clock - (d > last ? (d - mark) / (d - last) * dt : 0); };
	cross(0.3, reaction); cross(18.288, t60); cross(100, t100); cross(201.168, t201); cross(402.336, t402);
	if (t402 > 0) { trapKmh = speed * 3.6; state = State::Finished; }
	last = d;
}

void DriftScorer::Update(double dt, double angle, double speed, bool onRoad, bool crashed)
{
	const double a = std::abs(angle);
	const bool drifting = a > 0.17 && a < 1.6 && speed > 8 && onRoad;
	if (crashed) { current = 0; multiplier = 1; grace = 0; return; }
	if (drifting)
	{
		grace = 1.0;
		current += a * speed * 12 * dt * multiplier;
		multiplier = std::min(5.0, multiplier + 0.35 * dt);
	}
	else if (current > 0)
	{
		grace -= dt;
		if (grace <= 0) { total += current; best = std::max(best, current); current = 0; multiplier = 1; }
	}
}

double TrafficSim::IdmAccel(double v, double desired, double gap, double closing)
{
	constexpr double a = 1.8, b = 2.5, s0 = 3.0, T = 1.4;
	const double want = s0 + std::max(0.0, v * T + v * closing / (2 * std::sqrt(a * b)));
	const double acc = a * (1 - std::pow(v / std::max(0.1, desired), 4) - std::pow(want / std::max(0.5, gap), 2));
	return Clamp(acc, -8.0, a);
}

void TrafficSim::Populate(const RoadNetwork& net, const std::vector<int>& ids, int count, uint32_t seed)
{
	std::mt19937 rng(seed);
	auto uniform = [&] { return rng() / 4294967296.0; };
	agents.clear();
	double total = 0;
	for (int r : ids) total += net.Roads()[r].length;
	if (total <= 0 || count <= 0) return;
	const double spacing = total / count;
	double carry = 0;
	for (int r : ids)
	{
		const Road& road = net.Roads()[r];
		double s = carry;
		for (; s < road.length - 8; s += spacing)
		{
			const int dir = agents.size() % 2 ? 1 : -1;
			const double lateral = dir * road.width * 0.25; // правостороннее движение
			agents.push_back({r, s, lateral, 10, 13 + 9 * uniform(), dir});
		}
		carry = std::max(0.0, s - road.length);
	}
}

void TrafficSim::Update(double dt, const RoadNetwork& net, const std::vector<Obstacle>& obstacles)
{
	std::vector<double> acc(agents.size());
	for (size_t i = 0; i < agents.size(); ++i)
	{
		auto& a = agents[i];
		const Road& road = net.Roads()[a.road];
		double gap = 1e9, closing = 0;
		bool blocked = false;
		auto consider = [&](double s, double v, bool player)
		{
			double d = (s - a.s) * a.dir;
			if (road.closed) { d = std::fmod(d, road.length); if (d < 0) d += road.length; }
			if (d <= 0) return;
			d -= 4.8;
			if (d < gap) { gap = std::max(0.5, d); closing = a.speed - v; blocked = player; }
		};
		for (size_t j = 0; j < agents.size(); ++j)
			if (j != i && agents[j].road == a.road && agents[j].dir == a.dir) consider(agents[j].s, agents[j].speed, false);
		for (const auto& o : obstacles)
			if (o.road == a.road && std::abs(o.lateral - a.lateral) < 2.2) consider(o.s, o.speed * a.dir, true);
		const double bend = std::sqrt(3.0 / std::max(1e-4, std::abs(road.At(a.s + a.dir * a.speed * 1.5).curvature)));
		acc[i] = IdmAccel(a.speed, std::min(a.desired, bend), gap, closing);
		a.honk = blocked && gap < 6 && a.speed < 3;
	}
	for (size_t i = 0; i < agents.size(); ++i)
	{
		auto& a = agents[i];
		const Road& road = net.Roads()[a.road];
		a.speed = std::max(0.0, a.speed + acc[i] * dt);
		a.s += a.dir * a.speed * dt;
		if (road.closed) a.s = std::fmod(a.s + road.length, road.length);
		else if (a.s < 1 || a.s > road.length - 1) // разворот в конце тупиковой дороги
		{
			a.s = Clamp(a.s, 1, road.length - 1);
			a.dir = -a.dir; a.lateral = -a.lateral; a.speed = 0;
		}
	}
}
}
