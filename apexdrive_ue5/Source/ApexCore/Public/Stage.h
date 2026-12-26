#pragma once
#include "CarCatalog.h"

// Сцена меню и гаража: ракурсы камеры, мебель гаража, очередь загрузки. По этим же данным делаются рендеры в SourceArt/blender/ui.
namespace apex
{
struct CameraPose
{
	Vec3 eye, target; // в осях машины: начало на земле посередине базы, X вперёд
	double fov = 40;  // по горизонтали, градусы
	double shift = 0; // сдвиг машины вправо, доля ширины кадра: слева стоит меню
	double focus = 5;
};

constexpr double kShotSeconds = 9; // один ракурс главного меню
constexpr int kShots = 4;
constexpr double kShowSeconds = kShotSeconds * kShots; // потом другая машина
APEXCORE_API CameraPose MenuShot(double time, const CarSpec& car);
// Затемнение на стыке ракурсов и машин, 0..1.
APEXCORE_API double MenuFade(double time);
// Яркость фар: загораются с коротким миганием, 0..1.
APEXCORE_API double LampRamp(double sinceSwitch);

struct Orbit
{
	double yaw = 35, pitch = 8, distance = 6.2; // градусы и метры
	double yawGoal = 35, pitchGoal = 8, distanceGoal = 6.2;
	bool inside = false; // место водителя
	void Turn(double dYaw, double dPitch) { yawGoal += dYaw; pitchGoal = Clamp(pitchGoal + dPitch, inside ? -35 : 1.5, inside ? 40 : 55); }
	void Zoom(double k) { distanceGoal = Clamp(distanceGoal * k, 3.2, 9.0); }
	void Step(double dt) { const double k = 1 - std::exp(-dt * 7); yaw += (yawGoal - yaw) * k; pitch += (pitchGoal - pitch) * k; distance += (distanceGoal - distance) * k; }
};
APEXCORE_API CameraPose OrbitShot(const Orbit& orbit, const CarSpec& car, const Vec3& driverEye);

// Гараж собран из простых тел, поэтому одинаков в игре и на рендерах.
struct StagePart
{
	enum class Shape : uint8_t { Box, Cylinder } shape = Shape::Box;
	Vec3 pos, size;      // метры; цилиндр стоит вдоль Z, size — диаметры и высота
	double pitch = 0, yaw = 0; // градусы
	float color[3] = {.1f, .1f, .1f};
	float roughness = .6f, metallic = 0, glow = 0; // glow > 0 — светящаяся панель
};
struct StageLamp { Vec3 pos; double width, height, lumens; float color[3]; bool down; };
APEXCORE_API std::vector<StagePart> GarageParts();
APEXCORE_API std::vector<StageLamp> GarageLamps();
constexpr double kGarageHalfX = 9, kGarageHalfY = 7.5, kGarageHeight = 4.2;

// Загрузка по шагам с настоящим прогрессом. Каждый шаг выполняется целиком между кадрами, поэтому экран успевает рисоваться.
class APEXCORE_API LoadQueue
{
public:
	enum class State : uint8_t { Idle, Running, Done, Failed };
	void Begin(double timeoutSeconds) { steps.clear(); at = 0; clock = 0; timeout = timeoutSeconds; error.clear(); state = State::Running; }
	// run возвращает: 1 готово, 0 ещё не всё (позвать снова), -1 ошибка.
	void Add(const char* key, double weight, std::function<int()> run) { steps.push_back({key, weight, std::move(run)}); }
	void Step(double dt);
	void Fail(const std::string& why) { error = why; state = State::Failed; }
	void Retry() { if (state == State::Failed) { clock = 0; error.clear(); state = State::Running; } } // с того шага, на котором сорвалось
	void Cancel() { steps.clear(); state = State::Idle; }
	State Status() const { return state; }
	double Progress() const;      // 0..1 по весам готовых шагов
	const char* Current() const { return at < steps.size() ? steps[at].key : ""; }
	const std::string& Error() const { return error; }
private:
	struct Item { const char* key; double weight; std::function<int()> run; };
	std::vector<Item> steps;
	size_t at = 0;
	double clock = 0, timeout = 60;
	std::string error;
	State state = State::Idle;
};
}
