#include "Ui.h"

namespace apex::ui
{
static bool ClipToCircle(P2& a, P2& b, float r) // отрезок относительно центра
{
	const float dx = b.x - a.x, dy = b.y - a.y, qa = dx * dx + dy * dy, qb = 2 * (a.x * dx + a.y * dy), qc = a.x * a.x + a.y * a.y - r * r, d = qb * qb - 4 * qa * qc;
	if (qa < 1e-6f || d <= 0) return false;
	const float s = std::sqrt(d), t0 = std::max(0.f, (-qb - s) / (2 * qa)), t1 = std::min(1.f, (-qb + s) / (2 * qa));
	if (t0 >= t1) return false;
	const P2 p = a;
	a = {p.x + dx * t0, p.y + dy * t0};
	b = {p.x + dx * t1, p.y + dy * t1};
	return true;
}

void Ui::DrawCluster(float cx, float cy)
{
	const Telemetry& t = v->t;
	const float r = 142, from = 2.356f, sweep = 4.712f; // 135..405 градусов
	const float redline = static_cast<float>(std::max(1000.0, t.redline)), f = std::clamp(static_cast<float>(t.rpm) / redline, 0.f, 1.06f);
	A("v.rpm").init = true;
	const float n = Value("rpm", f, .12f);
	const bool hot = f > .94f, blink = hot && std::fmod(clock, .16) < .08;
	paint.Circle({cx, cy}, r + 20, kGraphite.A(.64f));
	paint.Arc({cx, cy}, r + 20, 0, 6.2832f, 1.2f, kWhite.A(.10f), kWhite.A(.10f));
	paint.Arc({cx, cy}, r, from, from + sweep, 12, kWhite.A(.10f), kWhite.A(.10f));
	paint.Arc({cx, cy}, r, from + sweep * .92f, from + sweep, 12, kRed.A(.5f), kRed);
	const float low = std::min(n, .74f), high = std::min(n, 1.f);
	if (n > .01f) paint.Arc({cx, cy}, r, from, from + sweep * low, 12, Mix(kCyan, kGraphite, .35f), kCyan, 10);
	if (high > .74f) paint.Arc({cx, cy}, r, from + sweep * .74f, from + sweep * high, 12, kCyan, hot ? kRed : Mix(kCyan, kOrange, (high - .74f) / .2f), 12); // у красной зоны дуга теплеет
	const int marks = static_cast<int>(redline / 1000), by = marks > 12 ? 4 : 1; // у электромобиля обороты до 16 тысяч
	for (int i = 0; i <= marks; i += by)
	{
		const float q = from + sweep * static_cast<float>(i) * 1000 / redline, c = std::cos(q), s = std::sin(q);
		paint.Line({{cx + c * (r - 12), cy + s * (r - 12)}, {cx + c * (r - 20), cy + s * (r - 20)}}, 2, kWhite.A(.6f));
		paint.Text(Format("%d", i), cx + c * (r - 34), cy + s * (r - 34), 15, kDim, Font::Bold, Align::Center);
	}
	const float q = from + sweep * std::min(1.03f, n), c = std::cos(q), s = std::sin(q);
	paint.Line({{cx + c * (r - 26), cy + s * (r - 26)}, {cx + c * (r + 10), cy + s * (r + 10)}}, 4, blink ? kRed : kOrange, false, 9);
	const double speed = std::abs(t.kmh) / (v->prefs->mph ? 1.609344 : 1);
	paint.Text(Format("%.0f", speed), cx, cy + 4, 78, kWhite, Font::Display, Align::Center);
	paint.Text(Tr(v->prefs->mph ? "unit.mph" : "unit.kmh"), cx, cy + 50, 17, kDim, Font::Bold, Align::Center);
	const std::string gear = t.gear < 0 ? "R" : t.gear == 0 ? "N" : Format("%d", t.gear);
	const auto box = Slant({cx - 29, cy + 76, 58, 54}, 12);
	if (hot) paint.Glow(box, 14, kRed.A(.6f));
	paint.Poly(box, blink ? kRed : kGraphite.A(.9f));
	paint.Line(box, 1.6f, hot ? kRed : kOrange, true);
	paint.Text(gear, cx, cy + 103, 38, kWhite, Font::Display, Align::Center);
	// Лампы помощников: горят при срабатывании, перечёркнуты — выключены.
	float x = cx - r - 98;
	auto lamp = [&](const char* text, bool on, bool active, const Color& col, float y)
	{
		const Rect box2{x - 34, y - 16, 68, 32};
		const bool lit = active && std::fmod(clock, .2) < .13;
		if (lit) paint.Glow(Slant(box2, 7), 12, col.A(.6f));
		paint.Poly(Slant(box2, 7), lit ? col : kGraphite.A(.55f));
		paint.Text(text, box2.Cx(), y, 16, lit ? kGraphite : on ? kDim : kDim.A(.45f), Font::Bold, Align::Center);
		if (!on) paint.Line({{box2.x + 8, y + 9}, {box2.Right() - 8, y - 9}}, 2, kRed.A(.8f));
	};
	lamp("ABS", t.absOn, t.abs, kOrange, cy + 20);
	lamp("ESP", t.espOn, t.esp, kOrange, cy + 60);
	lamp("(P)", true, t.handbrake, kRed, cy + 100);
	if (t.lights) paint.DrawIcon(Icon::Light, {x, cy - 24}, 30, kCyan, 2);
	if (t.damage > .02) { paint.DrawIcon(Icon::Wrench, {x, cy - 66}, 26, t.damage > .4 ? kRed : kOrange, 2); paint.Text(Format("%.0f%%", t.damage * 100), x - 22, cy - 66, 17, kWhite, Font::Bold, Align::Right); }
}

void Ui::DrawMinimap(P2 c, float radius)
{
	const Telemetry& t = v->t;
	const float range = 260 + 1.2f * static_cast<float>(std::min(200.0, std::abs(t.kmh))), k = radius / range, s = std::sin(static_cast<float>(t.yaw)), co = std::cos(static_cast<float>(t.yaw));
	paint.Circle(c, radius + 8, kGraphite.A(.70f));
	auto local = [&](double x, double y) { const float dx = static_cast<float>(x - t.x), dy = static_cast<float>(y - t.y); return P2{(-dx * s + dy * co) * k, -(dx * co + dy * s) * k + radius * .28f}; }; // машина ниже середины: впереди видно дальше
	auto draw = [&](P2 a, P2 b, float w, const Color& col, float glow) { if (ClipToCircle(a, b, radius)) paint.Line({{c.x + a.x, c.y + a.y}, {c.x + b.x, c.y + b.y}}, w, col, false, glow); };
	for (int r = 0; r < static_cast<int>(v->net->Roads().size()); ++r)
	{
		const Road& road = v->net->Roads()[static_cast<size_t>(r)];
		for (size_t i = 0; i + 8 < road.samples.size() + (road.closed ? 8u : 0u); i += 8)
		{
			const RoadSample &a = road.samples[i], &b = road.samples[std::min(i + 8, road.samples.size() - 1) % road.samples.size()];
			if (std::abs(a.x - t.x) > range * 1.5 || std::abs(a.y - t.y) > range * 1.5) continue;
			draw(local(a.x, a.y), local(b.x, b.y), static_cast<float>(road.width) * k * 1.25f, r == t.road ? kOrange.A(.85f) : kWhite.A(.62f), 0);
		}
	}
	for (size_t i = 1; i < std::min<size_t>(route.size(), 90); ++i) draw(local(route[i - 1].x, route[i - 1].y), local(route[i].x, route[i].y), 5, kCyan, 5);
	for (const P2& q : t.rivals) { const P2 p = local(q.x, q.y); if (p.x * p.x + p.y * p.y < radius * radius) paint.Circle({c.x + p.x, c.y + p.y}, 5.5f, kRed); }
	paint.Arc(c, radius + 6, 0, 6.2832f, 2.4f, kCyan.A(.85f), kCyan.A(.85f), 8);
	const float cy = c.y + radius * .28f;
	const std::vector<P2> arrow = {{c.x, cy - 13}, {c.x + 9, cy + 9}, {c.x, cy + 4}, {c.x - 9, cy + 9}};
	paint.Poly({arrow[0], arrow[1], arrow[2]}, kOrange); paint.Poly({arrow[0], arrow[2], arrow[3]}, kOrange);
	paint.Text("N", c.x - s * (radius + 6), c.y - co * (radius + 6), 17, kWhite, Font::Bold, Align::Center);
	if (route.size() > 1)
	{
		// Подсказка: куда поворачивает путь через 60-120 метров.
		double run = 0, turn = 0;
		auto dir = [&](size_t i) { return std::atan2(route[i + 1].y - route[i].y, route[i + 1].x - route[i].x); };
		size_t near = 0;
		for (size_t i = 0; i + 2 < route.size() && run < 180; ++i)
		{
			run += Length(route[i + 1] - route[i]);
			if (run < 25) near = i;
			const double q = WrapAngle(dir(i + 1) - dir(near));
			if (std::abs(q) > .6) { turn = q; break; }
		}
		const Rect r{c.x - radius, c.y - radius - 74, radius * 2, 46};
		paint.Poly(Slant(r, 12), kGraphite.A(.8f));
		paint.Line(Slant(r, 12), 1.4f, kCyan, true);
		const float side = turn > 0 ? 1.f : -1.f, ax = r.x + 40;
		if (turn == 0) paint.Line({{ax, r.Cy() + 13}, {ax, r.Cy() - 12}, {ax - 8, r.Cy() - 4}, {ax, r.Cy() - 12}, {ax + 8, r.Cy() - 4}}, 3.4f, kCyan);
		else paint.Line({{ax - 8 * side, r.Cy() + 13}, {ax - 8 * side, r.Cy() - 5}, {ax + 11 * side, r.Cy() - 5}, {ax + 4 * side, r.Cy() - 12}, {ax + 11 * side, r.Cy() - 5}, {ax + 4 * side, r.Cy() + 2}}, 3.4f, kCyan);
		const double left = RoutePlanner::LengthOf(route);
		paint.Text((turn != 0 ? Format("%.0f ", std::round(run / 10) * 10) + Tr("unit.m") + "   " : "") + Num(left / 1000, 1) + " " + Tr("unit.km"), r.Right() - 24, r.Cy(), 20, kWhite, Font::Bold, Align::Right);
	}
}

void Ui::DrawPerformance(float x, float y)
{
	const Telemetry& t = v->t;
	const Rect r{x - 340, y, 340, 190};
	paint.Poly(Cut(r, 14), kGraphite.A(.72f));
	const double ms = std::max(.01, t.frameMs);
	std::vector<double> recent(t.frames.begin(), t.frames.end());
	const BenchResult b = Summarize(recent);
	paint.Text(Num(1000 / ms) + " FPS", r.x + 20, r.y + 28, 26, ms < 17 ? kGreen : ms < 34 ? kOrange : kRed, Font::Bold);
	paint.Text("1% low " + Num(b.low1), r.Right() - 20, r.y + 28, 17, kDim, Font::Medium, Align::Right);
	paint.Text(Format("GPU %.1f   CPU %.1f   RT %.1f ms", t.gpuMs, t.gameMs, t.renderMs), r.x + 20, r.y + 60, 16, kWhite);
	paint.Text(t.vramBudget > 0 ? Format("VRAM %.1f / %.1f GB", t.vramMb / 1024, t.vramBudget / 1024) : "VRAM -", r.x + 20, r.y + 84, 16, t.vramBudget > 0 && t.vramMb > .95 * t.vramBudget ? kRed : kWhite);
	const float base = r.Bottom() - 14, step = 300.f / 240;
	for (size_t i = 0; i < t.frames.size(); ++i)
	{
		const float h = std::min(t.frames[i] / 40, 1.f) * 74;
		paint.Fill({r.x + 20 + static_cast<float>(i) * step, base - h, step, h}, t.frames[i] < 17 ? kGreen.A(.8f) : t.frames[i] < 34 ? kOrange.A(.8f) : kRed.A(.8f));
	}
}

void Ui::DrawHud()
{
	const Telemetry& t = v->t;
	const Prefs& p = *v->prefs;
	// GPS живёт и при выключенном HUD.
	if (!route.empty())
	{
		if (Length2D(goal.x - t.x, goal.y - t.y) < 45 || Length2D(route.back().x - t.x, route.back().y - t.y) < 30) { route.clear(); Toast(Tr("map.arrived"), UiSound::Primary); }
		else if (!RoutePlanner::Trim(route, t.x, t.y) && clock > replanAt) { replanAt = clock + 2; SetDestination(*v, goal.x, goal.y); }
	}
	// Отсчёт звучит всегда.
	const int count = t.counting ? static_cast<int>(std::ceil(t.countdown)) : 0;
	if (count != lastCount) { if (count > 0) host.Play(UiSound::Beep); else if (lastCount > 0 && t.kind == EventKind::Race) { host.Play(UiSound::Go); A("v.go").value = 1; wasGo = true; } lastCount = count; }
	if (t.photo) { paint.Text(Tr("photo.help"), L, 1040, 18, kDim); return; }
	if (p.performance) DrawPerformance(R, 40);
	if (t.replay) { paint.Circle({L + 12, 70}, 9, std::fmod(clock, 1.0) < .6 ? kRed : kRed.A(.2f)); paint.Text(Tr("hud.replay"), L + 34, 70, 28, kWhite, Font::Display); return; }
	if (!p.hud) return;
	// На сверхшироком экране приборы держатся ближе к центру.
	const float side = std::max(0.f, (W - 1920) * .5f) * .55f, left = 60 + side, right = W - 60 - side;
	const float k = p.uiScale;
	auto anchor = [&](float x, float y) { paint.pivot = {x, y}; paint.scale = k; };
	anchor(right, 1050); DrawCluster(right - 170, 880);
	if (p.minimap && v->net) { anchor(left, 1050); DrawMinimap({left + 150, 880}, 142); }

	anchor(left, 40);
	auto plate = [&](const Rect& r) { paint.Poly(Slant(r, r.h * .22f), {kGraphite.A(.78f), kGraphite.A(.45f), kGraphite.A(.45f), kGraphite.A(.78f)}); };
	if (t.kind == EventKind::Race || t.kind == EventKind::Benchmark)
	{
		plate({left, 40, 330, 116});
		paint.Poly(Slant({left - 6, 40, 34, 116}, 25), kOrange);
		const std::string pos = Format("%d", t.position);
		paint.Text(pos, left + 46, 94, 86, kWhite, Font::Display);
		const float x = left + 56 + paint.Width(pos, 86, Font::Display);
		paint.Text("/ " + Format("%d", t.racers), x, 112, 32, kDim, Font::Display);
		paint.Text(Tr("race.lap"), left + 300, 74, 17, kDim, Font::Medium, Align::Right);
		paint.Text(Format("%d / %d", t.lap, t.laps), left + 296, 112, 32, kWhite, Font::Bold, Align::Right);
		anchor(W * .5f, 40);
		plate({W * .5f - 170, 40, 340, 84});
		paint.Text(Time(t.lapTime), W * .5f, 72, 44, kWhite, Font::Display, Align::Center);
		paint.Text(Tr("race.best") + "  " + (t.best > 0 ? Time(t.best) : "-:--.--"), W * .5f, 106, 17, kDim, Font::Medium, Align::Center);
	}
	else if (t.kind == EventKind::Drag)
	{
		anchor(W * .5f, 40);
		plate({W * .5f - 190, 40, 380, 92});
		paint.Text(t.staged ? Tr("drag.wait") : Num(t.dragTime, 3), W * .5f, 86, t.staged ? 34.f : 56.f, t.staged ? kRed : kGreen, Font::Display, Align::Center);
	}
	else if (t.kind == EventKind::Drift)
	{
		anchor(W * .5f, 40);
		plate({W * .5f - 210, 40, 420, 96});
		paint.Text(Group(static_cast<int>(Value("drift", static_cast<float>(t.drift), .3f))), W * .5f, 78, 52, kWhite, Font::Display, Align::Center);
		if (t.target > 0)
		{
			paint.Text(Tr("career.target") + " " + Group(static_cast<int>(t.target)), W * .5f, 116, 17, kDim, Font::Medium, Align::Center);
			paint.Fill({W * .5f - 190, 134, 380, 3}, kWhite.A(.15f)); paint.Fill({W * .5f - 190, 134, 380 * std::clamp(static_cast<float>(t.drift / t.target), 0.f, 1.f), 3}, kOrange);
		}
		if (t.driftNow > 0) { paint.Text("+" + Group(static_cast<int>(t.driftNow)), W * .5f, 188, 40, kOrange, Font::Display, Align::Center); paint.Text("x" + Num(t.driftMultiplier, 1) + "   " + Format("%.0f", t.driftAngle * 180 / kPi) + " " + Tr("unit.deg"), W * .5f, 224, 22, kWhite, Font::Bold, Align::Center); }
	}
	if (t.left >= 0) { anchor(left, 40); plate({left, 40, 210, 70}); paint.DrawIcon(Icon::Clock, {left + 44, 75}, 30, t.left < 10 ? kRed : kCyan, 2); paint.Text(Format("%d:%02d", static_cast<int>(t.left) / 60, static_cast<int>(t.left) % 60), left + 72, 75, 36, t.left < 10 ? kRed : kWhite, Font::Display); }
	if (t.kind == EventKind::TestDrive) { anchor(W * .5f, 40); paint.Text(Tr("kind.test") + "  /  " + Shown().name, W * .5f, 70, 24, kWhite, Font::Bold, Align::Center); }
	paint.scale = 1; paint.pivot = {};

	if (count > 0)
	{
		const float f = static_cast<float>(t.countdown - std::floor(t.countdown)), q = 1 + .5f * Ease(f);
		for (int i = 0; i < 3; ++i) { const Rect r{W * .5f - 150 + static_cast<float>(i) * 102, 250, 96, 22}; const bool on = i < 4 - count; if (on) paint.Glow(Slant(r, 8), 18, kRed.A(.6f)); paint.Poly(Slant(r, 8), on ? kRed : kGraphite.A(.7f)); }
		paint.Text(Format("%d", count), W * .5f, 380, 170 * q, kWhite.A(1 - .55f * (1 - std::min(1.f, f * 3))), Font::Display, Align::Center);
	}
	else if (wasGo)
	{
		Anim& go = A("v.go");
		go.value -= static_cast<float>(dtNow) / 1.1f;
		if (go.value <= 0) wasGo = false;
		else { for (int i = 0; i < 3; ++i) { const Rect r{W * .5f - 150 + static_cast<float>(i) * 102, 250, 96, 22}; paint.Glow(Slant(r, 8), 18, kGreen.A(.6f * go.value)); paint.Poly(Slant(r, 8), kGreen.A(go.value)); } paint.Text(Tr("race.go"), W * .5f, 380, 150 * (1.25f - .25f * go.value), kGreen.A(Smooth(go.value * 1.6f)), Font::Display, Align::Center); }
	}
	if (t.wrongWay && std::fmod(clock, .8) < .55) { const Rect r{W * .5f - 330, 300, 660, 74}; paint.Glow(Slant(r, 18), 22, kRed.A(.5f)); paint.Poly(Slant(r, 18), kRed.A(.9f)); paint.DrawIcon(Icon::Warn, {r.x + 60, r.Cy()}, 38, kWhite, 2.6f); paint.Text(Tr("race.wrong"), r.Cx() + 20, r.Cy(), 32, kWhite, Font::Display, Align::Center); }
	if (t.stalled) paint.Text(Tr("hud.stalled"), W * .5f, 700, 26, kRed, Font::Bold, Align::Center);
}
}
