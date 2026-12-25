// Кусок игрового мира в JSON для SourceArt/blender/env/scene.py: dump_slice <дорога> <s> <радиус> <файл>
#include "Scenery.h"
#include <cstdio>
#include <cstdlib>
#include <map>
using namespace apex;

static void Write(FILE* f, const char* name, const GroundMesh& m, double cx, double cy, double radius)
{
	std::vector<int> map(m.vertices.size(), -1), keep;
	std::vector<int> tris;
	for (size_t t = 0; t < m.triangles.size(); t += 3)
	{
		bool in = false;
		for (int k = 0; k < 3; ++k) { const Vec3& v = m.vertices[m.triangles[t + k]]; in |= Length2D(v.x - cx, v.y - cy) < radius; }
		if (!in) continue;
		for (int k = 0; k < 3; ++k) { int& i = map[m.triangles[t + k]]; if (i < 0) { i = static_cast<int>(keep.size()); keep.push_back(m.triangles[t + k]); } tris.push_back(i); }
	}
	if (keep.empty()) return;
	std::fprintf(f, "{\"name\":\"%s\",\"v\":[", name);
	for (size_t i = 0; i < keep.size(); ++i) { const Vec3& v = m.vertices[keep[i]]; std::fprintf(f, "%s[%.3f,%.3f,%.4f]", i ? "," : "", v.x, v.y, v.z); }
	std::fprintf(f, "],\"uv\":[");
	for (size_t i = 0; i < keep.size(); ++i) std::fprintf(f, "%s[%.3f,%.3f]", i ? "," : "", m.uv[keep[i]][0], m.uv[keep[i]][1]);
	std::fprintf(f, "],\"c\":[");
	for (size_t i = 0; i < keep.size(); ++i) { const auto& c = m.color[keep[i]]; std::fprintf(f, "%s[%.3f,%.3f,%.3f,%.3f]", i ? "," : "", c[0], c[1], c[2], c[3]); }
	std::fprintf(f, "],\"t\":[");
	for (size_t i = 0; i < tris.size(); ++i) std::fprintf(f, "%s%d", i ? "," : "", tris[i]);
	std::fprintf(f, "]},\n");
}

int main(int argc, char** argv)
{
	if (argc < 5) return 2;
	RoadNetwork net;
	const int road = net.Find(argv[1]);
	if (road < 0) return 2;
	const double s0 = std::atof(argv[2]), radius = std::atof(argv[3]);
	const RoadSample c = net.Roads()[road].At(s0);
	FILE* f = std::fopen(argv[4], "w");
	if (!f) return 1;
	std::fprintf(f, "{\"center\":[%.3f,%.3f,%.3f,%.5f],\"width\":%.2f,\n\"path\":[", c.x, c.y, c.z, c.heading, net.Roads()[road].width);
	for (int i = -60; i <= 60; ++i) { const RoadSample p = net.Roads()[road].At(s0 + i * 2); std::fprintf(f, "%s[%.3f,%.3f,%.3f,%.5f]", i > -60 ? "," : "", p.x, p.y, net.BaseHeight(p.x, p.y) + RoadLift(road), p.heading); }
	std::fprintf(f, "],\n\"meshes\":[\n");
	for (int r = 0; r < static_cast<int>(net.Roads().size()); ++r)
	{
		Write(f, "Road", BuildRoadMesh(net, r), c.x, c.y, radius);
		for (int side : {-1, 1}) Write(f, "Verge", BuildVergeMesh(net, r, side), c.x, c.y, radius);
	}
	GroundMesh terrain; // та же сетка 8 м, что в игре
	constexpr double kStep = 8;
	const int n = static_cast<int>(radius / kStep) + 2, side = 2 * n + 1;
	const double ox = std::round((c.x + net.kHalfSize) / kStep) * kStep - net.kHalfSize, oy = std::round((c.y + net.kHalfSize) / kStep) * kStep - net.kHalfSize;
	for (int y = -n; y <= n; ++y)
		for (int x = -n; x <= n; ++x)
		{
			const double px = ox + x * kStep, py = oy + y * kStep;
			terrain.vertices.push_back({px, py, net.TerrainHeight(px, py)});
			terrain.uv.push_back({px, py});
			terrain.color.push_back(GroundLayers(net, px, py));
			if (x < n && y < n) { const int a = (y + n) * side + x + n; for (int k : {a, a + side, a + 1, a + 1, a + side, a + side + 1}) terrain.triangles.push_back(k); }
		}
	Write(f, "Terrain", terrain, c.x, c.y, radius);
	std::fprintf(f, "{\"name\":\"End\"}],\n\"items\":[");
	bool first = true;
	for (const auto& i : BuildScenery(net))
	{
		if (Length2D(i.x - c.x, i.y - c.y) > radius) continue;
		std::fprintf(f, "%s[\"%s\",%d,%.3f,%.3f,%.3f,%.4f,%.4f,%.3f,%.3f]", first ? "" : ",\n", PropName(i.prop), i.variant, i.x, i.y, i.z, i.yaw, i.pitch, i.scale, i.height);
		first = false;
	}
	std::fprintf(f, "]}\n");
	std::fclose(f);
}
