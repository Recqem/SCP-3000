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

// Машины с моделями из SourceArt/blender: свои колея, шины и характер мотора. Числа 27 машин, добавленных после M5, RS 6 и E 63, по памяти и с источниками не сверены.
enum class Unit { TurboV8, FlatTurboV8, V8, TurboSix, Six, TurboFive, V10, HybridV6, Electric };

static CarSpec Detailed(CarSpec c, Unit unit, double track, double radius, double shift, double torqueRpm, double launchRpm, double hz)
{
	c.track = track; c.wheelRadius = radius; c.shiftTime = shift; c.torqueRpm = torqueRpm; c.launchRpm = launchRpm; c.springHz = hz;
	c.efficiency = c.drive == DriveType::AWD ? .84 : .88; // гидротрансформатор и полный привод
	static const int cylinders[] = {8, 8, 8, 6, 6, 5, 10, 6, 6};
	c.cylinders = cylinders[static_cast<int>(unit)];
	c.turbo = unit == Unit::TurboV8 || unit == Unit::FlatTurboV8 || unit == Unit::TurboSix || unit == Unit::TurboFive || unit == Unit::HybridV6;
	c.crossplane = unit == Unit::TurboV8 || unit == Unit::V8;
	c.electric = unit == Unit::Electric;
	if (unit == Unit::HybridV6) c.idleRpm = 1200;
	if (c.electric) { c.idleRpm = 200; c.efficiency = .92; }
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
		Detailed(Make("m5f90", "BMW M5 Competition (F90)", 118000, D::AWD, 1895, .55, 2.982, 4.966, 1.903, 1.469, 625, 750, 7200, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.154, .78, .18, 1.10, .38, 305), Unit::TurboV8, 1.61, .352, .08, 1800, 3000, 2.0),
		Detailed(Make("rs6c8", "Audi RS 6 Avant (C8)", 121000, D::AWD, 2075, .55, 2.929, 4.995, 1.951, 1.46, 600, 800, 6800, {4.714, 3.143, 2.106, 1.667, 1.285, 1.0, .839, .667}, 3.204, .84, .16, 1.08, .4, 305), Unit::TurboV8, 1.659, .365, .10, 2100, 2600, 1.9),
		Detailed(Make("e63s", "Mercedes-AMG E 63 S (W213)", 116000, D::AWD, 1950, .55, 2.939, 4.988, 1.907, 1.46, 612, 850, 7000, {5.36, 3.25, 2.26, 1.64, 1.22, 1.0, .87, .72, .61}, 3.06, .76, .16, 1.08, .36, 300), Unit::TurboV8, 1.622, .345, .10, 2500, 3000, 1.95),
		Detailed(Make("m3e46", "BMW M3 (E46)", 34000, D::RWD, 1570, .51, 2.731, 4.492, 1.78, 1.372, 343, 365, 8000, {4.227, 2.528, 1.669, 1.226, 1.0, .828}, 3.62, .68, .05, 1.02, 0, 250), Unit::Six, 1.5165, .3265, .16, 4200, 3800, 1.9),
		Detailed(Make("m3e92", "BMW M3 (E92)", 46000, D::RWD, 1655, .52, 2.761, 4.615, 1.804, 1.418, 420, 400, 8400, {4.78, 3.056, 2.153, 1.678, 1.39, 1.203, 1.0}, 3.154, .7, .06, 1.04, 0, 250), Unit::V8, 1.5395, .3335, .08, 3600, 3800, 1.95),
		Detailed(Make("m3g80", "BMW M3 Competition (G80)", 78000, D::AWD, 1780, .54, 2.857, 4.794, 1.903, 1.433, 510, 650, 7200, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.154, .75, .14, 1.1, .35, 290), Unit::TurboSix, 1.6165, .344, .08, 2750, 3200, 2.05),
		Detailed(Make("m4g82", "BMW M4 Competition (G82)", 80000, D::AWD, 1775, .54, 2.857, 4.794, 1.887, 1.393, 510, 650, 7200, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.154, .72, .15, 1.11, .35, 290), Unit::TurboSix, 1.6165, .344, .08, 2750, 3200, 2.1),
		Detailed(Make("m5e60", "BMW M5 (E60)", 52000, D::RWD, 1755, .53, 2.889, 4.855, 1.846, 1.469, 507, 520, 8250, {3.985, 2.652, 1.806, 1.392, 1.159, 1.0, .833}, 3.62, .74, .06, 1.03, 0, 250), Unit::V10, 1.573, .337, .12, 4500, 4000, 1.85),
		Detailed(Make("m5g90", "BMW M5 (G90)", 139000, D::AWD, 2435, .52, 3.006, 5.096, 1.97, 1.51, 727, 1000, 7200, {5.5, 3.52, 2.2, 1.72, 1.317, 1.0, .823, .64}, 3.15, .83, .16, 1.1, .38, 305), Unit::TurboV8, 1.672, .3625, .08, 1800, 2800, 2),
		Detailed(Make("m8f92", "BMW M8 Competition (F92)", 134000, D::AWD, 1885, .55, 2.827, 4.867, 1.907, 1.362, 625, 750, 7200, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.154, .76, .17, 1.12, .38, 305), Unit::TurboV8, 1.6295, .352, .08, 1800, 3000, 2.05),
		Detailed(Make("m2g87", "BMW M2 (G87)", 59000, D::RWD, 1725, .52, 2.747, 4.58, 1.887, 1.403, 460, 550, 7200, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.154, .73, .1, 1.14, 0, 250), Unit::TurboSix, 1.6165, .344, .08, 2650, 3000, 2),
		Detailed(Make("x5m", "BMW X5 M Competition", 128000, D::AWD, 2310, .54, 2.972, 4.938, 2.015, 1.747, 625, 750, 7200, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.154, 1.06, .08, 1.08, .4, 290), Unit::TurboV8, 1.689, .386, .09, 1800, 3000, 2),
		Detailed(Make("rs3", "Audi RS 3 (8Y)", 62000, D::AWD, 1575, .59, 2.631, 4.542, 1.851, 1.412, 400, 500, 7000, {3.56, 2.146, 1.348, .938, .722, .585, .488}, 4.06, .7, .08, 1.08, .5, 290), Unit::TurboFive, 1.56, .327, .06, 2250, 3000, 2.05),
		Detailed(Make("rs4b9", "Audi RS 4 Avant (B9)", 82000, D::AWD, 1745, .55, 2.826, 4.781, 1.866, 1.404, 450, 600, 6700, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.2, .76, .1, 1.06, .4, 280), Unit::TurboSix, 1.5915, .3365, .14, 3000, 2100, 1.95),
		Detailed(Make("rs5f5", "Audi RS 5 Coupe (F5)", 83000, D::AWD, 1655, .55, 2.766, 4.723, 1.861, 1.36, 450, 600, 6700, {5.0, 3.2, 2.143, 1.72, 1.313, 1.0, .823, .64}, 3.2, .72, .1, 1.07, .4, 280), Unit::TurboSix, 1.5915, .3365, .14, 3000, 2100, 2),
		Detailed(Make("rs7c8", "Audi RS 7 Sportback (C8)", 124000, D::AWD, 2065, .55, 2.926, 5.009, 1.95, 1.424, 600, 800, 6800, {4.714, 3.143, 2.106, 1.667, 1.285, 1.0, .839, .667}, 3.204, .76, .16, 1.09, .4, 305), Unit::TurboV8, 1.6595, .365, .1, 2100, 2600, 1.95),
		Detailed(Make("r8v10", "Audi R8 V10 Plus", 178000, D::AWD, 1580, .43, 2.65, 4.426, 1.94, 1.24, 610, 560, 8700, {3.89, 2.588, 1.958, 1.544, 1.215, .976, .841}, 3.94, .72, .42, 1.14, .3), Unit::V10, 1.6165, .34, .05, 5000, 4500, 2.2),
		Detailed(Make("r8gt", "Audi R8 GT", 152000, D::AWD, 1525, .44, 2.65, 4.434, 1.929, 1.234, 560, 540, 8700, {3.9, 2.42, 1.72, 1.32, 1.06, .87}, 3.9, .7, .35, 1.12, .25), Unit::V10, 1.6165, .328, .18, 6200, 3600, 2.25),
		Detailed(Make("rsq8", "Audi RS Q8", 131000, D::AWD, 2315, .55, 2.998, 5.012, 1.998, 1.694, 600, 800, 6800, {4.714, 3.143, 2.106, 1.667, 1.285, 1.0, .839, .667}, 3.204, .99, .08, 1.08, .4, 305), Unit::TurboV8, 1.6945, .395, .1, 2200, 2600, 1.95),
		Detailed(Make("ttrs", "Audi TT RS (8S)", 66000, D::AWD, 1450, .59, 2.505, 4.191, 1.832, 1.344, 400, 480, 7000, {3.56, 2.146, 1.348, .938, .722, .585, .488}, 4.06, .66, .12, 1.08, .5, 280), Unit::TurboFive, 1.553, .3305, .06, 1950, 3000, 2.1),
		Detailed(Make("rsetron", "Audi RS e-tron GT", 142000, D::AWD, 2347, .49, 2.9, 4.989, 1.964, 1.396, 646, 830, 16400, {15.5, 8.05}, 1, .56, .1, 1.1, .4, 250), Unit::Electric, 1.6845, .3585, .05, 200, 2500, 1.95),
		Detailed(Make("c63s", "Mercedes-AMG C 63 S (W205)", 76000, D::RWD, 1730, .55, 2.84, 4.756, 1.839, 1.442, 510, 700, 7000, {4.377, 2.859, 1.921, 1.368, 1.0, .82, .728}, 2.82, .72, .08, 1.16, 0, 290), Unit::TurboV8, 1.5775, .336, .09, 1750, 2800, 2),
		Detailed(Make("gtbs", "Mercedes-AMG GT Black Series", 330000, D::RWD, 1520, .47, 2.63, 4.622, 2.007, 1.264, 730, 800, 7200, {3.4, 2.19, 1.63, 1.29, 1.03, .84, .72}, 3.67, .92, 1.1, 1.22, 0, 325), Unit::FlatTurboV8, 1.6935, .35, .08, 3800, 3000, 2.5),
		Detailed(Make("gt63s", "Mercedes-AMG GT 63 S", 158000, D::AWD, 2045, .55, 2.951, 5.054, 1.953, 1.447, 639, 900, 7000, {5.36, 3.25, 2.26, 1.64, 1.22, 1.0, .87, .72, .61}, 3.06, .78, .2, 1.11, .36, 315), Unit::TurboV8, 1.667, .3525, .1, 2500, 3000, 2),
		Detailed(Make("amgone", "Mercedes-AMG ONE", 2700000, D::AWD, 1695, .43, 2.72, 4.756, 2.01, 1.261, 1063, 820, 11000, {3.6, 2.55, 1.95, 1.55, 1.26, 1.04, .87}, 4.55, .86, 1.6, 1.2, .32, 352), Unit::HybridV6, 1.668, .349, .14, 7000, 3200, 2.8),
		Detailed(Make("s223", "Mercedes-Benz S 580 (W223)", 112000, D::AWD, 2065, .53, 3.106, 5.179, 1.954, 1.503, 503, 700, 6500, {5.36, 3.25, 2.26, 1.64, 1.22, 1.0, .87, .72, .61}, 2.65, .62, .03, .98, .45, 250), Unit::TurboV8, 1.674, .3605, .18, 2800, 2000, 1.45),
		Detailed(Make("g63", "Mercedes-AMG G 63", 165000, D::AWD, 2485, .54, 2.89, 4.873, 1.984, 1.969, 585, 850, 7000, {5.36, 3.25, 2.26, 1.64, 1.22, 1.0, .87, .72, .61}, 3.06, 1.6, 0, 1.02, .4, 220), Unit::TurboV8, 1.6515, .4025, .17, 3000, 2100, 1.7),
		Detailed(Make("sls", "Mercedes-Benz SLS AMG", 210000, D::RWD, 1620, .47, 2.68, 4.638, 1.939, 1.262, 571, 650, 7200, {3.4, 2.19, 1.63, 1.29, 1.03, .84, .72}, 3.67, .74, .14, 1.09, 0, 317), Unit::V8, 1.6675, .339, .1, 4300, 3500, 2.1),
		Detailed(Make("sl63", "Mercedes-AMG SL 63", 183000, D::AWD, 1895, .54, 2.7, 4.705, 1.915, 1.353, 585, 800, 7000, {5.36, 3.25, 2.26, 1.64, 1.22, 1.0, .87, .72, .61}, 3.06, .7, .12, 1.08, .36, 315), Unit::TurboV8, 1.647, .35, .15, 3000, 2300, 2),
		Detailed(Make("cls63", "Mercedes-AMG CLS 63 S", 89000, D::AWD, 1945, .55, 2.874, 4.996, 1.881, 1.416, 585, 800, 6700, {4.377, 2.859, 1.921, 1.368, 1.0, .82, .728}, 2.85, .68, .08, 1.05, .33, 300), Unit::TurboV8, 1.6155, .3405, .16, 2600, 2000, 1.85),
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
