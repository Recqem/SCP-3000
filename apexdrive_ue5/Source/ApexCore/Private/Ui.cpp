#include "Ui.h"

namespace apex::ui
{
constexpr float kIn = .24f, kOut = .15f, kHover = .18f; // секунды, всё в пределах 150-300 мс

Ui::Ui(Host& h) : host(h)
{
	quick.kind = EventKind::Race; quick.road = "circuit";
	roam.road = "city";
}

const std::vector<std::string>& Ui::Featured()
{
	static const std::vector<std::string> ids = {"m5f90", "rs6c8", "e63s"};
	return ids;
}

void Ui::LoadLanguage(bool eng, const std::string& text)
{
	auto& dict = words[eng ? 1 : 0];
	dict.clear();
	size_t i = text.rfind("\xef\xbb\xbf", 0) == 0 ? 3 : 0;
	while (i < text.size())
	{
		size_t e = text.find('\n', i);
		if (e == std::string::npos) e = text.size();
		std::string line = text.substr(i, e - i);
		i = e + 1;
		while (!line.empty() && (line.back() == '\r' || line.back() == ' ')) line.pop_back();
		const size_t q = line.find('=');
		if (!line.empty() && line[0] != '#' && q != std::string::npos) dict[line.substr(0, q)] = line.substr(q + 1);
	}
}

const std::string& Ui::Tr(const std::string& key) const
{
	for (int k : {english ? 1 : 0, english ? 0 : 1})
	{
		const auto it = words[k].find(key);
		if (it != words[k].end()) return it->second;
		missing.insert((k ? "en:" : "ru:") + key);
	}
	return *missing.insert(key).first;
}

StageKind Ui::Stage() const
{
	switch (screen)
	{
	case Screen::Garage: case Screen::Paint: case Screen::Tuning: case Screen::Showroom: case Screen::Compare: return paused ? StageKind::World : StageKind::Garage;
	case Screen::Hud: case Screen::Pause: case Screen::Results: return StageKind::World;
	default: return paused ? StageKind::World : StageKind::Menu;
	}
}

CameraPose Ui::Camera(const CarSpec& car, const Vec3& eye) const
{
	if (Stage() == StageKind::Menu) return MenuShot(menuTime, car);
	CameraPose p = OrbitShot(orbit, car, eye);
	if (!orbit.inside) p.shift = screen == Screen::Showroom ? .20 : screen == Screen::Garage ? .03 : screen == Screen::Compare ? 0 : .17;
	return p;
}

double Ui::Fade() const
{
	if (Stage() == StageKind::Menu) return screen == Screen::Main ? MenuFade(menuTime) : std::max(.0, MenuFade(menuTime));
	return 0;
}

const CarSpec& Ui::Shown() const
{
	const CarSpec* c = v ? FindCar(v->shownCar) : nullptr;
	return c ? *c : Catalog()[0];
}

const CarFacts& Ui::FactsOf(const CarSpec& c)
{
	// Ключ с настройками: у тюнингованной машины свои числа.
	const std::string key = c.id + Format("|%.0f|%.0f|%.3f|%.2f|%.2f", c.powerW, c.mass, c.grip, c.finalDrive, c.dragArea);
	const auto it = facts.find(key);
	return it != facts.end() ? it->second : facts.emplace(key, Facts(c)).first->second;
}

std::string Ui::Num(double x, int digits) const
{
	std::string s = Format("%.*f", digits, x);
	if (!english) for (char& c : s) if (c == '.') c = ',';
	return s;
}

std::string Ui::Speed(double kmh) const { return Num(v->prefs->mph ? kmh / 1.609344 : kmh) + " " + Tr(v->prefs->mph ? "unit.mph" : "unit.kmh"); }

std::string Ui::Time(double s) const
{
	const int m = static_cast<int>(s / 60);
	return Format("%d:%05.2f", m, s - m * 60);
}

float Ui::Value(const std::string& id, float target, float seconds)
{
	Anim& a = A("v." + id);
	if (!a.init) { a.init = true; a.value = v && v->prefs->motion ? 0.f : target; }
	a.value += (target - a.value) * (1 - std::exp(-static_cast<float>(dtNow) * 4.2f / seconds));
	if (std::abs(a.value - target) < std::abs(target) * .0005f + 1e-4f) a.value = target;
	return a.value;
}

void Ui::Toast(const std::string& text, UiSound sound, bool warn)
{
	for (ToastItem& t : toasts) if (t.text == text) { t.left = 3.5; return; }
	toasts.push_back({text, 3.5, 0, warn});
	if (toasts.size() > 3) toasts.erase(toasts.begin());
	host.Play(sound);
}

void Ui::Ask(const std::string& title, const std::string& text, const std::string& yes, std::function<void()> action, UiSound sound)
{
	dialog = {true, title, text, yes, std::move(action), 0, sound};
	remembered[screen] = focus;
	focus = "dialog.no"; // опасное действие не должно быть под пальцем
	hold.clear();
}

void Ui::Open(Screen s)
{
	if (s == next) return;
	remembered[screen] = focus;
	next = s;
	host.Play(UiSound::Whoosh);
}

void Ui::OpenPause()
{
	if (screen != Screen::Hud || Busy()) return;
	paused = true;
	history.clear();
	Open(Screen::Pause);
}

void Ui::Launch(const EventSetup& e)
{
	paused = false; resultsShown = false; wasGo = false;
	history.clear();
	route.clear();
	next = screen = Screen::Hud;
	shift = 1;
	host.Start(e);
}

void Ui::LeaveRace(StageKind stage, Screen to)
{
	paused = false; resultsShown = false;
	history.clear();
	if (to != Screen::Main) history.push_back(Screen::Main);
	route.clear();
	next = screen = to;
	shift = 0;
	focus.clear();
	menuTime = 0; lampAt = 1.4;
	host.ToMenu(stage);
}

void Ui::Leave(StageKind stage, Screen to, const std::string& message)
{
	LeaveRace(stage, to);
	Toast(message, UiSound::Whoosh);
}
void Ui::Back()
{
	if (dialog.open) { dialog.open = false; focus = remembered[screen]; host.Play(UiSound::Back); return; }
	if (orbit.inside) { orbit = Orbit(); host.Play(UiSound::Back); return; }
	if (screen == Screen::Main || Busy()) return;
	if (screen == Screen::Results) { LeaveRace(StageKind::Menu, Screen::Main); return; }
	host.Play(UiSound::Back);
	if (screen == Screen::Pause) { paused = false; host.Resume(); next = Screen::Hud; return; }
	const bool stage = screen == Screen::Showroom || screen == Screen::Garage;
	Screen to = paused ? Screen::Pause : Screen::Main;
	if (!history.empty()) { to = history.back(); history.pop_back(); }
	if (stage && v->shownCar != v->profile->current) { wanted.clear(); host.ShowCar(v->profile->current); } // осмотренная, но не купленная машина остаётся в салоне
	remembered[screen] = focus;
	next = to;
}

// Регистрирует элемент, обновляет его анимацию и сообщает о нажатии.
Ui::Hit Ui::Touch(const std::string& id, const Rect& raw, bool enabled, bool change, const Rect* clip)
{
	Hit h;
	const P2 at = paint.Map({raw.x, raw.y});
	const Rect r{at.x, at.y, raw.w * paint.scale, raw.h * paint.scale};
	items.push_back({id, r, enabled, change});
	const bool live = !blocked && !Busy() && shift > .5f;
	const bool over = live && !in.gamepad && r.Has(in.mouse) && (!clip || clip->Has(in.mouse));
	if (over && in.moved && focus != id) { focus = id; if (enabled) host.Play(UiSound::Hover); }
	h.focused = live && focus == id;
	h.hover = over && focus == id;
	if (over && in.pressed) hold = id;
	const bool mouseClick = over && in.released && hold == id;
	const bool padClick = h.focused && in.accept;
	if (mouseClick || padClick)
	{
		if (enabled) { h.click = true; h.mouse = mouseClick; } else { host.Play(UiSound::Deny); }
		in.accept = in.released = false; // одно нажатие — один элемент, даже если выбор тут же перейдёт на соседний
		hold.clear();
	}
	if (h.focused && enabled && change)
	{
		h.change = in.dx;
		if (mouseClick) h.change = in.mouse.x < r.x + r.w * .74f ? -1 : 1;
		else if (padClick) h.change = 1;
	}
	Anim& a = A(id);
	const float dt = static_cast<float>(dtNow);
	auto move = [&](float& x, bool on, float sec) { x = std::clamp(x + (on ? dt : -dt) / sec, 0.f, 1.f); };
	move(a.hover, h.focused, kHover);
	const bool down = enabled && ((over && in.down && hold == id) || (h.focused && in.acceptHeld));
	move(a.press, down || h.click, down || h.click ? .06f : .16f);
	if (h.click) a.press = 1;
	return h;
}

void Ui::Navigate()
{
	if (items.empty()) return;
	const Item* cur = nullptr;
	for (const Item& i : items) if (i.id == focus) cur = &i;
	if (!cur)
	{
		const Item* first = nullptr;
		for (const Item& i : items) if (i.enabled && (!dialog.open || i.id.rfind("dialog.", 0) == 0)) { first = &i; break; }
		if (first) focus = first->id;
		return;
	}
	if ((in.dx == 0 || cur->change) && in.dy == 0) return;
	const int dx = cur->change ? 0 : in.dx, dy = in.dy;
	const Item* best = nullptr;
	float score = 1e9f;
	for (const Item& i : items)
	{
		if (i.id == cur->id || (dialog.open && i.id.rfind("dialog.", 0) != 0)) continue;
		// Расстояние между краями: у широких кнопок центры далеко, а сами они рядом.
		const float gx = std::max({0.f, i.r.x - cur->r.Right(), cur->r.x - i.r.Right()}), gy = std::max({0.f, i.r.y - cur->r.Bottom(), cur->r.y - i.r.Bottom()});
		const float cx = i.r.Cx() - cur->r.Cx(), cy = i.r.Cy() - cur->r.Cy();
		if (dx != 0 && (cx * static_cast<float>(dx) < 4 || gx <= 0)) continue;
		if (dy != 0 && (cy * static_cast<float>(dy) < 4 || gy <= -1 || std::abs(cy) < 6)) continue;
		if (dy != 0 && gy == 0 && std::abs(cy) < cur->r.h * .5f) continue;
		const float s = dx != 0 ? gx + 3 * gy + std::abs(cy) * .4f : gy + 3 * gx + std::abs(cx) * .25f + (i.enabled ? 0 : 2);
		if (s < score) { score = s; best = &i; }
	}
	if (best) { focus = best->id; host.Play(UiSound::Hover); }
}

// ---------- Компоненты ----------

void Ui::Panel(const Rect& r, float strength, bool accent)
{
	if (v->prefs->glass) paint.Blur(r, .8f * strength);
	const std::vector<P2> p = Cut(r, 22);
	paint.Glow(p, 26, Color{0, 0, 0, .30f * strength});
	const float a = (v->prefs->glass ? .66f : .90f) * strength;
	paint.Poly(p, {kSteel.A(a), Mix(kSteel, kGraphite, .3f).A(a), Mix(kSteel, kGraphite, .5f).A(a), kGraphite.A(a), kGraphite.A(a), Mix(kSteel, kGraphite, .7f).A(a)});
	paint.Line(p, 1.1f, kWhite.A(.10f), true);
	if (accent)
	{
		paint.Line({{r.x, r.y}, {r.x + std::min(150.f, r.w * .3f), r.y}}, 2.6f, kCyan, false, 7);
		paint.Line({{r.Right(), r.Bottom()}, {r.Right() - std::min(90.f, r.w * .2f), r.Bottom()}}, 2.6f, kOrange, false, 7);
	}
}

bool Ui::Button(const std::string& id, const Rect& r, const std::string& label, Icon icon, bool primary, bool enabled, const std::string& note)
{
	const Hit h = Touch(id, r, enabled);
	const Anim& a = A(id);
	const float hv = Smooth(a.hover), pr = Smooth(a.press), k = 1 + .035f * hv - .045f * pr, skew = r.h * .30f;
	const float w = r.w * k, hh = r.h * k;
	const Rect q{r.x + 14 * hv, r.Cy() - hh * .5f, w, hh};
	const std::vector<P2> p = Slant(q, skew);
	const Color base = primary ? kOrange : kCyan;
	if (enabled) paint.Glow(p, 22 + 10 * hv, base.A(.42f * hv + (primary ? .10f : 0)));
	Color c0, c1;
	if (!enabled) { c0 = kSteel.A(.38f); c1 = kSteel.A(.20f); }
	else if (primary) { c0 = Mix(Hex(0xE85A00), Hex(0xFF7A1F), hv); c1 = Mix(Hex(0xB23F00), kOrange, hv); }
	else { c0 = Mix(kSteel.A(.80f), Hex(0x0B5F78, .94f), hv); c1 = Mix(kGraphite.A(.62f), Hex(0x14303C, .90f), hv); }
	const Color lit = Mix(c0, kWhite, .28f * pr), lit1 = Mix(c1, kWhite, .20f * pr);
	paint.Poly(p, {lit, lit1, lit1, lit});
	// Световая полоса пробегает при наведении и дальше раз в пару секунд.
	if (enabled && hv > .01f && v->prefs->motion)
	{
		const float u = static_cast<float>(std::fmod(clock, 2.2) / .7) * 1.3f - .15f;
		if (u < 1.15f)
		{
			auto edge = [&](float t) { t = std::clamp(t, 0.f, 1.f); return q.x + t * (q.w - skew); };
			const float x0 = edge(u - .10f), x1 = edge(u), x2 = edge(u + .10f);
			const Color z = kWhite.A(0), m = kWhite.A(.26f * hv);
			paint.Poly({{x0 + skew, q.y}, {x1 + skew, q.y}, {x1, q.Bottom()}, {x0, q.Bottom()}}, {z, m, m, z});
			paint.Poly({{x1 + skew, q.y}, {x2 + skew, q.y}, {x2, q.Bottom()}, {x1, q.Bottom()}}, {m, z, z, m});
		}
	}
	if (enabled) paint.Line(p, 1.2f + .8f * hv, Mix(kWhite.A(.13f), base, hv), true, 7 * hv);
	else paint.Line(p, 1, kWhite.A(.06f), true);
	if (h.focused && in.gamepad) // выбор геймпадом заметен издалека: уголок слева
	{
		const float s = 3 * static_cast<float>(std::sin(clock * 6));
		paint.Poly({{q.x - 22 + s, q.y + hh * .24f}, {q.x - 8 + s, q.y + hh * .5f}, {q.x - 22 + s, q.y + hh * .76f}}, kOrange);
	}
	const Color ink = enabled ? Mix(kWhite.A(.88f), kWhite, hv) : kDim.A(.50f);
	const float ic = q.x + skew + r.h * .52f, fs = r.h * .37f;
	paint.DrawIcon(enabled ? icon : Icon::Lock, {ic, q.Cy()}, r.h * .46f, enabled ? Mix(primary ? kWhite : kCyan, kWhite, hv) : kDim.A(.5f), 2);
	paint.Text(label, ic + r.h * .48f, q.Cy(), fs, ink, Font::Bold);
	if (!note.empty()) paint.Text(note, q.Right() - skew - 14, q.Cy(), fs * .72f, enabled ? Mix(primary ? kWhite : kDim, kWhite, hv) : kDim.A(.6f), primary ? Font::Bold : Font::Medium, Align::Right);
	if (h.click) host.Play(primary ? UiSound::Primary : UiSound::Select);
	return h.click;
}

bool Ui::Chip(const std::string& id, const Rect& r, const std::string& label, bool on, bool enabled)
{
	const Hit h = Touch(id, r, enabled);
	const float hv = Smooth(A(id).hover), pr = A(id).press, s = Value(id + ".on", on ? 1.f : 0.f, .25f);
	const std::vector<P2> p = Slant(r.Grow(1.5f * hv - 1.5f * pr), r.h * .28f);
	if (hv > 0) paint.Glow(p, 14, kCyan.A(.35f * hv));
	const Color c = Mix(Mix(kSteel.A(.72f), Hex(0x155164, .9f), hv), kCyan.A(.92f), s);
	paint.Poly(p, {c, Mix(c, kGraphite, .25f), Mix(c, kGraphite, .35f), c});
	paint.Line(p, 1.2f, Mix(kWhite.A(.12f), kCyan, std::max(hv, s)), true);
	paint.Text(label, r.Cx(), r.Cy(), r.h * .42f, enabled ? Mix(kWhite, kGraphite, s) : kDim.A(.5f), Font::Bold, Align::Center);
	if (h.click) host.Play(UiSound::Tab);
	return h.click;
}

int Ui::Row(const std::string& id, float y, const std::string& label, const std::string& value, float fraction, bool enabled)
{
	const float x = L, w = 900, hgt = 50;
	const Rect r{x, y, w, hgt};
	const Hit h = Touch(id, r, enabled, true);
	const float hv = Smooth(A(id).hover);
	const std::vector<P2> p = Slant(r, 12);
	const Color c = Mix(kSteel.A(.62f), Hex(0x0E4252, .90f), hv);
	if (hv > 0) paint.Glow(p, 14, kCyan.A(.30f * hv));
	paint.Poly(p, {c, c.A(.75f), c.A(.6f), c});
	paint.Line(p, 1.1f, Mix(kWhite.A(.07f), kCyan, hv), true);
	const float cy = r.Cy();
	const Color ink = enabled ? kWhite.A(.80f + .2f * hv) : kDim.A(.5f);
	paint.Text(label, x + 30, cy, 21, ink);
	const float vx = x + w * .74f;
	int change = h.change;
	if (fraction >= 0)
	{
		const float f = Value(id + ".f", fraction, .2f), x0 = x + w * .50f, len = w * .32f;
		paint.Line({{x0, cy}, {x0 + len, cy}}, 5, kWhite.A(.14f));
		if (f > .003f) paint.Line({{x0, cy}, {x0 + len * f, cy}}, 5, enabled ? kCyan : kDim.A(.4f), false, 5 * hv);
		paint.Poly({{x0 + len * f + 3, cy - 11}, {x0 + len * f + 9, cy - 11}, {x0 + len * f + 3, cy + 11}, {x0 + len * f - 3, cy + 11}}, enabled ? kWhite : kDim.A(.5f));
		paint.Text(value, x + w - 30, cy, 20, ink, Font::Bold, Align::Right);
		if (h.mouse) change = in.mouse.x < paint.Map({x0 + len * f, 0}).x ? -1 : 1; // щелчок слева или справа от ползунка
	}
	else
	{
		paint.Text(value, vx, cy, 20, enabled ? Mix(kWhite, kCyan, .35f + .65f * hv) : kDim.A(.5f), Font::Bold, Align::Center);
		if (enabled) for (int s : {-1, 1})
		{
			const float ax = vx + static_cast<float>(s) * (w * .215f + 3 * hv), d = static_cast<float>(s) * 7;
			paint.Line({{ax - d * .5f, cy - 8}, {ax + d * .5f, cy}, {ax - d * .5f, cy + 8}}, 2.4f, Mix(kDim, kCyan, hv));
		}
	}
	if (change != 0) host.Play(UiSound::Change);
	return change;
}

void Ui::Bar(const std::string& id, float x, float y, float w, const std::string& label, const std::string& value, float fraction, float ghost, const Color& c)
{
	const float f = Value(id, std::clamp(fraction, 0.f, 1.f), .7f), g = ghost >= 0 ? Value(id + ".g", std::clamp(ghost, 0.f, 1.f), .7f) : f;
	paint.Text(label, x, y, 17, kDim);
	paint.Text(value, x + w, y, 20, kWhite, Font::Bold, Align::Right);
	const Rect r{x, y + 17, w, 7};
	auto part = [&](float a, float b, const Color& c0, const Color& c1) { if (b - a > .002f) paint.Poly({{r.x + a * w + 3, r.y}, {r.x + b * w + 3, r.y}, {r.x + b * w - 1, r.Bottom()}, {r.x + a * w - 1, r.Bottom()}}, {c0, c1, c1, c0}); };
	part(0, 1, kWhite.A(.10f), kWhite.A(.10f));
	part(0, std::min(f, g), Mix(c, kGraphite, .45f), c);
	if (g > f) part(f, g, kGreen, kGreen); // станет лучше
	else if (g < f) part(g, f, kOrange.A(.8f), kOrange.A(.8f));
}

void Ui::Shade(float left, float right, float top, float bottom)
{
	const Color z = kGraphite.A(0);
	if (left > 0) paint.Fill({0, 0, W * .62f, 1080}, kGraphite.A(left), z, z, kGraphite.A(left));
	if (right > 0) paint.Fill({W * .52f, 0, W * .48f, 1080}, z, kGraphite.A(right), kGraphite.A(right), z);
	if (top > 0) paint.Fill({0, 0, W, 260}, kGraphite.A(top), kGraphite.A(top), z, z);
	if (bottom > 0) paint.Fill({0, 800, W, 280}, z, z, kGraphite.A(bottom), kGraphite.A(bottom));
}

void Ui::Header(const std::string& title, const std::string& note)
{
	paint.Poly(Slant({L, 66, 12, 52}, 9), kOrange);
	paint.Poly(Slant({L + 11, 66, 12, 52}, 9), kCyan);
	paint.Text(title, L + 42, 92, 46, kWhite, Font::Display);
	if (!note.empty()) paint.Text(note, L + 44, 138, 19, kDim);
}

void Ui::Wallet()
{
	const float money = Value("wallet", static_cast<float>(v->profile->money), .8f);
	const std::string m = Group(static_cast<int>(std::lround(money))) + " " + Tr("unit.credits"), lv = Tr("ui.level") + " " + Format("%d", v->profile->Level()), st = Format("%d", v->career->Total());
	float x = R;
	auto put = [&](Icon i, const std::string& s, const Color& c) { x -= paint.Width(s, 22, Font::Bold); paint.Text(s, x, 92, 22, kWhite, Font::Bold); x -= 26; paint.DrawIcon(i, {x, 92}, 26, c, 2); x -= 44; };
	put(Icon::Star, st, kOrange); put(Icon::Trophy, lv, kCyan); put(Icon::Coin, m, kOrange);
}

void Ui::Footer(bool orbitHint)
{
	const float y = 1030;
	paint.Line({{L, 992}, {R, 992}}, 1, kWhite.A(.12f));
	float x = L;
	auto hint = [&](const std::string& key, const std::string& text)
	{
		const float w = std::max(34.f, paint.Width(key, 16, Font::Bold) + 20);
		if (in.gamepad) { paint.Poly(Cut({x, y - 16, w, 32}, 7), kWhite.A(.92f)); paint.Text(key, x + w * .5f, y, 16, kGraphite, Font::Bold, Align::Center); }
		else { paint.Line(Cut({x, y - 16, w, 32}, 6), 1.4f, kDim, true); paint.Text(key, x + w * .5f, y, 16, kWhite, Font::Bold, Align::Center); }
		x += w + 12;
		paint.Text(text, x, y, 18, kDim);
		x += paint.Width(text, 18) + 34;
	};
	hint(in.gamepad ? "A" : "Enter", Tr("hint.select"));
	if (screen != Screen::Main) hint(in.gamepad ? "B" : "Esc", Tr("hint.back"));
	if (screen == Screen::Settings || screen == Screen::Tuning) hint(in.gamepad ? "LB  RB" : "Q  E", Tr("hint.tabs"));
	if (orbitHint) { hint(in.gamepad ? "RS" : Tr("key.mouse"), Tr("hint.orbit")); hint(in.gamepad ? "LT  RT" : Tr("key.wheel"), Tr("hint.zoom")); }
}

// Знак — две наклонные полосы, надпись набирается по буквам, потом по ней пробегает блик.
void Ui::Logo(float x, float y, float size, double t)
{
	const float a = Ease(static_cast<float>(t / .45)), b = Ease(static_cast<float>((t - .12) / .45));
	const float hh = size * .74f;
	auto bar = [&](float bx, float grow, const Color& c) { const float h = hh * grow; if (grow > 0) { const auto p = Slant({bx, y + hh * .5f - h, size * .30f + (hh - h) * 0, h}, size * .17f * grow); paint.Glow(p, size * .3f, c.A(.35f)); paint.Poly(p, c); } };
	bar(x, a, kOrange);
	bar(x + size * .24f, b, kCyan);
	float tx = x + size * .72f;
	const double sweep = std::fmod(std::max(0.0, t - 1.2), 6.0) * 1.4;
	const std::string name = "APEX DRIVE";
	const float total = paint.Width(name, size, Font::Display);
	for (size_t i = 0; i < name.size(); ++i)
	{
		const float k = Ease(static_cast<float>((t - .25 - .045 * static_cast<double>(i)) / .35));
		const std::string ch(1, name[i]);
		const float adv = paint.Width(name.substr(0, i + 1), size, Font::Display) - paint.Width(name.substr(0, i), size, Font::Display);
		const float pos = (tx - x) / total, lit = static_cast<float>(std::exp(-std::pow((pos - sweep) * 7, 2)));
		if (k > 0 && ch != " ") paint.Text(ch, tx + (1 - k) * size * .5f, y, size, Mix(kWhite, kCyan, lit).A(k), Font::Display);
		tx += adv;
	}
	const float k = Ease(static_cast<float>((t - .85) / .3));
	if (k > 0) paint.Text("2.0", tx + size * .22f, y, size, kOrange.A(k), Font::Display);
	const float line = Ease(static_cast<float>((t - .6) / .6));
	if (line > 0) paint.Line({{x, y + hh * .5f + size * .22f}, {x + (total + size * 2.1f) * line, y + hh * .5f + size * .22f}}, 2, kWhite.A(.5f), false, 5);
}

void Ui::Badge(CarClass c, float x, float cy, float size)
{
	static const char* names[] = {"D", "C", "B", "A", "S", "X"};
	static const Color col[] = {Hex(0x8792A0), Hex(0x35B87A), Hex(0x2F8BFF), Hex(0xF0B400), Hex(0xFF6200), Hex(0xFF2F6E)};
	const Rect r{x, cy - size * .5f, size * 1.25f, size};
	paint.Poly(Slant(r, size * .25f), col[static_cast<int>(c)]);
	paint.Text(names[static_cast<int>(c)], r.Cx(), cy, size * .72f, kWhite, Font::Bold, Align::Center);
}

void Ui::Stars(float x, float cy, float size, int have)
{
	for (int i = 0; i < 3; ++i)
	{
		std::vector<P2> p;
		for (int q = 0; q < 10; ++q) { const float a = static_cast<float>(-kPi / 2 + q * kPi / 5), r = size * (q % 2 ? .22f : .5f); p.push_back({x + size * (.5f + 1.15f * static_cast<float>(i)) + std::cos(a) * r, cy + std::sin(a) * r}); }
		if (i < have) for (int q = 0; q < 5; ++q) { const size_t s = static_cast<size_t>(q) * 2; paint.Poly({p[s], p[(s + 1) % 10], {x + size * (.5f + 1.15f * static_cast<float>(i)), cy}, p[(s + 9) % 10]}, kOrange); }
		paint.Line(p, 1.3f, i < have ? kOrange : kDim.A(.6f), true);
	}
}

void Ui::CarPicture(const std::string& id, const Rect& r, float a)
{
	const std::string name = "car/" + id;
	if (host.HasImage(name)) { paint.Image(name, r, a); return; }
	// Рендера нет — силуэт по габаритам машины.
	const CarSpec* c = FindCar(id);
	if (!c) return;
	const float k = r.w * .82f / 5.2f, x = r.Cx() - static_cast<float>(c->length) * k * .5f, y = r.Bottom() - r.h * .2f, len = static_cast<float>(c->length) * k, h = static_cast<float>(c->height) * k;
	paint.Line({{x, y - h * .25f}, {x + len * .03f, y - h * .55f}, {x + len * .30f, y - h * .64f}, {x + len * .44f, y - h}, {x + len * .70f, y - h * .98f}, {x + len * .90f, y - h * .68f}, {x + len, y - h * .60f}, {x + len, y - h * .25f}}, 2, kCyan.A(.7f * a), true, 6);
	for (float q : {.19f, .81f}) paint.Arc({x + len * q, y - h * .22f}, h * .22f, 0, 6.2832f, 2.4f, kWhite.A(.7f * a), kWhite.A(.7f * a));
}

void Ui::FactsPanel(const Rect& r, const CarSpec& car, const CarSpec* after)
{
	Panel(r);
	const CarFacts& f = FactsOf(car);
	const CarFacts& g = after ? FactsOf(*after) : f;
	const float x = r.x + 34, w = r.w - 68;
	Badge(ClassOf(after ? *after : car), x, r.y + 44, 32);
	paint.Text(Tr(car.drive == DriveType::AWD ? "drive.awd" : car.drive == DriveType::RWD ? "drive.rwd" : "drive.fwd"), x + 58, r.y + 44, 19, kDim);
	const float step = (r.h - 96) / 6;
	float y = r.y + 92;
	auto row = [&](const char* key, double now, double then, double top, const std::string& text, bool less = false)
	{
		auto n = [&](double q) { return static_cast<float>(less ? Clamp((top - q) / top, .03, 1) : q / top); };
		Bar(std::string("facts.") + key, x, y, w, Tr(std::string("fact.") + key), text, n(now), after ? n(then) : -1.f);
		y += step;
	};
	auto delta = [&](double a, double b, int digits, const std::string& unit) { return std::abs(a - b) < (digits ? .05 : .5) ? Num(a, digits) + " " + unit : Num(a, digits) + " > " + Num(b, digits) + " " + unit; };
	row("power", f.hp, g.hp, 1100, delta(f.hp, g.hp, 0, Tr("unit.hp")));
	row("torque", f.nm, g.nm, 1050, delta(f.nm, g.nm, 0, Tr("unit.nm")));
	row("accel", f.to100, g.to100, 11, delta(f.to100, g.to100, 1, Tr("unit.sec")), true);
	row("top", f.vmax, g.vmax, 370, v->prefs->mph ? delta(f.vmax / 1.609, g.vmax / 1.609, 0, Tr("unit.mph")) : delta(f.vmax, g.vmax, 0, Tr("unit.kmh")));
	row("mass", f.kg, g.kg, 2900, delta(f.kg, g.kg, 0, Tr("unit.kg")), true);
	row("grip", f.grip - .7, g.grip - .7, .75, delta(f.grip, g.grip, 2, "g"));
}

void Ui::OrbitInput(bool allowed)
{
	orbit.Step(dtNow);
	idle += dtNow;
	if (!allowed || blocked || Busy()) return;
	const float dt = static_cast<float>(dtNow), s = orbit.inside ? -1.f : 1.f;
	if (in.down && hold.empty() && (in.drag.x != 0 || in.drag.y != 0)) { orbit.Turn(-in.drag.x * .22 * s, in.drag.y * .16 * s); idle = 0; }
	if (std::abs(in.look.x) > .15f || std::abs(in.look.y) > .15f) { orbit.Turn(-in.look.x * 95 * dt * s, in.look.y * 55 * dt * s); idle = 0; }
	if (in.zoom != 0) { orbit.Zoom(1 - in.zoom * dt * 1.2); idle = 0; }
	if (idle > 4 && !orbit.inside && v->prefs->motion) orbit.yawGoal += dtNow * 5; // витрина медленно поворачивается сама
}

// ---------- Кадр ----------

void Ui::Frame(const Input& input, const View& view, float aspect, double dt)
{
	v = &view; in = input; dtNow = dt; clock += dt;
	english = view.prefs->english;
	paint.list.Clear();
	paint.alpha = paint.scale = 1; paint.offset = paint.pivot = {};
	W = 1080 * std::max(aspect, 1.6f);
	// На широких экранах поля растут медленнее ширины: меню не разъезжается по углам.
	L = 80 + std::max(0.f, W - 1920) * .16f;
	R = W - L;
	items.clear();
	if (in.pressed) hold.clear();

	if (view.loading.active || !view.loading.error.empty()) { if (reveal < 1) { artIndex = view.prefs->loadingArt % 8; ++view.prefs->loadingArt; tip = static_cast<int>(clock * 7) % 14; art = 0; anims["v.load"] = Anim(); } reveal = 1; }
	const bool loading = LoadingVisible();
	if (!loading) menuTime += Stage() == StageKind::Menu ? dt : 0;

	if (Busy()) { shift -= static_cast<float>(dt) / kOut; if (shift <= 0) { shift = 0; screen = next; focus = remembered[screen]; scroll = scrollGoal = 0; } }
	else shift = std::min(1.f, shift + static_cast<float>(dt) / kIn);

	// Смена машины на заднем плане — пока экран затемнён.
	if (!loading && Stage() == StageKind::Menu && !Busy())
	{
		const int shown = static_cast<int>(menuTime / kShowSeconds) % static_cast<int>(Featured().size());
		const std::string& id = Featured()[static_cast<size_t>(shown)];
		if (view.shownCar != id) { host.ShowCar(id); lampAt = menuTime + 1.4; }
		const bool on = menuTime > lampAt;
		if (on != scenicLights) { scenicLights = on; host.SetLights(on); }
	}
	else scenicLights = false;

	if (view.results.ready && !resultsShown && screen == Screen::Hud && !loading) { resultsShown = true; Open(Screen::Results); }
	if (!view.results.ready) resultsShown = false;

	if (loading && reveal >= 1) DrawLoading(dt);
	else
	{
		blocked = dialog.open || view.rebinding >= 0 || loading || clock - boughtAt < 2.4;
		const float e = Ease(shift);
		if (screen != Screen::Hud)
		{
			const double dark = Fade();
			if (dark > 0) paint.Fill({0, 0, W, 1080}, Color{0, 0, 0, static_cast<float>(dark)});
		}
		paint.alpha = e;
		if (view.prefs->motion && screen != Screen::Hud) paint.offset = {(Busy() ? 26.f : -34.f) * (1 - e), 0};
		switch (screen)
		{
		case Screen::Main: DrawMain(); break;
		case Screen::Career: DrawCareer(); break;
		case Screen::FreeRoam: DrawFreeRoam(); break;
		case Screen::Garage: DrawGarage(); break;
		case Screen::Paint: DrawPaint(); break;
		case Screen::Tuning: DrawTuning(); break;
		case Screen::Showroom: DrawShowroom(); break;
		case Screen::Compare: DrawCompare(); break;
		case Screen::Settings: DrawSettings(); break;
		case Screen::Keys: DrawKeys(); break;
		case Screen::Map: DrawMap(); break;
		case Screen::Pause: DrawPause(); break;
		case Screen::Results: DrawResults(); break;
		default: DrawHud(); break;
		}
		paint.alpha = 1; paint.offset = {};
		const bool shut = blocked;
		blocked = false;
		if (dialog.open) DrawDialog();
		blocked = shut;
		DrawPurchase();
		DrawToasts();
		if (view.rebinding >= 0)
		{
			paint.Fill({0, 0, W, 1080}, Color{0, 0, 0, .72f});
			paint.Text(Tr("keys.press"), W * .5f, 510, 34, kWhite, Font::Bold, Align::Center);
			paint.Text(Tr("action." + std::to_string(view.rebinding)), W * .5f, 570, 26, kCyan, Font::Bold, Align::Center);
		}
		if (loading) DrawLoading(dt); // мир проступает из-под экрана загрузки
	}

	if (in.back && !Busy() && !loading && view.rebinding < 0 && clock - boughtAt >= 2.4) { if (screen != Screen::Hud) Back(); }
	else if (!Busy()) Navigate();
	if (in.released) hold.clear();
	v = nullptr;
}

void Ui::DrawDialog()
{
	dialog.t = std::min(1.f, dialog.t + static_cast<float>(dtNow) / .22f);
	const float e = Ease(dialog.t);
	paint.alpha = e;
	paint.Fill({0, 0, W, 1080}, Color{0, 0, 0, .62f});
	paint.pivot = {W * .5f, 540}; paint.scale = .94f + .06f * e;
	const Rect r{W * .5f - 380, 380, 760, 320};
	paint.Poly(Cut(r, 22), kGraphite.A(.80f)); // под вопросом не должно ничего просвечивать
	Panel(r, 1.3f);
	paint.Text(dialog.title, r.x + 48, r.y + 62, 34, kWhite, Font::Display);
	paint.Wrapped(dialog.text, r.x + 48, r.y + 118, r.w - 96, 21, kDim);
	const bool yes = Button("dialog.yes", {r.x + 40, r.Bottom() - 90, 330, 60}, dialog.yes, Icon::Check, true);
	const bool no = Button("dialog.no", {r.x + 392, r.Bottom() - 90, 330, 60}, Tr("ui.cancel"), Icon::Back);
	paint.scale = 1; paint.alpha = 1;
	if (yes) { const auto run = dialog.action; dialog.open = false; focus = remembered[screen]; host.Play(dialog.sound); if (run) run(); }
	else if (no) { dialog.open = false; focus = remembered[screen]; }
}

void Ui::DrawToasts()
{
	float y = 190;
	for (ToastItem& t : toasts)
	{
		t.left -= dtNow; t.age += dtNow;
		const float a = Ease(static_cast<float>(t.age / .25)) * Smooth(static_cast<float>(t.left / .3)), w = paint.Width(t.text, 22, Font::Bold) + 110;
		paint.alpha = a;
		const Rect r{W * .5f - w * .5f, y - 26 - 14 * (1 - a), w, 52};
		const auto p = Slant(r, 14);
		paint.Glow(p, 20, (t.warn ? kOrange : kCyan).A(.35f));
		paint.Poly(p, kGraphite.A(.92f));
		paint.Line(p, 1.4f, t.warn ? kOrange : kCyan, true);
		paint.DrawIcon(t.warn ? Icon::Warn : Icon::Check, {r.x + 42, r.Cy()}, 24, t.warn ? kOrange : kCyan, 2);
		paint.Text(t.text, r.x + 66, r.Cy(), 22, kWhite, Font::Bold);
		y += 64;
	}
	paint.alpha = 1;
	toasts.erase(std::remove_if(toasts.begin(), toasts.end(), [](const ToastItem& t) { return t.left <= 0; }), toasts.end());
}

// Покупка: полосы сходятся, вспышка, имя машины.
void Ui::DrawPurchase()
{
	const float t = static_cast<float>(clock - boughtAt);
	if (t < 0 || t > 2.6f) return;
	const float in0 = Ease(t / .35f), out = Smooth((2.6f - t) / .4f);
	paint.alpha = out;
	const float hgt = 230 * in0;
	const Color z = kGraphite.A(0);
	paint.Fill({0, 540 - hgt * .5f, W * .5f, hgt}, kGraphite.A(.2f), kGraphite.A(.95f), kGraphite.A(.95f), kGraphite.A(.2f));
	paint.Fill({W * .5f, 540 - hgt * .5f, W * .5f, hgt}, kGraphite.A(.95f), kGraphite.A(.2f), kGraphite.A(.2f), kGraphite.A(.95f));
	for (int s : {-1, 1})
	{
		const float x = W * .5f + static_cast<float>(s) * W * .62f * (1 - in0), y = 540 + static_cast<float>(s) * hgt * .5f;
		paint.Line({{x - W * .42f, y}, {x + W * .42f, y}}, 3, s < 0 ? kCyan : kOrange, false, 14);
	}
	const float sweep = (t - .35f) / .9f;
	if (sweep > 0 && sweep < 1) { const float x = W * sweep; paint.Poly({{x - 160 + 60, 540 - hgt * .5f}, {x + 60, 540 - hgt * .5f}, {x - 60, 540 + hgt * .5f}, {x - 220, 540 + hgt * .5f}}, {z, kWhite.A(.22f), kWhite.A(.22f), z}); }
	const float k = Ease((t - .25f) / .4f);
	const CarSpec* c = FindCar(bought);
	paint.alpha = out * k;
	paint.Text(Tr("shop.done"), W * .5f, 500, 30, kCyan, Font::Bold, Align::Center);
	paint.Text(c ? c->name : bought, W * .5f, 560 + 18 * (1 - k), 64, kWhite, Font::Display, Align::Center);
	paint.alpha = 1;
}
}
