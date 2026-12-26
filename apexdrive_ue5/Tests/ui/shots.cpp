// Снимки интерфейса без Unreal: тот же код ApexCore, что и в игре, выводится поверх подготовленных фонов.
// shots <Content/UI> <папка фонов> <папка снимков> [ширина высота] [en] [фильтр]
// Нужны FreeType и stb (stb_image.h, stb_image_write.h).
#include "MockHost.h"
#include "CarRig.h"
#include <ft2build.h>
#include FT_FREETYPE_H
#define STB_IMAGE_IMPLEMENTATION
#define STB_IMAGE_WRITE_IMPLEMENTATION
#if defined(__GNUC__)
#pragma GCC diagnostic push
#pragma GCC diagnostic ignored "-Wall"
#pragma GCC diagnostic ignored "-Wextra"
#endif
#include <stb_image.h>
#include <stb_image_write.h>
#if defined(__GNUC__)
#pragma GCC diagnostic pop
#endif
#include <cstdio>
#include <cstring>

using namespace apex;
using namespace apex::ui;

struct Picture
{
	int w = 0, h = 0;
	std::vector<unsigned char> px;
	bool Load(const std::string& path) { int n; unsigned char* d = stbi_load(path.c_str(), &w, &h, &n, 4); if (!d) return false; px.assign(d, d + size_t(w) * size_t(h) * 4); stbi_image_free(d); return true; }
	void Sample(float x, float y, float* o) const
	{
		x = std::clamp(x - .5f, 0.f, float(w - 1)); y = std::clamp(y - .5f, 0.f, float(h - 1));
		const int x0 = int(x), y0 = int(y), x1 = std::min(x0 + 1, w - 1), y1 = std::min(y0 + 1, h - 1);
		const float fx = x - float(x0), fy = y - float(y0);
		for (int c = 0; c < 4; ++c)
		{
			auto at = [&](int a, int b) { return float(px[(size_t(b) * size_t(w) + size_t(a)) * 4 + size_t(c)]) / 255; };
			o[c] = (at(x0, y0) * (1 - fx) + at(x1, y0) * fx) * (1 - fy) + (at(x0, y1) * (1 - fx) + at(x1, y1) * fx) * fy;
		}
	}
	Picture Shrink(int k) const // среднее по k x k, чтобы уменьшенная картинка не рябила
	{
		Picture o; o.w = w / k; o.h = h / k; o.px.resize(size_t(o.w) * size_t(o.h) * 4);
		for (int y = 0; y < o.h; ++y) for (int x = 0; x < o.w; ++x) for (int c = 0; c < 4; ++c) { int s = 0; for (int j = 0; j < k; ++j) for (int i = 0; i < k; ++i) s += px[(size_t(y * k + j) * size_t(w) + size_t(x * k + i)) * 4 + size_t(c)]; o.px[(size_t(y) * size_t(o.w) + size_t(x)) * 4 + size_t(c)] = (unsigned char)(s / (k * k)); }
		return o;
	}
};

struct Canvas
{
	int w, h; std::vector<float> px; // rgb, как на экране
	FT_Library ft{}; FT_Face faces[3]{};
	std::map<std::string, Picture> pictures;
	std::string content;
	Canvas(int a, int b, const std::string& dir) : w(a), h(b), px(size_t(a) * size_t(b) * 3), content(dir)
	{
		FT_Init_FreeType(&ft);
		static const char* names[] = {"Exo2-Medium.ttf", "Exo2-Bold.ttf", "Exo2-ExtraBoldItalic.ttf"};
		for (int i = 0; i < 3; ++i) if (FT_New_Face(ft, (dir + "/Fonts/" + names[i]).c_str(), 0, &faces[i])) { std::printf("нет шрифта %s\n", names[i]); std::exit(1); }
	}
	void Blend(int x, int y, float r, float g, float b, float a) { if (x < 0 || y < 0 || x >= w || y >= h || a <= 0) return; float* p = &px[(size_t(y) * size_t(w) + size_t(x)) * 3]; p[0] += (r - p[0]) * a; p[1] += (g - p[1]) * a; p[2] += (b - p[2]) * a; }
	void Tri(const Vertex& a, const Vertex& b, const Vertex& c, float k)
	{
		const float ax = a.x * k, ay = a.y * k, bx = b.x * k, by = b.y * k, cx = c.x * k, cy = c.y * k, area = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax);
		if (std::abs(area) < 1e-6f) return;
		const int x0 = std::max(0, int(std::floor(std::min({ax, bx, cx})))), x1 = std::min(w - 1, int(std::ceil(std::max({ax, bx, cx})))), y0 = std::max(0, int(std::floor(std::min({ay, by, cy})))), y1 = std::min(h - 1, int(std::ceil(std::max({ay, by, cy}))));
		auto top = [&](float ex, float ey) { return area > 0 ? (ey < 0 || (ey == 0 && ex > 0)) : (ey > 0 || (ey == 0 && ex < 0)); }; // общий край соседних треугольников красится один раз
		const bool ta = top(cx - bx, cy - by), tb = top(ax - cx, ay - cy), tc = top(bx - ax, by - ay);
		for (int y = y0; y <= y1; ++y) for (int x = x0; x <= x1; ++x)
		{
			const float qx = float(x) + .5f, qy = float(y) + .5f;
			const float u = ((bx - qx) * (cy - qy) - (by - qy) * (cx - qx)) / area, v = ((cx - qx) * (ay - qy) - (cy - qy) * (ax - qx)) / area, t = 1 - u - v;
			if (u < 0 || v < 0 || t < 0 || (u == 0 && !ta) || (v == 0 && !tb) || (t == 0 && !tc)) continue;
			Blend(x, y, a.color.r * u + b.color.r * v + c.color.r * t, a.color.g * u + b.color.g * v + c.color.g * t, a.color.b * u + b.color.b * v + c.color.b * t, a.color.a * u + b.color.a * v + c.color.a * t);
		}
	}
	static uint32_t Next(const std::string& s, size_t& i)
	{
		const unsigned char c = (unsigned char)s[i++];
		if (c < 0x80) return c;
		const int n = c >= 0xF0 ? 3 : c >= 0xE0 ? 2 : 1; uint32_t v = c & (0x3F >> n);
		for (int k = 0; k < n && i < s.size(); ++k) v = v << 6 | ((unsigned char)s[i++] & 0x3F);
		return v;
	}
	float Measure(apex::ui::Font f, float size, const std::string& s) { FT_Face q = faces[int(f)]; FT_Set_Pixel_Sizes(q, 0, 256); float n = 0; for (size_t i = 0; i < s.size();) { if (!FT_Load_Char(q, Next(s, i), FT_LOAD_NO_BITMAP | FT_LOAD_NO_HINTING)) n += float(q->glyph->linearHoriAdvance) / 65536; } return n * size / 256; }
	void Text(const DrawCmd& c, float k)
	{
		FT_Face q = faces[int(c.font)];
		const float size = c.size * k; if (size < 1) return;
		FT_Set_Char_Size(q, 0, FT_F26Dot6(size * 64), 72, 72);
		float x = c.rect.x * k; const float base = (c.rect.y + kFontCap * .5f * c.size) * k;
		for (size_t i = 0; i < c.text.size();)
		{
			const uint32_t code = Next(c.text, i);
			if (!FT_Get_Char_Index(q, code)) { std::printf("нет знака U+%04X в \"%s\"\n", code, c.text.c_str()); continue; }
			FT_Vector shift{FT_Pos((x - std::floor(x)) * 64), FT_Pos((std::ceil(base) - base) * 64)}; FT_Set_Transform(q, nullptr, &shift);
			if (FT_Load_Char(q, code, FT_LOAD_RENDER | FT_LOAD_NO_HINTING)) continue;
			const FT_GlyphSlot g = q->glyph; const int gx = int(std::floor(x)) + g->bitmap_left, gy = int(std::ceil(base)) - g->bitmap_top;
			for (int b = 0; b < int(g->bitmap.rows); ++b) for (int a = 0; a < int(g->bitmap.width); ++a) Blend(gx + a, gy + b, c.color.r, c.color.g, c.color.b, c.color.a * float(g->bitmap.buffer[b * g->bitmap.pitch + a]) / 255);
			x += float(g->linearHoriAdvance) / 65536;
		}
		FT_Set_Transform(q, nullptr, nullptr);
	}
	const Picture* Get(const std::string& name)
	{
		auto it = pictures.find(name);
		if (it == pictures.end()) { Picture p; const std::string base = content + (name.rfind("car/", 0) == 0 ? "/Cars/" + name.substr(4) : "/Load/" + name.substr(5)); if (!p.Load(base + ".png")) p.Load(base + ".jpg"); it = pictures.emplace(name, p).first; }
		return it->second.w ? &it->second : nullptr;
	}
	void Image(const Picture& src, const Rect& r, const Rect& uv, float alpha, float k)
	{
		const int s = std::max(1, int(float(src.w) * uv.w / std::max(1.f, r.w * k) + .3f)); const Picture small = s > 1 ? src.Shrink(s) : Picture(); const Picture& p = s > 1 ? small : src;
		for (int y = std::max(0, int(r.y * k)); y < std::min(h, int(std::ceil(r.Bottom() * k))); ++y) for (int x = std::max(0, int(r.x * k)); x < std::min(w, int(std::ceil(r.Right() * k))); ++x)
		{
			const float u = uv.x + uv.w * ((float(x) + .5f) / k - r.x) / r.w, v = uv.y + uv.h * ((float(y) + .5f) / k - r.y) / r.h;
			if (u < 0 || v < 0 || u > 1 || v > 1) continue;
			float c[4]; p.Sample(u * float(p.w), v * float(p.h), c); Blend(x, y, c[0], c[1], c[2], c[3] * alpha);
		}
	}
	void Blur(const DrawCmd& c, float k)
	{
		const int x0 = std::max(0, int(c.rect.x * k)), x1 = std::min(w, int(c.rect.Right() * k)), y0 = std::max(0, int(c.rect.y * k)), y1 = std::min(h, int(c.rect.Bottom() * k)), rad = std::max(1, int(c.size * 16 * k)); if (x1 <= x0 || y1 <= y0) return;
		for (int pass = 0; pass < 6; ++pass)
		{
			const bool hor = pass % 2 == 0; std::vector<float> line(size_t(std::max(w, h)) * 3);
			for (int a = hor ? y0 : x0; a < (hor ? y1 : x1); ++a)
			{
				const int lo = hor ? x0 : y0, hi = hor ? x1 : y1; auto at = [&](int i) { i = std::clamp(i, lo, hi - 1); return &px[(hor ? size_t(a) * size_t(w) + size_t(i) : size_t(i) * size_t(w) + size_t(a)) * 3]; };
				float s[3] = {}; for (int i = lo - rad; i <= lo + rad; ++i) for (int q = 0; q < 3; ++q) s[q] += at(i)[q];
				for (int i = lo; i < hi; ++i) { for (int q = 0; q < 3; ++q) { line[size_t(i) * 3 + size_t(q)] = s[q] / float(2 * rad + 1); s[q] += at(i + rad + 1)[q] - at(i - rad)[q]; } }
				for (int i = lo; i < hi; ++i) std::memcpy(at(i), &line[size_t(i) * 3], 12);
			}
		}
	}
	void Draw(const DrawList& l)
	{
		const float k = float(h) / 1080;
		for (const DrawCmd& c : l.commands) if (c.kind == DrawCmd::Kind::Blur) Blur(c, k); // стекло размывает только сцену, как UBackgroundBlur под виджетом
		for (const DrawCmd& c : l.commands)
		{
			if (c.kind == DrawCmd::Kind::Mesh) for (int i = c.first; i + 2 < c.first + c.count; i += 3) Tri(l.vertices[size_t(l.indices[size_t(i)])], l.vertices[size_t(l.indices[size_t(i) + 1])], l.vertices[size_t(l.indices[size_t(i) + 2])], k);
			else if (c.kind == DrawCmd::Kind::Text) Text(c, k);
			else if (c.kind == DrawCmd::Kind::Image) if (const Picture* p = Get(c.text)) Image(*p, c.rect, c.uv, c.color.a, k);
		}
	}
	void Save(const std::string& path) { std::vector<unsigned char> o(px.size()); for (size_t i = 0; i < px.size(); ++i) o[i] = (unsigned char)std::clamp(px[i] * 255 + .5f, 0.f, 255.f); stbi_write_png(path.c_str(), w, h, 3, o.data(), w * 3); }
};

struct Shot { const char* name; const char* back; std::vector<const char*> path; float extra; };

int main(int argc, char** argv)
{
	if (argc < 4) { std::printf("shots <Content/UI> <фоны> <снимки> [ширина высота] [en] [фильтр]\n"); return 2; }
	const std::string content = argv[1], backs = argv[2], out = argv[3];
	const int w = argc > 5 ? std::atoi(argv[4]) : 1920, h = argc > 5 ? std::atoi(argv[5]) : 1080;
	const bool eng = argc > 6 && std::string(argv[6]) == "en"; const std::string filter = argc > 7 ? argv[7] : "";
	const RoadNetwork net; int bad = 0;
	const std::vector<Shot> shots = {
		{"01_menu", "menu", {}, 0}, {"02_new_game", "menu", {"main.new"}, 0}, {"03_career", "menu", {"main.career"}, 0}, {"04_free_roam", "menu", {"main.free"}, 0}, {"05_quick_race", "menu", {"main.career", "career.quick"}, 0},
		{"06_garage", "garage", {"main.garage", "@garage.engine"}, 1}, {"07_garage_open", "garage_open", {"main.garage", "garage.doors"}, 1}, {"08_interior", "interior", {"main.garage", "garage.seat"}, 1}, {"09_paint", "garage_side", {"main.garage", "garage.paint", "@paint.s11"}, 1},
		{"10_tuning", "garage_side", {"main.tuning", "@part.engine"}, 1.5f}, {"11_setup", "garage_side", {"main.tuning", "tune.setup", "@setup.springs"}, 1}, {"12_wheels", "garage_side", {"main.tuning", "tune.wheels"}, 1},
		{"13_showroom", "showroom", {"main.shop", "card.rs6c8", "@card.gt63s"}, 1.5f}, {"14_buy", "showroom", {"main.shop", "card.rs6c8", "shop.buy"}, 1}, {"15_purchase", "showroom", {"main.shop", "card.rs6c8", "shop.buy", "dialog.yes"}, .5f}, {"16_compare", "garage", {"main.shop", "card.m5g90", "shop.compare", "card.rs6c8", "shop.compare", "card.e63s", "shop.compare", "shop.show"}, 2},
		{"17_graphics", "menu", {"main.settings"}, 1}, {"18_display", "menu", {"main.settings", "tab.1"}, 1}, {"19_sound", "menu", {"main.settings", "tab.2", "@snd.music"}, 1}, {"20_controls", "menu", {"main.settings", "tab.3"}, 1}, {"21_gameplay", "menu", {"main.settings", "tab.4"}, 1}, {"22_interface", "menu", {"main.settings", "tab.5"}, 1}, {"23_language", "menu", {"main.settings", "tab.6"}, 1}, {"24_keys", "menu", {"main.settings", "tab.3", "ctl.keys"}, 1},
		{"25_hud_free", "road", {"main.continue", "#drive"}, 1}, {"26_hud_race", "road", {"main.continue", "#race"}, 1}, {"27_hud_start", "road", {"main.continue", "#count"}, .3f}, {"28_hud_drift", "road", {"main.continue", "#drift"}, 1}, {"29_hud_drag", "road", {"main.continue", "#drag"}, 1}, {"30_pause", "road", {"main.continue", "#race", "#pause"}, 1}, {"31_map", "road", {"main.continue", "#pause", "pause.map", "map.touge"}, 1}, {"32_results", "road", {"main.career", "career.rookie_cup", "#results"}, 2},
		{"40_load_0", "", {"#load0"}, 5}, {"41_load_1", "", {"#load1"}, 5}, {"42_load_2", "", {"#load2"}, 5}, {"43_load_3", "", {"#load3"}, 5}, {"44_load_4", "", {"#load4"}, 5}, {"45_load_5", "", {"#load5"}, 5}, {"46_load_6", "", {"#load6"}, 5}, {"47_load_7", "", {"#load7"}, 5}, {"48_load_open", "road", {"main.continue", "#open"}, 0}, {"49_load_error", "", {"#error"}, 1}};
	for (const Shot& s : shots)
	{
		if (!filter.empty() && std::string(s.name).find(filter) == std::string::npos) continue;
		Canvas c(w, h, content); MockGame g(net); Ui ui(g);
		g.pictures = true; g.prefs.english = eng; g.prefs.started = true;
		ui.LoadLanguage(false, ReadAll(content + "/Text/ru.txt")); ui.LoadLanguage(true, ReadAll(content + "/Text/en.txt"));
		ui.paint.measure = [&](apex::ui::Font f, float size, const std::string& t) { return c.Measure(f, size, t); };
		g.profile.cars["m5f90"].tuning.engine = 1; g.profile.cars["e63s"]; g.profile.cars["m3e46"]; g.profile.cars["r8v10"]; g.profile.current = "m5f90"; g.profile.money = 248500; g.profile.xp = 9400;
		g.career.stars = {3, 3, 2, 1, 3}; g.view.caps.hardwareRayTracing = g.view.caps.dlss = g.view.caps.dlssFrameGen = true; g.graphics = MakeProfile(Quality::Ultra);
		auto& t = g.view.t; t.frameMs = 11.8; t.gpuMs = 10.9; t.gameMs = 5.1; t.renderMs = 6.2; t.vramMb = 7300; t.vramBudget = 11200; t.redline = 7200; t.rpm = 5650; t.kmh = 187; t.gear = 4; t.lights = true;
		const Road& road = net.Roads()[size_t(net.Find("city"))]; const RoadSample at = road.At(700); t.x = at.x; t.y = at.y; t.yaw = at.heading;
		Input in; in.gamepad = true;
		auto wait = [&](float sec) { for (float q = 0; q < sec; q += 1 / 60.f) ui.Frame(in, g.view, float(w) / float(h), 1 / 60.); };
		wait(3.2f);
		for (const std::string id : s.path)
		{
			if (id == "#drive") { const RoadSample q = net.Roads()[size_t(net.Find("circuit"))].At(30); ui.SetDestination(g.view, q.x, q.y); }
			else if (id == "#race") { t.kind = EventKind::Race; t.position = 2; t.racers = 6; t.lap = 2; t.laps = 3; t.lapTime = 48.37; t.raceTime = 131.2; t.best = 82.61; t.abs = true; for (double q : {-60., 45., 90., 130.}) { const RoadSample r = road.At(700 + q); t.rivals.push_back({float(r.x), float(r.y)}); } g.prefs.performance = true; for (int i = 0; i < 240; ++i) t.frames.push_back(11.5f + 1.4f * std::sin(float(i) * .3f) + (i % 61 == 0 ? 9.f : 0.f)); }
			else if (id == "#count") { t.kind = EventKind::Race; t.position = 4; t.racers = 6; t.laps = 3; t.counting = true; t.countdown = 1.8; t.kmh = 0; t.rpm = 4200; t.gear = 1; }
			else if (id == "#drift") { t.kind = EventKind::Drift; t.drift = 5240; t.driftNow = 860; t.driftMultiplier = 2.4; t.driftAngle = .61; t.target = 6000; t.left = 47; t.esp = true; t.espOn = false; t.kmh = 96; t.rpm = 7050; t.gear = 3; }
			else if (id == "#drag") { t.kind = EventKind::Drag; t.dragTime = 7.482; t.kmh = 214; }
			else if (id == "#pause") { ui.OpenPause(); wait(.6f); }
			else if (id == "#results") { auto& r = g.view.results; r.ready = true; r.setup = CareerEvents()[0].setup; r.place = 1; r.racers = 4; r.stars = 3; r.prize = 5200; r.bonus = 4000; r.time = 83.42; r.best = 83.42; wait(1); }
			else if (id.rfind("#load", 0) == 0) { ui.Frame(in, g.view, float(w) / float(h), 1); wait(1.f); g.prefs.loadingArt = id[5] - '0'; g.view.loading = {true, .13 + .11 * (id[5] - '0'), "scenery", ""}; }
			else if (id == "#open") { g.view.loading = {true, 1, "warm", ""}; g.prefs.loadingArt = 5; wait(3); g.view.loading.active = false; wait(.42f); }
			else if (id == "#error") { g.prefs.loadingArt = 6; wait(1); g.view.loading = {false, .4, "roads", "roads"}; }
			else if (id[0] == '@') { ui.SetFocus(id.substr(1)); wait(.4f); }
			else { bool have = false; for (const Item& i : ui.Items()) have |= i.id == id; if (!have) { std::printf("%s: нет %s\n", s.name, id.c_str()); ++bad; } ui.SetFocus(id); in.accept = true; ui.Frame(in, g.view, float(w) / float(h), 1 / 60.); in.accept = false; wait(id == "dialog.yes" ? .1f : .7f); }
		}
		wait(s.extra);
		const std::string back = s.back;
		Picture p; if (!back.empty()) { if (!p.Load(backs + "/" + back + ".png")) p.Load(backs + "/" + back + ".jpg"); }
		if (p.w) { const float k = std::max(1920.f * float(w) / float(h) / (1920.f * 16 / 9), 1.f); const float bw = 1080 * std::max(float(w) / float(h), 16 / 9.f), bh = bw * 9 / 16; (void)k; c.Image(p, {540 * float(w) / float(h) - bw / 2, 540 - bh / 2, bw, bh}, {0, 0, 1, 1}, 1, float(h) / 1080); }
		const DrawList& l = ui.paint.list; c.Draw(l);
		for (const DrawCmd& d : l.commands) if (d.kind == DrawCmd::Kind::Text && d.color.a > .05f) { const float x1 = d.rect.x + c.Measure(d.font, d.size, d.text); if (d.rect.x < -1 || x1 > 1080 * float(w) / float(h) + 1) { std::printf("%s: строка за краем экрана: %s\n", s.name, d.text.c_str()); ++bad; } }
		for (const std::string& m : ui.Missing()) { std::printf("%s: нет строки %s\n", s.name, m.c_str()); ++bad; }
		c.Save(out + "/" + s.name + ".png");
		std::printf("%s\n", s.name); std::fflush(stdout);
	}
	return bad ? 1 : 0;
}
