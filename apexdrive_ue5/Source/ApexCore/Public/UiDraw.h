#pragma once
#include "ApexMath.h"

// Рисование интерфейса без движка: экран превращается в список треугольников, строк, картинок и размытых областей.
// Список выводит UApexUIWidget (Slate) и Tests/ui/shots.cpp (снимки для проверки). Единица — 1/1080 высоты экрана.
namespace apex::ui
{
struct P2 { float x = 0, y = 0; };
struct Rect
{
	float x = 0, y = 0, w = 0, h = 0;
	bool Has(P2 p) const { return p.x >= x && p.y >= y && p.x < x + w && p.y < y + h; }
	float Cx() const { return x + w * .5f; }
	float Cy() const { return y + h * .5f; }
	float Right() const { return x + w; }
	float Bottom() const { return y + h; }
	Rect Grow(float d) const { return {x - d, y - d, w + 2 * d, h + 2 * d}; }
};

struct Color
{
	float r = 1, g = 1, b = 1, a = 1; // sRGB, как в макете
	Color A(float alpha) const { return {r, g, b, a * alpha}; }
};
constexpr Color Hex(uint32_t v, float a = 1) { return {static_cast<float>((v >> 16) & 255) / 255.f, static_cast<float>((v >> 8) & 255) / 255.f, static_cast<float>(v & 255) / 255.f, a}; }
inline Color Mix(const Color& a, const Color& b, float t) { return {a.r + (b.r - a.r) * t, a.g + (b.g - a.g) * t, a.b + (b.b - a.b) * t, a.a + (b.a - a.a) * t}; }

// Палитра Premium Automotive UI
constexpr Color kGraphite = Hex(0x101216), kSteel = Hex(0x20242B), kWhite = Hex(0xFFFFFF), kCyan = Hex(0x00D4FF), kOrange = Hex(0xFF6200);
constexpr Color kDim = Hex(0x9AA3B0), kRed = Hex(0xFF2F3D), kGreen = Hex(0x35E07A);

enum class Font : uint8_t { Medium, Bold, Display, Count }; // Exo 2: Medium, Bold и курсивный ExtraBold
enum class Align : uint8_t { Left, Center, Right };
// Доли кегля у Exo 2: верх строки и высота прописной буквы. По ним текст ставится по центру прописных.
constexpr float kFontAscent = .999f, kFontCap = .69f;

struct Vertex { float x, y; Color color; };
struct DrawCmd
{
	enum class Kind : uint8_t { Mesh, Text, Image, Blur } kind = Kind::Mesh;
	int first = 0, count = 0;   // Mesh: диапазон индексов
	Rect rect;                  // Image и Blur; у текста x, y — левый край и середина прописных
	Color color;
	Font font = Font::Medium;
	float size = 0;             // кегль в единицах экрана; у Blur — сила 0..1
	std::string text;           // строка UTF-8 или имя картинки
	Rect uv{0, 0, 1, 1};
};

struct DrawList
{
	std::vector<Vertex> vertices;
	std::vector<int> indices;
	std::vector<DrawCmd> commands;
	void Clear() { vertices.clear(); indices.clear(); commands.clear(); }
};

enum class Icon : uint8_t
{
	Play, Flag, Road, Trophy, Garage, Cart, Wrench, Gear, Exit, Map, Restart, Swap, Home, Back, Paint, Door, Engine, Seat, Light, Compare,
	Screen, Sound, Pad, Wheel, Layout, Globe, Lock, Check, Star, Coin, Bolt, Weight, Turn, Tire, Brake, Gearbox, Wing, Drift, Warn, Pin, Plus, Search, Rain, Clock, Count
};

class APEXCORE_API Painter
{
public:
	DrawList list;
	std::function<float(Font, float, const std::string&)> measure; // ширина строки

	// Состояние, действует на всё, что рисуется дальше.
	float alpha = 1, scale = 1;
	P2 pivot, offset;

	P2 Map(P2 p) const { return {(p.x - pivot.x) * scale + pivot.x + offset.x, (p.y - pivot.y) * scale + pivot.y + offset.y}; }

	void Poly(const std::vector<P2>& pts, const std::vector<Color>& colors);            // выпуклый, сглаженный край
	void Poly(const std::vector<P2>& pts, const Color& c) { Poly(pts, std::vector<Color>(pts.size(), c)); }
	void Fill(const Rect& r, const Color& c) { Fill(r, c, c, c, c); }
	void Fill(const Rect& r, const Color& tl, const Color& tr, const Color& br, const Color& bl); // без сглаживания, для полос и подложек
	void Glow(const std::vector<P2>& pts, float width, const Color& c);                 // свечение наружу от выпуклого контура
	void Line(const std::vector<P2>& pts, float width, const Color& c, bool closed = false, float glow = 0);
	void Arc(P2 c, float r, float from, float to, float width, const Color& a, const Color& b, float glow = 0); // углы в радианах, 0 — вправо, по часовой
	void Circle(P2 c, float r, const Color& fill);
	void Text(const std::string& s, float x, float cy, float size, const Color& c, Font f = Font::Medium, Align a = Align::Left);
	float Width(const std::string& s, float size, Font f = Font::Medium) const { return measure ? measure(f, size, s) : static_cast<float>(s.size()) * size * .5f; }
	int Wrapped(const std::string& s, float x, float cy, float width, float size, const Color& c, Font f = Font::Medium, float step = 1.45f); // число строк
	void Image(const std::string& name, const Rect& r, float a = 1, const Rect& uv = {0, 0, 1, 1});
	void Blur(const Rect& r, float strength);
	void DrawIcon(Icon i, P2 c, float size, const Color& col, float width = 1.8f);

private:
	int Add(P2 p, const Color& c);
	void Tri(int a, int b, int c);
	void Strip(const std::vector<P2>& pts, bool closed, const std::vector<std::pair<float, float>>& profile, const std::vector<Color>& colors);
	DrawCmd& Mesh();
};

// Параллелограмм с наклоном вправо: основная форма кнопок и плашек.
APEXCORE_API std::vector<P2> Slant(const Rect& r, float skew);
// Панель со срезанными правым верхним и левым нижним углами.
APEXCORE_API std::vector<P2> Cut(const Rect& r, float cut);
APEXCORE_API std::string Group(int value); // 118000 -> "118 000"
APEXCORE_API std::string Format(const char* f, ...);
inline float Ease(float t) { t = std::min(1.f, std::max(0.f, t)); return 1 - (1 - t) * (1 - t) * (1 - t); }
inline float Smooth(float t) { t = std::min(1.f, std::max(0.f, t)); return t * t * (3 - 2 * t); }
}
