#pragma once
#include "CarCatalog.h"

namespace apex
{
// Подвижные узлы модели. Порядок совпадает с rig_row в SourceArt/blender/build.py.
enum class CarPart : int { DoorFL, DoorFR, DoorRL, DoorRR, Hood, Trunk, SteeringWheel, Throttle, Brake, Count };
constexpr int kCarParts = static_cast<int>(CarPart::Count);

// Координаты модели: начало на земле посередине базы, X вперёд, Y вправо, Z вверх, метры.
struct CarRig
{
	std::string id;
	double wheelbase = 0;
	std::array<Vec3, kCarParts> pivot;
	double trunkAngle = 70;
	Vec3 eye, mirror, innerMirror; // mirror — левое, правое симметрично
	double columnTilt = 22;
	int cluster = 0; // рисунок приборов: 0 BMW, 1 Audi, 2 AMG
	int doors = 0;   // двери: 0 обычные, 1 «крыло чайки», 2 «бабочка»
};

struct AxisAngle { Vec3 axis{0, 0, 1}; double angle = 0; }; // поворот по правилу FQuat(axis, angle)

APEXCORE_API const std::vector<CarRig>& Rigs();
APEXCORE_API const CarRig* FindRig(const std::string& id);
APEXCORE_API const char* PartName(CarPart part);
// amount: 0..1 для дверей и педалей, -1..1 для руля (+1 вправо).
APEXCORE_API AxisAngle PartPose(const CarRig& rig, CarPart part, double amount);
}
