// Гараж и ракурсы меню в JSON для SourceArt/blender/ui: dump_stage <файл>
#include "CarRig.h"
#include "Stage.h"
#include <cstdio>
using namespace apex;

int main(int argc, char** argv)
{
	FILE* f = argc > 1 ? std::fopen(argv[1], "w") : nullptr;
	if (!f) return 1;
	std::fprintf(f, "{\"parts\":[");
	bool first = true;
	for (const StagePart& p : GarageParts())
	{
		std::fprintf(f, "%s\n{\"cylinder\":%s,\"pos\":[%.4f,%.4f,%.4f],\"size\":[%.4f,%.4f,%.4f],\"pitch\":%.3f,\"yaw\":%.3f,\"color\":[%.4f,%.4f,%.4f],\"rough\":%.3f,\"metal\":%.3f,\"glow\":%.3f}", first ? "" : ",", p.shape == StagePart::Shape::Cylinder ? "true" : "false",
			p.pos.x, p.pos.y, p.pos.z, p.size.x, p.size.y, p.size.z, p.pitch, p.yaw, p.color[0], p.color[1], p.color[2], p.roughness, p.metallic, p.glow);
		first = false;
	}
	std::fprintf(f, "],\n\"lamps\":[");
	first = true;
	for (const StageLamp& l : GarageLamps()) { std::fprintf(f, "%s\n{\"pos\":[%.3f,%.3f,%.3f],\"w\":%.3f,\"h\":%.3f,\"lumens\":%.1f,\"color\":[%.3f,%.3f,%.3f],\"down\":%s}", first ? "" : ",", l.pos.x, l.pos.y, l.pos.z, l.width, l.height, l.lumens, l.color[0], l.color[1], l.color[2], l.down ? "true" : "false"); first = false; }
	std::fprintf(f, "],\n\"poses\":{");
	first = true;
	auto pose = [&](const char* name, const CameraPose& p) { std::fprintf(f, "%s\n\"%s\":{\"eye\":[%.4f,%.4f,%.4f],\"target\":[%.4f,%.4f,%.4f],\"fov\":%.2f,\"shift\":%.3f,\"focus\":%.3f}", first ? "" : ",", name, p.eye.x, p.eye.y, p.eye.z, p.target.x, p.target.y, p.target.z, p.fov, p.shift, p.focus); first = false; };
	const CarSpec& car = *FindCar("m5f90");
	for (int i = 0; i < kShots; ++i) pose(("menu" + std::to_string(i)).c_str(), MenuShot(kShotSeconds * (i + .4), car));
	Orbit o;
	auto orbit = [&](const char* name, double yaw, double pitch, double dist, double shift, bool inside) { o.yaw = yaw; o.pitch = pitch; o.distance = dist; o.inside = inside; CameraPose p = OrbitShot(o, car, FindRig(car.id)->eye); if (!inside) p.shift = shift; pose(name, p); };
	orbit("garage", 35, 8, 6.2, .03, false); orbit("garage_side", 48, 9, 6.0, .17, false); orbit("showroom", 32, 7, 6.2, .20, false); orbit("open", 40, 14, 6.6, .03, false); orbit("interior", 0, 17, 6, 0, true); orbit("art", 28, 5, 6.0, 0, false);
	std::fprintf(f, "}}\n");
	std::fclose(f);
}
