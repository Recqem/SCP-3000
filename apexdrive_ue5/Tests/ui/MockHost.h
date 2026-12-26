#pragma once
// Игра понарошку: настоящий интерфейс ApexCore поверх выдуманных данных. Нужна тестам и снимкам.
#include "Ui.h"
#include <fstream>
#include <sstream>

inline std::string ReadAll(const std::string& path) { std::ifstream f(path, std::ios::binary); std::stringstream s; s << f.rdbuf(); return s.str(); }

struct MockGame final : apex::ui::Host
{
	apex::Profile profile;
	apex::GraphicsSettings graphics;
	apex::Assists assists;
	apex::ui::Prefs prefs;
	apex::CareerState career;
	apex::ui::View view;
	std::vector<std::string> log; // что просил интерфейс
	bool pictures = false;
	bool resultsKept = false;

	explicit MockGame(const apex::RoadNetwork& net)
	{
		view.profile = &profile; view.graphics = &graphics; view.assists = &assists; view.prefs = &prefs; view.career = &career; view.net = &net;
		view.shownCar = profile.current; view.resolution = "2560 x 1440"; view.quality = apex::Quality::Ultra;
		view.t.road = net.Find("city");
		if (view.t.road >= 0) { const auto s = net.Roads()[size_t(view.t.road)].At(60); view.t.x = s.x; view.t.y = s.y; }
	}
	void Add(const std::string& s) { log.push_back(s); }
	void Start(const apex::EventSetup& e) override { Add("start " + std::to_string(int(e.kind)) + " " + e.road); view.t.kind = e.kind; view.results.ready = false; if (!e.car.empty()) view.shownCar = e.car; prefs.started = true; }
	void Continue() override { Add("continue"); view.t.kind = apex::EventKind::FreeRoam; }
	void NewGame() override { Add("newgame"); profile = apex::Profile(); career = apex::CareerState(); }
	void Resume() override { Add("resume"); }
	void Restart() override { Add("restart"); view.results.ready = false; }
	void ToMenu(apex::ui::StageKind s) override { Add("menu " + std::to_string(int(s))); view.t.kind = apex::EventKind::FreeRoam; view.results.ready = false; view.shownCar = profile.current; }
	void Quit() override { Add("quit"); }
	void ShowCar(const std::string& id) override { Add("show " + id); view.shownCar = id; view.engine = view.doors = false; }
	void RefreshCar() override { Add("refresh"); view.shownCar = profile.current; }
	void RefreshPaint() override { Add("paint"); }
	void ToggleDoors() override { Add("doors"); view.doors = !view.doors; }
	void ToggleEngine() override { Add("engine"); view.engine = !view.engine; }
	void SetLights(bool on) override { Add("lights"); view.lights = on; }
	void ApplyGraphics() override { Add("graphics"); }
	void SetQuality(apex::Quality q) override { Add("quality"); view.quality = q; graphics = apex::MakeProfile(q); }
	void ApplyPrefs() override { Add("prefs"); }
	void ChangeResolution(int) override { Add("resolution"); }
	void ChangeWindow(int d) override { Add("window"); view.windowMode = (view.windowMode + d + 3) % 3; }
	void SetFfb(float f, bool i) override { Add("ffb"); view.ffb = f; view.ffbInvert = i; }
	void Rebind(int a) override { Add("rebind " + std::to_string(a)); }
	void ResetKeys() override { Add("resetkeys"); }
	std::string KeyName(int a, bool pad) override
	{
		static const char* keys[] = {"W", "S", "A", "D", "Space", "Left Shift", "E", "Q", "C", "B", "R", "L", "P", "V", "Escape", "O"};
		static const char* pads[] = {"RT", "LT", "LS left", "LS right", "A", "LB", "B", "X", "Y", "RS", "Back", "D-pad up", "D-pad left", "D-pad right", "Start", "D-pad down"};
		return a < 0 || a > 15 ? "?" : pad ? pads[a] : keys[a];
	}
	void RetryLoading() override { Add("retry"); view.loading.error.clear(); view.loading.active = true; }
	void Save() override { Add("save"); }
	void Play(apex::UiSound s) override { ++sounds[size_t(s)]; }
	bool HasImage(const std::string&) override { return pictures; }
	std::array<int, 32> sounds{};
};
