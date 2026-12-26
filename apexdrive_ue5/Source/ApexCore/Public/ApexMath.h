#pragma once
// ApexCore: чистый C++20 без заголовков движка. Тестируется отдельно (Tests/CMakeLists.txt).
// Оси как в UE: X вперёд, Y вправо, Z вверх. Единицы СИ (метры, кг, секунды, радианы).
#ifdef APEXCORE_API
#include "CoreTypes.h" // сборка в Unreal: UBT пишет сюда DLLEXPORT или DLLIMPORT, а определены они здесь
#else
#define APEXCORE_API
#endif
#include <algorithm>
#include <array>
#include <cmath>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>

namespace apex
{
constexpr double kPi = 3.14159265358979323846;
constexpr double kGravity = 9.81;

struct Vec3
{
	double x = 0, y = 0, z = 0;
	Vec3 operator+(const Vec3& o) const { return {x + o.x, y + o.y, z + o.z}; }
	Vec3 operator-(const Vec3& o) const { return {x - o.x, y - o.y, z - o.z}; }
	Vec3 operator*(double s) const { return {x * s, y * s, z * s}; }
	Vec3& operator+=(const Vec3& o) { x += o.x; y += o.y; z += o.z; return *this; }
};
inline double Dot(const Vec3& a, const Vec3& b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline Vec3 Cross(const Vec3& a, const Vec3& b)
{
	return {a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x};
}
inline double Length(const Vec3& a) { return std::sqrt(Dot(a, a)); }
inline double Length2D(double x, double y) { return std::sqrt(x * x + y * y); }
inline double Clamp(double v, double lo, double hi) { return std::min(hi, std::max(lo, v)); }
inline double Lerp(double a, double b, double t) { return a + (b - a) * t; }
inline double SmoothStep(double a, double b, double v)
{
	const double t = Clamp((v - a) / (b - a), 0.0, 1.0);
	return t * t * (3.0 - 2.0 * t);
}
inline double WrapAngle(double a)
{
	a = std::fmod(a + kPi, 2.0 * kPi);
	return a < 0 ? a + kPi : a - kPi;
}
}
