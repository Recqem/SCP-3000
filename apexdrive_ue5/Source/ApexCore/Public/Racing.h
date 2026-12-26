#pragma once
#include "RoadNetwork.h"
#include "VehicleSim.h"

namespace apex
{
struct Pose { double x = 0, y = 0, heading = 0, speed = 0, drift = 0; }; // drift — угол вектора скорости к корпусу

// Преследование гоночной линии с объездом машин впереди.
class APEXCORE_API AIDriver
{
public:
	double skill = 1.0; // 0.8 новичок .. 1.0 эксперт
	DriverInput Drive(double dt, const Road& road, const RacingLine& line, const RoadHit& where, const Pose& self,
		const VehicleSim& car, const std::vector<Pose>& others, double gripScale);
private:
	double avoid = 0, stuck = 0, reversing = 0;
};

enum class RaceState : uint8_t { Countdown, Running, Finished };

class APEXCORE_API RaceTracker
{
public:
	struct Racer
	{
		double lastS = 0, progress = 0, best = 0, time = 0, lapStart = 0;
		int laps = 0, nextSector = 0;
		bool finished = false, wrongWay = false, started = false;
	};
	void Setup(double roadLength, bool closed, int laps, int racers, double countdown = 3.0);
	void Update(double dt);
	void Report(int racer, double s, double speedAlongRoad); // s текущего положения на дороге
	int Position(int racer) const;                             // 1..N
	RaceState state = RaceState::Countdown;
	double countdown = 3, clock = 0;
	int laps = 1;
	std::vector<Racer> racers;
private:
	static constexpr int kSectors = 10;
	static constexpr double kMaxJump = 60; // м за один отчёт: длиннее — срез трассы
	double length = 1;
	bool closed = true;
};

class APEXCORE_API DragTimer
{
public:
	enum class State : uint8_t { Staged, Green, Finished, FalseStart };
	State state = State::Staged;
	double green = 3, clock = 0, reaction = 0, t60 = 0, t100 = 0, t201 = 0, t402 = 0, trapKmh = 0;
	void Update(double dt, double distance, double speed);
private:
	double last = 0;
};

class APEXCORE_API DriftScorer
{
public:
	double total = 0, current = 0, multiplier = 1, best = 0;
	void Update(double dt, double angleRad, double speed, bool onRoad, bool crashed);
private:
	double grace = 0;
};

// Гражданский трафик: Intelligent Driver Model на полосах.
class APEXCORE_API TrafficSim
{
public:
	struct Agent { int road; double s, lateral, speed, desired; int dir; bool honk = false; };
	struct Obstacle { int road; double s, lateral, speed; }; // speed вдоль направления дороги
	std::vector<Agent> agents;
	void Populate(const RoadNetwork& net, const std::vector<int>& roads, int count, uint32_t seed);
	void Update(double dt, const RoadNetwork& net, const std::vector<Obstacle>& obstacles);
	static double IdmAccel(double v, double desired, double gap, double closing);
};
}
