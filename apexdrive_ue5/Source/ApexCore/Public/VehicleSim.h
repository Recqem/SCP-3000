#pragma once
#include "CarCatalog.h"

namespace apex
{
struct DriverInput
{
	double throttle = 0, brake = 0, steer = 0, clutch = 0, handbrake = 0; // steer: -1 влево, +1 вправо
	bool shiftUp = false, shiftDown = false; // фронт нажатия, не удержание
	bool reverse = false; // только для автомата: газ едет назад
};

struct Assists { bool automatic = true, abs = true, tractionControl = true, autoClutch = true, stability = true; };

// Кинематика корпуса в ЛОКАЛЬНЫХ осях машины.
struct BodyState { Vec3 velocity, angularVelocity, up{0, 0, 1}; };

struct WheelContact
{
	bool hit = false;
	double distance = 0;   // от точки крепления вниз до земли, м
	Vec3 normal{0, 0, 1};  // локальная нормаль
	double surfaceGrip = 1; // 1 асфальт, 0.72 мокрый, 0.55 трава
	double rolling = 0.013;
};

struct WheelState
{
	double omega = 0, load = 0, compression = 0, slip = 0, slipAngle = 0, spinAngle = 0;
	bool grounded = false, locked = false;
};

struct SimOutput { Vec3 force, torque; double wheelTorque = 0; }; // локальные, относительно центра масс; wheelTorque — обратная связь руля -1..1

class APEXCORE_API VehicleSim
{
public:
	explicit VehicleSim(const CarSpec& spec = CarSpec{}, const Tuning& tuning = Tuning{});

	SimOutput Step(double dt, const DriverInput& in, const BodyState& body, const std::array<WheelContact, 4>& contacts);
	void Reset();

	// 0 FL, 1 FR, 2 RL, 3 RR
	Vec3 WheelMount(int i) const;
	double RayLength() const { return kSuspTravel + car.wheelRadius; }
	double RestRideHeight() const; // высота ЦМ над землёй в покое
	double MaxTorqueAt(double rpm) const;
	double Rpm() const { return engineOmega * 60.0 / (2 * kPi); }
	double SteerAngle() const { return steerAngle; }

	CarSpec car;
	Assists assists;
	std::array<WheelState, 4> wheels;
	int gear = 1;           // -1 задний, 0 нейтраль
	bool stalled = false;
	bool absActive = false, escActive = false; // сработали на последнем шаге: лампы на приборах
	double enginePower = 1; // 0.3..1, снижается повреждениями

	static constexpr double kSuspTravel = 0.28;

private:
	double GearRatio() const;
	void UpdateGearbox(double dt, const DriverInput& in, double speed);

	double engineOmega = 0, steerAngle = 0, shiftTimer = 0, shiftCooldown = 0, brakeBias = .62, camberGrip = 0;
	int pendingGear = 1;
};

// Нормированная кривая сцепления: максимум 1 при rho=1, далее плавный спад к скольжению.
APEXCORE_API double TireCurve(double rho);
}
