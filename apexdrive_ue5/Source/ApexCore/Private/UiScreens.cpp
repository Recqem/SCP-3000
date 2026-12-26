#include "CarRig.h"
#include "Ui.h"

namespace apex::ui
{
static const char* kRoads[] = {"circuit", "city", "ring", "touge"};
static const char* kBrands[] = {"", "BMW", "Audi", "Mercedes", "Apex"};
static const int kPrices[] = {0, 60000, 130000, 1 << 30};
static const double kSkills[] = {.80, .90, .98};

void Ui::DrawMain()
{
	Shade(.90f, 0, .35f, .75f);
	paint.Poly({{0, 0}, {L + 800, 0}, {L + 570, 1080}, {0, 1080}}, {kGraphite.A(.50f), kGraphite.A(.10f), kGraphite.A(.10f), kGraphite.A(.62f)});
	paint.Line({{L + 800, 0}, {L + 570, 1080}}, 1.4f, kCyan.A(.35f), false, 10);
	Logo(L, 150, 76, clock);
	Wallet();

	struct Entry { const char* id; Icon icon; };
	static const Entry entries[] = {{"continue", Icon::Play}, {"new", Icon::Flag}, {"free", Icon::Road}, {"career", Icon::Trophy}, {"garage", Icon::Garage}, {"shop", Icon::Cart}, {"tuning", Icon::Wrench}, {"settings", Icon::Gear}, {"exit", Icon::Exit}};
	for (int i = 0; i < 9; ++i)
	{
		const std::string id = std::string("main.") + entries[i].id;
		const float in0 = Ease(static_cast<float>((menuTime - .25 - i * .045) / .35)); // кнопки выезжают по очереди
		const P2 keep = paint.offset;
		const float a = paint.alpha;
		paint.offset.x -= 60 * (1 - in0); paint.alpha *= in0;
		const std::string note = i == 3 ? Format("%d / %d", v->career->Total(), static_cast<int>(CareerEvents().size()) * 3) : i == 4 ? Format("%d", static_cast<int>(v->profile->cars.size())) : "";
		const bool click = Button(id, {L, 272 + static_cast<float>(i) * 74, 480, 62}, Tr(id), entries[i].icon, i == 0, i != 0 || v->prefs->started, note);
		paint.offset = keep; paint.alpha = a;
		if (!click) continue;
		auto go = [&](Screen s) { history = {Screen::Main}; Open(s); };
		switch (i)
		{
		case 0: paused = false; history.clear(); next = screen = Screen::Hud; shift = 1; host.Continue(); return;
		case 1:
			if (v->prefs->started) Ask(Tr("new.title"), Tr("new.text"), Tr("new.yes"), [this] { host.NewGame(); Launch(EventSetup()); });
			else { host.NewGame(); Launch(EventSetup()); return; }
			break;
		case 2: go(Screen::FreeRoam); break;
		case 3: go(Screen::Career); break;
		case 4: host.ShowCar(v->profile->current); orbit = Orbit(); go(Screen::Garage); break;
		case 5: host.ShowCar(v->profile->current); orbit = Orbit(); go(Screen::Showroom); break;
		case 6: host.ShowCar(v->profile->current); orbit = Orbit(); go(Screen::Tuning); break;
		case 7: go(Screen::Settings); break;
		default: Ask(Tr("exit.title"), Tr("exit.text"), Tr("main.exit"), [this] { host.Quit(); }); break;
		}
	}
	// Машина в кадре: имя и главные числа.
	const CarSpec& car = Shown();
	const float show = Smooth(static_cast<float>((std::fmod(menuTime, kShowSeconds) - .8) / .6)) * (1 - static_cast<float>(MenuFade(menuTime)));
	const float a = paint.alpha;
	paint.alpha *= show;
	paint.Text(car.name, R, 858, 46, kWhite, Font::Display, Align::Right);
	const CarFacts& f = FactsOf(car);
	float x = R;
	for (const std::string& s : {Speed(f.vmax), Num(f.to100, 1) + " " + Tr("unit.sec"), Num(f.hp) + " " + Tr("unit.hp")})
	{
		const float w = paint.Width(s, 21, Font::Bold) + 44;
		x -= w;
		paint.Poly(Slant({x, 900, w, 40}, 12), kSteel.A(.80f));
		paint.Text(s, x + w * .5f, 920, 21, kWhite, Font::Bold, Align::Center);
		x -= 8;
	}
	paint.alpha = a;
	for (int i = 0; i < kShots; ++i) // какой ракурс идёт
	{
		const int now = static_cast<int>(std::fmod(menuTime, kShowSeconds) / kShotSeconds);
		const float px = R - 46 * static_cast<float>(kShots - i), t = i < now ? 1.f : i == now ? static_cast<float>(std::fmod(menuTime, kShotSeconds) / kShotSeconds) : 0.f;
		paint.Fill({px, 962, 38, 3}, kWhite.A(.2f));
		paint.Fill({px, 962, 38 * t, 3}, kCyan);
	}
	Footer();
}

void Ui::DrawCareer()
{
	Shade(.80f, .55f, .6f, .75f);
	Header(Tr("main.career"), Tr("career.note"));
	Wallet();
	const auto& all = CareerEvents();
	const int need = NextEvent(*v->career);
	const float gap = 20, w = (R - L - 3 * gap) / 4, h = 180;
	const EventSetup* chosen = nullptr;
	int chosenIndex = 0;
	for (int i = 0; i < static_cast<int>(all.size()); ++i)
	{
		const CareerEvent& e = all[static_cast<size_t>(i)];
		const std::string id = std::string("career.") + e.id;
		const Rect r{L + static_cast<float>(i % 4) * (w + gap), 186 + static_cast<float>(i / 4) * (h + gap), w, h};
		const bool open = Unlocked(*v->career, i);
		const Hit hit = Touch(id, r, open);
		const float hv = Smooth(A(id).hover), pr = A(id).press;
		const std::vector<P2> p = Cut(r.Grow(3 * hv - 4 * pr), 20);
		if (hv > 0) paint.Glow(p, 20, kCyan.A(.40f * hv));
		const Color c = open ? Mix(kSteel.A(.86f), Hex(0x0D4252, .95f), hv) : kGraphite.A(.62f);
		paint.Poly(p, {c, c, Mix(c, kGraphite, .3f), Mix(c, kGraphite, .6f), Mix(c, kGraphite, .6f), Mix(c, kGraphite, .3f)});
		paint.Line(p, 1.3f, Mix(i == need ? kOrange : kWhite.A(.12f), kCyan, hv), true);
		const Icon icon = !open ? Icon::Lock : e.setup.kind == EventKind::Drag ? Icon::Clock : e.setup.kind == EventKind::Drift ? Icon::Drift : Icon::Flag;
		paint.DrawIcon(icon, {r.x + 42, r.y + 44}, 34, open ? (i == need ? kOrange : kCyan) : kDim.A(.6f), 2);
		paint.Text(Tr(std::string("event.") + e.id), r.x + 74, r.y + 36, 23, open ? kWhite : kDim, Font::Bold);
		const std::string kind = e.setup.kind == EventKind::Drag ? "kind.drag" : e.setup.kind == EventKind::Drift ? "kind.drift" : "kind.race";
		paint.Text(Tr(kind) + "  /  " + Tr("road." + e.setup.road), r.x + 74, r.y + 66, 17, kDim);
		if (open)
		{
			Stars(r.x + 28, r.Bottom() - 38, 24, v->career->Stars(i));
			if (e.setup.rain > .3) paint.DrawIcon(Icon::Rain, {r.x + 136, r.Bottom() - 38}, 24, kCyan, 1.8f);
			paint.Text((v->career->Stars(i) >= 3 ? Tr("career.done") : "+" + Group(e.bonus) + " " + Tr("unit.credits")), r.Right() - 24, r.Bottom() - 38, 19, v->career->Stars(i) >= 3 ? kGreen : kOrange, Font::Bold, Align::Right);
		}
		else paint.Text(Tr("career.need") + " " + Format("%d", e.stars), r.x + 28, r.Bottom() - 38, 19, kDim);
		if (hit.focused || (!chosen && i == std::max(0, need))) { chosen = &e.setup; chosenIndex = i; }
		if (hit.click) { host.Play(UiSound::Primary); Launch(e.setup); return; }
	}
	// Подробности выбранного события и быстрая гонка.
	const Rect d{L, 802, 1100, 158};
	Panel(d);
	if (chosen)
	{
		const CareerEvent& e = all[static_cast<size_t>(chosenIndex)];
		paint.Text(Tr(std::string("event.") + e.id), d.x + 36, d.y + 44, 30, kWhite, Font::Display);
		std::string line = Tr("road." + chosen->road);
		if (chosen->kind == EventKind::Race) line += "   " + (chosen->road == "touge" ? Tr("race.sprint") : Tr("race.laps") + " " + Format("%d", chosen->laps)) + "   " + Tr("race.rivals") + " " + Format("%d", chosen->opponents);
		if (chosen->kind == EventKind::Drift) line += "   " + Tr("career.target") + " " + Group(static_cast<int>(chosen->target)) + "   " + Format("%d ", static_cast<int>(chosen->seconds)) + Tr("unit.sec");
		if (chosen->kind == EventKind::Drag) line += "   402 " + Tr("unit.m");
		paint.Text(line, d.x + 36, d.y + 86, 20, kDim);
		paint.Text(Tr(chosen->kind == EventKind::Drift ? "career.rule.drift" : chosen->kind == EventKind::Drag ? "career.rule.drag" : "career.rule.race"), d.x + 36, d.y + 120, 18, kDim);
		paint.Text(Format("%02d:%02d", static_cast<int>(chosen->hour), static_cast<int>(std::fmod(chosen->hour, 1) * 60)), d.Right() - 36, d.y + 44, 26, kCyan, Font::Bold, Align::Right);
	}
	if (Button("career.quick", {L + 1130, 802, R - L - 1130, 70}, Tr("career.quick"), Icon::Flag)) { history.push_back(Screen::Career); roam = quick; Open(Screen::FreeRoam); }
	if (Button("career.garage", {L + 1130, 890, R - L - 1130, 70}, Tr("main.garage"), Icon::Garage)) { history.push_back(Screen::Career); host.ShowCar(v->profile->current); orbit = Orbit(); Open(Screen::Garage); }
	Footer();
}

// Свободная езда и быстрый заезд: один экран, отличается набор строк.
void Ui::DrawFreeRoam()
{
	Shade(.88f, 0, .5f, .75f);
	const bool race = roam.kind == EventKind::Race;
	Header(Tr(race ? "career.quick" : "main.free"), Tr(race ? "quick.note" : "free.note"));
	Wallet();
	float y = 186;
	const float step = 60;
	auto cycle = [](int i, int d, int n) { return (i + d + n) % n; };
	static const EventKind kinds[] = {EventKind::FreeRoam, EventKind::Race, EventKind::Drag, EventKind::Drift};
	static const char* kindNames[] = {"kind.free", "kind.race", "kind.drag", "kind.drift"};
	int k = 0;
	for (int i = 0; i < 4; ++i) if (kinds[i] == roam.kind) k = i;
	if (const int d = Row("free.kind", y, Tr("free.kind"), Tr(kindNames[k]))) { roam.kind = kinds[cycle(k, d, 4)]; if (roam.kind == EventKind::Drag) roam.road = "drag"; else if (roam.road == "drag") roam.road = roam.kind == EventKind::FreeRoam ? "city" : "circuit"; }
	y += step;
	if (roam.kind != EventKind::Drag)
	{
		int r = 0;
		for (int i = 0; i < 4; ++i) if (roam.road == kRoads[i]) r = i;
		if (const int d = Row("free.road", y, Tr(roam.kind == EventKind::FreeRoam ? "free.where" : "race.road"), Tr(std::string("road.") + kRoads[r]))) roam.road = kRoads[cycle(r, d, 4)];
		y += step;
	}
	if (roam.kind == EventKind::Race)
	{
		const bool sprint = roam.road == "touge";
		if (const int d = Row("free.laps", y, Tr("race.laps"), sprint ? Tr("race.sprint") : Format("%d", roam.laps), -1, !sprint)) roam.laps = std::clamp(roam.laps + d, 1, 20);
		y += step;
		if (const int d = Row("free.rivals", y, Tr("race.rivals"), Format("%d", roam.opponents))) roam.opponents = std::clamp(roam.opponents + d, 0, 11);
		y += step;
	}
	if (roam.kind == EventKind::Race || roam.kind == EventKind::Drag)
	{
		int s = 1;
		for (int i = 0; i < 3; ++i) if (std::abs(kSkills[i] - roam.skill) < .01) s = i;
		if (const int d = Row("free.skill", y, Tr("race.skill"), Tr("skill." + std::to_string(s)))) roam.skill = kSkills[std::clamp(s + d, 0, 2)];
		y += step;
	}
	if (const int d = Row("free.hour", y, Tr("free.hour"), roam.hour < 0 ? Tr("free.asis") : Format("%02d:00", static_cast<int>(roam.hour)))) roam.hour = roam.hour < 0 ? (d > 0 ? 0 : 23) : roam.hour + d > 23 || roam.hour + d < 0 ? -1 : roam.hour + d;
	y += step;
	const int w = roam.rain < 0 ? 0 : roam.rain < .1 ? 1 : roam.rain < .6 ? 2 : 3;
	if (const int d = Row("free.rain", y, Tr("free.weather"), Tr("weather." + std::to_string(w)))) { static const double rain[] = {-1, 0, .4, .9}; roam.rain = rain[cycle(w, d, 4)]; }
	y += step;
	if (const int d = Row("free.traffic", y, Tr("game.traffic"), Format("%d", v->prefs->traffic), static_cast<float>(v->prefs->traffic) / 120)) { v->prefs->traffic = std::clamp(v->prefs->traffic + d * 10, 0, 120); host.ApplyPrefs(); host.Save(); }
	// Своя машина.
	const Rect p{R - 520, 186, 520, 356};
	Panel(p);
	const CarSpec* own = FindCar(v->profile->current);
	CarPicture(v->profile->current, {p.x + 30, p.y + 24, 460, 230});
	if (own) { paint.Text(own->name, p.x + 34, p.y + 284, 25, kWhite, Font::Bold); Badge(ClassOf(ApplyTuning(*own, v->profile->cars[own->id].tuning)), p.Right() - 78, p.y + 284, 32); }
	paint.Text(Tr("free.yourcar"), p.x + 34, p.y + 320, 18, kDim);
	if (Button("free.start", {R - 520, 566, 520, 74}, Tr("free.start"), Icon::Play, true)) { if (roam.kind == EventKind::Race) quick = roam; roam.career = -1; roam.seconds = 0; Launch(roam); return; }
	if (Button("free.garage", {R - 520, 654, 520, 62}, Tr("pause.car"), Icon::Swap)) { history.push_back(Screen::FreeRoam); host.ShowCar(v->profile->current); orbit = Orbit(); Open(Screen::Garage); }
	Footer();
}

void Ui::DrawGarage()
{
	OrbitInput(true);
	const CarSpec& base = Shown();
	Profile& me = *v->profile;
	if (orbit.inside)
	{
		Shade(0, 0, .4f, .7f);
		Header(base.name, Tr("garage.inside"));
		if (Button("garage.outside", {L, 890, 420, 62}, Tr("garage.leave"), Icon::Back)) orbit = Orbit();
		if (Button("garage.engine", {L + 440, 890, 420, 62}, Tr(v->engine ? "garage.stop" : "garage.start"), Icon::Engine)) host.ToggleEngine();
		Footer(true);
		return;
	}
	Shade(.72f, .45f, .5f, .8f);
	Header(Tr("main.garage"), base.name);
	Wallet();
	const bool body = FindRig(base.id) != nullptr; // у процедурных машин нет ни салона, ни дверей
	const float bw = 420, bh = 56, step = 66;
	float y = 186;
	auto put = [&](const char* id, const std::string& label, Icon icon, bool primary = false, bool enabled = true) { const bool c = Button(std::string("garage.") + id, {L, y, bw, bh}, label, icon, primary, enabled); y += step; return c; };
	if (put("drive", Tr("garage.drive"), Icon::Play, true)) { roam = EventSetup(); Launch(roam); return; }
	if (put("doors", Tr(v->doors ? "garage.close" : "garage.open"), Icon::Door, false, body)) host.ToggleDoors();
	if (put("seat", Tr("garage.seat"), Icon::Seat, false, body)) { orbit.inside = true; orbit.yaw = orbit.yawGoal = 0; orbit.pitch = orbit.pitchGoal = 17; host.Play(UiSound::Whoosh); }
	if (put("engine", Tr(v->engine ? "garage.stop" : "garage.start"), Icon::Engine)) host.ToggleEngine();
	if (put("lights", Tr(v->lights ? "garage.lightsoff" : "garage.lightson"), Icon::Light)) host.SetLights(!v->lights);
	if (put("paint", Tr("garage.paint"), Icon::Paint)) { history.push_back(Screen::Garage); Open(Screen::Paint); }
	if (put("tuning", Tr("main.tuning"), Icon::Wrench)) { history.push_back(Screen::Garage); Open(Screen::Tuning); }
	if (put("shop", Tr("main.shop"), Icon::Cart)) { history.push_back(Screen::Garage); Open(Screen::Showroom); }

	const auto own = me.cars.find(base.id);
	const CarSpec car = own != me.cars.end() ? ApplyTuning(base, own->second.tuning) : base;
	FactsPanel({R - 440, 186, 440, 486}, car);

	// Лента своих машин.
	const float cw = 250, ch = 156, strip = 762;
	const int n = static_cast<int>(me.cars.size()), fit = std::max(1, static_cast<int>((R - L) / (cw + 14)));
	int i = 0, at = 0;
	for (const auto& pair : me.cars) { if (focus == "own." + pair.first) at = i; ++i; }
	scrollGoal = static_cast<float>(std::clamp(at - fit / 2, 0, std::max(0, n - fit)));
	scroll += (scrollGoal - scroll) * (1 - std::exp(-static_cast<float>(dtNow) * 10));
	i = 0;
	for (const auto& pair : me.cars)
	{
		const Rect r{L + (static_cast<float>(i++) - scroll) * (cw + 14), strip, cw, ch};
		if (r.Right() < L - 4 || r.x > R) continue;
		const float edge = std::clamp(std::min((r.Right() - L) / cw, (R + 8 - r.x) / cw), 0.f, 1.f), keep = paint.alpha;
		paint.alpha *= edge;
		const std::string id = "own." + pair.first;
		const bool on = pair.first == me.current;
		const Hit h = Touch(id, r);
		const float hv = Smooth(A(id).hover);
		const auto p = Cut(r, 16);
		if (hv > 0) paint.Glow(p, 18, kCyan.A(.4f * hv));
		paint.Poly(p, Mix(kSteel.A(.78f), Hex(0x0D4252, .92f), hv));
		CarPicture(pair.first, {r.x + 18, r.y + 8, cw - 36, (cw - 36) * .5f});
		const CarSpec* c = FindCar(pair.first);
		paint.Text(c ? c->name : pair.first, r.x + 16, r.Bottom() - 20, 16, kWhite, Font::Bold);
		paint.Line(p, 1.6f, on ? kOrange : Mix(kWhite.A(.12f), kCyan, hv), true);
		paint.alpha = keep;
		if (h.click && !on) { host.Play(UiSound::Primary); me.current = pair.first; host.ShowCar(pair.first); host.Save(); }
	}
	Footer(true);
}

void Ui::DrawPaint()
{
	OrbitInput(true);
	Shade(.85f, 0, .5f, .75f);
	Header(Tr("garage.paint"), Shown().name);
	Wallet();
	OwnedCar& car = v->profile->cars[v->profile->current];
	auto done = [&] { host.RefreshPaint(); host.Save(); };
	struct Swatch { uint32_t rgb; float metal, rough; };
	static const Swatch swatches[] = {{0x0B0C0E, .3f, .22f}, {0x3A3F46, .7f, .30f}, {0x8C939C, .8f, .28f}, {0xF2F3F5, .05f, .25f}, {0x8E0C10, .35f, .25f}, {0xD81E1E, .1f, .22f}, {0xFF6200, .25f, .25f}, {0xF2B200, .15f, .25f},
		{0x1F5C2E, .5f, .28f}, {0x7ACB1E, .2f, .25f}, {0x00A6A6, .5f, .26f}, {0x0E3E8C, .5f, .25f}, {0x1E7BFF, .3f, .24f}, {0x2A1550, .6f, .28f}, {0x6D28C9, .4f, .26f}, {0x5A3A22, .7f, .32f}, {0x2B3138, .1f, .75f}, {0x24402F, .1f, .72f}};
	auto linear = [](uint32_t rgb, int i) { return static_cast<float>(std::pow(((rgb >> (16 - 8 * i)) & 255) / 255.0, 2.2)); };
	for (int i = 0; i < 18; ++i)
	{
		const std::string id = "paint.s" + std::to_string(i);
		const Rect r{L + static_cast<float>(i % 9) * 100, 190 + static_cast<float>(i / 9) * 78, 92, 64};
		const Hit h = Touch(id, r);
		const float hv = Smooth(A(id).hover);
		const auto p = Slant(r.Grow(3 * hv), 16);
		const Color c = Hex(swatches[i].rgb);
		const bool on = std::abs(car.color[0] - linear(swatches[i].rgb, 0)) + std::abs(car.color[1] - linear(swatches[i].rgb, 1)) + std::abs(car.color[2] - linear(swatches[i].rgb, 2)) < .01f;
		if (hv > 0) paint.Glow(p, 16, kCyan.A(.5f * hv));
		paint.Poly(p, {Mix(c, kWhite, .35f), c, Mix(c, kGraphite, .45f), c});
		paint.Line(p, on ? 2.6f : 1.2f, on ? kOrange : Mix(kWhite.A(.25f), kCyan, hv), true);
		if (h.click) { for (int k = 0; k < 3; ++k) car.color[k] = linear(swatches[i].rgb, k); car.metallic = swatches[i].metal; car.roughness = swatches[i].rough; host.Play(UiSound::Select); done(); }
	}
	float y = 372;
	static const char* rgb[] = {"paint.r", "paint.g", "paint.b"};
	for (int i = 0; i < 3; ++i, y += 58)
	{
		const float s = std::pow(std::max(0.f, car.color[i]), 1 / 2.2f);
		if (const int d = Row(rgb[i], y, Tr(rgb[i]), Format("%.0f%%", s * 100), s)) { car.color[i] = std::pow(std::clamp(s + static_cast<float>(d) * .05f, 0.f, 1.f), 2.2f); done(); }
	}
	if (const int d = Row("paint.metal", y, Tr("paint.metal"), Format("%.0f%%", car.metallic * 100), car.metallic)) { car.metallic = std::clamp(car.metallic + static_cast<float>(d) * .1f, 0.f, 1.f); done(); }
	y += 58;
	if (const int d = Row("paint.matte", y, Tr("paint.matte"), Format("%.0f%%", car.roughness * 100), car.roughness)) { car.roughness = std::clamp(car.roughness + static_cast<float>(d) * .05f, .05f, .9f); done(); }
	y += 58;
	if (const int d = Row("paint.livery", y, Tr("paint.livery"), Tr("livery." + std::to_string(std::clamp(car.livery, 0, 3))))) { car.livery = (car.livery + d + 4) % 4; done(); }
	Footer(true);
}

void Ui::DrawTuning()
{
	OrbitInput(true);
	Shade(.85f, .45f, .5f, .75f);
	Header(Tr("main.tuning"), Shown().name);
	Wallet();
	Profile& me = *v->profile;
	OwnedCar& own = me.cars[me.current];
	Tuning& t = own.tuning;
	const CarSpec* base = FindCar(me.current);
	if (!base) return;
	if (in.prevTab) { tuneTab = (tuneTab + 2) % 3; focus.clear(); host.Play(UiSound::Tab); }
	if (in.nextTab) { tuneTab = (tuneTab + 1) % 3; focus.clear(); host.Play(UiSound::Tab); }
	static const char* tabs[] = {"tune.parts", "tune.setup", "tune.wheels"};
	for (int i = 0; i < 3; ++i) if (Chip(tabs[i], {L + static_cast<float>(i) * 236, 182, 224, 46}, Tr(tabs[i]), tuneTab == i)) tuneTab = i;

	CarSpec now = ApplyTuning(*base, t), after = now;
	bool preview = false;
	auto changed = [&] { host.RefreshCar(); host.Save(); };
	if (tuneTab == 0)
	{
		struct Part { const char* id; int Tuning::*member; Icon icon; };
		static const Part parts[] = {{"part.engine", &Tuning::engine, Icon::Engine}, {"part.tires", &Tuning::tires, Icon::Tire}, {"part.brakes", &Tuning::brakes, Icon::Brake}, {"part.weight", &Tuning::weight, Icon::Weight}, {"part.gearbox", &Tuning::gearbox, Icon::Gearbox}, {"part.aero", &Tuning::aero, Icon::Wing}};
		for (int i = 0; i < 6; ++i)
		{
			const Part& q = parts[i];
			const int level = t.*q.member, cost = level < 3 ? UpgradePrice(*base, level + 1) : 0;
			const Rect r{L + static_cast<float>(i % 2) * 456, 252 + static_cast<float>(i / 2) * 176, 440, 160};
			const Hit h = Touch(q.id, r, level < 3);
			const float hv = Smooth(A(q.id).hover), pr = A(q.id).press;
			const auto p = Cut(r.Grow(3 * hv - 4 * pr), 18);
			if (hv > 0) paint.Glow(p, 18, kCyan.A(.4f * hv));
			paint.Poly(p, Mix(kSteel.A(.82f), Hex(0x0D4252, .94f), hv));
			paint.Line(p, 1.3f, Mix(kWhite.A(.12f), kCyan, hv), true);
			paint.DrawIcon(q.icon, {r.x + 54, r.y + 56}, 56, Mix(kCyan, kWhite, hv), 2.2f);
			paint.Text(Tr(q.id), r.x + 104, r.y + 42, 24, kWhite, Font::Bold);
			paint.Text(level >= 3 ? Tr("tune.max") : Tr(std::string(q.id) + ".gain"), r.x + 104, r.y + 74, 17, level >= 3 ? kGreen : kDim);
			for (int k = 0; k < 3; ++k) paint.Poly(Slant({r.x + 26 + static_cast<float>(k) * 62, r.Bottom() - 42, 56, 14}, 6), k < level ? kOrange : kWhite.A(.14f));
			if (level < 3) paint.Text(Group(cost) + " " + Tr("unit.credits"), r.Right() - 24, r.Bottom() - 35, 21, me.money >= cost ? kWhite : kRed, Font::Bold, Align::Right);
			if (h.focused && level < 3) { Tuning next1 = t; ++(next1.*q.member); after = ApplyTuning(*base, next1); preview = true; }
			if (h.click)
			{
				if (Upgrade(me, q.member)) { host.Play(UiSound::Upgrade); Toast(Tr(q.id) + ": " + Tr("tune.level") + " " + std::to_string(level + 1)); changed(); }
				else Toast(Tr("shop.nomoney"), UiSound::Deny, true);
			}
		}
	}
	else if (tuneTab == 1)
	{
		struct Knob { const char* id; double Tuning::*member; double lo, hi, step; int kind; }; // 0 проценты, 1 проценты со знаком, 2 миллиметры, 3 число
		static const Knob knobs[] = {{"setup.final", &Tuning::finalDriveScale, .8, 1.2, .02, 3}, {"setup.bias", &Tuning::brakeBias, .4, .8, .01, 0}, {"setup.grip", &Tuning::camberGrip, -.03, .03, .005, 1}, {"setup.springs", &Tuning::springs, .7, 1.6, .05, 0},
			{"setup.dampers", &Tuning::dampers, .6, 1.6, .05, 0}, {"setup.arbf", &Tuning::antiRollFront, .4, 1.8, .05, 0}, {"setup.arbr", &Tuning::antiRollRear, .4, 1.8, .05, 0}, {"setup.height", &Tuning::rideHeight, -.04, .03, .005, 2}};
		float y = 252;
		for (const Knob& k : knobs)
		{
			double& x = t.*k.member;
			const std::string text = k.kind == 0 ? Format("%.0f%%", x * 100) : k.kind == 1 ? Num(x * 100, 1) + "%" : k.kind == 2 ? Format("%+.0f ", x * 1000) + Tr("unit.mm") : Num(x, 2);
			if (const int d = Row(k.id, y, Tr(k.id), text, static_cast<float>((x - k.lo) / (k.hi - k.lo)))) { x = Clamp(std::round((x + d * k.step) / k.step) * k.step, k.lo, k.hi); changed(); }
			y += 58;
		}
		if (Button("setup.reset", {L, y + 10, 420, 56}, Tr("setup.reset"), Icon::Restart))
		{
			const Tuning clean;
			for (const Knob& k : knobs) t.*k.member = clean.*k.member;
			changed();
		}
	}
	else
	{
		paint.Text(Tr("wheels.note") + " " + Group(kWheelPrice) + " " + Tr("unit.credits"), L, 262, 20, kDim);
		std::vector<std::string> sets = {""};
		for (const CarRig& rig : Rigs()) if (rig.id != me.current) sets.push_back(rig.id);
		int i = 0;
		for (const std::string& set : sets)
		{
			const Rect r{L + static_cast<float>(i % 3) * 304, 288 + static_cast<float>(i / 3) * 62, 294, 52};
			const std::string id = "wheels." + (set.empty() ? "stock" : set);
			const CarSpec* donor = FindCar(set);
			std::string name = donor ? donor->name : Tr("wheels.stock");
			const Hit h = Touch(id, r);
			const float hv = Smooth(A(id).hover);
			const bool on = own.wheels == set;
			const auto p = Slant(r, 12);
			if (hv > 0) paint.Glow(p, 12, kCyan.A(.35f * hv));
			paint.Poly(p, Mix(kSteel.A(.78f), Hex(0x0D4252, .94f), hv));
			paint.Line(p, 1.3f, on ? kOrange : Mix(kWhite.A(.1f), kCyan, hv), true);
			paint.DrawIcon(on ? Icon::Check : Icon::Tire, {r.x + 34, r.Cy()}, 26, on ? kOrange : kCyan, 1.8f);
			float size = 18;
			while (size > 11 && paint.Width(name, size, Font::Bold) > r.w - 76) size -= 1;
			paint.Text(name, r.x + 56, r.Cy(), size, kWhite, Font::Bold);
			if (h.click && !on) { if (FitWheels(me, set)) { host.Play(UiSound::Upgrade); changed(); } else Toast(Tr("shop.nomoney"), UiSound::Deny, true); }
			++i;
		}
	}
	FactsPanel({R - 440, 186, 440, 486}, now, preview ? &after : nullptr);
	Footer(true);
}

void Ui::DrawShowroom()
{
	OrbitInput(true);
	Shade(.92f, .35f, .55f, .75f);
	Header(Tr("main.shop"), Tr("shop.note"));
	Wallet();
	Profile& me = *v->profile;
	float x = L;
	for (int i = 0; i < 5; ++i)
	{
		const std::string id = "shop.b" + std::to_string(i), label = i == 0 ? Tr("shop.all") : i == 4 ? Tr("shop.other") : kBrands[i];
		const float w = paint.Width(label, 18, Font::Bold) + 48;
		if (Chip(id, {x, 180, w, 42}, label, brand == i)) { brand = i; scroll = scrollGoal = 0; }
		x += w + 8;
	}
	if (Chip("shop.price", {x + 12, 180, 200, 42}, Tr("shop.price" + std::to_string(price)), price != 0)) { price = (price + 1) % 4; scroll = scrollGoal = 0; }
	if (Chip("shop.class", {x + 220, 180, 170, 42}, klass == 0 ? Tr("shop.anyclass") : Tr("shop.class") + " " + "DCBASX"[klass - 1], klass != 0)) { klass = (klass + 1) % 7; scroll = scrollGoal = 0; }

	std::vector<const CarSpec*> cars;
	for (const CarSpec& c : Catalog())
	{
		const std::string b = BrandOf(c);
		const bool main = b == "BMW" || b == "Audi" || b == "Mercedes";
		if (brand > 0 && (brand == 4 ? main : b != kBrands[brand])) continue;
		if (price > 0 && (c.price > kPrices[price] || c.price <= kPrices[price - 1] - (price == 1 ? 1 : 0))) continue;
		if (klass > 0 && static_cast<int>(ClassOf(c)) != klass - 1) continue;
		cars.push_back(&c);
	}
	std::sort(cars.begin(), cars.end(), [](const CarSpec* a, const CarSpec* b) { return a->price < b->price; });

	const float cw = 316, ch = 214, gap = 14;
	const Rect clip{L - 10, 236, 3 * (cw + gap) + 10, 740};
	const int rows = (static_cast<int>(cars.size()) + 2) / 3;
	const float deepest = std::max(0.f, static_cast<float>(rows) * (ch + gap) - clip.h + 8);
	if (clip.Has(in.mouse) && in.wheel != 0) scrollGoal -= in.wheel * 110;
	for (int i = 0; i < static_cast<int>(cars.size()); ++i)
		if (in.gamepad && focus == "card." + cars[static_cast<size_t>(i)]->id) { const float top = static_cast<float>(i / 3) * (ch + gap); scrollGoal = std::clamp(scrollGoal, top + ch + gap - clip.h, top); }
	scrollGoal = std::clamp(scrollGoal, 0.f, deepest);
	scroll += (scrollGoal - scroll) * (1 - std::exp(-static_cast<float>(dtNow) * 11));
	if (cars.empty()) paint.Text(Tr("shop.none"), L, 300, 24, kDim);
	for (int i = 0; i < static_cast<int>(cars.size()); ++i)
	{
		const CarSpec& c = *cars[static_cast<size_t>(i)];
		const Rect r{L + static_cast<float>(i % 3) * (cw + gap), clip.y + 6 + static_cast<float>(i / 3) * (ch + gap) - scroll, cw, ch};
		const std::string id = "card." + c.id;
		const Hit h = Touch(id, r, true, false, &clip);
		// Обрезки у списка нет: карточка у края тает.
		const float edge = std::clamp(std::min((r.Bottom() - clip.y) / ch, (clip.Bottom() - r.y) / ch) * 1.6f - .6f, 0.f, 1.f);
		if (edge <= 0) continue;
		const float keep = paint.alpha, hv = Smooth(A(id).hover);
		paint.alpha *= edge;
		const bool owned = me.cars.count(c.id) > 0, on = v->shownCar == c.id;
		const auto p = Cut(r.Grow(3 * hv - 4 * A(id).press), 18);
		if (hv > 0) paint.Glow(p, 20, kCyan.A(.42f * hv));
		const Color top = Mix(Hex(0x2A3038, .92f), Hex(0x0E4B5E, .96f), hv);
		paint.Poly(p, {top, top, top, kGraphite.A(.94f), kGraphite.A(.94f), kGraphite.A(.94f)});
		CarPicture(c.id, {r.x + 22, r.y + 12, 272, 136});
		Badge(ClassOf(c), r.x + 14, r.y + 24, 24);
		float size = 19;
		while (size > 12 && paint.Width(c.name, size, Font::Bold) > cw - 36) size -= .5f;
		paint.Text(c.name, r.x + 20, r.y + 163, size, kWhite, Font::Bold);
		paint.Text(Num(c.powerW / 735.5) + " " + Tr("unit.hp"), r.x + 20, r.y + 191, 17, kDim);
		paint.Text(owned ? Tr("shop.owned") : Group(c.price) + " " + Tr("unit.credits"), r.Right() - 20, r.y + 191, 18, owned ? kGreen : me.money >= c.price ? kWhite : kDim, Font::Bold, Align::Right);
		paint.Line(p, on ? 2.2f : 1.3f, on ? kOrange : Mix(kWhite.A(.12f), kCyan, hv), true);
		paint.alpha = keep;
		if (h.focused && wanted != c.id && in.gamepad) { wanted = c.id; wantedAt = clock + .35; } // модель грузим, когда выбор остановился
		if (h.click) { host.Play(UiSound::Select); wanted = c.id; wantedAt = clock; if (in.gamepad) focus = "shop.buy"; }
	}
	if (deepest > 0) { const float h = clip.h * clip.h / (deepest + clip.h), y = clip.y + (clip.h - h) * scroll / deepest; paint.Fill({clip.Right() + 2, clip.y, 3, clip.h}, kWhite.A(.08f)); paint.Fill({clip.Right() + 2, y, 3, h}, kCyan); }
	if (!wanted.empty() && clock >= wantedAt) { if (v->shownCar != wanted) host.ShowCar(wanted); wanted.clear(); }

	const CarSpec& car = Shown();
	const bool owned = me.cars.count(car.id) > 0;
	const float px = R - 440;
	paint.Text(car.name, R, 190, 34, kWhite, Font::Display, Align::Right);
	FactsPanel({px, 224, 440, 430}, car);
	float y = 676;
	if (owned) { if (Button("shop.buy", {px, y, 440, 64}, Tr(me.current == car.id ? "shop.current" : "shop.choose"), Icon::Check, true, me.current != car.id)) { me.current = car.id; host.RefreshCar(); host.Save(); Toast(car.name + ": " + Tr("shop.chosen"), UiSound::Primary); } }
	else if (Button("shop.buy", {px, y, 440, 64}, Tr("shop.buy"), Icon::Cart, true, true, Group(car.price)))
	{
		if (me.money < car.price) Toast(Tr("shop.nomoney"), UiSound::Deny, true);
		else
		{
			const std::string id = car.id;
			Ask(Tr("shop.ask"), car.name + "  /  " + Group(car.price) + " " + Tr("unit.credits"), Tr("shop.buy"), [this, id] {
				if (BuyCar(*v->profile, id)) { v->profile->current = id; bought = id; boughtAt = clock; host.RefreshCar(); host.Save(); }
			}, UiSound::Buy);
		}
	}
	y += 74;
	if (Button("shop.test", {px, y, 440, 56}, Tr("shop.test"), Icon::Wheel, false, true, "2:00")) { EventSetup e; e.kind = EventKind::TestDrive; e.road = "city"; e.car = car.id; e.seconds = 120; Launch(e); return; }
	y += 66;
	const bool picked = std::find(compare.begin(), compare.end(), car.id) != compare.end();
	if (Button("shop.compare", {px, y, 440, 56}, Tr(picked ? "shop.uncompare" : "shop.compare"), Icon::Compare, false, true, Format("%d / 3", static_cast<int>(compare.size()))))
	{
		if (picked) compare.erase(std::remove(compare.begin(), compare.end(), car.id), compare.end()); else { if (compare.size() >= 3) compare.erase(compare.begin()); compare.push_back(car.id); }
	}
	y += 66;
	if (Button("shop.show", {px, y, 440, 56}, Tr("shop.showcompare"), Icon::Compare, false, compare.size() >= 2)) { history.push_back(Screen::Showroom); Open(Screen::Compare); }
	Footer(true);
}

void Ui::DrawCompare()
{
	OrbitInput(true);
	paint.Fill({0, 0, W, 1080}, kGraphite.A(.80f));
	Header(Tr("shop.showcompare"), Tr("compare.note"));
	const float n = static_cast<float>(std::max<size_t>(compare.size(), 1)), w = std::min(560.f, (R - L - 24 * (n - 1)) / n);
	double best[6] = {0, 0, 1e9, 0, 1e9, 0};
	auto numbers = [&](const CarSpec& c) { const CarFacts& f = FactsOf(c); return std::array<double, 6>{f.hp, f.nm, f.to100, f.vmax, f.kg, f.grip}; };
	for (const std::string& id : compare) if (const CarSpec* c = FindCar(id)) { const auto q = numbers(*c); for (size_t i = 0; i < 6; ++i) best[i] = i == 2 || i == 4 ? std::min(best[i], q[i]) : std::max(best[i], q[i]); }
	float x = L;
	std::string drop;
	for (const std::string& id : compare)
	{
		const CarSpec* c = FindCar(id);
		if (!c) continue;
		const Rect r{x, 180, w, 760};
		Panel(r);
		CarPicture(id, {r.x + w * .5f - 210, r.y + 20, 420, 210});
		Badge(ClassOf(*c), r.x + 30, r.y + 250, 30);
		float size = 27;
		while (size > 14 && paint.Width(c->name, size, Font::Bold) > w - 116) size -= 1;
		paint.Text(c->name, r.x + 84, r.y + 250, size, kWhite, Font::Bold);
		paint.Text(c->price > 0 ? Group(c->price) + " " + Tr("unit.credits") : Tr("shop.free"), r.x + 84, r.y + 284, 19, kOrange, Font::Bold);
		static const char* keys[] = {"power", "torque", "accel", "top", "mass", "grip"};
		const auto q = numbers(*c);
		const std::string text[] = {Num(q[0]) + " " + Tr("unit.hp"), Num(q[1]) + " " + Tr("unit.nm"), Num(q[2], 1) + " " + Tr("unit.sec"), Speed(q[3]), Num(q[4]) + " " + Tr("unit.kg"), Num(q[5], 2) + " g"};
		for (size_t i = 0; i < 6; ++i)
		{
			const bool less = i == 2 || i == 4;
			const double share = less ? best[i] / q[i] : q[i] / best[i];
			Bar("cmp." + id + keys[i], r.x + 32, r.y + 336 + static_cast<float>(i) * 58, w - 64, Tr(std::string("fact.") + keys[i]), text[i], static_cast<float>(share), -1, share > .999 ? kOrange : kCyan);
		}
		if (Button("compare." + id, {r.x + 28, r.Bottom() - 70, w - 56, 50}, Tr("shop.uncompare"), Icon::Exit)) drop = id;
		x += w + 24;
	}
	if (!drop.empty()) { compare.erase(std::remove(compare.begin(), compare.end(), drop), compare.end()); if (compare.empty()) Back(); }
	Footer();
}

void Ui::DrawSettings()
{
	Shade(.92f, 0, .55f, .75f);
	Header(Tr("main.settings"), Tr("set.note" + std::to_string(static_cast<int>(tab))));
	const int tabs = static_cast<int>(Tab::Count);
	auto turn = [&](int d) { tab = static_cast<Tab>((static_cast<int>(tab) + d + tabs) % tabs); focus.clear(); host.Play(UiSound::Tab); };
	if (in.prevTab) turn(-1);
	if (in.nextTab) turn(1);
	static const Icon icons[] = {Icon::Layout, Icon::Screen, Icon::Sound, Icon::Pad, Icon::Wheel, Icon::Layout, Icon::Globe};
	(void)icons;
	const float tw = (R - L) / static_cast<float>(tabs);
	for (int i = 0; i < tabs; ++i) if (Chip("tab." + std::to_string(i), {L + static_cast<float>(i) * tw, 166, tw - 8, 46}, Tr("tab." + std::to_string(i)), static_cast<int>(tab) == i)) { tab = static_cast<Tab>(i); }

	Prefs& p = *v->prefs;
	GraphicsSettings& g = *v->graphics;
	float y = 230;
	const float step = 56;
	auto onoff = [&](bool b) { return Tr(b ? "ui.on" : "ui.off"); };
	auto prefs = [&] { host.ApplyPrefs(); host.Save(); };
	auto graphics = [&] { host.ApplyGraphics(); host.Save(); };
	auto flag = [&](const char* id, bool& b, auto after, bool enabled = true) { if (Row(id, y, Tr(id), onoff(b), -1, enabled)) { b = !b; after(); } y += step; };
	auto percent = [&](const char* id, float& f, auto after, float lo = 0, float hi = 1, float by = .05f) { if (const int d = Row(id, y, Tr(id), Format("%.0f%%", f * 100), (f - lo) / (hi - lo))) { f = std::clamp(std::round((f + static_cast<float>(d) * by) / by) * by, lo, hi); after(); } y += step; };
	switch (tab)
	{
	case Tab::Graphics:
	{
		if (const int d = Row("gfx.profile", y, Tr("gfx.profile"), Tr("quality." + std::to_string(static_cast<int>(v->quality))))) { const int n = static_cast<int>(Quality::Count); host.SetQuality(static_cast<Quality>((static_cast<int>(v->quality) + d + n) % n)); host.Save(); }
		y += step;
		struct Level { const char* id; int GraphicsSettings::*m; };
		static const Level levels[] = {{"gfx.textures", &GraphicsSettings::textures}, {"gfx.shadows", &GraphicsSettings::shadows}, {"gfx.reflections", &GraphicsSettings::reflections}, {"gfx.gi", &GraphicsSettings::globalIllumination}, {"gfx.foliage", &GraphicsSettings::foliage}, {"gfx.distance", &GraphicsSettings::viewDistance}, {"gfx.effects", &GraphicsSettings::effects}};
		for (const Level& l : levels)
		{
			int& q = g.*l.m;
			if (const int d = Row(l.id, y, Tr(l.id), Tr("level." + std::to_string(std::clamp(q, 0, 5))), static_cast<float>(q) / 5)) { q = std::clamp(q + d, 0, 5); graphics(); }
			y += step;
		}
		if (const int d = Row("gfx.rt", y, Tr("gfx.rt"), Tr("rt." + std::to_string(g.rayTracing)), -1, v->caps.hardwareRayTracing)) { g.rayTracing = std::clamp(g.rayTracing + d, 0, 3); graphics(); }
		y += step;
		const bool have[] = {true, v->caps.dlss, v->caps.fsr, v->caps.xess};
		static const char* names[] = {"TSR", "NVIDIA DLSS", "AMD FSR", "Intel XeSS"};
		if (const int d = Row("gfx.upscaler", y, Tr("gfx.upscaler"), names[static_cast<int>(g.upscaler)], -1, have[1] || have[2] || have[3])) { int n = static_cast<int>(g.upscaler); do n = (n + d + 4) % 4; while (!have[n]); g.upscaler = static_cast<Upscaler>(n); graphics(); }
		y += step;
		if (const int d = Row("gfx.mode", y, Tr("gfx.mode"), Tr("upmode." + std::to_string(static_cast<int>(g.upscaleMode))))) { g.upscaleMode = static_cast<UpscaleMode>(std::clamp(static_cast<int>(g.upscaleMode) + d, 0, 4)); graphics(); }
		y += step;
		flag("gfx.framegen", g.frameGeneration, graphics, (v->caps.dlssFrameGen && g.upscaler == Upscaler::DLSS) || (v->caps.fsrFrameGen && g.upscaler == Upscaler::FSR) || (v->caps.xessFrameGen && g.upscaler == Upscaler::XeSS));
		// Предпросмотр: настройки применяются сразу к сцене справа, цифры показывают цену.
		const Rect r{R - 520, 660, 520, 300};
		Panel(r);
		paint.Text(Tr("gfx.preview"), r.x + 34, r.y + 38, 24, kWhite, Font::Bold);
		const double ms = std::max(.01, v->t.frameMs);
		paint.Text(Num(1000 / ms) + " FPS", r.Right() - 34, r.y + 38, 26, ms < 17 ? kGreen : ms < 34 ? kOrange : kRed, Font::Display, Align::Right);
		Bar("gfx.vram", r.x + 34, r.y + 84, r.w - 68, Tr("perf.vram"), v->t.vramBudget > 0 ? Num(v->t.vramMb / 1024, 1) + " / " + Num(v->t.vramBudget / 1024, 1) + " GB" : Tr("perf.nodata"), v->t.vramBudget > 0 ? static_cast<float>(v->t.vramMb / v->t.vramBudget) : 0.f, -1, kOrange);
		Bar("gfx.gpu", r.x + 34, r.y + 140, r.w - 68, "GPU", Num(v->t.gpuMs, 1) + " ms", static_cast<float>(v->t.gpuMs / 33.3));
		if (Button("gfx.bench", {r.x + 30, r.Bottom() - 86, r.w - 60, 54}, Tr("gfx.bench"), Icon::Clock)) { EventSetup e; e.kind = EventKind::Benchmark; e.road = "circuit"; Launch(e); return; }
		float ny = 250;
		for (const std::string& note : v->notes) { paint.DrawIcon(Icon::Warn, {R - 506, ny}, 24, kOrange, 2); ny += 30 * static_cast<float>(paint.Wrapped(Tr("note." + note), R - 480, ny, 480, 18, kWhite)) + 6; }
		break;
	}
	case Tab::Display:
	{
		if (const int d = Row("scr.size", y, Tr("scr.size"), v->resolution)) host.ChangeResolution(d);
		y += step;
		if (const int d = Row("scr.window", y, Tr("scr.window"), Tr("window." + std::to_string(v->windowMode)))) host.ChangeWindow(d);
		y += step;
		flag("scr.vsync", g.vsync, graphics);
		static const int limits[] = {0, 30, 60, 90, 120, 144, 165, 240};
		int at = 0;
		for (int i = 0; i < 8; ++i) if (limits[i] == g.fpsLimit) at = i;
		if (const int d = Row("scr.fps", y, Tr("scr.fps"), g.fpsLimit ? Format("%d", g.fpsLimit) : Tr("scr.nolimit"))) { g.fpsLimit = limits[(at + d + 8) % 8]; graphics(); }
		y += step;
		flag("scr.hdr", g.hdr, graphics, v->caps.hdrDisplay);
		if (const int d = Row("scr.nits", y, Tr("scr.nits"), Format("%d ", g.hdrNits) + Tr("unit.nits"), static_cast<float>(g.hdrNits - 400) / 1600, g.hdr)) { g.hdrNits = std::clamp(g.hdrNits + d * 100, 400, 2000); graphics(); }
		break;
	}
	case Tab::Sound:
		percent("snd.master", p.master, prefs); percent("snd.music", p.music, prefs); percent("snd.car", p.car, prefs); percent("snd.effects", p.effects, prefs);
		break;
	case Tab::Controls:
	{
		if (Button("ctl.keys", {L, y, 440, 54}, Tr("ctl.keys"), Icon::Pad)) { history.push_back(Screen::Settings); Open(Screen::Keys); }
		y += 72;
		percent("ctl.deadzone", p.deadzone, prefs, 0, .4f, .01f);
		if (const int d = Row("ctl.ffb", y, Tr("ctl.ffb"), Format("%.0f%%", v->ffb * 100), v->ffb)) { host.SetFfb(std::clamp(v->ffb + static_cast<float>(d) * .05f, 0.f, 1.f), v->ffbInvert); host.Save(); }
		y += step;
		if (Row("ctl.invert", y, Tr("ctl.invert"), onoff(v->ffbInvert))) { host.SetFfb(v->ffb, !v->ffbInvert); host.Save(); }
		y += step + 26;
		paint.DrawIcon(Icon::Wheel, {L + 24, y}, 34, v->hasWheel ? kGreen : kDim, 2);
		paint.Text(v->hasWheel ? Tr("ctl.wheel") + " " + v->wheelName : Tr("ctl.nowheel"), L + 56, y, 20, v->hasWheel ? kWhite : kDim);
		break;
	}
	case Tab::Gameplay:
	{
		Assists& a = *v->assists;
		flag("game.auto", a.automatic, prefs); flag("game.clutch", a.autoClutch, prefs); flag("game.abs", a.abs, prefs); flag("game.tc", a.tractionControl, prefs); flag("game.esp", a.stability, prefs);
		if (const int d = Row("game.traffic", y, Tr("game.traffic"), Format("%d", p.traffic), static_cast<float>(p.traffic) / 120)) { p.traffic = std::clamp(p.traffic + d * 10, 0, 120); prefs(); }
		break;
	}
	case Tab::Interface:
		flag("ui.hud", p.hud, prefs); flag("ui.minimap", p.minimap, prefs, p.hud); flag("ui.perf", p.performance, prefs);
		if (Row("ui.units", y, Tr("ui.units"), Tr(p.mph ? "unit.mph" : "unit.kmh"))) { p.mph = !p.mph; prefs(); }
		y += step;
		percent("ui.scale", p.uiScale, prefs, .8f, 1.2f, .05f);
		flag("ui.glass", p.glass, prefs); flag("ui.motion", p.motion, prefs);
		break;
	default:
		for (int i = 0; i < 2; ++i)
		{
			const std::string id = i ? "lang.en" : "lang.ru";
			if (Button(id, {L, y, 520, 64}, i ? "English" : Tr("lang.russian"), p.english == (i == 1) ? Icon::Check : Icon::Globe, p.english == (i == 1))) { p.english = i == 1; prefs(); }
			y += 80;
		}
		break;
	}
	Footer();
}

void Ui::DrawKeys()
{
	Shade(.92f, .6f, .55f, .75f);
	Header(Tr("ctl.keys"), Tr("keys.note"));
	const int n = 16;
	const float w = (R - L - 24) / 2;
	for (int i = 0; i < n; ++i)
	{
		const std::string id = "key." + std::to_string(i);
		const Rect r{L + static_cast<float>(i / 8) * (w + 24), 190 + static_cast<float>(i % 8) * 74, w, 62};
		const Hit h = Touch(id, r);
		const float hv = Smooth(A(id).hover);
		const auto p = Slant(r, 14);
		if (hv > 0) paint.Glow(p, 14, kCyan.A(.35f * hv));
		paint.Poly(p, Mix(kSteel.A(.75f), Hex(0x0D4252, .94f), hv));
		paint.Line(p, 1.2f, Mix(kWhite.A(.08f), kCyan, hv), true);
		paint.Text(Tr("action." + std::to_string(i)), r.x + 34, r.Cy(), 21, kWhite);
		for (int k = 0; k < 2; ++k)
		{
			const Rect c{r.Right() - 420 + static_cast<float>(k) * 200, r.y + 12, 188, 38};
			paint.Poly(Cut(c, 8), kGraphite.A(.85f));
			std::string s = host.KeyName(i, k == 1);
			float size = 18;
			while (size > 10 && paint.Width(s, size, Font::Bold) > c.w - 16) size -= 1;
			paint.Text(s, c.Cx(), c.Cy(), size, k ? kOrange : kCyan, Font::Bold, Align::Center);
		}
		if (h.click) { host.Play(UiSound::Select); host.Rebind(i); }
	}
	if (Button("keys.reset", {L, 806, 440, 58}, Tr("keys.reset"), Icon::Restart)) { host.ResetKeys(); host.Save(); Toast(Tr("keys.done")); }
	Footer();
}

void Ui::SetDestination(const View& view, double x, double y)
{
	if (!view.net) return;
	if (!planner) planner = std::make_unique<RoutePlanner>(*view.net);
	goal = {static_cast<float>(x), static_cast<float>(y)};
	route = planner->Plan(view.t.x, view.t.y, x, y);
}

void Ui::DrawMap()
{
	paint.Fill({0, 0, W, 1080}, kGraphite.A(.86f));
	Header(Tr("map.title"), Tr("map.note"));
	const Rect m{R - 790, 180, 790, 790};
	Panel(m);
	const float k = (m.w - 60) / static_cast<float>(2 * RoadNetwork::kHalfSize);
	// Север карты вверху: X мира вверх, Y вправо.
	auto at = [&](double x, double y) { return P2{m.Cx() + static_cast<float>(y) * k, m.Cy() - static_cast<float>(x) * k}; };
	const RoadNetwork& net = *v->net;
	paint.Circle(at(RoadNetwork::kLakeX, RoadNetwork::kLakeY), static_cast<float>(RoadNetwork::kLakeRadius) * k, Hex(0x16516B, .8f));
	for (const Road& road : net.Roads())
	{
		std::vector<P2> p;
		for (size_t i = 0; i < road.samples.size(); i += 8) p.push_back(at(road.samples[i].x, road.samples[i].y));
		if (!road.closed) p.push_back(at(road.samples.back().x, road.samples.back().y));
		const bool main = road.id.rfind("link", 0) != 0;
		paint.Line(p, main ? 4.f : 2.4f, main ? kWhite.A(.82f) : kDim.A(.7f), road.closed);
	}
	if (route.size() > 1) { std::vector<P2> p; for (size_t i = 0; i < route.size(); i += i + 3 < route.size() || i + 1 == route.size() ? 3 : route.size() - 1 - i) p.push_back(at(route[i].x, route[i].y)); paint.Line(p, 5, kCyan, false, 10); }
	struct Place { const char* road; double share; Icon icon; };
	static const Place places[] = {{"city", .02, Icon::Garage}, {"circuit", 0, Icon::Flag}, {"drag", .1, Icon::Clock}, {"touge", .05, Icon::Drift}, {"ring", .4, Icon::Road}};
	float y = 190;
	const bool drive = paused; // из главного меню карта не открывается
	for (const Place& q : places)
	{
		const int r = net.Find(q.road);
		if (r < 0) continue;
		const Road& road = net.Roads()[static_cast<size_t>(r)];
		const RoadSample s = road.At(road.length * q.share);
		const P2 c = at(s.x, s.y);
		const std::string id = std::string("map.") + q.road;
		if (Button(id, {L, y, 560, 62}, Tr(std::string("road.") + q.road), q.icon, false, drive, Num(Length2D(s.x - v->t.x, s.y - v->t.y) / 1000, 1) + " " + Tr("unit.km"))) { SetDestination(*v, s.x, s.y); host.Play(UiSound::Select); }
		const float hv = Smooth(A(id).hover);
		paint.Circle(c, 15 + 4 * hv, kGraphite);
		paint.Arc(c, 15 + 4 * hv, 0, 6.2832f, 2, Mix(kOrange, kCyan, hv), Mix(kOrange, kCyan, hv), 6 * hv);
		paint.DrawIcon(q.icon, c, 18, kWhite, 1.6f);
		y += 74;
	}
	if (Button("map.clear", {L, y + 14, 560, 58}, Tr("map.clear"), Icon::Exit, false, !route.empty())) route.clear();
	if (!route.empty()) { paint.DrawIcon(Icon::Pin, {L + 20, y + 116}, 32, kCyan, 2); paint.Text(Tr("map.route") + " " + Num(RoutePlanner::LengthOf(route) / 1000, 1) + " " + Tr("unit.km"), L + 48, y + 116, 24, kWhite, Font::Bold); }
	if (!blocked && !Busy() && in.released && hold.empty() && !in.gamepad && m.Has(in.mouse)) // щелчок в любую точку карты
	{
		SetDestination(*v, (m.Cy() - in.mouse.y) / k, (in.mouse.x - m.Cx()) / k);
		host.Play(UiSound::Select);
	}
	if (!route.empty()) { const P2 c = at(route.back().x, route.back().y); paint.DrawIcon(Icon::Pin, {c.x, c.y - 14}, 34, kCyan, 2.4f); }
	const P2 c = at(v->t.x, v->t.y);
	const float a = static_cast<float>(v->t.yaw), s = std::sin(a), co = std::cos(a);
	auto spin = [&](float f, float r) { return P2{c.x + s * f + co * r, c.y - co * f + s * r}; };
	const std::vector<P2> arrow = {spin(15, 0), spin(-10, 9), spin(-10, -9)};
	paint.Glow(arrow, 14, kOrange.A(.6f));
	paint.Poly(arrow, kOrange);
	paint.Text("N", m.Right() - 34, m.y + 34, 22, kDim, Font::Bold, Align::Center);
	Footer();
}

void Ui::DrawPause()
{
	if (v->prefs->glass) paint.Blur({0, 0, W, 1080}, .35f);
	paint.Fill({0, 0, W, 1080}, kGraphite.A(.42f));
	Shade(.85f, 0, .4f, .6f);
	Header(Tr("pause.title"), Tr("kind." + std::string(v->t.kind == EventKind::Race ? "race" : v->t.kind == EventKind::Drag ? "drag" : v->t.kind == EventKind::Drift ? "drift" : v->t.kind == EventKind::TestDrive ? "test" : v->t.kind == EventKind::Benchmark ? "bench" : "free")));
	Wallet();
	const bool race = v->t.kind != EventKind::FreeRoam && v->t.kind != EventKind::TestDrive;
	struct Entry { const char* id; Icon icon; };
	static const Entry entries[] = {{"resume", Icon::Play}, {"map", Icon::Map}, {"restart", Icon::Restart}, {"car", Icon::Swap}, {"settings", Icon::Gear}, {"garage", Icon::Garage}, {"menu", Icon::Home}, {"exit", Icon::Exit}};
	for (int i = 0; i < 8; ++i)
	{
		const std::string id = std::string("pause.") + entries[i].id;
		if (!Button(id, {L, 200 + static_cast<float>(i) * 78, 500, 64}, Tr(id), entries[i].icon, i == 0, i != 2 || race)) continue;
		switch (i)
		{
		case 0: Back(); return;
		case 1: history.push_back(Screen::Pause); Open(Screen::Map); break;
		case 2: paused = false; resultsShown = false; history.clear(); next = screen = Screen::Hud; host.Restart(); return;
		case 3: if (race) Ask(Tr("leave.title"), Tr("leave.text"), Tr("leave.yes"), [this] { orbit = Orbit(); LeaveRace(StageKind::Garage, Screen::Showroom); }); else { orbit = Orbit(); LeaveRace(StageKind::Garage, Screen::Showroom); return; } break;
		case 4: history.push_back(Screen::Pause); Open(Screen::Settings); break;
		case 5: if (race) Ask(Tr("leave.title"), Tr("leave.text"), Tr("leave.yes"), [this] { orbit = Orbit(); LeaveRace(StageKind::Garage, Screen::Garage); }); else { orbit = Orbit(); LeaveRace(StageKind::Garage, Screen::Garage); return; } break;
		case 6: if (race) Ask(Tr("leave.title"), Tr("leave.text"), Tr("leave.yes"), [this] { LeaveRace(StageKind::Menu, Screen::Main); }); else { LeaveRace(StageKind::Menu, Screen::Main); return; } break;
		default: Ask(Tr("exit.title"), Tr("exit.text"), Tr("main.exit"), [this] { host.Quit(); }); break;
		}
	}
	const Rect p{R - 480, 200, 480, 300};
	Panel(p);
	float y = p.y + 46;
	auto line = [&](const std::string& a, const std::string& b) { paint.Text(a, p.x + 34, y, 20, kDim); paint.Text(b, p.Right() - 34, y, 23, kWhite, Font::Bold, Align::Right); y += 52; };
	if (v->t.kind == EventKind::Race) { line(Tr("race.place"), Format("%d / %d", v->t.position, v->t.racers)); line(Tr("race.lap"), Format("%d / %d", v->t.lap, v->t.laps)); }
	else { const CarSpec& car = Shown(); line(Tr("free.yourcar"), car.name); line(Tr("perf.damage"), Format("%.0f%%", v->t.damage * 100)); }
	line(Tr("race.best"), v->t.best > 0 ? Time(v->t.best) : "-");
	line(Tr("race.time"), Time(v->t.raceTime));
	line(Tr("map.route"), route.empty() ? "-" : Num(RoutePlanner::LengthOf(route) / 1000, 1) + " " + Tr("unit.km"));
	Footer();
}

void Ui::DrawResults()
{
	const ::apex::ui::Results& q = v->results;
	if (v->prefs->glass) paint.Blur({0, 0, W, 1080}, .3f);
	paint.Fill({0, 0, W, 1080}, kGraphite.A(.55f));
	const bool win = q.stars >= 3;
	const Rect r{W * .5f - 520, 150, 1040, 760};
	Panel(r, 1.2f);
	const bool career = q.setup.career >= 0;
	paint.Text(career ? Tr(std::string("event.") + CareerEvents()[static_cast<size_t>(q.setup.career)].id) : Tr("result.title"), r.Cx(), r.y + 56, 24, kDim, Font::Bold, Align::Center);
	const std::string head = q.falseStart ? Tr("result.false") : q.setup.kind == EventKind::Drift ? Group(static_cast<int>(q.score)) : q.setup.kind == EventKind::Drag ? Tr(q.place == 1 ? "result.win" : "result.lose") : win ? Tr("result.win") : Format("%d ", q.place) + Tr("result.place");
	paint.Text(head, r.Cx(), r.y + 130, 84, win ? kOrange : kWhite, Font::Display, Align::Center);
	const float s = 74;
	Stars(r.Cx() - s * 1.65f, r.y + 230, s, static_cast<int>(std::lround(Value("result.stars", static_cast<float>(q.stars), 1.4f))));
	float y = r.y + 330;
	auto line = [&](const std::string& a, const std::string& b, const Color& c = kWhite) { paint.Text(a, r.x + 150, y, 23, kDim); paint.Text(b, r.Right() - 150, y, 27, c, Font::Bold, Align::Right); paint.Fill({r.x + 150, y + 24, r.w - 300, 1}, kWhite.A(.08f)); y += 54; };
	if (q.setup.kind == EventKind::Race) { line(Tr("race.place"), Format("%d / %d", q.place, q.racers)); line(Tr("race.time"), Time(q.time)); if (q.best > 0) line(Tr("race.best"), Time(q.best)); }
	else if (q.setup.kind == EventKind::Drag && !q.falseStart) { line("402 " + Tr("unit.m"), Num(q.time, 3) + " " + Tr("unit.sec")); line(Tr("drag.trap"), Speed(q.trap)); line(Tr("drag.reaction"), Num(q.best, 3) + " " + Tr("unit.sec")); }
	else if (q.setup.kind == EventKind::Drift) line(Tr("career.target"), Group(static_cast<int>(q.setup.target)));
	line(Tr("result.prize"), "+" + Group(static_cast<int>(std::lround(Value("result.prize", static_cast<float>(q.prize), 1.2f)))) + " " + Tr("unit.credits"), kOrange);
	if (q.bonus > 0) line(Tr("result.bonus"), "+" + Group(q.bonus) + " " + Tr("unit.credits"), kOrange);
	const float bw = 300, by = r.Bottom() - 96, x0 = r.Cx() - bw * 1.5f - 14;
	if (Button("result.next", {x0, by, bw, 60}, Tr(career ? "result.next" : "main.free"), Icon::Play, true)) { if (career) { LeaveRace(StageKind::Menu, Screen::Career); } else { EventSetup e; Launch(e); } anims.erase("v.result.prize"); anims.erase("v.result.stars"); return; }
	if (Button("result.again", {x0 + bw + 14, by, bw, 60}, Tr("result.again"), Icon::Restart)) { resultsShown = false; history.clear(); next = screen = Screen::Hud; anims.erase("v.result.prize"); anims.erase("v.result.stars"); host.Restart(); return; }
	if (Button("result.menu", {x0 + 2 * (bw + 14), by, bw, 60}, Tr("pause.menu"), Icon::Home)) { LeaveRace(StageKind::Menu, Screen::Main); anims.erase("v.result.prize"); anims.erase("v.result.stars"); return; }
	Footer();
}

// ---------- Загрузка ----------

void Ui::DrawLoading(double dt)
{
	const ui::Loading& q = v->loading;
	const bool failed = !q.error.empty();
	if (!q.active && !failed) reveal = std::max(0.f, reveal - static_cast<float>(dt) / .9f);
	art += static_cast<float>(dt);
	if (art > 11) { art = 0; artIndex = (artIndex + 1) % 8; tip = (tip + 1) % 14; } // долгая загрузка показывает следующие картины
	const float open = 1 - reveal, a = Smooth(reveal * 1.25f);
	paint.alpha = a;
	paint.pivot = {W * .5f, 540}; paint.scale = 1 + .10f * Ease(open);
	paint.Fill({-W * .1f, -100, W * 1.2f, 1280}, kGraphite);
	auto picture = [&](int i, float age, float strength)
	{
		const std::string name = "load/" + std::to_string(i);
		// Медленный наезд и проезд, у каждой картины в свою сторону.
		const float k = v->prefs->motion ? 1.05f + .006f * age : 1.05f, side = i % 2 ? 1.f : -1.f;
		float w = W * k, h = w * 9 / 16;
		if (h < 1080 * k) { h = 1080 * k; w = h * 16 / 9; }
		const Rect r{W * .5f - w * .5f + side * (age - 5) * (v->prefs->motion ? 3.f : 0.f), 540 - h * .5f, w, h};
		if (host.HasImage(name)) paint.Image(name, r, strength);
		else paint.Fill({0, 0, W, 1080}, Hex(0x1B2B3A, strength), Hex(0x14202B, strength), Hex(0x101216, strength), Hex(0x24190F, strength));
	};
	picture(artIndex, art, 1);
	if (art > 10) picture((artIndex + 1) % 8, art - 11, Smooth(art - 10));
	const Color z = kGraphite.A(0);
	paint.Fill({0, 640, W, 440}, z, z, kGraphite.A(.96f), kGraphite.A(.96f));
	paint.Fill({0, 0, W, 220}, kGraphite.A(.6f), kGraphite.A(.6f), z, z);
	paint.scale = 1;
	Logo(L, 108, 50, clock);
	const float in0 = Ease((art - .2f) / .6f), keep = paint.alpha;
	paint.alpha *= in0;
	const std::string n = std::to_string(artIndex);
	paint.Text(Tr("load.title" + n), L, 736 + 14 * (1 - in0), 48, kWhite, Font::Display);
	paint.Wrapped(Tr("load.fact" + n), L, 788, 900, 20, kDim);
	paint.alpha = keep;
	if (failed)
	{
		const Rect r{W * .5f - 400, 360, 800, 320};
		Panel(r, 1.3f);
		paint.DrawIcon(Icon::Warn, {r.x + 66, r.y + 66}, 46, kOrange, 2.4f);
		paint.Text(Tr("load.failed"), r.x + 106, r.y + 66, 32, kWhite, Font::Display);
		paint.Wrapped(Tr("error." + q.error), r.x + 46, r.y + 124, r.w - 92, 20, kDim);
		blocked = false;
		if (Button("load.retry", {r.x + 40, r.Bottom() - 88, 350, 58}, Tr("load.retry"), Icon::Restart, true)) host.RetryLoading();
		if (Button("load.exit", {r.x + 410, r.Bottom() - 88, 350, 58}, Tr("main.exit"), Icon::Exit)) host.Quit();
		paint.alpha = 1; paint.offset = paint.pivot = {};
		return;
	}
	// Совет справа.
	const Rect c{R - 620, 700, 620, 150};
	Panel(c, .9f);
	paint.Text(Tr("load.tip"), c.x + 32, c.y + 34, 18, kCyan, Font::Bold);
	paint.Wrapped(Tr("tip." + std::to_string(tip)), c.x + 32, c.y + 70, c.w - 64, 20, kWhite);
	const float p = q.active ? Value("load", static_cast<float>(q.progress), .25f) : 1.f, y = 940;
	paint.Fill({L, y, R - L, 4}, kWhite.A(.14f));
	if (p > 0) paint.Line({{L, y + 2}, {L + (R - L) * p, y + 2}}, 4, kCyan, false, 10);
	paint.Poly({{L + (R - L) * p - 2, y - 9}, {L + (R - L) * p + 8, y - 9}, {L + (R - L) * p + 2, y + 13}, {L + (R - L) * p - 8, y + 13}}, kOrange);
	paint.Text(q.active ? Tr("step." + q.step) : Tr("step.ready"), L, y + 42, 20, kDim);
	paint.Text(Format("%.0f%%", p * 100), R, y + 46, 34, kWhite, Font::Display, Align::Right);
	paint.alpha = 1; paint.offset = paint.pivot = {};
	// Мир открывается двумя косыми створками.
	if (open > 0)
	{
		const float k = Ease(open) * (W * .5f + 340);
		for (int s : {-1, 1}) { const float x = W * .5f + static_cast<float>(s) * k; paint.Line({{x + 120, 0}, {x - 120, 1080}}, 4, (s < 0 ? kCyan : kOrange).A(reveal), false, 22); }
	}
}
}
