#include "UiDraw.h"
#include <cstdarg>
#include <cstdio>
#include <cstdlib>

namespace apex::ui
{
int Painter::Add(P2 p, const Color& c)
{
	const P2 q = Map(p);
	list.vertices.push_back({q.x, q.y, c.A(alpha)});
	return static_cast<int>(list.vertices.size()) - 1;
}

DrawCmd& Painter::Mesh()
{
	if (list.commands.empty() || list.commands.back().kind != DrawCmd::Kind::Mesh)
	{
		DrawCmd c;
		c.first = static_cast<int>(list.indices.size());
		list.commands.push_back(c);
	}
	return list.commands.back();
}

void Painter::Tri(int a, int b, int c)
{
	DrawCmd& m = Mesh();
	for (int v : {a, b, c}) list.indices.push_back(v);
	m.count += 3;
}

static float Area(const std::vector<P2>& p)
{
	float s = 0;
	for (size_t i = 0; i < p.size(); ++i) { const P2 a = p[i], b = p[(i + 1) % p.size()]; s += a.x * b.y - b.x * a.y; }
	return s;
}

// Нормаль стыка в точке i, длина учитывает угол.
static P2 Joint(const std::vector<P2>& p, size_t i, bool closed)
{
	const size_t n = p.size();
	auto dir = [&](size_t a, size_t b) { const float x = p[b].x - p[a].x, y = p[b].y - p[a].y, l = std::sqrt(x * x + y * y); return l > 1e-4f ? P2{x / l, y / l} : P2{0, 0}; };
	P2 a = i > 0 || closed ? dir((i + n - 1) % n, i) : dir(i, i + 1), b = i + 1 < n || closed ? dir(i, (i + 1) % n) : a;
	if (a.x == 0 && a.y == 0) a = b;
	if (b.x == 0 && b.y == 0) b = a;
	const P2 m{-(a.y + b.y) * .5f, (a.x + b.x) * .5f};
	const float l2 = std::max(.18f, m.x * m.x + m.y * m.y);
	return {m.x / l2, m.y / l2};
}

void Painter::Strip(const std::vector<P2>& pts, bool closed, const std::vector<std::pair<float, float>>& profile, const std::vector<Color>& colors)
{
	const int n = static_cast<int>(pts.size()), k = static_cast<int>(profile.size());
	if (n < 2) return;
	const int base = static_cast<int>(list.vertices.size());
	for (int i = 0; i < n; ++i)
	{
		const P2 m = Joint(pts, static_cast<size_t>(i), closed);
		for (const auto& [d, a] : profile) Add({pts[i].x + m.x * d, pts[i].y + m.y * d}, colors[colors.size() == 1 ? 0 : i].A(a));
	}
	for (int i = 0; i < (closed ? n : n - 1); ++i)
		for (int j = 0; j + 1 < k; ++j)
		{
			const int a = base + i * k + j, b = base + ((i + 1) % n) * k + j;
			Tri(a, b, b + 1); Tri(a, b + 1, a + 1);
		}
}

void Painter::Poly(const std::vector<P2>& pts, const std::vector<Color>& colors)
{
	const int n = static_cast<int>(pts.size());
	if (n < 3) return;
	const float side = Area(pts) > 0 ? -.7f : .7f; // наружу
	const int base = static_cast<int>(list.vertices.size());
	for (int i = 0; i < n; ++i) Add(pts[i], colors[i]);
	for (int i = 0; i < n; ++i) { const P2 m = Joint(pts, static_cast<size_t>(i), true); Add({pts[i].x + m.x * side, pts[i].y + m.y * side}, colors[i].A(0)); }
	for (int i = 2; i < n; ++i) Tri(base, base + i - 1, base + i);
	for (int i = 0; i < n; ++i) { const int j = (i + 1) % n; Tri(base + i, base + j, base + n + j); Tri(base + i, base + n + j, base + n + i); }
}

void Painter::Fill(const Rect& r, const Color& tl, const Color& tr, const Color& br, const Color& bl)
{
	const int a = Add({r.x, r.y}, tl), b = Add({r.Right(), r.y}, tr), c = Add({r.Right(), r.Bottom()}, br), d = Add({r.x, r.Bottom()}, bl);
	Tri(a, b, c); Tri(a, c, d);
}

void Painter::Glow(const std::vector<P2>& pts, float width, const Color& c)
{
	const float s = Area(pts) > 0 ? -1.f : 1.f;
	Strip(pts, true, {{0, 1}, {s * width * .25f, .5f}, {s * width * .55f, .16f}, {s * width, 0}}, {c});
}

void Painter::Line(const std::vector<P2>& pts, float width, const Color& c, bool closed, float glow)
{
	const float h = std::max(.5f, width * .5f);
	if (glow > 0) Strip(pts, closed, {{-h - glow, 0}, {-h - glow * .4f, .10f}, {-h, .34f}, {h, .34f}, {h + glow * .4f, .10f}, {h + glow, 0}}, {c});
	Strip(pts, closed, {{-h - .6f, 0}, {-h + .4f, 1}, {h - .4f, 1}, {h + .6f, 0}}, {c});
}

void Painter::Arc(P2 c, float r, float from, float to, float width, const Color& a, const Color& b, float glow)
{
	const int n = std::max(3, static_cast<int>(std::abs(to - from) * std::max(12.f, r * .16f)));
	std::vector<P2> p;
	std::vector<Color> col;
	for (int i = 0; i <= n; ++i)
	{
		const float t = static_cast<float>(i) / static_cast<float>(n), q = from + (to - from) * t;
		p.push_back({c.x + std::cos(q) * r, c.y + std::sin(q) * r});
		col.push_back(Mix(a, b, t));
	}
	const float h = width * .5f;
	if (glow > 0) Strip(p, false, {{-h - glow, 0}, {-h - glow * .4f, .10f}, {-h, .34f}, {h, .34f}, {h + glow * .4f, .10f}, {h + glow, 0}}, col);
	Strip(p, false, {{-h - .6f, 0}, {-h + .4f, 1}, {h - .4f, 1}, {h + .6f, 0}}, col);
}

void Painter::Circle(P2 c, float r, const Color& fill)
{
	const int n = std::max(12, static_cast<int>(r * 1.6f));
	std::vector<P2> p;
	for (int i = 0; i < n; ++i) { const float q = static_cast<float>(2 * kPi) * static_cast<float>(i) / static_cast<float>(n); p.push_back({c.x + std::cos(q) * r, c.y + std::sin(q) * r}); }
	Poly(p, fill);
}

void Painter::Text(const std::string& s, float x, float cy, float size, const Color& c, Font f, Align a)
{
	if (s.empty() || alpha * c.a < .004f) return;
	if (a != Align::Left) x -= Width(s, size, f) * (a == Align::Center ? .5f : 1.f);
	const P2 p = Map({x, cy});
	DrawCmd d;
	d.kind = DrawCmd::Kind::Text; d.rect = {p.x, p.y, 0, 0}; d.color = c.A(alpha); d.font = f; d.size = size * scale; d.text = s;
	list.commands.push_back(d);
}

int Painter::Wrapped(const std::string& s, float x, float cy, float width, float size, const Color& c, Font f, float step)
{
	std::string line;
	int lines = 0;
	auto flush = [&] { Text(line, x, cy + static_cast<float>(lines) * size * step, size, c, f); ++lines; line.clear(); };
	for (size_t i = 0; i < s.size();)
	{
		size_t e = s.find(' ', i);
		if (e == std::string::npos) e = s.size();
		const std::string word = s.substr(i, e - i), next = line.empty() ? word : line + " " + word;
		if (!line.empty() && Width(next, size, f) > width) { flush(); line = word; } else line = next;
		i = e + 1;
	}
	if (!line.empty()) flush();
	return lines;
}

void Painter::Image(const std::string& name, const Rect& r, float a, const Rect& uv)
{
	const P2 p = Map({r.x, r.y});
	DrawCmd d;
	d.kind = DrawCmd::Kind::Image; d.rect = {p.x, p.y, r.w * scale, r.h * scale}; d.color = Color{1, 1, 1, a * alpha}; d.text = name; d.uv = uv;
	list.commands.push_back(d);
}

void Painter::Blur(const Rect& r, float strength)
{
	const P2 p = Map({r.x, r.y});
	DrawCmd d;
	d.kind = DrawCmd::Kind::Blur; d.rect = {p.x, p.y, r.w * scale, r.h * scale}; d.size = strength * alpha;
	list.commands.push_back(d);
}

// Иконки на сетке 24x24. L — ломаная, Z — замкнутая, F — заливка (выпуклая), C x y r — окружность, D x y r — круг, A x y r от до — дуга в градусах.
static const char* kIcons[] = {
	"Z 7 4 19 12 7 20",
	"L 5 21 5 3 L 5 4 19 4 15.5 8.5 19 13 5 13",
	"L 8 3 4 21 L 16 3 20 21 L 12 4 12 7 L 12 10.5 12 13.5 L 12 17 12 20.5",
	"L 7 3.5 17 3.5 16.4 10 14.5 13 12 14 9.5 13 7.6 10 7 3.5 L 12 14 12 18.5 L 8 20.5 16 20.5 L 9 18.5 15 18.5 L 7 5.5 3.5 5.5 4.5 9.5 7.6 10.5 L 17 5.5 20.5 5.5 19.5 9.5 16.4 10.5",
	"L 3 21 3 9 12 3.5 21 9 21 21 L 7 21 7 12 17 12 17 21 L 7 15 17 15 L 7 18 17 18",
	"L 2 4 5 4 7.6 15 18 15 20.5 7 6 7 C 9 19 1.6 C 16.5 19 1.6",
	"L 14.5 9.5 5 19 C 4.7 19.3 1.7 A 17 7 4.6 -20 290 L 21.3 5.4 17.6 8.6 15.4 6.4 18.6 2.7",
	"C 12 12 3.4 C 12 12 7 L 12 2.5 12 5 L 12 19 12 21.5 L 2.5 12 5 12 L 19 12 21.5 12 L 5.3 5.3 7 7 L 17 17 18.7 18.7 L 5.3 18.7 7 17 L 17 7 18.7 5.3",
	"L 14 4 5 4 5 20 14 20 L 10 12 21 12 L 17 8 21 12 17 16",
	"Z 3 6 9 3.5 15 6 21 3.5 21 18 15 20.5 9 18 3 20.5 L 9 3.5 9 18 L 15 6 15 20.5",
	"A 12 12 8 -60 220 L 16.4 1.5 16.2 5.6 20.2 6.2",
	"L 4 8 19 8 L 15.5 4.5 19 8 15.5 11.5 L 20 16 5 16 L 8.5 12.5 5 16 8.5 19.5",
	"L 3 11.5 12 4 21 11.5 L 5.5 9.8 5.5 20 18.5 20 18.5 9.8 L 10 20 10 14 14 14 14 20",
	"L 20 12 4 12 L 10 6 4 12 10 18",
	"A 12 12 8.5 60 360 L 20.5 12 16 13 15.2 16.6 16.2 19.4 C 8 10 1.1 C 12 7.3 1.1 C 8.4 14.4 1.1 C 16 9 1.1",
	"Z 5 20 5 10 11 4 19 4 19 20 L 5 11 19 11 L 14.5 14 17 14",
	"Z 7 8 14 8 16 10.5 18.5 10.5 18.5 17 16 17 14 19 8.5 19 6 16.5 6 10 L 10.5 8 10.5 5 L 7.5 5 13.5 5 L 3 11 3 16 L 3 13.5 6 13.5 L 21.5 9.5 21.5 18",
	"L 7 3.5 10 3.5 11.5 13 17 13 19 20 L 11.5 13 9 13 7 3.5 L 9 13 9.5 17 17.6 17",
	"L 11 5 11 19 L 11 5 7 6 4.5 9 4 12 4.5 15 7 18 11 19 L 14 7 21 5.5 L 14 12 21 12 L 14 17 21 18.5",
	"L 12 4 12 20 L 5 7 19 7 L 2.5 14 5 7 7.5 14 L 16.5 14 19 7 21.5 14 A 5 14 2.5 0 180 A 19 14 2.5 0 180 L 8 20 16 20",
	"Z 3 4.5 21 4.5 21 16.5 3 16.5 L 9 20.5 15 20.5 L 12 16.5 12 20.5",
	"Z 4 9.5 8 9.5 12.5 5.5 12.5 18.5 8 14.5 4 14.5 A 12.5 12 4.2 -45 45 A 12.5 12 8 -45 45",
	"L 7.5 7 16.5 7 20 9 21.5 17 19 18.5 15.5 14.5 8.5 14.5 5 18.5 2.5 17 4 9 7.5 7 L 8 9 8 12.6 L 6.2 10.8 9.8 10.8 D 15.2 11.6 1 D 17.4 9.8 1",
	"C 12 12 8.8 C 12 12 2.2 L 3.4 10.5 9.8 11.5 L 20.6 10.5 14.2 11.5 L 12 14.2 12 20.6",
	"Z 3 4 21 4 21 20 3 20 L 3 9 21 9 L 9 9 9 20",
	"C 12 12 8.8 L 3.2 12 20.8 12 L 12 3.2 8.6 7 8.6 17 12 20.8 L 12 3.2 15.4 7 15.4 17 12 20.8",
	"Z 5 10.5 19 10.5 19 20.5 5 20.5 A 12 8.5 4.2 180 360 L 7.8 8.5 7.8 10.5 L 16.2 8.5 16.2 10.5 L 12 14 12 17",
	"L 4 12.5 9.5 18 20 6",
	"Z 12 2.8 14.7 9 21.4 9.6 16.3 14 17.9 20.6 12 17.1 6.1 20.6 7.7 14 2.6 9.6 9.3 9",
	"C 12 12 8.8 L 9.5 17 9.5 7 13 7 15 8.5 15 11 13 12.5 8 12.5 L 8 15 13 15",
	"Z 13.5 2.5 5 13.5 11 13.5 10 21.5 19 9.5 13 9.5",
	"Z 6 9 18 9 21 20.5 3 20.5 C 12 6 2.6",
	"A 12 14 8.5 180 360 L 12 14 16.8 8.6 L 2.5 18.5 21.5 18.5",
	"C 12 12 9 C 12 12 5 D 12 12 1.4 L 12 3 12 7 L 12 17 12 21 L 3 12 7 12 L 17 12 21 12",
	"C 12 12 6.4 C 12 12 2.3 A 12 12 9.6 -50 50 D 12 7.6 .7 D 12 16.4 .7 D 7.6 12 .7",
	"L 5 5 5 19 L 12 5 12 19 L 19 5 19 12 L 5 12 19 12 D 5 5 1.4 D 12 5 1.4 D 19 5 1.4 D 5 19 1.4 D 12 19 1.4",
	"L 2.5 7 21.5 5 21.5 8 2.5 10.5 2.5 7 L 7 10 8.5 17 L 17 8.8 15.5 17 L 5 17 19 17",
	"L 4 20 6 15 10 12 14 11 18 8 20 3.5 L 9 21 10.6 17.6 14 15.6 17.5 14.5 21 11.5 21.8 9",
	"Z 12 3.5 22 20.5 2 20.5 L 12 9.5 12 14.5 D 12 17.5 .9",
	"Z 12 21.5 6 13.5 5 9.5 6.6 5.3 12 2.8 17.4 5.3 19 9.5 18 13.5 C 12 9.5 2.4",
	"L 12 4.5 12 19.5 L 4.5 12 19.5 12",
	"C 10.5 10.5 6.5 L 15.3 15.3 21 21",
	"A 8 10 4 100 270 A 12.5 7.5 5 190 340 A 17.5 10.5 3.6 -80 90 L 7.5 14 17.8 14 L 8 17 6.8 20.5 L 12.4 17 11.2 20.5 L 16.8 17 15.6 20.5",
	"C 12 12 8.8 L 12 6.5 12 12 16 14.5"};
static_assert(sizeof(kIcons) / sizeof(kIcons[0]) == static_cast<size_t>(Icon::Count), "icon table");

void Painter::DrawIcon(Icon i, P2 c, float size, const Color& col, float width)
{
	const float k = size / 24.f, rad = static_cast<float>(kPi) / 180.f;
	auto at = [&](float x, float y) { return P2{c.x + (x - 12) * k, c.y + (y - 12) * k}; };
	const char* s = kIcons[static_cast<int>(i)];
	while (*s)
	{
		while (*s == ' ') ++s;
		const char op = *s++;
		std::vector<float> v;
		for (;;)
		{
			char* end = nullptr;
			const double q = std::strtod(s, &end);
			if (end == s) break;
			v.push_back(static_cast<float>(q));
			s = end;
		}
		while (*s == ' ') ++s;
		if (op == 'C') { Arc(at(v[0], v[1]), v[2] * k, 0, 2 * static_cast<float>(kPi), width, col, col); }
		else if (op == 'D') { Circle(at(v[0], v[1]), v[2] * k, col); }
		else if (op == 'A') { Arc(at(v[0], v[1]), v[2] * k, v[3] * rad, v[4] * rad, width, col, col); }
		else
		{
			std::vector<P2> p;
			for (size_t q = 0; q + 1 < v.size(); q += 2) p.push_back(at(v[q], v[q + 1]));
			Line(p, width, col, op == 'Z');
		}
	}
}

std::vector<P2> Slant(const Rect& r, float k) { return {{r.x + k, r.y}, {r.Right(), r.y}, {r.Right() - k, r.Bottom()}, {r.x, r.Bottom()}}; }
std::vector<P2> Cut(const Rect& r, float c) { return {{r.x, r.y}, {r.Right() - c, r.y}, {r.Right(), r.y + c}, {r.Right(), r.Bottom()}, {r.x + c, r.Bottom()}, {r.x, r.Bottom() - c}}; }

std::string Format(const char* f, ...)
{
	char b[512];
	va_list a;
	va_start(a, f);
	std::vsnprintf(b, sizeof b, f, a);
	va_end(a);
	return b;
}

std::string Group(int value)
{
	std::string s = std::to_string(std::abs(value));
	for (int i = static_cast<int>(s.size()) - 3; i > 0; i -= 3) s.insert(static_cast<size_t>(i), " ");
	return value < 0 ? "-" + s : s;
}
}
