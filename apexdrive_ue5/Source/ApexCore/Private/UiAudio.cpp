#include "UiAudio.h"

namespace apex
{
static double Tone(double hz, double t) { return std::sin(2 * kPi * hz * t); }
static double Pluck(double t, double decay) { return t < 0 ? 0 : std::min(1.0, t * 400) * std::exp(-t * decay); }

void UiSynth::Play(UiSound s)
{
	if (s == UiSound::None) return;
	Voice* slot = &voices[0];
	for (Voice& v : voices)
	{
		if (v.kind == s && v.t < .03) return; // тот же звук в тот же миг не удваиваем
		if (v.kind == UiSound::None) { slot = &v; break; }
		if (v.t > slot->t) slot = &v;
	}
	*slot = {s, 0};
}

double UiSynth::Effect(Voice& v)
{
	const double t = v.t;
	v.t += 1 / rate;
	double y = 0, length = .3;
	auto arp = [&](std::initializer_list<double> hz, double step, double decay) { double s = 0; int i = 0; for (double f : hz) { const double q = t - i++ * step; if (q > 0) s += (Tone(f, q) + .35 * Tone(f * 2, q)) * Pluck(q, decay); } return s; };
	switch (v.kind)
	{
	case UiSound::Hover: length = .07; y = .20 * Tone(1850 + 900 * t, t) * Pluck(t, 70); break;
	case UiSound::Select: length = .22; y = .42 * (Tone(620, t) + .5 * Tone(1240, t)) * Pluck(t, 26) + .10 * Noise() * Pluck(t, 120); break;
	case UiSound::Primary: length = .55; y = .34 * arp({392, 587, 784}, .055, 11) + .30 * Tone(98 - 40 * t, t) * Pluck(t, 14); break;
	case UiSound::Back: length = .20; y = .36 * (Tone(520 - 900 * t, t)) * Pluck(t, 24); break;
	case UiSound::Change: length = .08; y = .30 * Tone(1180, t) * Pluck(t, 62) + .08 * Noise() * Pluck(t, 200); break;
	case UiSound::Deny: length = .26; y = .34 * (Tone(170, t) + .4 * Tone(178, t) + .2 * Tone(510, t)) * (t < .09 || t > .13 ? 1 : 0) * Pluck(std::fmod(t, .13), 16); break;
	case UiSound::Tab: length = .16; y = .26 * Tone(900 + 1600 * t, t) * Pluck(t, 34) + .16 * Noise() * std::sin(kPi * std::min(1.0, t / .16)) * .5; break;
	case UiSound::Buy: length = 1.9; y = .26 * arp({523, 659, 784, 1047, 1319}, .09, 4.2) + .26 * Tone(65.4, t) * Pluck(t, 3); break;
	case UiSound::Upgrade: // пневмогайковёрт
		length = .62; y = (t < .34 ? .28 * Noise() * (.5 + .5 * std::sin(2 * kPi * 34 * t)) + .16 * Tone(210 + 120 * std::sin(2 * kPi * 34 * t), t) : 0) + .30 * arp({784, 1175}, .07, 12) * (t > .34 ? 1 : 0); break;
	case UiSound::Logo: length = 2.4; y = .30 * (Tone(55 + 55 * std::min(1.0, t), t) + .5 * Tone(110, t) + .3 * Tone(165, t)) * std::min(1.0, t * 3) * std::exp(-std::max(0.0, t - .9) * 2.6) + .10 * Noise() * std::exp(-std::pow((t - .85) / .22, 2)); break;
	case UiSound::Whoosh: length = .45; y = .22 * Noise() * std::pow(std::sin(kPi * std::min(1.0, t / .45)), 2); break;
	case UiSound::Beep: length = .22; y = .40 * Tone(660, t) * std::min(1.0, (length - t) * 60); break;
	case UiSound::Go: length = .60; y = .40 * Tone(1320, t) * std::min(1.0, (length - t) * 20); break;
	default: length = 0; break;
	}
	if (v.t >= length) v.kind = UiSound::None;
	return y * std::min(1.0, std::max(0.0, (length - t) * 200));
}

// Спокойный синтвейв, 92 удара в минуту, восемь тактов по кругу: Am F C G | Am F Dm E.
double UiSynth::Song()
{
	static const int roots[] = {45, 41, 48, 43, 45, 41, 50, 40};
	static const int minor[] = {1, 0, 0, 0, 1, 0, 1, 0};
	static const int steps[] = {0, 7, 12, 15, 19, 15, 12, 7, 0, 12, 7, 15, 24, 19, 15, 12};
	auto hz = [](double note) { return 440 * std::pow(2, (note - 69) / 12); };
	beat += 92.0 / 60 / rate;
	if (beat >= 32) beat -= 32;
	const int bar = static_cast<int>(beat / 4) % 8;
	const double inBar = beat - bar * 4, root = roots[bar], sec = 60.0 / 92;
	const int third = minor[bar] ? 3 : 4;
	double y = 0;
	auto osc = [&](int i, double f) { phase[i] += f / rate; if (phase[i] >= 1) phase[i] -= 1; return 2 * phase[i] - 1; };
	// Подушка: три пары чуть расстроенных пил через фильтр, который медленно открывается.
	const double pad = (osc(0, hz(root + 12)) + osc(1, hz(root + 12) * 1.005) + osc(2, hz(root + 12 + third)) + osc(3, hz(root + 19)) + osc(4, hz(root + 19) * .995)) * .2;
	const double open = .015 + .02 * (.5 + .5 * std::sin(2 * kPi * beat / 32));
	low += (pad - low) * open; low2 += (low - low2) * open;
	const double swell = std::min(1.0, inBar * 2.5) * std::min(1.0, (4 - inBar) * 6);
	y += low2 * .9 * swell;
	// Бас восьмыми.
	const double eighth = std::fmod(beat, .5) * sec;
	y += .30 * std::sin(2 * kPi * phase[5]) * Pluck(eighth, 5.5);
	osc(5, hz(root - 12));
	// Арпеджио шестнадцатыми, вступает со второй половины круга.
	const int k = static_cast<int>(beat * 4) % 16;
	int note = steps[k];
	if (note % 12 == 3) note += third - 3;
	const double sixteenth = std::fmod(beat, .25) * sec;
	const double arp = std::sin(2 * kPi * phase[6]) * Pluck(sixteenth, 13);
	osc(6, hz(root + 24 + note));
	y += arp * (beat >= 16 ? .13 : .06);
	// Бочка и хэт.
	const double kick = std::fmod(beat, 2) * sec, off = std::fmod(beat + .5, 1) * sec;
	y += .42 * std::sin(2 * kPi * (48 * kick + 7 * (1 - std::exp(-kick * 28)))) * Pluck(kick, 7);
	const double n = Noise();
	const double high = n - hat; hat = n;
	y += .035 * high * Pluck(off, 38);
	return y;
}

void UiSynth::Render(float* out, int count)
{
	if (echo.size() != static_cast<size_t>(rate * .489)) { echo.assign(static_cast<size_t>(rate * .489), 0.0); echoAt = 0; } // три шестнадцатых
	for (int i = 0; i < count; ++i)
	{
		double fx = 0;
		for (Voice& v : voices) if (v.kind != UiSound::None) fx += Effect(v);
		fade = Clamp(fade + (musicOn ? 1 : -1) / (rate * 1.6), 0, 1);
		double song = 0;
		if (fade > 0)
		{
			const double dry = Song();
			song = dry + echo[echoAt] * .32;
			echo[echoAt] = song * .55;
			if (++echoAt >= echo.size()) echoAt = 0;
		}
		out[i] = static_cast<float>(std::tanh(fx * effectGain + song * musicGain * fade));
	}
}
}
