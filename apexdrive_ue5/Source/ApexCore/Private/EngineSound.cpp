#include "EngineSound.h"

namespace apex
{
namespace
{
constexpr double kStarter = 0.75; // с, работа стартера
constexpr double kFlare = 2.2;    // с, прогазовка после запуска
double Wrap(double x) { return x - std::floor(x); }
}

SoundSpec SoundFor(const CarSpec& car)
{
	SoundSpec s;
	s.cylinders = car.cylinders > 0 ? car.cylinders : car.powerW > 380e3 ? 8 : car.powerW > 200e3 ? 6 : 4;
	s.crossplane = car.crossplane; s.turbo = car.turbo; s.electric = car.electric;
	s.idleRpm = car.idleRpm; s.redlineRpm = car.redlineRpm;
	// Большой момент — глуше и ниже, высокая отсечка — звонче.
	s.exhaustHz = Clamp(150 - car.torqueNm * 0.07, 75, 140);
	s.brightness = Clamp((car.redlineRpm - 5500) / 3500, 0.1, 1);
	s.crackle = car.turbo ? 0.5 : 0.25;
	struct Voice { const char* id; double hz, bright, crackle; };
	static const Voice voices[] = {
		{"m5f90", 104, .62, .45},
		{"rs6c8", 88, .4, .55},
		{"e63s", 78, .5, .85},
		{"m3e46", 132, .85, .15},
		{"m3e92", 118, .9, .15},
		{"m3g80", 108, .58, .6},
		{"m4g82", 110, .6, .62},
		{"m5e60", 122, .95, .15},
		{"m5g90", 92, .45, .35},
		{"m8f92", 102, .6, .5},
		{"m2g87", 112, .56, .55},
		{"x5m", 98, .55, .5},
		{"rs3", 116, .66, .75},
		{"rs4b9", 100, .42, .5},
		{"rs5f5", 103, .45, .52},
		{"rs7c8", 86, .42, .6},
		{"r8v10", 126, .98, .45},
		{"r8gt", 128, 1, .4},
		{"rsq8", 84, .38, .55},
		{"ttrs", 120, .7, .7},
		{"c63s", 82, .52, .9},
		{"gtbs", 112, .8, .8},
		{"gt63s", 80, .52, .85},
		{"amgone", 140, 1, .7},
		{"s223", 75, .15, 0},
		{"g63", 76, .45, .95},
		{"sls", 86, .75, .8},
		{"sl63", 79, .5, .8},
		{"cls63", 80, .46, .85},
	};
	for (const Voice& v : voices)
		if (car.id == v.id) { s.exhaustHz = v.hz; s.brightness = v.bright; s.crackle = v.crackle; }
	return s;
}

void EngineSound::Resonator::Tune(double hz, double q, double sampleRate)
{
	const double w = 2 * kPi * std::min(hz, sampleRate * 0.45) / sampleRate, r = std::exp(-w / (2 * q));
	a1 = 2 * r * std::cos(w); a2 = -r * r; gain = 1 - r;
}

double EngineSound::Resonator::Run(double x)
{
	const double y = x * gain + a1 * y1 + a2 * y2;
	y2 = y1; y1 = y;
	return y;
}

double EngineSound::Noise()
{
	seed = seed * 1664525u + 1013904223u;
	return (seed >> 16) / 32768.0 - 1.0;
}

void EngineSound::Setup(const SoundSpec& newSpec, double sampleRate)
{
	spec = newSpec;
	spec.cylinders = std::max(1, std::min(spec.cylinders, 12));
	rate = sampleRate;
	pipe[0].Tune(spec.exhaustHz, 2.2, rate);
	pipe[1].Tune(spec.exhaustHz * 2.7, 2.6, rate);
	pipe[2].Tune(spec.exhaustHz * (6 + 5 * spec.brightness), 3.0, rate);
	// Порядок работы 1-5-4-8-6-3-7-2: в одном ряду вспышки идут неравномерно, отсюда рокот.
	static const double cross[8] = {1.0, .62, .95, .70, 1.05, .98, .58, .66};
	for (int i = 0; i < 12; ++i) strength[i] = spec.crossplane && spec.cylinders == 8 ? cross[i % 8] : 1.0 - 0.05 * (i % 2);
}

void EngineSound::Render(const SoundInput& in, float* out, int count)
{
	const double dt = 1 / rate, ease = 1 - std::exp(-dt / 0.02);
	for (int i = 0; i < count; ++i)
	{
		now.rpm += (in.rpm - now.rpm) * ease; now.throttle += (in.throttle - now.throttle) * ease; now.speed += (in.speed - now.speed) * ease;
		now.slip += (in.slip - now.slip) * ease; now.rough += (in.rough - now.rough) * ease; now.wet += (in.wet - now.wet) * ease; now.cabin += (in.cabin - now.cabin) * ease;
		startTime = std::min(99.0, startTime + dt);
		clock = Wrap(clock + dt / 10); // период 10 с, все медленные колебания ему кратны
		const double revs = Clamp(now.rpm / spec.redlineRpm, 0, 1.1);
		double motor = 0;
		if (spec.electric)
		{
			// Свист инвертора и зубчатой пары: частота от скорости, громкость от нагрузки.
			whine = Wrap(whine + (40 + now.speed * 22) * dt);
			const double load = 0.25 + 0.75 * now.throttle, a = 2 * kPi * whine;
			motor = (std::sin(a * 6) * .10 + std::sin(a * 11 + .4) * .05 + std::sin(a) * .16) * load * Clamp(now.speed / 8 + now.throttle * .3, 0, 1);
		}
		else
		{
			double rpm = now.rpm, gate = 1;
			if (startTime < kStarter)
			{
				rpm = 220; gate = 0.15;
				starter = Wrap(starter + 310 * dt);
				motor += (starter - .5) * .10 * (.7 + .3 * std::sin(2 * kPi * 7 * startTime));
			}
			else if (startTime < kStarter + kFlare)
			{
				const double t = (startTime - kStarter) / kFlare; // холодный мотор держит повышенные обороты
				rpm = std::max(rpm, spec.idleRpm * (1 + 1.3 * std::sin(kPi * std::min(1.0, t * 1.6 + .08)) * (1 - t) + .35 * (1 - t)));
			}
			rpm *= 1 + 0.008 * std::sin(2 * kPi * 13 * clock) * std::pow(std::max(0.0, 1 - revs), 6); // живой холостой ход
			phase = Wrap(phase + rpm / 120 * dt);
			const double fire = phase * spec.cylinders;
			const int cylinder = std::min(spec.cylinders - 1, static_cast<int>(fire));
			if (cylinder != lastCylinder)
			{
				lastCylinder = cylinder;
				pulse += strength[cylinder] * (0.35 + 0.65 * now.throttle) * (0.94 + 0.06 * Noise());
				// Хлопки: топливо догорает в выпуске после сброса газа на высоких оборотах.
				if (now.throttle < 0.08 && revs > 0.42 && Noise() > 1 - spec.crackle * 0.16) pop = 1;
			}
			const double decay = std::exp(-dt * (260 + rpm * .35)), burst = std::exp(-dt * 90);
			pulse *= decay; pop *= burst;
			const double gas = (pulse + pop * Noise() * .8) * gate + Noise() * .05 * now.throttle;
			mean += (gas - mean) * dt * 260; // звучит только переменная часть давления, иначе насыщение съедает тон
			const double x = gas - mean;
			const double raw = pipe[0].Run(x) * 2.0 + pipe[1].Run(x) * (1.3 + .8 * now.throttle) + pipe[2].Run(x) * (.4 + 2.2 * spec.brightness * now.throttle * revs);
			motor += std::tanh(raw * (1.5 + 2.0 * now.throttle)) * (0.20 + 0.30 * now.throttle + .12 * revs);
			if (spec.turbo)
			{
				const double target = now.throttle * Clamp(revs * 2.4 - .35, 0, 1);
				boost += (target - boost) * dt * (target > boost ? 3.2 : 7);
				if (lastThrottle - now.throttle > 0.15 && boost > 0.35) valve = std::max(valve, boost); // сброс давления
				lastThrottle += (now.throttle - lastThrottle) * dt * 6;
				valve *= std::exp(-dt * 9);
				whine = Wrap(whine + (2200 + 5200 * boost) * dt);
				hiss += (Noise() - hiss) * .45;
				motor += std::sin(2 * kPi * whine) * .016 * boost * boost + hiss * (.05 * boost + .16 * valve);
			}
		}
		// Шины и ветер.
		road += (Noise() - road) * (0.03 + 0.10 * now.rough);
		squeal = Wrap(squeal + (820 + 90 * std::sin(2 * kPi * 18 * clock) + now.speed * 4) * dt);
		const double pace = Clamp(now.speed / 60, 0, 1);
		double tyre = road * pace * (.35 + 1.3 * now.rough) + Noise() * .035 * now.wet * pace;
		tyre += now.slip * (1 - now.rough) * (1 - .8 * now.wet) * (std::sin(2 * kPi * squeal) + .5 * std::sin(4 * kPi * squeal)) * .10 * (.8 + .2 * Noise());

		double v = motor + tyre;
		// В салоне верх срезан дважды, низ остаётся.
		const double k = 1 - std::exp(-2 * kPi * 520 * dt);
		low += (v - low) * k; low2 += (low - low2) * k;
		v = Lerp(v, low2 * 1.25, now.cabin);
		dcOut = v - dcIn + 0.9985 * dcOut; dcIn = v; // без постоянной составляющей
		out[i] = static_cast<float>(std::tanh(dcOut) * .8);
	}
}
}
