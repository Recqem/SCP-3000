#include "Stage.h"

namespace apex
{
CameraPose MenuShot(double time, const CarSpec& car)
{
	const double local = std::fmod(std::max(0.0, time), kShowSeconds);
	const int shot = std::min(kShots - 1, static_cast<int>(local / kShotSeconds));
	const double u = (local - shot * kShotSeconds) / kShotSeconds, k = u * u * (3 - 2 * u) * .35 + u * .65; // медленный ход без остановок
	const double L = car.length, H = car.height;
	CameraPose p;
	auto orbit = [&](double yaw, double dist, double z, double lookX, double lookZ) { const double a = yaw * kPi / 180; p.eye = {lookX + std::cos(a) * dist, std::sin(a) * dist, z}; p.target = {lookX, 0, lookZ}; };
	switch (shot)
	{
	case 0: orbit(Lerp(38, 27, k), L * Lerp(1.62, 1.50, k), .78, L * .08, H * .42); p.fov = 40; p.shift = .17; break;      // три четверти спереди
	case 1: orbit(Lerp(16, 24, k), L * Lerp(1.10, 1.02, k), .42, L * .30, H * .40); p.fov = 36; p.shift = .19; break;      // низко у фары
	case 2: orbit(Lerp(78, 98, k), L * 1.72, 1.02, 0, H * .44); p.fov = 40; p.shift = .15; break;                          // проезд вдоль борта
	default: orbit(Lerp(150, 138, k), L * Lerp(1.45, 1.56, k), Lerp(1.45, .95, k), -L * .08, H * .44); p.fov = 40; p.shift = .17; break; // сзади
	}
	p.focus = Length(p.eye - p.target) - .4;
	return p;
}

double MenuFade(double time)
{
	const double local = std::fmod(std::max(0.0, time), kShowSeconds), s = std::fmod(local, kShotSeconds);
	const bool first = local < kShotSeconds, last = local >= kShowSeconds - kShotSeconds;
	const double in = first ? 1.1 : .35, out = last ? 1.1 : .35; // смена машины дольше смены ракурса
	const double depth = 1;
	return depth * std::max(1 - SmoothStep(0, in, s), SmoothStep(kShotSeconds - out, kShotSeconds, s));
}

double LampRamp(double t)
{
	if (t < 0) return 0;
	if (t < .09) return .35;
	if (t < .20) return .05;
	return SmoothStep(.20, .75, t);
}

CameraPose OrbitShot(const Orbit& o, const CarSpec& car, const Vec3& driverEye)
{
	CameraPose p;
	const double a = o.yaw * kPi / 180, e = o.pitch * kPi / 180;
	if (o.inside)
	{
		p.eye = driverEye + Vec3{-.05, 0, .01}; // чуть дальше от руля, чем в езде: видно всю панель
		p.target = p.eye + Vec3{std::cos(a) * std::cos(e), std::sin(a) * std::cos(e), -std::sin(e)};
		p.fov = 84; p.focus = .9;
		return p;
	}
	const Vec3 at{0, 0, car.height * .45};
	p.eye = at + Vec3{std::cos(a) * std::cos(e), std::sin(a) * std::cos(e), std::sin(e)} * o.distance;
	p.eye.x = Clamp(p.eye.x, -kGarageHalfX + .5, kGarageHalfX - .5);
	p.eye.y = Clamp(p.eye.y, -kGarageHalfY + .5, kGarageHalfY - .5);
	p.eye.z = Clamp(p.eye.z, .25, kGarageHeight - .45);
	p.target = at;
	p.fov = 52; p.focus = Length(p.eye - at) - .6;
	return p;
}

std::vector<StagePart> GarageParts()
{
	std::vector<StagePart> v;
	using S = StagePart::Shape;
	const double X = kGarageHalfX, Y = kGarageHalfY, H = kGarageHeight;
	auto add = [&](Vec3 pos, Vec3 size, uint32_t rgb, float rough, float metal = 0, float glow = 0, S shape = S::Box, double pitch = 0, double yaw = 0)
	{
		StagePart p;
		p.shape = shape; p.pos = pos; p.size = size; p.pitch = pitch; p.yaw = yaw; p.roughness = rough; p.metallic = metal; p.glow = glow;
		for (int i = 0; i < 3; ++i) { const double s = ((rgb >> (16 - 8 * i)) & 255) / 255.0; p.color[i] = static_cast<float>(std::pow(s, 2.2)); }
		v.push_back(p);
	};
	// Пол: тёмный полированный, светлая площадка под машиной с тонкой световой рамкой.
	add({0, 0, -.10}, {2 * X, 2 * Y, .20}, 0x2B2E33, .16f);
	add({0, 0, .002}, {7.0, 3.9, .012}, 0x3A3E45, .10f);
	for (int s : {-1, 1})
	{
		add({0, s * 2.0, .006}, {7.0, .035, .014}, 0x00D4FF, .4f, 0, 5);
		add({s * 3.52, 0, .006}, {.035, 4.03, .014}, 0x00D4FF, .4f, 0, 5);
	}
	// Стены: графитовые панели с вертикальными рёбрами и нижней подсветкой.
	add({-X - .1, 0, H / 2}, {.2, 2 * Y, H}, 0x25282E, .55f);
	add({X + .1, 0, H / 2}, {.2, 2 * Y, H}, 0x25282E, .55f);
	for (int s : {-1, 1}) add({0, s * (Y + .1), H / 2}, {2 * X + .4, .2, H}, 0x25282E, .55f);
	for (int s : {-1, 1})
		for (int i = -8; i <= 8; ++i) add({i * 1.05, s * (Y - .03), H / 2 + .15}, {.05, .06, H - .3}, 0x14161A, .35f, .8f);
	for (int s : {-1, 1})
	{
		add({0, s * (Y - .02), .12}, {2 * X, .03, .04}, 0xFF6200, .4f, 0, 3);
		add({s * (X - .02), 0, .12}, {.03, 2 * Y, .04}, 0xFF6200, .4f, 0, 3);
	}
	// Потолок: диагональные световые панели.
	add({0, 0, H + .1}, {2 * X, 2 * Y, .2}, 0x15171B, .8f);
	for (int i = -3; i <= 3; ++i) add({i * 2.3, 0, H - .05}, {.22, 7.6, .06}, 0xF4F8FF, .4f, 0, 11, S::Box, 0, 24);
	for (int i = -4; i <= 4; ++i) add({i * 2.0, 0, H - .16}, {.09, 2 * Y, .16}, 0x0E1013, .5f, .6f);
	// Дальняя стена: верстак, шкафы с инструментом, полки, доска с ключами.
	add({-X + .45, -3.4, .45}, {.75, 4.6, .9}, 0x1A1D22, .38f, .55f);
	add({-X + .45, -3.4, .93}, {.82, 4.7, .06}, 0x7A5A3A, .45f);
	for (int i = 0; i < 6; ++i)
	{
		add({-X + .84, -5.3 + i * .76, .45}, {.03, .70, .80}, 0xC8261A, .28f, .3f);
		for (int k = 0; k < 4; ++k) add({-X + .865, -5.3 + i * .76, .2 + k * .19}, {.025, .46, .022}, 0xC9CDD3, .22f, 1);
	}
	add({-X + .06, -3.4, 1.95}, {.05, 4.6, 1.3}, 0x30343B, .5f, .3f);
	for (int i = 0; i < 14; ++i) add({-X + .11, -5.4 + i * .31, 1.85 + .12 * (i % 3)}, {.03, .035, .34 + .07 * (i % 4)}, 0xBFC4CB, .25f, 1);
	add({-X + .10, -3.4, 2.70}, {.06, 4.6, .05}, 0xF4F8FF, .4f, 0, 9);
	// Стойка с колёсами.
	for (int k = 0; k < 2; ++k) for (int s : {-1, 1}) add({-X + .5, 3.4 + s * 1.75, .62 + k * 1.0}, {.05, .05, 1.24}, 0x9BA1AA, .3f, 1);
	for (int k = 0; k < 2; ++k)
	{
		add({-X + .5, 3.4, .35 + k * 1.0}, {.42, 3.5, .04}, 0x9BA1AA, .3f, 1);
		for (int i = 0; i < 5; ++i)
		{
			add({-X + .5, 2.0 + i * .70, .71 + k * 1.0}, {.66, .66, .27}, 0x0B0B0C, .85f, 0, 0, S::Cylinder, 90, 90);
			add({-X + .5, 2.0 + i * .70, .71 + k * 1.0}, {.46, .46, .275}, 0x8C929B, .25f, 1, 0, S::Cylinder, 90, 90);
		}
	}
	// Боковая стена: ворота с окнами и подъёмник у стены.
	for (int i = 0; i < 6; ++i) add({3.2, Y - .10, .32 + i * .56}, {4.6, .08, .52}, i == 4 ? 0x5B7C96 : 0x3B4048, i == 4 ? .08f : .42f, .2f, i == 4 ? .35f : 0);
	for (int s : {-1, 1}) add({3.2 + s * 2.4, Y - .10, 1.8}, {.16, .16, 3.6}, 0xFF6200, .35f, .2f);
	for (int s : {-1, 1}) add({-4.6 + s * 1.5, Y - .55, 1.55}, {.28, .34, 3.1}, 0xD9A400, .35f, .3f);
	add({-4.6, Y - .55, 3.05}, {3.3, .22, .18}, 0xD9A400, .35f, .3f);
	// Диван и столик в зоне отдыха.
	add({5.6, -Y + .75, .24}, {2.4, .85, .42}, 0x17191D, .75f);
	add({5.6, -Y + .40, .62}, {2.4, .22, .62}, 0x17191D, .75f);
	add({5.6, -Y + 1.75, .34}, {1.1, .55, .05}, 0x8FA3AD, .06f, .1f);
	add({5.6, -Y + 1.75, .16}, {.5, .3, .32}, 0x9BA1AA, .3f, 1);
	add({5.6, -Y + .03, 2.3}, {3.0, .05, .9}, 0x0B0D10, .12f);   // экран
	add({5.6, -Y + .06, 2.3}, {2.9, .012, .05}, 0x00D4FF, .4f, 0, 4);
	// Канистры и бочка у ворот.
	add({7.9, Y - .8, .45}, {.58, .58, .9}, 0x1C3F6B, .4f, .5f, 0, S::Cylinder);
	add({7.2, Y - .7, .22}, {.36, .20, .44}, 0xC8261A, .45f);
	return v;
}

std::vector<StageLamp> GarageLamps()
{
	std::vector<StageLamp> v;
	for (int i = -1; i <= 1; ++i) v.push_back({{i * 3.6, 0, kGarageHeight - .2}, 1.1, 6.6, 6500, {1, .98f, .95f}, true});
	v.push_back({{-kGarageHalfX + .6, -3.4, 2.6}, .2, 4.4, 1500, {.92f, .96f, 1}, true});
	for (int s : {-1, 1}) v.push_back({{0, s * (kGarageHalfY - .4), 1.6}, 5.5, .8, 1300, {.70f, .88f, 1}, false});
	return v;
}

void LoadQueue::Step(double dt)
{
	if (state != State::Running) return;
	clock += std::min(dt, .5); // время самого шага не считается: долгая сборка на слабом диске — не зависание
	if (at >= steps.size()) { state = State::Done; return; }
	if (clock > timeout) { Fail("timeout"); return; }
	const int r = steps[at].run ? steps[at].run() : 1;
	if (state != State::Running) return; // шаг сам отменил или прервал загрузку
	if (r < 0) { if (error.empty()) error = steps[at].key; state = State::Failed; return; }
	if (r <= 0) return;
	clock = 0; // предел — на один шаг
	if (++at >= steps.size()) state = State::Done;
}

double LoadQueue::Progress() const
{
	if (state == State::Done) return 1;
	double all = 0, ready = 0;
	for (size_t i = 0; i < steps.size(); ++i) { all += steps[i].weight; if (i < at) ready += steps[i].weight; }
	return all > 0 ? ready / all : 0;
}
}
