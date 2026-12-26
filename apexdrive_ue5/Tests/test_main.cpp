// Тесты ядра ApexCore без движка. Твёрдое тело интегрируется здесь; в игре это делает Chaos.
#include "ui/MockHost.h"
#include "CarRig.h"
#include "CarState.h"
#include "EngineSound.h"
#include "GraphicsProfiles.h"
#include "Racing.h"
#include "Scenery.h"
#include "Surface.h"
#include <cstdio>
#include <functional>
#include <map>
#include <set>

using namespace apex;

static int failures = 0, checks = 0;
#define EXPECT(cond, ...) do { ++checks; if (!(cond)) { ++failures; std::printf("  FAIL %s:%d  %s  ", __FILE__, __LINE__, #cond); std::printf(__VA_ARGS__); std::printf("\n"); } } while (0)

struct Rig // машина + интегратор
{
	VehicleSim sim;
	Vec3 pos, vel, ang; // мировые; ang — в локальных осях
	Vec3 X{1, 0, 0}, Y{0, 1, 0}, Z{0, 0, 1};
	std::function<double(double, double)> height = [](double, double) { return 0.0; };
	std::function<double(double, double)> grip = [](double, double) { return 1.0; };
	SimOutput last;
	explicit Rig(const CarSpec& c, Tuning t = {}) : sim(c, t) { pos.z = sim.RestRideHeight(); }
	Vec3 ToWorld(const Vec3& l) const { return X * l.x + Y * l.y + Z * l.z; }
	Vec3 ToLocal(const Vec3& w) const { return {Dot(w, X), Dot(w, Y), Dot(w, Z)}; }
	double Heading() const { return std::atan2(X.y, X.x); }
	void Place(double x, double y, double heading)
	{
		pos = {x, y, height(x, y) + sim.RestRideHeight()};
		X = {std::cos(heading), std::sin(heading), 0}; Y = {-std::sin(heading), std::cos(heading), 0}; Z = {0, 0, 1};
	}
	void Step(double dt, const DriverInput& in)
	{
		std::array<WheelContact, 4> c;
		for (int i = 0; i < 4; ++i)
		{
			const Vec3 m = pos + ToWorld(sim.WheelMount(i));
			const double h = height(m.x, m.y);
			Vec3 n{h - height(m.x + 1, m.y), h - height(m.x, m.y + 1), 1};
			n = n * (1 / Length(n));
			c[i].distance = (m.z - h) / std::max(0.3, Z.z);
			c[i].hit = c[i].distance < sim.RayLength();
			c[i].normal = ToLocal(n);
			c[i].surfaceGrip = grip(m.x, m.y);
		}
		last = sim.Step(dt, in, {ToLocal(vel), ang, ToLocal({0, 0, 1})}, c);
		vel += (ToWorld(last.force) * (1 / sim.car.mass) + Vec3{0, 0, -kGravity}) * dt;
		pos += vel * dt;
		const double m = sim.car.mass, L = sim.car.length, W = sim.car.width, H = sim.car.height;
		ang += Vec3{last.torque.x / (m * (W * W + H * H) / 12), last.torque.y / (m * (L * L + H * H) / 12), last.torque.z / (m * (L * L + W * W) / 12)} * dt;
		const Vec3 w = ToWorld(ang);
		X += Cross(w, X) * dt; X = X * (1 / Length(X));
		Y += Cross(w, Y) * dt; Y = Y - X * Dot(X, Y); Y = Y * (1 / Length(Y));
		Z = Cross(X, Y);
	}
	double Speed() const { return Dot(vel, X); }
};

static double ZeroToHundred(const CarSpec& c, double fps, Tuning t = {})
{
	Rig r(c, t);
	DriverInput in; in.throttle = 1;
	for (double s = 0; s < 40; s += 1 / fps) { r.Step(1 / fps, in); if (r.Speed() >= 100 / 3.6) return s; }
	return 99;
}

static void TestTire()
{
	EXPECT(std::abs(TireCurve(1) - 1) < 1e-9, "%f", TireCurve(1));
	for (double r = 0; r < 8; r += .1) EXPECT(TireCurve(r) <= 1 + 1e-9 && TireCurve(r) >= 0, "%f", r);
}

static void TestLongitudinal()
{
	struct Ref { const char* id; double t100, vmax, t200 = 0, tol = .15; };
	const Ref refs[] = {{"m4", 3.9, 290}, {"rs7", 3.6, 305}, {"amggt", 3.7, 317}, {"gtr", 3.0, 315}, {"p911", 3.7, 308}, {"huracan", 2.9, 325}, {"supra", 4.3, 270}, {"m5f90", 3.3, 305, 10.8, .06}, {"rs6c8", 3.6, 305, 12.0, .06}, {"e63s", 3.4, 300, 0, .06},
		{"m3e46", 5.2, 250, 0, .06}, {"m3e92", 4.6, 250, 0, .06}, {"m3g80", 3.5, 290, 0, .06}, {"m4g82", 3.5, 290, 0, .06}, {"m5e60", 4.7, 250, 0, .06}, {"m5g90", 3.5, 305, 10.9, .06}, {"m8f92", 3.2, 305, 0, .06}, {"m2g87", 4.1, 250, 0, .06}, {"x5m", 3.8, 290, 0, .06},
		{"rs3", 3.8, 290, 0, .06}, {"rs4b9", 4.1, 280, 0, .06}, {"rs5f5", 3.9, 280, 0, .06}, {"rs7c8", 3.6, 305, 12.0, .06}, {"r8v10", 3.2, 330, 9.9, .06}, {"r8gt", 3.6, 320, 0, .06}, {"rsq8", 3.8, 305, 13.7, .06}, {"ttrs", 3.7, 280, 0, .06}, {"rsetron", 3.3, 250, 0, .06},
		{"c63s", 4.0, 290, 0, .06}, {"gtbs", 3.2, 325, 9.0, .06}, {"gt63s", 3.2, 315, 0, .06}, {"amgone", 2.9, 352, 7.0, .06}, {"s223", 4.4, 250, 0, .06}, {"g63", 4.5, 220, 0, .06}, {"sls", 3.8, 317, 0, .06}, {"sl63", 3.6, 315, 0, .06}, {"cls63", 3.6, 300, 0, .06}};
	std::printf("  %-10s %8s %8s %8s %8s %8s\n", "car", "0-100", "ref", "vmax", "ref", "100-0,m");
	for (const auto& c : Catalog())
	{
		const double t = ZeroToHundred(c, 120);
		Rig r(c); DriverInput in; in.throttle = 1;
		for (int i = 0; i < 120 * 120; ++i) r.Step(1 / 120.0, in);
		const double v = r.Speed() * 3.6;
		Rig b(c); b.vel.x = 100 / 3.6;
		for (auto& w : b.sim.wheels) w.omega = b.vel.x / c.wheelRadius;
		DriverInput br; br.brake = 1;
		for (int i = 0; i < 120 * 10 && b.Speed() > .1; ++i) b.Step(1 / 120.0, br);
		const Ref* ref = nullptr;
		for (const auto& q : refs) if (c.id == q.id) ref = &q;
		std::printf("  %-10s %8.2f %8.2f %8.0f %8.0f %8.1f\n", c.id.c_str(), t, ref ? ref->t100 : 0, v, ref ? ref->vmax : 0, b.pos.x);
		if (ref && ref->t200 > 0)
		{
			Rig q(c); double s = 0;
			for (; s < 60 && q.Speed() < 200 / 3.6; s += 1 / 120.0) q.Step(1 / 120.0, in);
			std::printf("  %-10s 0-200 %.2f, завод %.1f\n", c.id.c_str(), s, ref->t200);
			EXPECT(std::abs(s / ref->t200 - 1) < .08, "%s 0-200 %.2f", c.id.c_str(), s);
		}
		if (ref)
		{
			EXPECT(std::abs(t / ref->t100 - 1) < ref->tol, "%s 0-100 %.2f", c.id.c_str(), t);
			EXPECT(std::abs(v / ref->vmax - 1) < .08, "%s vmax %.0f", c.id.c_str(), v);
		}
		EXPECT(b.pos.x > 28 && b.pos.x < 46, "%s brake %.1f", c.id.c_str(), b.pos.x);
	}
}

static void TestFrameRateIndependence()
{
	const CarSpec& c = *FindCar("m4");
	const double ref = ZeroToHundred(c, 240);
	for (double fps : {30., 45., 60., 144., 500.})
	{
		const double t = ZeroToHundred(c, fps);
		std::printf("  %4.0f fps: 0-100 %.2f\n", fps, t);
		EXPECT(std::abs(t / ref - 1) < .04, "fps %f", fps);
	}
}

static void TestStandstillAndSlope()
{
	for (double fps : {30., 60., 240.})
		for (const auto& c : Catalog())
		{
			Rig r(c); DriverInput in; in.handbrake = 1;
			for (int i = 0; i < fps * 5; ++i) r.Step(1 / fps, in);
			EXPECT(Length(r.vel) < .02 && std::abs(r.pos.z - c.cgHeight) < .02, "%s fps %.0f v=%f z=%f", c.id.c_str(), fps, Length(r.vel), r.pos.z);
		}
}

static void TestCornering()
{
	std::printf("  %-10s %8s %8s\n", "car", "max g", "R=60m");
	for (const auto& c : Catalog())
	{
		Rig r(c); double best = 0;
		r.vel.x = 15;
		// Держим радиус 60 м, медленно наращивая скорость до срыва.
		for (int i = 0; i < 120 * 60; ++i)
		{
			const double v = r.Speed(), target = 12 + i / 120.0 * .4;
			const double ry = r.pos.y - 60, rad = Length2D(r.pos.x, ry);
			const double heading = std::atan2(ry, r.pos.x) + kPi / 2;
			DriverInput in;
			in.steer = Clamp((.045 * (rad - 60) + 1.6 * WrapAngle(heading - r.Heading()) + 1.3 * c.wheelbase / 60) / c.maxSteer, -1, 1);
			in.throttle = Clamp((target - v) * .5, 0, 1);
			r.Step(1 / 120.0, in);
			if (std::abs(rad - 60) < 3 && std::abs(WrapAngle(heading - r.Heading())) < .35) best = std::max(best, v * v / rad / kGravity);
		}
		std::printf("  %-10s %8.2f\n", c.id.c_str(), best);
		EXPECT(best > .8 * c.grip && best < 1.35 * c.grip, "%s %.2f", c.id.c_str(), best);
		EXPECT(r.Z.z > .9, "%s rolled over", c.id.c_str());
	}
}

static void TestSteerSignAndFfb()
{
	Rig r(*FindCar("m4")); r.vel.x = 20;
	DriverInput in; in.steer = .15; in.throttle = .2;
	for (int i = 0; i < 120; ++i) r.Step(1 / 120.0, in);
	EXPECT(r.pos.y > 1 && r.ang.z > .02, "руль вправо должен вести вправо: y=%f", r.pos.y);
	EXPECT(r.last.wheelTorque < -.05, "FFB должен возвращать руль: %f", r.last.wheelTorque);
}

static void TestManualClutch()
{
	Rig r(*FindCar("m4")); r.sim.assists = {false, true, true, false};
	DriverInput in; in.throttle = 0; in.clutch = 0;
	for (int i = 0; i < 120 * 3; ++i) { in.brake = 1; r.Step(1 / 120.0, in); }
	EXPECT(r.sim.stalled, "сцепление отпущено на тормозе — двигатель глохнет, rpm %f", r.sim.Rpm());
	in.clutch = 1; in.brake = 0; r.Step(1 / 120.0, in);
	EXPECT(!r.sim.stalled, "выжал сцепление — запуск");
	in.throttle = .5;
	for (int i = 0; i < 240; ++i) { in.clutch = std::max(0.0, 1 - i / 200.0); r.Step(1 / 120.0, in); }
	EXPECT(!r.sim.stalled && r.Speed() > 3, "плавный старт v=%f", r.Speed());
	in.shiftUp = true; r.Step(1 / 120.0, in); in.shiftUp = false;
	for (int i = 0; i < 60; ++i) r.Step(1 / 120.0, in);
	EXPECT(r.sim.gear == 2, "gear %d", r.sim.gear);
	for (int k = 0; k < 5; ++k) { in.shiftDown = true; r.Step(1 / 120.0, in); in.shiftDown = false; for (int i = 0; i < 60; ++i) r.Step(1 / 120.0, in); }
	EXPECT(r.sim.gear == -1, "gear %d", r.sim.gear);
}

static void TestReverse()
{
	Rig r(*FindCar("vulpe")); DriverInput in; in.reverse = true; in.throttle = .7;
	for (int i = 0; i < 360; ++i) r.Step(1 / 120.0, in);
	EXPECT(r.Speed() < -3, "v=%f", r.Speed());
}

static void TestHandbrakeDrift()
{
	Rig r(*FindCar("m4")); r.vel.x = 22; for (auto& w : r.sim.wheels) w.omega = 22 / .34;
	double maxAngle = 0;
	for (int i = 0; i < 120 * 2; ++i)
	{
		DriverInput in; in.steer = .7; in.handbrake = i < 90;
		r.Step(1 / 120.0, in);
		const Vec3 l = r.ToLocal(r.vel);
		if (Length(r.vel) > 5) maxAngle = std::max(maxAngle, std::abs(std::atan2(l.y, l.x)));
	}
	EXPECT(maxAngle > .3, "угол %f", maxAngle);
}

static void TestTuning()
{
	const CarSpec& c = *FindCar("supra");
	Tuning t; t.engine = t.tires = t.weight = t.gearbox = 3;
	const double a = ZeroToHundred(c, 120), b = ZeroToHundred(c, 120, t);
	std::printf("  Supra 0-100: сток %.2f, тюнинг %.2f\n", a, b);
	EXPECT(b < a * .92, "%f %f", a, b);
}

static void TestRoads()
{
	RoadNetwork net;
	EXPECT(net.Roads().size() == 9, "%zu", net.Roads().size());
	for (const auto& r : net.Roads())
	{
		double maxK = 0, maxGrade = 0;
		const int n = static_cast<int>(r.samples.size());
		for (int i = 0; i < n; ++i)
		{
			maxK = std::max(maxK, std::abs(r.samples[i].curvature));
			if (i) maxGrade = std::max(maxGrade, std::abs(r.samples[i].z - r.samples[i - 1].z) / r.step);
			EXPECT(std::abs(r.samples[i].x) < RoadNetwork::kHalfSize - 60 && std::abs(r.samples[i].y) < RoadNetwork::kHalfSize - 60, "%s", r.id.c_str());
			const auto h = net.Nearest(r.samples[i].x, r.samples[i].y, net.Find(r.id));
			EXPECT(h.road >= 0 && h.distance < .3, "%s %d %f", r.id.c_str(), i, h.distance);
			EXPECT(std::abs(net.TerrainHeight(r.samples[i].x, r.samples[i].y) - r.samples[i].z) < 1e-6, "%s", r.id.c_str());
		}
		std::printf("  %-8s %6.0f м  мин. радиус %4.0f м  уклон до %4.1f%%\n", r.id.c_str(), r.length, 1 / std::max(1e-6, maxK), maxGrade * 100);
		EXPECT(1 / std::max(1e-6, maxK) > r.width * .5 + 1, "%s: полотно самопересекается", r.id.c_str());
		EXPECT(maxGrade < .15, "%s", r.id.c_str());
	}
	EXPECT(net.Nearest(2000, 2000).road == -1, "далеко от дорог");
	const auto& c = net.Roads()[net.Find("circuit")];
	const auto h = net.Nearest(c.samples[100].x - 3 * std::sin(c.samples[100].heading), c.samples[100].y + 3 * std::cos(c.samples[100].heading), net.Find("circuit"));
	EXPECT(std::abs(h.lateral - 3) < .2, "%f", h.lateral);
	// Все дороги связаны в одну сеть.
	std::set<int> seen{0};
	for (bool grew = true; grew;)
	{
		grew = false;
		for (int i = 0; i < 9; ++i) if (!seen.count(i))
			for (int j : std::set<int>(seen))
				for (const auto& p : net.Roads()[i].samples)
				{
					const auto q = net.Nearest(p.x, p.y, j);
					if (q.road >= 0 && q.distance < net.Roads()[j].width * .5 + net.Roads()[i].width * .5) { seen.insert(i); grew = true; break; }
				}
	}
	EXPECT(seen.size() == 9, "связано %zu из 9", seen.size());
}

static double AiRun(const RoadNetwork& net, const char* road, const char* car, double fps, double skill, double wet, double* offroad)
{
	const int ri = net.Find(road);
	const Road& r = net.Roads()[ri];
	const CarSpec& c = *FindCar(car);
	const double wetG = Lerp(1, .7, wet);
	const auto line = BuildRacingLine(r, c.grip * .92 * wetG, 6, 8.0 * wetG, 80);
	Rig rig(c);
	rig.height = [&](double x, double y) { return net.TerrainHeight(x, y); };
	rig.grip = [&](double x, double y) { return net.GripAt(x, y, wet); };
	const auto st = r.At(1);
	rig.Place(st.x, st.y, st.heading);
	RaceTracker race; race.Setup(r.length, r.closed, 1, 1, 0);
	AIDriver ai; ai.skill = skill;
	double off = 0;
	int tick = 0;
	SimOutput o;
	for (double t = 0; t < 600; t += 1 / fps, ++tick)
	{
		const auto where = net.Nearest(rig.pos.x, rig.pos.y, ri);
		if (where.road < 0) { std::printf("  %s: ИИ улетел с трассы, t=%.1f\n", road, t); return 1e9; }
		race.Update(1 / fps);
		race.Report(0, where.s, rig.Speed());
		if (race.racers[0].finished) break;
		if (where.distance > r.width * .5) off += 1 / fps;
		const auto in = ai.Drive(1 / fps, r, line, where, {rig.pos.x, rig.pos.y, rig.Heading(), rig.Speed(), rig.Speed() > 4 ? std::atan2(rig.ToLocal(rig.vel).y, rig.Speed()) : 0}, rig.sim, {}, 1);
		rig.Step(1 / fps, in);
	}
	if (offroad) *offroad = off;
	std::printf("  %-8s %-8s %3.0f fps skill %.2f wet %.1f: %6.1f с (оценка линии %.1f), вне асфальта %.1f с\n", road, car, fps, skill, wet, race.racers[0].finished ? race.racers[0].time : -1, line.estimatedTime, off);
	return race.racers[0].finished ? race.racers[0].time : 1e9;
}

static void TestAI()
{
	RoadNetwork net;
	double off = 0;
	for (const auto& c : Catalog())
	{
		const double t = AiRun(net, "circuit", c.id.c_str(), 60, .95, 0, &off);
		EXPECT(t < 300 && off < 2, "%s %f %f", c.id.c_str(), t, off);
	}
	const double exp = AiRun(net, "circuit", "m4", 60, 1.0, 0, &off), nov = AiRun(net, "circuit", "m4", 60, .8, 0, &off);
	EXPECT(exp < nov, "эксперт быстрее новичка");
	for (const char* road : {"ring", "city", "touge", "drag"}) { const double t = AiRun(net, road, "gtr", 60, .95, 0, &off); EXPECT(t < 400 && off < 2, "%s", road); }
	EXPECT(AiRun(net, "circuit", "gtr", 60, .95, 1, &off) < 400 && off < 3, "дождь");
	EXPECT(AiRun(net, "circuit", "gtr", 30, .95, 0, &off) < 300 && off < 3, "30 fps");
}

static void TestPack()
{
	// Решётка из 6 машин: все финишируют, наезды друг на друга — редкость (столкновений в стенде нет, считаем перекрытия).
	RoadNetwork net; const int ri = net.Find("circuit"); const Road& r = net.Roads()[ri];
	const char* ids[] = {"vulpe", "supra", "m4", "gtr", "p911", "huracan"}; // медленные впереди: вынуждены обгонять
	std::vector<Rig> cars; std::vector<RacingLine> lines; std::vector<AIDriver> ai(6);
	std::vector<double> offsets;
	RaceTracker race; race.Setup(r.length, true, 1, 6, 1);
	for (int i = 0; i < 6; ++i)
	{
		const CarSpec& c = *FindCar(ids[i]);
		lines.push_back(BuildRacingLine(r, c.grip * .92, Clamp(c.powerW / c.mass / 40, 2.5, 8), 8, 80, offsets.empty() ? nullptr : &offsets));
		if (offsets.empty()) offsets = lines[0].offset;
		cars.emplace_back(c); ai[i].skill = .92;
		cars[i].height = [&](double x, double y) { return net.TerrainHeight(x, y); };
		cars[i].grip = [&](double x, double y) { return net.GripAt(x, y, 0); };
		const double s = r.length - 8 - i * 8, lat = i % 2 ? 2.9 : -2.9; const auto p = r.At(s);
		cars[i].Place(p.x - std::sin(p.heading) * lat, p.y + std::cos(p.heading) * lat, p.heading);
	}
	double overlap = 0; const double dt = 1 / 60.;
	for (int k = 0; k < 60 * 200 && race.state != RaceState::Finished; ++k)
	{
		race.Update(dt);
		std::vector<Pose> poses;
		for (auto& c : cars) poses.push_back({c.pos.x, c.pos.y, c.Heading(), c.Speed(), c.Speed() > 4 ? std::atan2(c.ToLocal(c.vel).y, c.Speed()) : 0});
		for (int i = 0; i < 6; ++i)
		{
			const auto where = net.Nearest(poses[i].x, poses[i].y, ri);
			if (where.road < 0) { EXPECT(false, "%s улетел", ids[i]); return; }
			race.Report(i, where.s, poses[i].speed);
			std::vector<Pose> others;
			for (int j = 0; j < 6; ++j) if (j != i) others.push_back(poses[j]);
			DriverInput in; in.handbrake = 1;
			if (race.state != RaceState::Countdown) in = ai[i].Drive(dt, r, lines[i], where, poses[i], cars[i].sim, others, 1);
			cars[i].Step(dt, in);
			for (const auto& o : others)
			{
				const Vec3 l = cars[i].ToLocal({o.x - poses[i].x, o.y - poses[i].y, 0});
				if (std::abs(l.x) < 4.4 && std::abs(l.y) < 1.8) overlap += dt / 2;
			}
		}
	}
	for (int i = 0; i < 6; ++i) std::printf("  %-8s старт %d -> финиш %d, %.1f с\n", ids[i], i + 1, race.Position(i), race.racers[i].time);
	std::printf("  суммарное время контакта: %.1f с\n", overlap);
	EXPECT(race.state == RaceState::Finished, "не все доехали");
	EXPECT(race.Position(0) > 3, "быстрые машины должны обгонять медленные");
	EXPECT(overlap < 4, "%f", overlap);
}

static void TestRacingLine()
{
	RoadNetwork net;
	const Road& r = net.Roads()[net.Find("circuit")];
	Road narrow = r; narrow.width = 3.8; // линия вынуждена идти по центру
	const double opt = BuildRacingLine(r, 1, 6, 8, 80).estimatedTime, mid = BuildRacingLine(narrow, 1, 6, 8, 80).estimatedTime;
	const auto a = BuildRacingLine(r, 1, 6, 8, 80), b = BuildRacingLine(r, 1, 6, 8, 80, &a.offset);
	EXPECT(std::abs(a.estimatedTime - b.estimatedTime) < 1e-9, "кэш траектории");
	std::printf("  по центру %.1f с, гоночная линия %.1f с\n", mid, opt);
	EXPECT(opt < mid * .97, "%f %f", opt, mid);
}

static void TestRace()
{
	RaceTracker t; t.Setup(1000, true, 2, 2, 1);
	t.Report(0, 990, 0); t.Report(1, 980, 0);
	for (int i = 0; i < 11; ++i) t.Update(.1);
	EXPECT(t.state == RaceState::Running, "старт");
	t.Report(0, 995, 10);
	t.Report(0, 700, 10); // срез назад через линию не даёт круг
	EXPECT(t.racers[0].laps == 0, "laps");
	double s1 = 980;
	for (int i = 0; i < 205; ++i) { t.Update(.1); s1 += 10; t.Report(1, std::fmod(s1, 1000), 100); }
	EXPECT(t.racers[1].finished && t.Position(1) == 1 && t.Position(0) == 2, "laps %d prog %f", t.racers[1].laps, t.racers[1].progress);
	double s0 = 995;
	for (int i = 0; i < 20; ++i) { s0 += 10; t.Report(0, std::fmod(s0, 1000), 100); }
	const double before = t.racers[0].progress;
	t.Report(0, 600, 100); t.Report(0, 610, 100);
	EXPECT(t.racers[0].progress == before, "срез не засчитан");
	RaceTracker p; p.Setup(500, false, 5, 1, 0); p.Update(.1);
	for (double s = 1; s <= 505; s += 5) { p.Update(.1); p.Report(0, std::min(s, 500.0), 50); }
	EXPECT(p.racers[0].finished, "спринт финиширует, %f", p.racers[0].progress);
}

static void TestDrag()
{
	double res[2]; int k = 0;
	for (double fps : {30., 240.})
	{
		Rig r(*FindCar("gtr")); DragTimer d; DriverInput in;
		for (int i = 0; i < fps * 60 && d.state != DragTimer::State::Finished; ++i)
		{
			in.throttle = d.green <= 0 ? 1 : 0; in.handbrake = d.green <= 0 ? 0 : 1;
			r.Step(1 / fps, in); d.Update(1 / fps, r.pos.x, r.Speed());
		}
		res[k++] = d.t402;
		std::printf("  GT-R %3.0f fps: 60ft %.2f  201 м %.2f  402 м %.2f с @ %.0f км/ч\n", fps, d.t60, d.t201, d.t402, d.trapKmh);
	}
	EXPECT(res[0] > 9.5 && res[0] < 12.5 && std::abs(res[0] - res[1]) < .15, "%f %f", res[0], res[1]);
	DragTimer f; f.Update(.1, 1, 5);
	EXPECT(f.state == DragTimer::State::FalseStart, "фальстарт");
}

static void TestDrift()
{
	DriftScorer d;
	for (int i = 0; i < 120; ++i) d.Update(1 / 60., .5, 20, true, false);
	EXPECT(d.current > 100 && d.total == 0, "%f", d.current);
	for (int i = 0; i < 90; ++i) d.Update(1 / 60., 0, 20, true, false);
	EXPECT(d.total > 100 && d.current == 0, "%f", d.total);
	const double t = d.total;
	d.Update(1, .5, 20, true, false); d.Update(.1, .5, 20, true, true);
	for (int i = 0; i < 90; ++i) d.Update(1 / 60., 0, 20, true, false);
	EXPECT(d.total == t, "авария сжигает очки");
}

static void TestTraffic()
{
	RoadNetwork net; TrafficSim t;
	const int ring = net.Find("ring"), city = net.Find("city"), link = net.Find("link_c");
	t.Populate(net, {ring, city, link}, 60, 7);
	EXPECT(t.agents.size() >= 55 && t.agents.size() <= 61, "%zu", t.agents.size());
	const auto& road = net.Roads()[city];
	const TrafficSim::Obstacle parked{city, road.length / 2, 3.5, 0};
	double minGap = 1e9, avg = 0;
	for (int i = 0; i < 30 * 300; ++i)
	{
		t.Update(1 / 30., net, {parked});
		if (i < 90) continue;
		for (size_t a = 0; a < t.agents.size(); ++a)
		{
			for (size_t b = 0; b < a; ++b)
			{
				const auto &p = t.agents[a], &q = t.agents[b];
				if (p.road != q.road || p.dir != q.dir || net.Roads()[p.road].closed == false) continue;
				double d = std::abs(p.s - q.s); d = std::min(d, net.Roads()[p.road].length - d);
				minGap = std::min(minGap, d);
			}
			const auto& p = t.agents[a];
			if (p.road == city && std::abs(p.lateral - parked.lateral) < 2) minGap = std::min(minGap, std::abs(p.s - parked.s));
		}
	}
	for (auto& a : t.agents) if (a.road == ring) avg = std::max(avg, a.speed);
	std::printf("  %zu машин, 5 минут: мин. дистанция центров %.1f м, макс. скорость на кольце %.0f км/ч\n", t.agents.size(), minGap, avg * 3.6);
	EXPECT(minGap > 4.8, "столкновение: %f", minGap);
	EXPECT(avg > 10, "%f", avg);
}

static void TestBodyAndDamage()
{
	for (const auto& c : Catalog())
	{
		const BodyMesh m = BuildBody(c);
		std::map<std::pair<int, int>, int> edges;
		for (size_t i = 0; i < m.triangles.size(); i += 3)
			for (int k = 0; k < 3; ++k) { const int a = m.triangles[i + k], b = m.triangles[i + (k + 1) % 3]; ++edges[{a, b}]; EXPECT(a >= 0 && a < (int)m.vertices.size(), "idx"); }
		int open = 0;
		for (const auto& [e, n] : edges) if (n != 1 || edges.find({e.second, e.first}) == edges.end()) ++open;
		EXPECT(open == 0, "%s: %d незамкнутых рёбер", c.id.c_str(), open);
		Vec3 lo{9, 9, 9}, hi{-9, -9, -9}; double outward = 0;
		for (size_t i = 0; i < m.vertices.size(); ++i)
		{
			const Vec3 v = m.vertices[i];
			lo = {std::min(lo.x, v.x), std::min(lo.y, v.y), std::min(lo.z, v.z)}; hi = {std::max(hi.x, v.x), std::max(hi.y, v.y), std::max(hi.z, v.z)};
			outward += Dot(m.normals[i], v) > 0;
		}
		EXPECT(outward > m.vertices.size() * .9, "%s: нормали внутрь (%f)", c.id.c_str(), outward / m.vertices.size());
		EXPECT(std::abs(hi.x - lo.x - c.length) < .01 && std::abs(hi.y - lo.y - c.width) < .06 && std::abs(hi.z + c.cgHeight - c.height) < .02, "%s габариты", c.id.c_str());
	}
	const BodyMesh clean = BuildBody(*FindCar("m4")); BodyMesh m = clean; DamageModel d;
	EXPECT(d.Impact(m, clean, {2.3, 0, 0}, {-1, 0, 0}, 1) == 0, "касание не мнёт");
	EXPECT(d.Impact(m, clean, {2.3, 0, 0}, {-1, 0, 0}, 12) > 10, "удар мнёт");
	for (int i = 0; i < 200; ++i) d.Impact(m, clean, {2.3, 0, 0}, {-1, 0, 0}, 20);
	double worst = 0;
	for (size_t i = 0; i < m.vertices.size(); ++i) worst = std::max(worst, Length(m.vertices[i] - clean.vertices[i]));
	EXPECT(worst <= DamageModel::kMaxDent + 1e-9 && d.EnginePower() >= .5, "%f", worst);
}

static void TestReplayAndBench()
{
	ReplayTrack r; r.keepSeconds = 10;
	for (int i = 0; i < 60 * 30; ++i) r.Record({i / 60., {i / 60. * 10, 0, 0}, {0, 0, 0, 1}, 0, 0, 0});
	EXPECT(r.End() - r.Start() <= 10.01 && r.Count() < 310, "%zu", r.Count());
	ReplayFrame f; EXPECT(r.Sample(25.0167, f) && std::abs(f.pos.x - 250.167) < .01, "%f", f.pos.x);
	std::vector<double> ms(990, 10); ms.insert(ms.end(), 10, 50);
	const auto b = Summarize(ms);
	EXPECT(std::abs(b.low1 - 20) < 1e-6 && b.maxMs == 50 && std::abs(b.avgFps - 1000 / 10.4) < 1e-6, "%f", b.low1);
	EXPECT(Summarize({}).frames == 0, "пусто");
}

static void TestLake()
{
	RoadNetwork net; const double L = net.LakeLevel();
	EXPECT(net.WaterDepth(net.kLakeX, net.kLakeY, net.TerrainHeight(net.kLakeX, net.kLakeY)) > 5, "глубина в центре");
	double maxStep = 0;
	for (int a = 0; a < 360; a += 3)
	{
		const double c = std::cos(a * kPi / 180), s = std::sin(a * kPi / 180); double prev = net.TerrainHeight(net.kLakeX, net.kLakeY);
		for (double r = 1; r < 400; r += 1)
		{
			const double h = net.TerrainHeight(net.kLakeX + c * r, net.kLakeY + s * r);
			maxStep = std::max(maxStep, std::abs(h - prev)); prev = h;
			if (r > 216 && r < 224) EXPECT(h > L, "вода видна за берегом: угол %d", a);
			EXPECT(net.Nearest(net.kLakeX + c * r, net.kLakeY + s * r).road < 0, "дорога у озера");
		}
	}
	EXPECT(maxStep < 1, "обрыв %f м на метр", maxStep);
	EXPECT(net.WaterDepth(0, 0, -100) == 0, "вне озера сухо");
}

static void TestGrass()
{
	RoadNetwork net; GrassField g;
	const auto tile = GrassField::TileOf(400, -300); const double ox = tile.x * 16.0, oy = tile.y * 16.0;
	const SurfaceMesh a = g.BuildTile(net, tile, 1, 0);
	EXPECT(a.vertices.size() > 3000 && a.vertices.size() < 7000, "%zu", a.vertices.size());
	for (double x = 0; x < 16; x += .1) g.Press(ox + x, oy + 8, 0, 10);
	const auto dirty = g.TakeDirty();
	EXPECT(dirty.size() >= 1 && dirty[0] == tile && g.TakeDirty().empty(), "%zu", dirty.size());
	const SurfaceMesh b = g.BuildTile(net, tile, 1, 10);
	EXPECT(a.vertices.size() == b.vertices.size() && a.triangles == b.triangles, "топология обязана совпадать");
	int bent = 0; double low = 0, high = 0;
	for (size_t i = 2; i < a.vertices.size(); i += 3)
	{
		const double root = net.TerrainHeight(a.vertices[i - 1].x, a.vertices[i - 1].y);
		if (Length(a.vertices[i] - b.vertices[i]) > .05) { ++bent; low = std::max(low, b.vertices[i].z - root); EXPECT(b.vertices[i].x > b.vertices[i - 1].x, "ложится по ходу"); }
		else high = std::max(high, b.vertices[i].z - root);
	}
	EXPECT(bent > 20 && bent < (int)a.vertices.size() / 3 / 4 && low < high * .5, "примято %d, высота %f / %f", bent, low, high);
	EXPECT(g.Pressed(ox + 5, oy + 8, 10) == 1 && g.Pressed(ox + 5, oy + 8, 10 + GrassField::kRecovery) == 0 && g.Pressed(ox + 5, oy + 2, 10) == 0, "восстановление");
	g.Forget(10 + GrassField::kRecovery + 1); EXPECT(g.Marks() == 0, "память");
	for (const char* id : {"circuit", "ring"}) // на асфальте не растёт
	{
		const auto& p = net.Roads()[net.Find(id)].samples[200]; const SurfaceMesh r = g.BuildTile(net, GrassField::TileOf(p.x, p.y), 1, 0);
		for (size_t i = 0; i < r.vertices.size(); i += 3) { const auto h = net.Nearest(r.vertices[i].x, r.vertices[i].y); EXPECT(h.road < 0 || h.distance > net.Roads()[h.road].width * .5, "трава на дороге"); }
	}
	EXPECT(g.BuildTile(net, GrassField::TileOf(net.kLakeX, net.kLakeY), 1, 0).vertices.empty(), "трава под водой");
	EXPECT(g.BuildTile(net, tile, .3, 0).vertices.size() < a.vertices.size() / 2, "плотность");
}

static void TestSkid()
{
	SkidMarks s;
	for (int i = 0; i < 100; ++i) s.Add(0, {i * .3, 0, 0}, {0, 0, 1}, .25, 1);
	size_t quads = 0; for (const auto& c : s.chunks) quads += c.mesh.triangles.size() / 6;
	EXPECT(quads == 99 && s.chunks.size() == 3, "%zu %zu", quads, s.chunks.size());
	for (const auto& c : s.chunks) for (size_t i = 0; i < c.mesh.triangles.size(); i += 3)
	{
		const auto &a = c.mesh.vertices[c.mesh.triangles[i]], &b = c.mesh.vertices[c.mesh.triangles[i + 1]], &d = c.mesh.vertices[c.mesh.triangles[i + 2]];
		EXPECT(Cross(d - a, b - a).z > 0, "лицом вверх");
	}
	s.Add(0, {30, 0, 0}, {0, 0, 1}, .25, 0); s.Add(0, {40, 0, 0}, {0, 0, 1}, .25, 1); s.Add(0, {90, 0, 0}, {0, 0, 1}, .25, 1);
	size_t after = 0; for (const auto& c : s.chunks) after += c.mesh.triangles.size() / 6;
	EXPECT(after == quads, "разрыв и телепорт не рисуют полосу");
	for (int i = 0; i < 40000; ++i) s.Add(i % 4, {i * .1, double(i % 4), 0}, {0, 0, 1}, .25, 1);
	EXPECT((int)s.chunks.size() <= SkidMarks::kMaxChunks, "%zu", s.chunks.size());
}

static void TestRain()
{
	const Vec3 cam{500, -200, 30};
	EXPECT(BuildRain(5, cam, {}, 0, 800).vertices.empty(), "ясно");
	for (const Vec3& v : {Vec3{}, Vec3{80, 0, 0}})
	{
		const SurfaceMesh m = BuildRain(1000.5, cam, v, 1, 800);
		EXPECT(m.vertices.size() > 3000 && m.vertices.size() <= 3200, "%zu", m.vertices.size());
		double far = 0, len = 0;
		for (size_t i = 0; i < m.vertices.size(); i += 4) { far = std::max(far, Length(m.vertices[i] - cam)); len = std::max(len, Length(m.vertices[i + 2] - m.vertices[i])); EXPECT(std::isfinite(m.vertices[i].z), "nan"); }
		EXPECT(far < 13 && len <= 1.21 && len > (v.x > 0 ? .9 : .15), "%f %f", far, len);
	}
}

static void TestProfile()
{
	Profile p;
	EXPECT(!BuyCar(p, "huracan") && !BuyCar(p, "vulpe") && !BuyCar(p, "нет"), "покупка");
	EXPECT(BuyCar(p, "falcon") && p.money == 3000, "%d", p.money);
	EXPECT(Upgrade(p, &Tuning::engine) && p.money == 1500 && !Upgrade(p, &Tuning::engine), "%d", p.money);
	EXPECT(FitWheels(p, "") == false && FitWheels(p, "vulpe") == true && !FitWheels(p, "falcon"), "чужих дисков без модели нет");
	EXPECT(!FitWheels(p, "m5f90") && (p.money = 3000) && FitWheels(p, "m5f90") && p.money == 500 && p.cars["vulpe"].wheels == "m5f90", "%d", p.money);
	EXPECT(FitWheels(p, "") && p.money == 500 && p.cars["vulpe"].wheels.empty(), "заводские бесплатно");
	EXPECT(RaceReward(1, 6, 4, 1) > RaceReward(2, 6, 4, 1) && RaceReward(1, 1, 4, 1) > 0, "награды");
}

static void TestGraphics()
{
	const auto get = [](const CVarList& l, const std::string& k) { for (const auto& [a, b] : l) if (a == k) return b; return std::string("?"); };
	int prev = -1;
	for (int q = 0; q < (int)Quality::Count; ++q)
	{
		const auto s = MakeProfile((Quality)q); const auto c = ToCVars(s);
		std::set<std::string> keys; for (const auto& kv : c) EXPECT(keys.insert(kv.first).second, "дубль %s", kv.first.c_str());
		EXPECT(get(c, "t.MaxFPS") == "0", "FPS не ограничен");
		EXPECT(get(c, "r.Lumen.HardwareRayTracing") == (q == 6 ? "1" : "0"), "RT");
		const int pool = std::stoi(get(c, "r.Streaming.PoolSize")); EXPECT(pool >= prev, "pool"); prev = pool;
	}
	std::vector<std::string> notes; GpuCaps weak; weak.vramMb = 4096;
	auto s = MakeProfile(Quality::ExtremeRTX); s.upscaler = Upscaler::DLSS; s.frameGeneration = s.hdr = true;
	s = Validate(s, weak, &notes);
	EXPECT(s.rayTracing == 0 && s.upscaler == Upscaler::TSR && !s.frameGeneration && !s.hdr && s.textures == 2 && notes.size() == 5, "tex %d notes %zu", s.textures, notes.size());
	GpuCaps top{true, true, true, true, true, true, true, true, 24576};
	auto full = MakeProfile(Quality::ExtremeRTX); full.upscaler = Upscaler::DLSS; full.frameGeneration = full.hdr = true;
	EXPECT(Validate(full, top) == full, "мощное железо не урезается");
}

static void TestRig()
{
	const double R = kPi / 180;
	auto turn = [](const AxisAngle& q, const Vec3& v) { const double c = std::cos(q.angle), s = std::sin(q.angle); return v * c + Cross(q.axis, v) * s + q.axis * (Dot(q.axis, v) * (1 - c)); };
	EXPECT(Rigs().size() == 30, "%zu", Rigs().size());
	for (const auto& r : Rigs())
	{
		const CarSpec* c = FindCar(r.id);
		EXPECT(c, "%s нет в каталоге", r.id.c_str());
		if (!c) continue;
		EXPECT(std::abs(c->wheelbase - r.wheelbase) < 1e-6, "%s база %f %f", r.id.c_str(), c->wheelbase, r.wheelbase);
		for (int i = 0; i < kCarParts; ++i)
		{
			const Vec3 p = r.pivot[i];
			// Начало координат посередине базы, а не кузова: у внедорожника корма дальше половины длины.
			EXPECT(std::abs(p.x) < c->length / 2 + .2 && std::abs(p.y) < c->width / 2 && p.z > 0 && p.z < c->height, "%s %s", r.id.c_str(), PartName((CarPart)i));
		}
		// Открытая дверь уходит наружу, капот и крышка — вверх, педаль — вперёд.
		const Vec3 fl = turn(PartPose(r, CarPart::DoorFL, 1), {r.doors == 1 ? 0. : -1., r.doors == 1 ? -1. : 0, 0}), fr = turn(PartPose(r, CarPart::DoorFR, 1), {r.doors == 1 ? 0. : -1., r.doors == 1 ? 1. : 0, 0});
		if (r.doors == 1) EXPECT(fl.z > .9 && fr.z > .9, "%s крыло чайки", r.id.c_str());
		else EXPECT(fl.y < -.5 && fr.y > .5 && (r.doors == 0 || (fl.z > .2 && fr.z > .2)), "%s двери", r.id.c_str());
		EXPECT(turn(PartPose(r, CarPart::Hood, 1), {1, 0, 0}).z > .5 && turn(PartPose(r, CarPart::Trunk, 1), {-1, 0, 0}).z > .5, "капот, багажник");
		EXPECT(turn(PartPose(r, CarPart::Throttle, 1), {0, 0, -1}).x > .1, "педаль");
		// Руль вправо: верх обода уходит к пассажиру (водитель слева).
		EXPECT(turn(PartPose(r, CarPart::SteeringWheel, 90.0 / 450), {std::sin(r.columnTilt * R), 0, std::cos(r.columnTilt * R)}).y > .99, "руль");
		EXPECT(r.eye.y < 0 && r.eye.x < r.pivot[(int)CarPart::SteeringWheel].x && r.eye.z > r.pivot[(int)CarPart::SteeringWheel].z && r.eye.z < c->height - .1, "глаза");
	}
}

static void TestSuspension()
{
	const CarSpec& c = *FindCar("m5f90");
	auto dive = [&](Tuning t)
	{
		Rig r(c, t);
		DriverInput in; in.throttle = 1;
		for (double s = 0; s < 6; s += 1 / 120.0) r.Step(1 / 120.0, in);
		in.throttle = 0; in.brake = 1;
		double most = 0;
		for (double s = 0; s < 1; s += 1 / 120.0) { r.Step(1 / 120.0, in); most = std::max(most, -std::asin(r.X.z)); }
		return most * 180 / kPi;
	};
	Tuning soft, hard; soft.springs = .7; hard.springs = 1.6;
	const double a = dive(soft), b = dive({}), d = dive(hard);
	std::printf("  клевок при торможении: мягкая %.2f, сток %.2f, жёсткая %.2f град\n", a, b, d);
	EXPECT(a > b && b > d && d > 0, "%f %f %f", a, b, d);
	Tuning low; low.rideHeight = -.03;
	Rig r(c, low);
	for (double s = 0; s < 3; s += 1 / 120.0) r.Step(1 / 120.0, {});
	EXPECT(std::abs(r.pos.z - (c.cgHeight - .03)) < .004, "высота %f", r.pos.z);
}

static std::vector<float> Listen(const SoundSpec& s, SoundInput in, double seconds, bool cold = false)
{
	EngineSound e; e.Setup(s, 48000);
	if (cold) e.ColdStart();
	std::vector<float> v((size_t)(seconds * 48000));
	for (size_t i = 0; i < v.size(); i += 480) e.Render(in, &v[i], 480);
	return v;
}
static double Rms(const std::vector<float>& v, size_t from) { double s = 0; for (size_t i = from; i < v.size(); ++i) s += v[i] * v[i]; return std::sqrt(s / (v.size() - from)); }
static double Tone(const std::vector<float>& v, size_t from, double hz)
{
	double a = 0, b = 0;
	for (size_t i = from; i < v.size(); ++i) { a += v[i] * std::cos(2 * kPi * hz * i / 48000); b += v[i] * std::sin(2 * kPi * hz * i / 48000); }
	return 2 * std::sqrt(a * a + b * b) / (v.size() - from);
}

static void TestSound()
{
	std::map<std::string, double> colour;
	for (const auto& c : Catalog())
	{
		const SoundSpec s = SoundFor(c);
		for (double thr : {0.0, 1.0}) for (double rpm : {c.idleRpm, c.redlineRpm})
		{
			const auto v = Listen(s, {rpm, thr, 40, .5, .5, .5, 0}, .4);
			bool ok = true; for (float x : v) ok = ok && std::isfinite(x) && std::abs(x) <= .8f;
			EXPECT(ok, "%s: перегруз", c.id.c_str());
			EXPECT(s.electric || Rms(v, 9600) > .01, "%s: тишина %f", c.id.c_str(), Rms(v, 9600));
		}
		// Основной тон — частота вспышек: обороты / 120 * цилиндры.
		if (s.electric) continue;
		const double fire = 4000.0 / 120 * s.cylinders;
		const auto v = Listen(s, {4000, 1, 0, 0, 0, 0, 0}, 1.2);
		EXPECT(Tone(v, 9600, fire) > 6 * Tone(v, 9600, fire * 1.13), "%s тон %f", c.id.c_str(), Tone(v, 9600, fire));
		double uneven = 0; // гармоники цикла между вспышками слышны, только когда цилиндры работают неровно
		for (int k = 1; k < s.cylinders; ++k) uneven += std::pow(Tone(v, 9600, fire * k / s.cylinders), 2);
		colour[c.id] = std::sqrt(uneven) / Tone(v, 9600, fire);
	}
	EXPECT(colour["m5f90"] != colour["rs6c8"] && colour["rs6c8"] != colour["e63s"], "машины звучат одинаково");
	EXPECT(colour["e63s"] > 3 * colour["huracan"], "рокот перекрёстного вала %f %f", colour["e63s"], colour["huracan"]);
	const SoundSpec s = SoundFor(*FindCar("e63s"));
	const auto out = Listen(s, {5000, 1, 30, 0, 0, 0, 0}, 1), in = Listen(s, {5000, 1, 30, 0, 0, 0, 1}, 1);
	auto rough = [](const std::vector<float>& v) { double d = 0, e = 0; for (size_t i = 9601; i < v.size(); ++i) { d += (v[i] - v[i - 1]) * (v[i] - v[i - 1]); e += v[i] * v[i]; } return d / e; };
	EXPECT(rough(in) < rough(out) * .3, "салон глушит верх %f %f", rough(in), rough(out));
	const auto cold = Listen(s, {s.idleRpm, 0, 0, 0, 0, 0, 0}, 4, true);
	EXPECT(Tone(cold, 160000, s.idleRpm / 120 * 8) > .5 * Tone(Listen(s, {s.idleRpm, 0, 0, 0, 0, 0, 0}, 4), 160000, s.idleRpm / 120 * 8), "после запуска обычный холостой");
	SoundSpec ev; ev.electric = true;
	EXPECT(Rms(Listen(ev, {0, 0, 0, 0, 0, 0, 0}, .5), 9600) < .002 && Rms(Listen(ev, {0, 1, 25, 0, 0, 0, 0}, .5), 9600) > .01, "электромобиль");
}

static void TestScenery()
{
	RoadNetwork net;
	const auto items = BuildScenery(net);
	std::map<Prop, int> count;
	int onRoad = 0, wet = 0, floating = 0, bad = 0;
	for (const auto& i : items)
	{
		++count[i.prop];
		const RoadHit hit = net.Nearest(i.x, i.y);
		const double clear = hit.road < 0 ? 60 : hit.distance - net.Roads()[hit.road].width * .5;
		static const std::map<Prop, double> need = {{Prop::Tree, 5.1}, {Prop::House, 12.9}, {Prop::Wall, 3.2}, {Prop::Fence, 3.2}, {Prop::Rock, 8.9}, {Prop::Stone, 2.3}, {Prop::Bush, 4.2}, {Prop::Block, 17.4}, {Prop::Grass, .6}, {Prop::Fern, 4}, {Prop::LeafPile, -.5}, {Prop::Log, 8.9}, {Prop::Sapling, 8.9}};
		onRoad += clear < need.at(i.prop);
		wet += Length2D(i.x - net.kLakeX, i.y - net.kLakeY) < net.kLakeRadius;
		floating += std::abs(i.z - net.TerrainHeight(i.x, i.y)) > (i.prop == Prop::Block ? 3.5 : 1.2); // городской дом на склоне стоит цоколем в земле
		bad += i.variant < 0 || i.variant >= PropVariants(i.prop) || i.scale < .2 || i.scale > 2.5 || !std::isfinite(i.x + i.y + i.z + i.yaw + i.pitch);
	}
	EXPECT(!onRoad && !wet && !floating && !bad, "дорога %d, озеро %d, в воздухе %d, ошибки %d", onRoad, wet, floating, bad);
	for (int p = 0; p < kProps; ++p) std::printf("  %s %d;", PropName(Prop(p)), count[Prop(p)]);
	std::printf("\n");
	for (const SceneryItem& i : items)
		if (i.prop == Prop::Block) for (int k = 0; k < 4; ++k) EXPECT(i.z - 2 < net.TerrainHeight(i.x + (k & 1 ? 11 : -11), i.y + (k & 2 ? 11 : -11)), "дом висит над склоном %.0f %.0f", i.x, i.y);
	EXPECT(count[Prop::Tree] > 12000 && count[Prop::House] > 40 && count[Prop::Wall] > 400 && count[Prop::Fence] > 400 && count[Prop::Block] > 60, "мир пустоват");
	const auto again = BuildScenery(net);
	EXPECT(again.size() == items.size() && again.back().x == items.back().x, "расстановка меняется от запуска к запуску");

	// Дома не стоят друг на друге, деревья не растут сквозь дома.
	double house = 1e9, tree = 1e9;
	for (const auto& a : items)
		if (a.prop == Prop::House)
			for (const auto& b : items)
				if (&a != &b && (b.prop == Prop::House || b.prop == Prop::Tree)) { double& m = b.prop == Prop::House ? house : tree; m = std::min(m, Length2D(a.x - b.x, a.y - b.y)); }
	EXPECT(house > 20 && tree > 11, "дом-дом %.1f, дом-дерево %.1f", house, tree);

	for (int r = 0; r < static_cast<int>(net.Roads().size()); ++r)
	{
		const GroundMesh road = BuildRoadMesh(net, r);
		double above = 1e9;
		for (int side : {-1, 1})
		{
			const GroundMesh verge = BuildVergeMesh(net, r, side);
			int flipped = 0, inRoad = 0;
			for (size_t t = 0; t < verge.triangles.size(); t += 3)
			{
				const Vec3 &a = verge.vertices[verge.triangles[t]], &b = verge.vertices[verge.triangles[t + 1]], &c = verge.vertices[verge.triangles[t + 2]];
				flipped += Cross(b - a, c - a).z > 1e-6; // в левой системе UE лицо вверх — отрицательный обход
				const Vec3 mid = (a + b + c) * (1 / 3.0);
				const RoadHit hit = net.Nearest(mid.x, mid.y);
				if (hit.road >= 0 && hit.road != r && hit.distance < net.Roads()[hit.road].width * .5 - 1.5) ++inRoad;
			}
			// на внутренней стороне крутых виражей соседние полосы могут сойтись
			EXPECT(flipped < verge.triangles.size() / 3 * .02 && inRoad == 0, "%s: перевёрнуто %d, на чужой дороге %d", net.Roads()[r].id.c_str(), flipped, inRoad);
			for (const auto& v : verge.vertices) { const RoadHit h = net.Nearest(v.x, v.y, r); if (h.road == r && h.distance < net.Roads()[r].width * .5 - .05) above = std::min(above, net.BaseHeight(v.x, v.y) + RoadLift(r) - v.z); }
			for (const auto& c : verge.color) EXPECT(c[0] >= 0 && c[0] <= 1 && c[1] >= 0 && c[1] <= 1 && c[2] >= 0 && c[2] <= 1, "доли слоёв");
		}
		EXPECT(above > .005, "%s: обочина выше асфальта, запас %.3f м", net.Roads()[r].id.c_str(), above);
		EXPECT(road.vertices.size() == road.uv.size() && road.triangles.size() % 3 == 0, "сетка дороги");
	}
}

static void TestSpray()
{
	auto run = [](double fps, SprayField::Kind kind, double speed, double amount)
	{
		SprayField f; size_t made = 0;
		for (int i = 0; i < int(fps); ++i) { const size_t before = f.Count(kind); f.Emit(kind, 1, {i / fps * speed, 0, 2}, {speed, 0, 0}, amount, 1 / fps); made += f.Count(kind) - before; f.Step(1 / fps); }
		return made;
	};
	const double a = double(run(30, SprayField::Water, 30, .5)), b = double(run(144, SprayField::Water, 30, .5));
	EXPECT(std::abs(a - b) <= 2 && a > 60, "частиц при 30 и 144 к/с: %.0f и %.0f", a, b);
	EXPECT(run(60, SprayField::Water, 1, 1) == 0 && run(60, SprayField::Dust, 30, 0) == 0, "стоящая машина не брызжет");

	SprayField f; double top = 0; bool ok = true;
	for (int i = 0; i < 600; ++i)
	{
		for (int k = 0; k < SprayField::Kinds; ++k) for (int w = 0; w < 24; ++w) f.Emit(SprayField::Kind(k), w, {i * .5, w * 2., 2}, {60, 0, 0}, 1, 1 / 60.);
		f.Step(1 / 60.);
		for (int k = 0; k < SprayField::Kinds; ++k)
			for (const auto& p : f.Get(SprayField::Kind(k))) { ok &= p.pos.z >= p.floor && std::isfinite(p.pos.x + p.pos.y + p.pos.z); if (k == SprayField::Water) top = std::max(top, p.pos.z - 2); }
	}
	EXPECT(ok, "частица под землёй");
	EXPECT(top > .4 && top < 3, "высота брызг %.2f м", top);
	for (int k = 0; k < SprayField::Kinds; ++k)
	{
		const auto kind = SprayField::Kind(k);
		EXPECT(f.Count(kind) > 100 && f.Count(kind) <= SprayField::kMax, "частиц %zu", f.Count(kind));
		const SurfaceMesh m = f.Build(kind, {290, 0, 4});
		bool good = m.vertices.size() == m.alpha.size() && m.vertices.size() == m.normals.size();
		for (int t : m.triangles) good &= t >= 0 && t < int(m.vertices.size());
		for (double q : m.alpha) good &= q >= 0 && q <= 1;
		EXPECT(good && !m.triangles.empty(), "сетка брызг");
	}
	for (int i = 0; i < 300; ++i) f.Step(1 / 60.);
	EXPECT(f.Count(SprayField::Water) + f.Count(SprayField::Dust) + f.Count(SprayField::Leaf) == 0, "частицы не исчезли");
}

// ---------- Интерфейс ----------

static const RoadNetwork& Net() { static const RoadNetwork net; return net; }

static void TestCareer()
{
	const auto& all = CareerEvents();
	CareerState c;
	EXPECT(NextEvent(c) == 0 && Unlocked(c, 0) && !Unlocked(c, int(all.size()) - 1) && !Unlocked(c, -1) && !Unlocked(c, 99), "начало карьеры");
	int money = 0;
	for (int step = 0; NextEvent(c) >= 0 && step < 50; ++step) money += Award(c, NextEvent(c), 3);
	int total = 0;
	for (const auto& e : all) { total += e.bonus; EXPECT(Net().Find(e.setup.road) >= 0, "нет дороги %s", e.setup.road.c_str()); }
	EXPECT(NextEvent(c) == -1 && c.Total() == int(all.size()) * 3 && money == total, "карьера проходится до конца, премии %d из %d", money, total);
	EXPECT(Award(c, 0, 3) == 0 && Award(c, 0, 1) == 0 && c.Stars(0) == 3, "премия один раз, звёзды не убывают");
	// Одной звезды за каждое открытое событие хватает, чтобы карьера не встала намертво: иначе игрок заперт.
	CareerState two;
	for (int round = 0; round < 3; ++round) for (int i = 0; i < int(all.size()); ++i) if (Unlocked(two, i)) Award(two, i, 3);
	EXPECT(Unlocked(two, int(all.size()) - 1), "финал открывается");
	EXPECT(StarsForPlace(1, 6) == 3 && StarsForPlace(2, 6) == 2 && StarsForPlace(6, 6) == 0 && StarsForScore(100, 100) == 3 && StarsForScore(0, 100) == 0, "звёзды");
}

static void TestFacts()
{
	for (const CarSpec& car : Catalog())
	{
		const CarFacts f = Facts(car);
		EXPECT(f.hp > 60 && f.to100 > 1.5 && f.to100 < 15 && f.vmax > 140 && f.vmax < 460 && f.grip > .7, "%s: %.0f л.с., %.1f с, %.0f км/ч", car.id.c_str(), f.hp, f.to100, f.vmax);
		const double real = ZeroToHundred(car, 120);
		EXPECT(std::abs(f.to100 - real) < std::max(.5, real * .2), "%s: разгон в карточке %.1f, на дороге %.1f", car.id.c_str(), f.to100, real);
	}
	CarSpec m5 = *FindCar("m5f90"); Tuning t; t.engine = 3; t.weight = 3;
	EXPECT(Facts(ApplyTuning(m5, t)).to100 < Facts(m5).to100 && BrandOf(m5) == "BMW" && BrandOf(*FindCar("e63s")) == "Mercedes", "тюнинг и марка");
}

static void TestRoute()
{
	const RoutePlanner planner(Net());
	for (const Road& a : Net().Roads()) for (const Road& b : Net().Roads())
	{
		const RoadSample p = a.At(a.length * .3), q = b.At(b.length * .7);
		auto path = planner.Plan(p.x, p.y, q.x, q.y);
		EXPECT(path.size() > 1, "нет пути %s - %s", a.id.c_str(), b.id.c_str());
		if (path.size() < 2) continue;
		double gap = 0;
		for (size_t i = 1; i < path.size(); ++i) gap = std::max(gap, Length(path[i] - path[i - 1]));
		EXPECT(gap < 90, "%s - %s: разрыв %.0f м", a.id.c_str(), b.id.c_str(), gap);
		EXPECT(Length2D(path.back().x - q.x, path.back().y - q.y) < 40, "путь не доходит до цели");
	}
	const RoadSample p = Net().Roads()[0].At(10), q = Net().Roads()[0].At(400);
	auto path = planner.Plan(p.x, p.y, q.x, q.y);
	const double before = RoutePlanner::LengthOf(path);
	const RoadSample m = Net().Roads()[0].At(200);
	EXPECT(RoutePlanner::Trim(path, m.x, m.y) && RoutePlanner::LengthOf(path) < before - 100, "пройденное убирается");
	EXPECT(!RoutePlanner::Trim(path, m.x + 5000, m.y), "ушли с маршрута");
}

static void TestStage()
{
	const auto parts = GarageParts();
	EXPECT(parts.size() > 40 && GarageLamps().size() >= 4, "гараж пуст");
	for (const auto& p : parts) EXPECT(p.size.x > 0 && p.size.y > 0 && p.size.z > 0 && std::isfinite(p.pos.x + p.pos.y + p.pos.z), "размер детали гаража");
	for (const char* id : {"m5f90", "rs6c8", "e63s"})
		for (double t = 0; t < kShowSeconds; t += .1)
		{
			const CameraPose a = MenuShot(t, *FindCar(id)), b = MenuShot(t + .1, *FindCar(id));
			EXPECT(a.eye.z > .1 && Length(a.eye - a.target) > .5 && a.fov > 5 && a.fov < 90, "камера меню t=%.1f", t);
			if (int(t / kShotSeconds) == int((t + .1) / kShotSeconds)) EXPECT(Length(a.eye - b.eye) < .12, "камера дёрнулась t=%.1f", t);
			EXPECT(MenuFade(t) >= 0 && MenuFade(t) <= 1, "затемнение");
		}
	EXPECT(MenuFade(kShotSeconds) > .95 && MenuFade(kShotSeconds * .5) == 0 && LampRamp(-1) == 0 && LampRamp(5) == 1, "стыки ракурсов и фары");
	Orbit o;
	for (int i = 0; i < 2000; ++i)
	{
		o.Turn(7, i % 200 < 100 ? 2 : -2); o.Zoom(i % 300 < 150 ? .97 : 1.03); o.Step(1 / 60.);
		for (const char* id : {"m5f90", "g63"}) { const CarSpec* c = FindCar(id); if (!c) continue; const Vec3 e = OrbitShot(o, *c, {0, .4, 1.1}).eye; EXPECT(std::abs(e.x) < kGarageHalfX && std::abs(e.y) < kGarageHalfY && e.z > .1 && e.z < kGarageHeight, "камера вышла из гаража"); }
	}
}

static void TestLoadQueue()
{
	LoadQueue q; int polls = 0, broken = 1; double last = 0; bool grows = true;
	q.Begin(10); q.Add("a", 1, [] { return 1; }); q.Add("b", 3, [&] { return ++polls >= 5 ? 1 : 0; }); q.Add("c", 1, [&] { return broken ? -1 : 1; });
	for (int i = 0; i < 100 && q.Status() == LoadQueue::State::Running; ++i) { q.Step(.016); grows &= q.Progress() >= last; last = q.Progress(); }
	EXPECT(q.Status() == LoadQueue::State::Failed && q.Error() == "c" && grows && last < 1, "ошибка шага");
	broken = 0; q.Retry(); q.Step(.016); EXPECT(q.Status() == LoadQueue::State::Done && q.Progress() == 1 && polls == 5, "повтор продолжает с места ошибки");
	q.Begin(2); q.Add("hang", 1, [] { return 0; });
	int frames = 0; while (q.Status() == LoadQueue::State::Running && frames < 10000) { q.Step(.016); ++frames; }
	EXPECT(q.Status() == LoadQueue::State::Failed && q.Error() == "timeout" && frames < 200, "зависший шаг обрывается, кадров %d", frames);
}

static void TestUiSound()
{
	UiSynth s; s.Setup(48000); s.Volumes(1, 1); s.Music(true);
	for (int i = 1; i <= int(UiSound::Go); ++i) s.Play(UiSound(i));
	std::vector<float> buf(48000 * 6); s.Render(buf.data(), int(buf.size()));
	double power = 0; float peak = 0; for (float x : buf) { peak = std::max(peak, std::abs(x)); power += x * x; EXPECT(std::isfinite(x), "NaN в звуке"); }
	EXPECT(peak <= 1 && power / double(buf.size()) > 1e-5, "громкость: пик %.2f", double(peak));
	UiSynth quiet; quiet.Setup(48000); quiet.Volumes(1, 1); quiet.Render(buf.data(), 48000);
	peak = 0; for (int i = 0; i < 48000; ++i) peak = std::max(peak, std::abs(buf[size_t(i)]));
	EXPECT(peak < 1e-4f, "без музыки и кнопок должно быть тихо");
}

using namespace apex::ui;

struct UiBench
{
	MockGame game{Net()};
	Ui ui{game};
	float aspect = 16.f / 9;
	explicit UiBench(float ratio = 16.f / 9) : aspect(ratio)
	{
		static const std::string ru = ReadAll(APEX_CONTENT "/UI/Text/ru.txt"), en = ReadAll(APEX_CONTENT "/UI/Text/en.txt");
		ui.LoadLanguage(false, ru); ui.LoadLanguage(true, en);
		ui.paint.measure = [](apex::ui::Font, float size, const std::string& s) { float n = 0; for (char c : s) n += (c & 0xC0) != 0x80; return n * size * .56f; };
		game.profile.cars["m5f90"]; game.profile.cars["rs6c8"]; game.profile.money = 5000000; game.prefs.started = true;
		game.view.caps.hardwareRayTracing = game.view.caps.dlss = game.view.caps.fsr = game.view.caps.hdrDisplay = true;
		Wait(3);
	}
	void Step(const Input& in = Input(), double dt = 1 / 30.) { ui.Frame(in, game.view, aspect, dt); }
	void Wait(double sec, bool pad = true) { Input in; in.gamepad = pad; for (double t = 0; t < sec; t += 1 / 30.) Step(in); }
	bool Has(const std::string& id) const { for (const Item& i : ui.Items()) if (i.id == id) return true; return false; }
	void Click(const std::string& id) { ui.SetFocus(id); Input in; in.gamepad = in.accept = true; Step(in); Wait(.6); }
	void Go(std::initializer_list<const char*> ids) { for (const char* id : ids) { EXPECT(Has(id), "нет кнопки %s", id); Click(id); } }
	void MouseClick(const std::string& id)
	{
		Input in;
		for (const Item& i : ui.Items()) if (i.id == id) in.mouse = {i.r.x + i.r.w * .9f, i.r.Cy()};
		in.moved = true; Step(in); in.moved = false;
		in.down = in.pressed = true; Step(in); in.pressed = false; Step(in);
		in.down = false; in.released = true; Step(in); in.released = false;
		for (int i = 0; i < 18; ++i) Step(in);
	}
	std::string State() const
	{
		std::string s = std::to_string(int(ui.Current())) + "/" + std::to_string(int(ui.CurrentTab())) + (ui.DialogOpen() ? "d" : "") + std::to_string(game.log.size()) + (ui.orbit.inside ? "i" : "") + std::to_string(ui.Route().size());
		for (const DrawCmd& c : ui.paint.list.commands) if (c.kind == DrawCmd::Kind::Text) s += "|" + c.text;
		return s;
	}
};

struct Place { const char* name; std::vector<const char*> path; };
static std::vector<Place> UiPlaces()
{
	return {{"меню", {}}, {"новая игра", {"main.new"}}, {"карьера", {"main.career"}}, {"быстрая гонка", {"main.career", "career.quick"}}, {"свободная езда", {"main.free"}}, {"гараж", {"main.garage"}}, {"салон машины", {"main.garage", "garage.seat"}},
		{"покраска", {"main.garage", "garage.paint"}}, {"тюнинг", {"main.tuning"}}, {"настройка", {"main.tuning", "tune.setup"}}, {"диски", {"main.tuning", "tune.wheels"}}, {"автосалон", {"main.shop"}},
		{"сравнение", {"main.shop", "shop.compare", "card.c63s", "shop.compare", "shop.show"}}, {"графика", {"main.settings"}}, {"экран", {"main.settings", "tab.1"}}, {"звук", {"main.settings", "tab.2"}}, {"управление", {"main.settings", "tab.3"}},
		{"игра", {"main.settings", "tab.4"}}, {"интерфейс", {"main.settings", "tab.5"}}, {"язык", {"main.settings", "tab.6"}}, {"клавиши", {"main.settings", "tab.3", "ctl.keys"}}, {"пауза", {"main.continue", "#pause"}}, {"карта", {"main.continue", "#pause", "pause.map"}},
		{"пауза гонки", {"main.free", "free.start", "#pause"}}, {"итоги", {"main.career", "career.rookie_cup", "#results"}}};
}
static void Walk(UiBench& b, const Place& p)
{
	for (const char* id : p.path)
	{
		if (std::string(id) == "#pause") { b.game.view.t.kind = std::string(p.name) == "пауза гонки" ? EventKind::Race : EventKind::FreeRoam; b.ui.OpenPause(); b.Wait(.6); }
		else if (std::string(id) == "#results") { auto& r = b.game.view.results; r.ready = true; r.setup = CareerEvents()[0].setup; r.place = 1; r.racers = 4; r.stars = 3; r.prize = 5200; r.bonus = 4000; r.time = 83; b.Wait(2); }
		else { EXPECT(b.Has(id), "%s: нет %s", p.name, id); b.Click(id); }
	}
}

static void TestUi()
{
	std::set<std::string> missing;
	for (const Place& p : UiPlaces())
	{
		UiBench b; Walk(b, p); b.Wait(1);
		std::vector<Item> items = b.ui.Items();
		EXPECT(!items.empty(), "%s: пустой экран", p.name);
		// Стрелками можно дойти до каждой кнопки.
		std::set<std::string> seen{b.ui.Focus()}; std::vector<std::string> open{b.ui.Focus()};
		EXPECT(!b.ui.Focus().empty(), "%s: ничего не выбрано", p.name);
		while (!open.empty())
		{
			const std::string from = open.back(); open.pop_back();
			for (int d = 0; d < 4; ++d)
			{
				bool change = false; for (const Item& i : items) if (i.id == from) change = i.change;
				if (change && d > 1) continue;
				b.ui.SetFocus(from); Input in; in.gamepad = true; in.dy = d == 0 ? 1 : d == 1 ? -1 : 0; in.dx = d == 2 ? 1 : d == 3 ? -1 : 0; b.Step(in);
				if (seen.insert(b.ui.Focus()).second) open.push_back(b.ui.Focus());
			}
		}
		for (const Item& i : items) if (!b.ui.DialogOpen() || i.id.rfind("dialog.", 0) == 0) EXPECT(seen.count(i.id), "%s: стрелками не дойти до %s", p.name, i.id.c_str());
		// Каждая доступная кнопка что-то делает, и мышью тоже.
		for (const Item& i : items)
		{
			if (!i.enabled || (b.ui.DialogOpen() && i.id.rfind("dialog.", 0) != 0)) continue;
			for (int mouse = 0; mouse < 2; ++mouse)
			{
				if (mouse && i.r.Bottom() > 990) continue; // ниже края списка, туда сначала листают
				UiBench c; Walk(c, p); c.Wait(1);
				const std::string before = c.State();
				if (mouse) c.MouseClick(i.id); else { c.Click(i.id); }
				bool same = c.State() == before && (mouse || c.ui.Focus() == i.id);
				if (same) for (const char* own : {"tab.", "shop.b0", "tune.parts", "tune.setup", "tune.wheels", "own.", "wheels.", "lang."}) if (i.id.rfind(own, 0) == 0) same = false; // уже выбранное
				if (i.change && same && !mouse) { Input in; in.gamepad = true; in.dx = -1; c.ui.SetFocus(i.id); c.Step(in); c.Wait(.3); same = c.State() == before; } // стояло на пределе
				if (i.change && same && mouse) same = false;
				EXPECT(!same, "%s: кнопка %s ничего не делает (%s)", p.name, i.id.c_str(), mouse ? "мышь" : "геймпад");
				for (const auto& m : c.ui.Missing()) missing.insert(m);
			}
		}
		for (const auto& m : b.ui.Missing()) missing.insert(m);
	}
	for (const auto& m : missing) EXPECT(false, "нет строки %s", m.c_str());
}

static void TestUiFlow()
{
	UiBench b;
	// Из любого экрана «назад» приводит в меню, а игра при паузе не теряется.
	for (const Place& p : UiPlaces())
	{
		UiBench c; Walk(c, p);
		Input back; back.gamepad = back.back = true;
		for (int i = 0; i < 8 && c.ui.Current() != Screen::Main && c.ui.Current() != Screen::Hud; ++i) { c.Step(back); c.Wait(.6); }
		EXPECT(c.ui.Current() == Screen::Main || c.ui.Current() == Screen::Hud, "%s: назад не выводит", p.name);
	}
	b.Go({"main.shop", "card.c63s", "shop.buy"});
	EXPECT(b.ui.DialogOpen() && b.ui.Focus() == "dialog.no", "покупка просит подтверждение");
	const int before = b.game.profile.money;
	b.Click("dialog.yes"); b.Wait(3);
	EXPECT(b.game.profile.cars.count("c63s") == 1 && b.game.profile.money < before && b.game.profile.current == "c63s", "покупка");
	b.game.profile.money = 0;
	b.Go({"card.m3e46", "shop.buy"});
	EXPECT(!b.ui.DialogOpen() && !b.game.profile.cars.count("m3e46"), "без денег не продают");
	b.Go({"shop.test"});
	EXPECT(b.ui.Playing() && b.game.log.back().rfind("start 5", 0) == 0 && b.game.view.shownCar == "m3e46", "тест-драйв чужой машины");
	b.ui.OpenPause(); b.Wait(.6); EXPECT(b.ui.Current() == Screen::Pause && b.ui.Paused() && !b.ui.Playing(), "пауза");
	b.Go({"pause.settings", "tab.5", "ui.hud"}); EXPECT(!b.game.prefs.hud, "HUD выключается");
	Input back; back.gamepad = back.back = true; b.Step(back); b.Wait(.6); b.Step(back); b.Wait(.6);
	EXPECT(b.ui.Playing() && b.game.log.back() == "resume", "возврат в заезд");
	// GPS: до цели, приехали, маршрут снят.
	const RoadSample s = Net().Roads()[size_t(Net().Find("circuit"))].At(5);
	b.ui.SetDestination(b.game.view, s.x, s.y); EXPECT(b.ui.Route().size() > 5, "маршрут");
	b.game.view.t.x = s.x; b.game.view.t.y = s.y; b.Wait(.2); EXPECT(b.ui.Route().empty(), "маршрут снимается на месте");
	// Загрузка: перекрывает всё, ошибка даёт повтор, конец открывает игру.
	b.game.view.loading.active = true; b.game.view.loading.step = "roads"; b.game.view.loading.progress = .4; b.Wait(1);
	EXPECT(!b.ui.Playing() && b.ui.Items().empty(), "загрузка перекрывает игру");
	b.game.view.loading.active = false; b.game.view.loading.error = "timeout"; b.Wait(.5); EXPECT(b.Has("load.retry") && b.Has("load.exit"), "ошибка загрузки");
	b.Click("load.retry"); EXPECT(b.game.view.loading.active, "повтор загрузки");
	b.game.view.loading.active = false; b.Wait(1.5); EXPECT(b.ui.Playing(), "игра открылась");
	// Меню показывает все три машины по очереди.
	UiBench m; m.Wait(kShowSeconds * 3 + 2);
	for (const std::string& id : Ui::Featured()) EXPECT(std::count(m.game.log.begin(), m.game.log.end(), "show " + id) >= 1, "в меню не показали %s", id.c_str());
}

static void TestUiLayout()
{
	for (const float ratio : {16 / 10.f, 16 / 9.f, 21 / 9.f, 32 / 9.f}) for (const bool eng : {false, true}) for (const Place& p : UiPlaces())
	{
		UiBench b(ratio); b.game.prefs.english = eng; b.game.prefs.uiScale = 1.2f; Walk(b, p); b.Wait(1);
		const float w = 1080 * ratio;
		for (const Item& i : b.ui.Items())
		{
			EXPECT(i.r.x >= 0 && i.r.Right() <= w + 1, "%s %.2f: %s за краем %.0f..%.0f из %.0f", p.name, double(ratio), i.id.c_str(), double(i.r.x), double(i.r.Right()), double(w));
			if (i.id.rfind("card.", 0) != 0) EXPECT(i.r.y >= 0 && i.r.Bottom() <= 1012, "%s: %s по высоте %.0f..%.0f", p.name, i.id.c_str(), double(i.r.y), double(i.r.Bottom()));
			for (const Item& j : b.ui.Items()) if (&i < &j && i.id.rfind("card.", 0) != 0 && j.id.rfind("card.", 0) != 0 && i.id.rfind("dialog.", 0) != 0 && j.id.rfind("dialog.", 0) != 0) EXPECT(std::min(i.r.Right(), j.r.Right()) - std::max(i.r.x, j.r.x) <= 1 || std::min(i.r.Bottom(), j.r.Bottom()) - std::max(i.r.y, j.r.y) <= 1, "%s: %s и %s перекрываются", p.name, i.id.c_str(), j.id.c_str());
		}
		const DrawList& l = b.ui.paint.list; bool good = true;
		for (const Vertex& q : l.vertices) good &= std::isfinite(q.x) && std::isfinite(q.y) && q.color.a >= -.001f && q.color.a <= 1.001f;
		for (int i : l.indices) good &= i >= 0 && i < int(l.vertices.size());
		EXPECT(good, "%s: испорченная сетка", p.name);
	}
	// Одни и те же ключи в обоих языках.
	auto keys = [](const char* path) { std::set<std::string> k; std::stringstream s(ReadAll(path)); std::string l; while (std::getline(s, l)) if (!l.empty() && l[0] != '#') k.insert(l.substr(0, l.find('='))); return k; };
	EXPECT(keys(APEX_CONTENT "/UI/Text/ru.txt") == keys(APEX_CONTENT "/UI/Text/en.txt"), "ключи языков расходятся");
}

int main(int argc, char** argv)
{
	const std::pair<const char*, void (*)()> tests[] = {
		{"tire", TestTire}, {"longitudinal", TestLongitudinal}, {"framerate", TestFrameRateIndependence}, {"standstill", TestStandstillAndSlope},
		{"cornering", TestCornering}, {"steer_ffb", TestSteerSignAndFfb}, {"manual_clutch", TestManualClutch}, {"reverse", TestReverse}, {"handbrake", TestHandbrakeDrift},
		{"tuning", TestTuning}, {"roads", TestRoads}, {"racing_line", TestRacingLine}, {"ai", TestAI}, {"pack", TestPack}, {"race", TestRace}, {"drag", TestDrag}, {"drift", TestDrift},
		{"traffic", TestTraffic}, {"body_damage", TestBodyAndDamage}, {"replay_bench", TestReplayAndBench}, {"scenery", TestScenery}, {"lake", TestLake}, {"grass", TestGrass}, {"skid", TestSkid}, {"rain", TestRain}, {"spray", TestSpray}, {"profile", TestProfile}, {"graphics", TestGraphics}, {"rig", TestRig}, {"suspension", TestSuspension}, {"sound", TestSound},
		{"career", TestCareer}, {"facts", TestFacts}, {"route", TestRoute}, {"stage", TestStage}, {"load_queue", TestLoadQueue}, {"ui_sound", TestUiSound}, {"ui", TestUi}, {"ui_flow", TestUiFlow}, {"ui_layout", TestUiLayout}};
	for (const auto& [name, fn] : tests)
	{
		if (argc > 1 && std::string(argv[1]) != name) continue;
		const int before = failures;
		std::printf("[%s]\n", name); fn();
		std::printf("  %s\n", failures == before ? "OK" : "ПРОВАЛ");
	}
	std::printf("\nПроверок: %d, провалов: %d\n", checks, failures);
	return failures ? 1 : 0;
}
