#pragma once
#include "Career.h"
#include "GraphicsProfiles.h"
#include "Stage.h"
#include "UiAudio.h"
#include "UiDraw.h"
#include "VehicleSim.h"
#include <map>
#include <memory>
#include <set>

// Весь интерфейс игры: экраны, переходы, кнопки, HUD. О движке не знает: данные берёт из View, действия отдаёт в Host.
namespace apex::ui
{
enum class Screen : uint8_t { Main, Career, FreeRoam, Garage, Paint, Tuning, Showroom, Compare, Settings, Keys, Map, Pause, Results, Hud, Count };
enum class Tab : uint8_t { Graphics, Display, Sound, Controls, Gameplay, Interface, Language, Count };
enum class StageKind : uint8_t { Menu, Garage, World }; // где стоит машина и чья камера

struct Prefs // личные настройки, сохраняются
{
	float master = .9f, music = .5f, car = .9f, effects = .8f; // громкость
	bool english = false, mph = false, hud = true, minimap = true, performance = false, motion = true, glass = true;
	float uiScale = 1, deadzone = .12f;
	int traffic = 70, loadingArt = 0;
	bool started = false;     // есть что продолжать
	std::string lastRoad = "city";
	double lastS = 60;
};

struct Results { bool ready = false; EventSetup setup; int place = 0, racers = 0, prize = 0, bonus = 0, stars = 0; double time = 0, best = 0, trap = 0, score = 0; bool falseStart = false; };

struct Telemetry
{
	EventKind kind = EventKind::FreeRoam;
	double kmh = 0, rpm = 0, idle = 800, redline = 7000, damage = 0;
	int gear = 1;
	bool abs = false, esp = false, absOn = true, espOn = true, stalled = false, handbrake = false, lights = false, replay = false, photo = false;
	double x = 0, y = 0, yaw = 0; // радианы
	int position = 1, racers = 1, lap = 1, laps = 1, road = -1;
	double lapTime = 0, raceTime = 0, best = 0, countdown = 0, left = -1; // left — сколько секунд до конца заезда на время
	bool counting = false, wrongWay = false, staged = false;
	double drift = 0, driftNow = 0, driftMultiplier = 1, driftAngle = 0, dragTime = 0, target = 0;
	std::vector<P2> rivals;
	double frameMs = 0, gpuMs = 0, gameMs = 0, renderMs = 0, vramMb = 0, vramBudget = 0;
	std::vector<float> frames;
};

struct Loading { bool active = false; double progress = 0; std::string step, error; };

struct View // снимок игры на этот кадр
{
	Profile* profile = nullptr;
	GraphicsSettings* graphics = nullptr;
	Assists* assists = nullptr;
	Prefs* prefs = nullptr;
	CareerState* career = nullptr;
	const RoadNetwork* net = nullptr;
	GpuCaps caps;
	Quality quality = Quality::High;
	std::vector<std::string> notes; // что урезал Validate
	std::string shownCar;
	bool doors = false, engine = false, lights = false;
	int rebinding = -1;
	std::string resolution;
	int windowMode = 0;       // 0 полный, 1 без рамки, 2 окно
	float ffb = .7f;
	bool ffbInvert = false, hasWheel = false;
	std::string wheelName;
	Telemetry t;
	Loading loading;
	Results results;
};

class Host
{
public:
	virtual ~Host() = default;
	virtual void Start(const EventSetup& setup) = 0;
	virtual void Continue() = 0;
	virtual void NewGame() = 0;
	virtual void Resume() = 0;           // снять паузу
	virtual void Restart() = 0;
	virtual void ToMenu(StageKind stage) = 0; // закончить заезд и поставить машину на сцену
	virtual void Quit() = 0;
	virtual void ShowCar(const std::string& id) = 0;
	virtual void RefreshCar() = 0;       // после тюнинга, дисков, покупки
	virtual void RefreshPaint() = 0;
	virtual void ToggleDoors() = 0;
	virtual void ToggleEngine() = 0;
	virtual void SetLights(bool on) = 0;
	virtual void ApplyGraphics() = 0;
	virtual void SetQuality(Quality q) = 0;
	virtual void ApplyPrefs() = 0;       // громкость, трафик
	virtual void ChangeResolution(int step) = 0;
	virtual void ChangeWindow(int step) = 0;
	virtual void SetFfb(float strength, bool invert) = 0;
	virtual void Rebind(int action) = 0;
	virtual void ResetKeys() = 0;
	virtual std::string KeyName(int action, bool gamepad) = 0;
	virtual void RetryLoading() = 0;
	virtual void Save() = 0;
	virtual void Play(UiSound s) = 0;
	virtual bool HasImage(const std::string& name) = 0; // "car/m5f90", "load/0"
};

struct Input
{
	P2 mouse, drag;           // в единицах экрана
	bool moved = false, down = false, pressed = false, released = false;
	float wheel = 0;
	int dx = 0, dy = 0;       // стрелки и крестовина, с автоповтором
	bool accept = false, acceptHeld = false, back = false, prevTab = false, nextTab = false, extra = false;
	bool gamepad = false;     // чем управляли последним
	P2 look;                  // правый стик
	float zoom = 0;           // курки
};

struct Item { std::string id; Rect r; bool enabled = true, change = false; };

class APEXCORE_API Ui
{
public:
	Painter paint;
	Orbit orbit;

	explicit Ui(Host& h);
	void LoadLanguage(bool english, const std::string& text); // строки "ключ=значение", UTF-8
	const std::string& Tr(const std::string& key) const;

	void Frame(const Input& in, const View& view, float aspect, double dt); // рисует кадр в paint.list
	void Open(Screen next);
	void OpenPause();
	void Launch(const EventSetup& e);
	void Leave(StageKind stage, Screen to, const std::string& message); // игра сама закончила заезд: вышло время тест-драйва, готов бенчмарк
	bool Playing() const { return screen == Screen::Hud && !dialog.open && !LoadingVisible(); } // ввод идёт в машину
	bool Paused() const { return paused; }
	bool Busy() const { return next != screen; } // идёт переход

	Screen Current() const { return screen; }
	Tab CurrentTab() const { return tab; }
	StageKind Stage() const;
	CameraPose Camera(const CarSpec& car, const Vec3& eye) const;
	double Fade() const;       // затемнение сцены под интерфейсом
	double Lamp() const { return LampRamp(menuTime - lampAt); } // яркость фар в главном меню
	bool WantsRain() const { return Stage() == StageKind::Menu; }

	const std::vector<Vec3>& Route() const { return route; }
	void SetDestination(const View& v, double x, double y);
	void Toast(const std::string& text, UiSound sound = UiSound::None, bool warn = false);

	// Для тестов.
	const std::vector<Item>& Items() const { return items; }
	const std::string& Focus() const { return focus; }
	void SetFocus(const std::string& id) { focus = id; }
	bool DialogOpen() const { return dialog.open; }
	const std::set<std::string>& Missing() const { return missing; }
	void SetTab(Tab t) { tab = t; }
	static const std::vector<std::string>& Featured();

private:
	struct Anim { float hover = 0, press = 0, seen = 0, value = 0; bool init = false; };
	struct Hit { bool click = false, mouse = false, focused = false, hover = false; int change = 0; };
	struct Dialog { bool open = false; std::string title, text, yes; std::function<void()> action; float t = 0; UiSound sound = UiSound::Primary; };
	struct ToastItem { std::string text; double left = 0, age = 0; bool warn = false; };

	Anim& A(const std::string& id) { return anims[id]; }
	float Value(const std::string& id, float target, float seconds = .45f); // плавно ведёт число к цели
	Hit Touch(const std::string& id, const Rect& r, bool enabled = true, bool change = false, const Rect* clip = nullptr);
	void Navigate();

	// Компоненты
	bool Button(const std::string& id, const Rect& r, const std::string& label, Icon icon, bool primary = false, bool enabled = true, const std::string& note = "");
	bool Chip(const std::string& id, const Rect& r, const std::string& label, bool on, bool enabled = true);
	int Row(const std::string& id, float y, const std::string& label, const std::string& value, float fraction = -1, bool enabled = true); // -1/+1 — изменить
	void Panel(const Rect& r, float strength = 1, bool accent = true);
	void Bar(const std::string& id, float x, float y, float w, const std::string& label, const std::string& value, float fraction, float ghost = -1, const Color& c = kCyan);
	void Header(const std::string& title, const std::string& note = "");
	void Footer(bool orbitHint = false);
	void Wallet();
	void Logo(float x, float y, float size, double t);
	void Badge(CarClass c, float x, float cy, float size);
	void Stars(float x, float cy, float size, int have);
	void FactsPanel(const Rect& r, const CarSpec& car, const CarSpec* after = nullptr);
	void CarPicture(const std::string& id, const Rect& r, float a = 1);
	void Ask(const std::string& title, const std::string& text, const std::string& yes, std::function<void()> action, UiSound sound = UiSound::Primary);
	void Shade(float left, float right, float top, float bottom);
	Color Accent(float h) const { return Mix(kDim, kCyan, h); }

	// Экраны
	void DrawMain(); void DrawCareer(); void DrawFreeRoam(); void DrawGarage(); void DrawPaint(); void DrawTuning(); void DrawShowroom(); void DrawCompare();
	void DrawSettings(); void DrawKeys(); void DrawMap(); void DrawPause(); void DrawResults(); void DrawHud(); void DrawLoading(double dt); void DrawDialog(); void DrawToasts(); void DrawPurchase();
	void DrawCluster(float x, float y); void DrawMinimap(P2 c, float radius); void DrawPerformance(float x, float y);
	bool LoadingVisible() const { return reveal > 0; }
	void LeaveRace(StageKind stage, Screen to);
	void Back();
	void OrbitInput(bool allowed);
	const CarSpec& Shown() const;
	std::string Speed(double kmh) const;
	std::string Num(double v, int digits = 0) const;
	std::string Time(double s) const;
	const CarFacts& FactsOf(const CarSpec& c);

	Host& host;
	const View* v = nullptr;
	Input in;
	float W = 1920, L = 80, R = 1840; // ширина экрана и поля содержимого
	double clock = 0, menuTime = 0, lampAt = 1.4, dtNow = 0;
	std::map<std::string, std::string> words[2];
	mutable std::set<std::string> missing;
	std::map<std::string, Anim> anims;
	std::map<std::string, CarFacts> facts;
	std::vector<Item> items, before; // before — разметка прошлого кадра для навигации
	std::string focus, hold;
	bool blocked = false, english = false, paused = false, scenicLights = false;
	Screen screen = Screen::Main, next = Screen::Main;
	std::vector<Screen> history;
	std::map<Screen, std::string> remembered;
	float shift = 1;             // 0..1 — появление экрана, при уходе убывает
	Tab tab = Tab::Graphics;
	int tuneTab = 0, brand = 0, price = 0, klass = 0, featured = 0;
	float scroll = 0, scrollGoal = 0;
	std::string wanted;          // машина, которую просили показать: ждём, пока выбор остановится
	double wantedAt = 0, idle = 0;
	std::vector<std::string> compare;
	EventSetup roam;
	EventSetup quick;
	Dialog dialog;
	std::vector<ToastItem> toasts;
	std::string bought;
	double boughtAt = -10;
	float reveal = 1, art = 0;
	int artIndex = 0, tip = 0, lastCount = 0;
	bool resultsShown = false, wasGo = false;
	std::vector<Vec3> route;
	P2 goal;
	std::unique_ptr<RoutePlanner> planner;
	double replanAt = 0;
};
}
