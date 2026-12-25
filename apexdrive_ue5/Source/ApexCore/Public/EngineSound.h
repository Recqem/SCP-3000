#pragma once
#include "CarCatalog.h"

namespace apex
{
// Чем одна машина звучит не так, как другая.
struct SoundSpec
{
	int cylinders = 6;
	bool crossplane = false, turbo = false, electric = false;
	double idleRpm = 800, redlineRpm = 7000;
	double exhaustHz = 110;   // нижний резонанс выпуска
	double brightness = 0.5;  // 0 глухой, 1 звонкий
	double crackle = 0.3;     // хлопки на сбросе газа
};
APEXCORE_API SoundSpec SoundFor(const CarSpec& car);

struct SoundInput
{
	double rpm = 800, throttle = 0, speed = 0;
	double slip = 0;       // 0..1, визг резины
	double rough = 0;      // 0 асфальт, 1 трава и гравий
	double wet = 0;        // 0..1, шум воды
	double cabin = 0;      // 1 — слушатель в салоне
};

// Полностью синтетический звук: без записей, поэтому без вопросов к лицензиям. Считается в звуковом потоке.
class APEXCORE_API EngineSound
{
public:
	void Setup(const SoundSpec& newSpec, double sampleRate);
	void ColdStart() { startTime = 0; }
	void Render(const SoundInput& in, float* out, int count);

private:
	struct Resonator { double a1 = 0, a2 = 0, gain = 0, y1 = 0, y2 = 0; void Tune(double hz, double q, double rate); double Run(double x); };
	double Noise();

	SoundSpec spec;
	SoundInput now;
	double rate = 48000, clock = 0, phase = 0, whine = 0, squeal = 0, starter = 0;
	double boost = 0, valve = 0, pop = 0, startTime = 99, lastThrottle = 0;
	double pulse = 0, mean = 0, low = 0, low2 = 0, hiss = 0, road = 0, dcIn = 0, dcOut = 0;
	std::array<double, 12> strength{};
	int lastCylinder = -1;
	std::array<Resonator, 3> pipe;
	uint32_t seed = 12345;
};
}
