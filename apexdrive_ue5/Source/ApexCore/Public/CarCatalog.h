#pragma once
#include "ApexMath.h"

namespace apex
{
enum class DriveType : uint8_t { FWD, RWD, AWD };

struct CarSpec
{
	std::string id, name;
	int price = 0;
	DriveType drive = DriveType::RWD;
	double mass = 1500;            // кг, снаряжённая
	double frontWeight = 0.5;      // доля массы на передней оси
	double wheelbase = 2.7, track = 1.6, cgHeight = 0.48;
	double length = 4.6, width = 1.88, height = 1.35;
	double wheelRadius = 0.34;
	double powerW = 300e3, torqueNm = 500;
	double idleRpm = 800, redlineRpm = 7000;
	std::vector<double> gears;     // передачи переднего хода
	double finalDrive = 3.5;
	double shiftTime = 0.12;
	double dragArea = 0.65;        // Cd*A, м²
	double downforceArea = 0.4;    // Cl*A, м²
	double grip = 1.05;            // пиковый коэффициент трения на сухом асфальте
	double frontDriveShare = 0.0;  // доля момента на переднюю ось
	double brakeTorque = 7000;     // суммарный, Н·м
	double maxSteer = 0.6;         // рад
	double limiterKmh = 0;         // электронный ограничитель, 0 — нет
	double torqueRpm = 0;          // обороты выхода на полный момент, 0 — треть отсечки
	double launchRpm = 0;          // обороты старта, 0 — 45% отсечки
	double efficiency = 0.90;      // КПД трансмиссии
	int cylinders = 0;             // 0 — определить по мощности
	bool turbo = false, crossplane = false, electric = false;
	// Подвеска.
	double springHz = 1.9, damping = 0.7, antiRollFront = 0.5, antiRollRear = 0.5;
};

struct Tuning
{
	int engine = 0, tires = 0, brakes = 0, weight = 0, gearbox = 0, aero = 0; // 0..3
	double finalDriveScale = 1.0;  // 0.8..1.2
	double brakeBias = 0.62;       // доля тормозов спереди
	double camberGrip = 0.0;       // -0.03..0.03, смещение баланса на переднюю ось
	double springs = 1.0;          // 0.7..1.6
	double dampers = 1.0;          // 0.6..1.6
	double rideHeight = 0.0;       // -0.04..0.03 м
	double antiRollFront = 1.0, antiRollRear = 1.0; // 0.4..1.8
	bool operator==(const Tuning&) const = default;
};

APEXCORE_API const std::vector<CarSpec>& Catalog();
APEXCORE_API const CarSpec* FindCar(const std::string& id);
APEXCORE_API CarSpec ApplyTuning(const CarSpec& base, const Tuning& t);
APEXCORE_API int UpgradePrice(const CarSpec& car, int nextLevel);
}
