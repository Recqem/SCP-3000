#include "CarRig.h"

namespace apex
{
const std::vector<CarRig>& Rigs()
{
	static const std::vector<CarRig> rigs = {
#include "CarRig.inl"
	};
	return rigs;
}

const CarRig* FindRig(const std::string& id)
{
	for (const auto& r : Rigs()) if (r.id == id) return &r;
	return nullptr;
}

const char* PartName(CarPart part)
{
	static const char* names[kCarParts] = {"Door_FL", "Door_FR", "Door_RL", "Door_RR", "Hood", "Trunk", "SteeringWheel", "Pedal_Throttle", "Pedal_Brake"};
	return names[static_cast<int>(part)];
}

AxisAngle PartPose(const CarRig& rig, CarPart part, double amount)
{
	const double rad = kPi / 180;
	switch (part)
	{
	case CarPart::DoorFL: case CarPart::DoorRL: case CarPart::DoorFR: case CarPart::DoorRR:
	{
		const double side = part == CarPart::DoorFL || part == CarPart::DoorRL ? 1 : -1;
		if (rig.doors == 1) return {{1, 0, 0}, -72 * rad * amount * side};       // петли у оси крыши
		if (rig.doors == 2) return {{-.6, 0, .8}, 70 * rad * amount * side};    // вперёд и вверх
		return {{0, 0, 1}, 62 * rad * amount * side};
	}
	case CarPart::Hood: return {{0, 1, 0}, -52 * rad * amount};
	case CarPart::Trunk: return {{0, 1, 0}, rig.trunkAngle * rad * amount};
	case CarPart::SteeringWheel: return {{-std::cos(rig.columnTilt * rad), 0, std::sin(rig.columnTilt * rad)}, 450 * rad * amount};
	default: return {{0, 1, 0}, -14 * rad * amount};
	}
}
}
