#pragma once
#include "ApexMath.h"

namespace apex
{
enum class UiSound : uint8_t { None, Hover, Select, Primary, Back, Change, Deny, Tab, Buy, Upgrade, Logo, Whoosh, Beep, Go, Count };

// Звуки интерфейса и музыка меню. Всё синтезируется, чужих записей нет. Render вызывается из звукового потока.
class APEXCORE_API UiSynth
{
public:
	void Setup(double sampleRate) { rate = sampleRate; }
	void Play(UiSound s);
	void Music(bool on) { musicOn = on; } // включается и гаснет плавно
	void Volumes(double effects, double music) { effectGain = effects; musicGain = music; }
	void Render(float* out, int count); // моно
private:
	struct Voice { UiSound kind = UiSound::None; double t = 0; };
	double Effect(Voice& v);
	double Song();
	double Noise() { seed = seed * 1664525u + 1013904223u; return static_cast<double>(seed) / 2147483648.0 - 1; }
	std::array<Voice, 8> voices;
	double rate = 48000, effectGain = .8, musicGain = .5, fade = 0, beat = 0;
	double phase[8] = {}, low = 0, low2 = 0, hat = 0;
	std::vector<double> echo;
	size_t echoAt = 0;
	bool musicOn = false;
	uint32_t seed = 9001;
};
}
