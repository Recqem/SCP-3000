#include "ApexHUD.h"
#include "ApexCar.h"
#include "ApexCommon.h"
#include "ApexController.h"
#include "ApexGameMode.h"
#include "ApexSettings.h"
#include "ApexUIWidget.h"
#include "ApexWorld.h"
#include "Blueprint/UserWidget.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "CommonInputSubsystem.h"
#include "Components/PointLightComponent.h"
#include "CommonInputTypeEnum.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/LocalPlayer.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/PlatformTime.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Misc/FileHelper.h"
#include "Misc/Paths.h"

using namespace apex::ui;

// Действия интерфейса в игре и снимок состояния для него.
class FApexBridge final : public Host
{
public:
	explicit FApexBridge(AApexHUD* InHud) : Screens(*this), Hud(InHud) {}

	Ui Screens;
	View Now;

	bool Connect(AApexController* InController)
	{
		Controller = InController;
		Game = Hud->GetWorld()->GetAuthGameMode<AApexGameMode>();
		Settings = Hud->GetGameInstance()->GetSubsystem<UApexSettings>();
		if (!Game || !Settings) { return false; }
		Now.profile = &Settings->Profile;
		Now.graphics = &Settings->Graphics;
		Now.assists = &Settings->Assists;
		Now.prefs = &Settings->Prefs;
		Now.career = &Settings->Career;
		return true;
	}

	void Collect()
	{
		Now.net = Game->World ? &Game->World->Net : nullptr;
		Now.caps = Settings->Caps;
		Now.quality = Settings->LastProfile;
		Now.notes = Settings->Notes;
		Now.shownCar = Game->ShownCar.empty() ? Settings->Profile.current : Game->ShownCar;
		Now.rebinding = Controller->RebindingAction();
		Now.ffb = Settings->FfbStrength;
		Now.ffbInvert = Settings->bInvertWheelForce;
		Now.hasWheel = Controller->Wheel.IsConnected();
		if (Now.hasWheel) { Now.wheelName = TCHAR_TO_UTF8(*Controller->Wheel.GetName()); }
		if (const UGameUserSettings* User = GEngine ? GEngine->GetGameUserSettings() : nullptr)
		{
			const FIntPoint Size = User->GetScreenResolution();
			Now.resolution = Format("%d x %d", int(Size.X), int(Size.Y));
			const EWindowMode::Type Window = User->GetFullscreenMode();
			Now.windowMode = Window == EWindowMode::Fullscreen ? 0 : Window == EWindowMode::WindowedFullscreen ? 1 : 2;
		}
		const apex::LoadQueue& Queue = Game->Loading;
		Now.loading.active = !Game->World || Queue.Status() == apex::LoadQueue::State::Running;
		Now.loading.progress = Queue.Progress();
		Now.loading.step = Queue.Current();
		Now.loading.error = Queue.Status() == apex::LoadQueue::State::Failed ? Queue.Error() : std::string();
		Now.results = Game->Results;
		if (Game->Player && Game->World) { CollectCar(); }
	}

	void CollectCar()
	{
		const AApexCar& Car = *Game->Player;
		const apex::VehicleSim& Sim = Car.Sim;
		Now.doors = Car.DoorsOpen();
		Now.engine = Car.EngineOn();
		Now.lights = Car.LightsOn();
		Telemetry& T = Now.t;
		T.kind = Game->Kind;
		T.kmh = FMath::Abs(Car.SpeedMs()) * 3.6;
		T.rpm = Sim.Rpm();
		T.idle = Sim.car.idleRpm;
		T.redline = Sim.car.redlineRpm;
		T.damage = Car.Damage.total;
		T.gear = Sim.gear;
		T.abs = Sim.absActive;
		T.esp = Sim.escActive;
		T.absOn = Sim.assists.abs;
		T.espOn = Sim.assists.stability;
		T.stalled = Sim.stalled;
		T.handbrake = Car.Input.handbrake > 0.1;
		T.lights = Now.lights;
		T.replay = Game->IsReplay();
		T.photo = Controller->bPhoto;
		const FVector P = Car.GetActorLocation() * 0.01;
		T.x = P.X; T.y = P.Y;
		T.yaw = FMath::DegreesToRadians(Car.GetActorRotation().Yaw);
		T.road = Game->World->Net.Nearest(P.X, P.Y).road;
		T.driftAngle = FMath::Abs(Car.DriftAngle());
		T.left = Game->TimeLeft;
		T.target = 0;
		T.raceTime = Game->DriveClock;
		T.best = T.lapTime = 0;
		T.counting = T.wrongWay = T.staged = false;
		T.rivals.clear();
		for (const AApexCar* Rival : Game->Rivals) { if (Rival) { const FVector R = Rival->GetActorLocation() * 0.01; T.rivals.push_back({float(R.X), float(R.Y)}); } }
		const int32 Mine = Game->Rivals.Num();
		if ((T.kind == apex::EventKind::Race || T.kind == apex::EventKind::Benchmark) && Mine < int32(Game->Race.racers.size()))
		{
			const apex::RaceTracker::Racer& Me = Game->Race.racers[Mine];
			T.position = Game->Race.Position(Mine);
			T.racers = Mine + 1;
			T.lap = FMath::Min(Me.laps + 1, Game->Race.laps);
			T.laps = Game->Race.laps;
			T.raceTime = Me.finished ? Me.time : Game->Race.clock;
			T.lapTime = FMath::Max(0.0, T.raceTime - Me.lapStart);
			T.best = Me.best;
			T.wrongWay = Me.wrongWay;
			T.counting = Game->Race.state == apex::RaceState::Countdown;
			T.countdown = Game->Race.countdown;
		}
		else if (T.kind == apex::EventKind::Drag)
		{
			T.staged = Game->DragRun.state == apex::DragTimer::State::Staged;
			T.dragTime = Game->DragRun.t402 > 0 ? Game->DragRun.t402 : Game->DragRun.clock;
		}
		else if (T.kind == apex::EventKind::Drift)
		{
			T.drift = Game->Drift.total;
			T.driftNow = Game->Drift.current;
			T.driftMultiplier = Game->Drift.multiplier;
			T.target = Game->Target();
		}
		if (Settings->Prefs.performance)
		{
			T.frameMs = Game->FrameMs; T.gpuMs = Game->GpuMs; T.gameMs = Game->GameMs; T.renderMs = Game->RenderMs;
			T.frames.assign(Game->FrameHistory.GetData(), Game->FrameHistory.GetData() + Game->FrameHistory.Num());
			const double Clock = FPlatformTime::Seconds();
			if (Clock - MemoryStamp > 0.5) { MemoryStamp = Clock; const FApexVideoMemory Memory = ApexUE::QueryVideoMemory(); T.vramMb = Memory.bValid ? Memory.UsedMb : 0; T.vramBudget = Memory.bValid ? Memory.BudgetMb : 0; }
		}
	}

	// Host
	virtual void Start(const apex::EventSetup& Setup) override { Settings->Prefs.started = true; Settings->Save(); Game->Begin(Setup); }
	virtual void Continue() override { apex::EventSetup Setup; Setup.road = Settings->Prefs.lastRoad; Game->Begin(Setup, Settings->Prefs.lastS); }
	virtual void NewGame() override
	{
		Settings->Profile = apex::Profile();
		Settings->Career = apex::CareerState();
		Settings->Prefs.lastRoad = "city";
		Settings->Prefs.lastS = 60;
		Settings->Save();
	}
	virtual void Resume() override {} // паузу снимает Frame по состоянию экрана
	virtual void Restart() override { Game->Restart(); }
	virtual void ToMenu(StageKind Stage) override { Game->GoToStage(Stage); }
	virtual void Quit() override
	{
		if (Game->Ready()) { Game->RememberPlace(); }
		Settings->Save();
		UKismetSystemLibrary::QuitGame(Hud, Controller, EQuitPreference::Quit, false);
	}
	virtual void ShowCar(const std::string& Id) override { if (Game->Ready() && Id != Game->ShownCar) { Game->SelectCar(Id); } }
	virtual void RefreshCar() override { if (Game->Ready()) { Game->SelectCar(Settings->Profile.current); } }
	virtual void RefreshPaint() override
	{
		const auto Owned = Settings->Profile.cars.find(Game->ShownCar);
		if (Game->Ready() && Owned != Settings->Profile.cars.end()) { Game->Player->ApplyPaint(Owned->second); }
	}
	virtual void ToggleDoors() override { if (Game->Ready()) { Game->Player->ToggleDoors(); } }
	virtual void ToggleEngine() override { if (Game->Ready()) { Game->Player->SetEngine(!Game->Player->EngineOn()); } }
	virtual void SetLights(bool bOn) override { if (Game->Ready() && Game->Stage != StageKind::Menu) { Game->Player->SetLamps(bOn ? 1.f : 0.f); } } // в главном меню яркость ведёт Frame
	virtual void ApplyGraphics() override { Settings->ApplyGraphics(); }
	virtual void SetQuality(apex::Quality Quality) override { Settings->SetProfile(Quality); }
	virtual void ApplyPrefs() override
	{
		Hud->UpdateMix();
		if (Game->Ready() && Game->Stage == StageKind::World) { Game->ShowTraffic(); }
	}
	virtual void ChangeResolution(int Step) override
	{
		UGameUserSettings* User = GEngine ? GEngine->GetGameUserSettings() : nullptr;
		if (!Sizes.Num()) { UKismetSystemLibrary::GetSupportedFullscreenResolutions(Sizes); } // включая 21:9 и 32:9, если их даёт монитор
		if (!User || !Sizes.Num()) { return; }
		const int32 At = FMath::Max(0, Sizes.IndexOfByKey(User->GetScreenResolution()));
		User->SetScreenResolution(Sizes[(At + Step + Sizes.Num()) % Sizes.Num()]);
		User->ApplyResolutionSettings(false);
		User->SaveSettings();
	}
	virtual void ChangeWindow(int Step) override
	{
		UGameUserSettings* User = GEngine ? GEngine->GetGameUserSettings() : nullptr;
		if (!User) { return; }
		static const EWindowMode::Type Modes[] = {EWindowMode::Fullscreen, EWindowMode::WindowedFullscreen, EWindowMode::Windowed};
		User->SetFullscreenMode(Modes[(Now.windowMode + Step + 3) % 3]);
		User->ApplyResolutionSettings(false);
		User->SaveSettings();
	}
	virtual void SetFfb(float Strength, bool bInvert) override { Settings->FfbStrength = Strength; Settings->bInvertWheelForce = bInvert; }
	virtual void Rebind(int Action) override { Controller->BeginRebind(EApexAction(Action)); }
	virtual void ResetKeys() override { Settings->ResetKeys(); }
	virtual std::string KeyName(int Action, bool bGamepad) override
	{
		if (Action < 0 || Action >= int(EApexAction::Count)) { return "?"; }
		const FString Name = Settings->GetKey(EApexAction(Action), bGamepad).GetDisplayName(false).ToString();
		return TCHAR_TO_UTF8(*Name);
	}
	virtual void RetryLoading() override { Game->Loading.Retry(); }
	virtual void Save() override { Settings->Save(); }
	virtual void Play(apex::UiSound Sound) override { Hud->Hit(Sound); }
	virtual bool HasImage(const std::string& Name) override { return Hud->HasPicture(Name); }

	AApexGameMode* Game = nullptr;
	UApexSettings* Settings = nullptr;

private:
	AApexHUD* Hud = nullptr;
	AApexController* Controller = nullptr;
	TArray<FIntPoint> Sizes;
	double MemoryStamp = 0;
};

bool AApexHUD::Playing() const { return Bridge && Bridge->Screens.Playing() && Bridge->Game && Bridge->Game->Driving(); }
void AApexHUD::OpenPause() { if (Bridge) { Bridge->Screens.OpenPause(); } }
void AApexHUD::Launch(const apex::EventSetup& Setup) { if (Bridge) { Bridge->Screens.Launch(Setup); } }
void AApexHUD::Hit(apex::UiSound Sound) { if (Sounds) { Sounds->Hit(Sound); } }
bool AApexHUD::HasPicture(const std::string& Name) const { return Widget && Widget->HasPicture(Name); }
void AApexHUD::Say(const char* Key, apex::UiSound Sound) { if (Bridge) { Bridge->Screens.Toast(Bridge->Screens.Tr(Key), Sound); } }
void AApexHUD::Leave(StageKind Stage, Screen To, const char* Key, const std::string& Extra) { if (Bridge) { Bridge->Screens.Leave(Stage, To, Bridge->Screens.Tr(Key) + Extra); } }

void AApexHUD::UpdateMix()
{
	if (!Bridge || !Bridge->Settings) { return; }
	const Prefs& P = Bridge->Settings->Prefs;
	if (Sounds) { Sounds->SetMix(P.effects * P.master, P.music * P.master, bMusic); }
	if (Bridge->Game && Bridge->Game->Player) { Bridge->Game->Player->SetVolume(P.car * P.master); }
}

void AApexHUD::Prepare(AApexController& Controller)
{
	Widget = CreateWidget<UApexUIWidget>(&Controller, UApexUIWidget::StaticClass());
	if (!Widget) { return; }
	bContent = Widget->LoadContent();
	Widget->SetVisibility(ESlateVisibility::HitTestInvisible); // мышь и клавиши читает контроллер
	Widget->AddToViewport(10);

	Bridge = std::make_shared<FApexBridge>(this);
	Bridge->Screens.paint.measure = [this](Font Face, float Size, const std::string& Text) { return Widget ? Widget->Measure(Face, Size, Text) : 0.f; };
	for (int32 i = 0; i < 2; ++i)
	{
		FString Text;
		const FString Path = UApexUIWidget::ContentDir() / TEXT("Text") / (i ? TEXT("en.txt") : TEXT("ru.txt"));
		if (!FFileHelper::LoadFileToString(Text, *Path))
		{
			bContent = false;
			UE_LOG(LogApex, Error, TEXT("UI text is missing: %s"), *Path);
			// Без файлов игра останавливается на первом шаге загрузки; эти строки нужны, чтобы сказать почему.
			Text = i ? TEXT("load.failed=LOADING FAILED\nerror.ui=Content/UI files are missing. Unpack the archive again.\nload.retry=RETRY\nmain.exit=EXIT\n")
				: TEXT("load.failed=ЗАГРУЗКА СОРВАЛАСЬ\nerror.ui=Не найдены файлы интерфейса Content/UI. Распакуйте архив заново.\nload.retry=ПОВТОРИТЬ\nmain.exit=ВЫХОД\n");
		}
		Bridge->Screens.LoadLanguage(i == 1, TCHAR_TO_UTF8(*Text));
	}

	Sounds = NewObject<UApexUIAudio>(this);
	Sounds->bAllowSpatialization = false;
	Sounds->bIsUISound = true; // слышны и на паузе
	Sounds->RegisterComponent();
	Sounds->Start();
}

void AApexHUD::ReadInput(AApexController& Controller, float DeltaSeconds, Input& Out)
{
	auto Hit1 = [&](std::initializer_list<FKey> Keys) { for (const FKey& Key : Keys) { if (Controller.WasInputKeyJustPressed(Key)) { return true; } } return false; };
	auto Held = [&](std::initializer_list<FKey> Keys) { for (const FKey& Key : Keys) { if (Controller.IsInputKeyDown(Key)) { return true; } } return false; };
	const UCommonInputSubsystem* Kind = Controller.GetLocalPlayer() ? UCommonInputSubsystem::Get(Controller.GetLocalPlayer()) : nullptr;
	Out.gamepad = Kind && Kind->GetCurrentInputType() == ECommonInputType::Gamepad;

	int32 W = 0, H = 0;
	Controller.GetViewportSize(W, H);
	const float Unit = H > 0 ? 1080.f / float(H) : 1.f;
	float X = 0, Y = 0;
	bool bPointer = Controller.GetMousePosition(X, Y), bDown = Controller.IsInputKeyDown(EKeys::LeftMouseButton);
#if PLATFORM_ANDROID
	bool bTouch = false;
	Controller.GetInputTouchState(ETouchIndex::Touch1, X, Y, bTouch);
	bPointer = bDown = bTouch;
#endif
	// Common UI на геймпаде превращает кнопку A в щелчок мыши: это не указатель, а подтверждение.
	const bool bFakeClick = Out.gamepad && bDown;
	const bool bWas = bMouseDown;
	bMouseDown = bDown;
	if (Out.gamepad) { bDown = false; }
	if (bPointer)
	{
		const P2 Next{X * Unit, Y * Unit};
		Out.moved = !Out.gamepad && (Next.x != Mouse.x || Next.y != Mouse.y);
		if (bDown && bWas) { Out.drag = {Next.x - Mouse.x, Next.y - Mouse.y}; }
		Mouse = Next;
	}
	else if (!bMouseDown && !PLATFORM_ANDROID) { Mouse = {-1000, -1000}; }
	Out.mouse = Mouse;
	Out.down = bDown;
	Out.pressed = bDown && !bWas;
	Out.released = !bDown && bWas && !Out.gamepad;
	Out.wheel = (Controller.WasInputKeyJustPressed(EKeys::MouseScrollUp) ? 1.f : 0.f) - (Controller.WasInputKeyJustPressed(EKeys::MouseScrollDown) ? 1.f : 0.f);

	// Стрелки, крестовина и левый стик с автоповтором.
	const float StickX = Controller.GetInputAnalogKeyState(EKeys::Gamepad_LeftX), StickY = Controller.GetInputAnalogKeyState(EKeys::Gamepad_LeftY);
	auto Repeat = [DeltaSeconds](int32 Now, int32& Before, float& Timer)
	{
		if (Now != Before) { Before = Now; Timer = 0.38f; return Now; }
		Timer -= DeltaSeconds;
		if (Now != 0 && Timer <= 0.f) { Timer = 0.09f; return Now; }
		return 0;
	};
	Out.dx = Repeat((Held({EKeys::Right, EKeys::D, EKeys::Gamepad_DPad_Right}) || StickX > 0.6f ? 1 : 0) - (Held({EKeys::Left, EKeys::A, EKeys::Gamepad_DPad_Left}) || StickX < -0.6f ? 1 : 0), HeldX, RepeatX);
	Out.dy = Repeat((Held({EKeys::Down, EKeys::S, EKeys::Gamepad_DPad_Down}) || StickY < -0.6f ? 1 : 0) - (Held({EKeys::Up, EKeys::W, EKeys::Gamepad_DPad_Up}) || StickY > 0.6f ? 1 : 0), HeldY, RepeatY);
	Out.accept = Hit1({EKeys::Enter, EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom}) || (bFakeClick && !bWas);
	Out.acceptHeld = Held({EKeys::Enter, EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom}) || bFakeClick;
	Out.back = Hit1({EKeys::Escape, EKeys::BackSpace, EKeys::Gamepad_FaceButton_Right});
	Out.prevTab = Hit1({EKeys::Q, EKeys::Gamepad_LeftShoulder});
	Out.nextTab = Hit1({EKeys::E, EKeys::Gamepad_RightShoulder});
	Out.extra = Hit1({EKeys::X, EKeys::Gamepad_FaceButton_Left});
	Out.look = {Controller.GetInputAnalogKeyState(EKeys::Gamepad_RightX), Controller.GetInputAnalogKeyState(EKeys::Gamepad_RightY)};
	Out.zoom = Controller.GetInputAnalogKeyState(EKeys::Gamepad_RightTriggerAxis) - Controller.GetInputAnalogKeyState(EKeys::Gamepad_LeftTriggerAxis);
}

// Камера меню, гаража и салона: ракурс считает ядро в осях машины.
void AApexHUD::Aim(AApexController& Controller, bool bStage)
{
	AApexCar* Car = Bridge->Game->Player;
	if (!bStage)
	{
		if (bStageView) { bStageView = false; Controller.SetViewTarget(Car); }
		return;
	}
	if (!StageCamera) { StageCamera = GetWorld()->SpawnActor<ACameraActor>(); }
	if (!StageCamera) { return; }
	if (!Dome)
	{
		Dome = NewObject<UPointLightComponent>(StageCamera);
		Dome->SetupAttachment(StageCamera->GetCameraComponent());
		Dome->SetRelativeLocation(FVector(10, 35, 12)); // над подлокотником
		Dome->SetIntensityUnits(ELightUnits::Lumens);
		Dome->SetIntensity(90.f);
		Dome->SetAttenuationRadius(260.f);
		Dome->SetLightColor(FLinearColor(1.f, 0.93f, 0.82f));
		Dome->SetCastShadows(false);
		Dome->RegisterComponent();
	}
	Dome->SetVisibility(Bridge->Screens.orbit.inside);
	const apex::CameraPose Pose = Bridge->Screens.Camera(Car->Sim.car, ApexUE::ToM(Car->DriverEye()));
	const FTransform Ground = Car->GroundFrame();
	const FVector Eye = Ground.TransformPositionNoScale(ApexUE::ToCm(Pose.eye)), Target = Ground.TransformPositionNoScale(ApexUE::ToCm(Pose.target));
	FRotator Look = (Target - Eye).Rotation();
	Look.Yaw -= FMath::RadiansToDegrees(FMath::Atan2(2 * Pose.shift * FMath::Tan(FMath::DegreesToRadians(Pose.fov * 0.5)), 1.0)); // слева стоит меню
	StageCamera->SetActorLocationAndRotation(Eye, Look);
	UCameraComponent* Lens = StageCamera->GetCameraComponent();
	Lens->bConstrainAspectRatio = false;
	Lens->SetFieldOfView(float(Pose.fov));
	Lens->PostProcessSettings.bOverride_DepthOfFieldFstop = true;
	Lens->PostProcessSettings.DepthOfFieldFstop = Bridge->Screens.orbit.inside ? 11.f : 4.f;
	Lens->PostProcessSettings.bOverride_DepthOfFieldFocalDistance = true;
	Lens->PostProcessSettings.DepthOfFieldFocalDistance = float(FMath::Max(0.3, Pose.focus) * 100.0);
	if (!bStageView) { bStageView = true; Controller.SetViewTarget(StageCamera); }
}

void AApexHUD::Frame(AApexController& Controller)
{
	if (!Widget) { Prepare(Controller); }
	if (!Widget || !Bridge || !Bridge->Connect(&Controller)) { return; }
	AApexGameMode* Game = Bridge->Game;
	const double Clock = FPlatformTime::Seconds();
	const float Dt = Stamp > 0 ? float(FMath::Clamp(Clock - Stamp, 0.0, 0.1)) : 0.f; // своё время: на паузе интерфейс живёт
	Stamp = Clock;

	Input In;
	ReadInput(Controller, Dt, In);
	const bool bDriving = Playing();
	if (bDriving || Controller.IsRebinding() || Controller.bPhoto) { const bool bPad = In.gamepad; In = Input(); In.gamepad = bPad; In.mouse = {-1000, -1000}; }
	int32 W = 0, H = 0;
	Controller.GetViewportSize(W, H);
	Bridge->Collect();
	Ui& Screens = Bridge->Screens;
	Screens.Frame(In, Bridge->Now, H > 0 ? float(W) / float(H) : 16.f / 9.f, Dt);
	Widget->Show(Screens.paint.list);
	Controller.bShowMouseCursor = !In.gamepad && !(bDriving || Controller.bPhoto);

	if (Screens.Paused() != bMenuPause) { bMenuPause = Screens.Paused(); Controller.SetPause(bMenuPause); }
	const bool bWantMusic = Screens.Stage() != StageKind::World;
	if (bWantMusic != bMusic || LampLevel < 0) { bMusic = bWantMusic; if (LampLevel < 0) { LampLevel = 0; } UpdateMix(); }
	if (!Game->Ready()) { if (Game->Player) { Aim(Controller, Game->Stage != StageKind::World); } return; }

	const StageKind Want = Screens.Stage();
	if (Want != StageKind::World && Game->Stage != StageKind::World && Want != Game->Stage) { Game->GoToStage(Want); }
	if (Controller.bPhoto) { bStageView = false; return; }
	Aim(Controller, Game->Stage != StageKind::World);
	if (Game->Stage == StageKind::Menu)
	{
		const float Level = float(Screens.Lamp());
		if (FMath::Abs(Level - LampLevel) > 0.01f || Level == 0.f) { LampLevel = Level; Game->Player->SetLamps(Level); }
	}
}
