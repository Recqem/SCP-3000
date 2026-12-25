#include "CarCatalog.h"

namespace apex
{
// Характеристики реальных машин — округлённые публичные данные, нужны для калибровки физики.
// Названия марок требуют лицензии до коммерческого релиза (см. TASK.md).
static CarSpec Make(const char* id, const char* name, int price, DriveType d, double mass, double fw,
	double wb, double len, double wid, double hgt, double hp, double nm, double redline,
	std::vector<double> gears, double fd, double cda, double cla, double grip, double frontShare, double limiter = 0)
{
	CarSpec c;
	c.id = id; c.name = name; c.price = price; c.drive = d; c.mass = mass; c.frontWeight = fw;
	c.wheelbase = wb; c.length = len; c.width = wid; c.height = hgt; c.track = wid - 0.27;
	c.cgHeight = hgt * 0.35; c.powerW = hp * 735.5; c.torqueNm = nm; c.redlineRpm = redline;
	c.gears = std::move(gears); c.finalDrive = fd; c.dragArea = cda; c.downforceArea = cla;
	c.grip = grip; c.frontDriveShare = frontShare; c.brakeTorque = mass * 5.2; c.limiterKmh = limiter;
	if (hp > 400) c.shiftTime = 0.07; // роботы с двумя сцеплениями и быстрые автоматы
	return c;
}

// Машины с моделями из SourceArt/blender: колея и шины по заводским данным, характер мотора свой.
static CarSpec Detailed(CarSpec c, double track, double radius, double shift, double torqueRpm, double launchRpm, double hz)
{
	c.track = track; c.wheelRadius = radius; c.shiftTime = shift; c.torqueRpm = torqueRpm; c.launchRpm = launchRpm; c.springHz = hz;
	c.efficiency = .84; // гидротрансформатор и полный привод
	c.cylinders = 8; c.turbo = c.crossplane = true;
	return c;
}

const std::vector<CarSpec>& Catalog()
{
	using D = DriveType;
	static const std::vector<CarSpec> cars = {
		Make("vulpe", "Vulpe Hatch", 0, D::FWD, 1050, .62, 2.50, 3.95, 1.74, 1.45, 120, 160, 6800, {3.55, 1.95, 1.28, .93, .74}, 4.05, .66, .05, .95, 1),
		Make("falcon", "Falcon RS", 12000, D::RWD, 1250, .52, 2.57, 4.25, 1.78, 1.29, 235, 250, 7400, {3.63, 2.19, 1.54, 1.21, 1.0, .77}, 3.9, .60, .1, 1.0, 0),
		Make("taur", "Taur V8", 26000, D::RWD, 1700, .54, 2.72, 4.78, 1.92, 1.38, 460, 570, 7200, {3.2, 2.14, 1.6, 1.24, 1.0, .72}, 3.55, .74, .1, 1.0, 0),
		Make("supra", "Toyota GR Supra", 38000, D::RWD, 1540, .50, 2.47, 4.38, 1.85, 1.29, 340, 500, 7000, {5.25, 3.36, 2.17, 1.72, 1.32, 1.0, .82}, 3.15, .64, .12, 1.03, 0, 270),
		Make("m4", "BMW M4 Competition", 62000, D::RWD, 1725, .53, 2.857, 4.79, 1.89, 1.39, 510, 650, 7200, {5.0, 3.2, 2.14, 1.72, 1.31, 1.0, .82}, 3.15, .72, .15, 1.10, 0, 290),
		Make("rs7", "Audi RS7 Sportback", 85000, D::AWD, 2065, .55, 2.926, 5.01, 1.95, 1.42, 600, 800, 6800, {5.0, 3.2, 2.14, 1.72, 1.31, 1.0, .82}, 3.08, .74, .15, 1.06, .4, 305),
		Make("amggt", "Mercedes-AMG GT", 98000, D::RWD, 1625, .47, 2.63, 4.55, 1.94, 1.29, 557, 680, 7000, {3.4, 2.19, 1.63, 1.29, 1.03, .84, .63}, 3.67, .71, .25, 1.09, 0),
		Make("gtr", "Nissan GT-R", 105000, D::AWD, 1752, .53, 2.78, 4.71, 1.895, 1.37, 565, 633, 7100, {4.06, 2.30, 1.59, 1.25, 1.0, .80}, 3.70, .61, .3, 1.10, .35),
		Make("p911", "Porsche 911 Carrera S", 115000, D::RWD, 1515, .39, 2.45, 4.52, 1.852, 1.30, 450, 530, 7500, {4.89, 3.17, 2.15, 1.56, 1.18, .94, .76}, 3.39, .60, .2, 1.10, 0),
		Make("huracan", "Lamborghini Huracan EVO", 190000, D::AWD, 1580, .43, 2.62, 4.52, 1.933, 1.165, 640, 600, 8500, {3.13, 2.59, 1.96, 1.24, .98, .84}, 3.95, .70, .45, 1.13, .35),
		Make("hyperion", "Hyperion X", 420000, D::AWD, 1380, .43, 2.68, 4.60, 2.0, 1.13, 1000, 950, 8800, {3.0, 2.1, 1.6, 1.28, 1.04, .86, .72}, 3.75, .66, .9, 1.2, .35),
		Detailed(Make("m5f90", "BMW M5 Competition (F90)", 118000, D::AWD, 1895, .55, 2.982, 4.966, 1.903, 1.469, 625, 750, 7200, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.154, .78, .18, 1.10, .38, 305), 1.61, .352, .08, 1800, 3000, 2.0),
		Detailed(Make("rs6c8", "Audi RS 6 Avant (C8)", 121000, D::AWD, 2075, .55, 2.929, 4.995, 1.951, 1.46, 600, 800, 6800, {4.714, 3.143, 2.106, 1.667, 1.285, 1.0, .839, .667}, 3.204, .84, .16, 1.08, .4, 305), 1.659, .365, .10, 2100, 2600, 1.9),
		Detailed(Make("e63s", "Mercedes-AMG E 63 S (W213)", 116000, D::AWD, 1950, .55, 2.939, 4.988, 1.907, 1.46, 612, 850, 7000, {5.36, 3.25, 2.26, 1.64, 1.22, 1.0, .87, .72, .61}, 3.06, .76, .16, 1.08, .36, 300), 1.622, .345, .10, 2500, 3000, 1.95),
	};
	return cars;
}

const CarSpec* FindCar(const std::string& id)
{
	for (const auto& c : Catalog())
		if (c.id == id) return &c;
	return nullptr;
}

CarSpec ApplyTuning(const CarSpec& base, const Tuning& t)
{
	auto lvl = [](int v) { return std::clamp(v, 0, 3); };
	CarSpec c = base;
	c.powerW *= 1.0 + 0.09 * lvl(t.engine);
	c.torqueNm *= 1.0 + 0.08 * lvl(t.engine);
	c.grip *= 1.0 + 0.05 * lvl(t.tires);
	c.brakeTorque *= 1.0 + 0.12 * lvl(t.brakes);
	c.mass *= 1.0 - 0.04 * lvl(t.weight);
	c.shiftTime *= 1.0 - 0.2 * lvl(t.gearbox);
	c.downforceArea += 0.35 * lvl(t.aero);
	c.dragArea *= 1.0 + 0.04 * lvl(t.aero);
	c.finalDrive *= Clamp(t.finalDriveScale, 0.8, 1.2);
	const double hz = std::sqrt(Clamp(t.springs, 0.7, 1.6)); // жёсткость -> частота
	c.springHz *= hz;
	c.damping *= Clamp(t.dampers, 0.6, 1.6);
	c.cgHeight += Clamp(t.rideHeight, -0.04, 0.03);
	c.antiRollFront *= Clamp(t.antiRollFront, 0.4, 1.8);
	c.antiRollRear *= Clamp(t.antiRollRear, 0.4, 1.8);
	return c;
}

int UpgradePrice(const CarSpec& car, int nextLevel)
{
	const int base = 1500 + car.price / 25;
	return base * std::clamp(nextLevel, 1, 3);
}
}
