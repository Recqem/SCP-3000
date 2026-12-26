#include "ApexGameMode.h"
#include "ApexCar.h"
#include "ApexCommon.h"
#include "ApexController.h"
#include "ApexHUD.h"
#include "ApexSettings.h"
#include "ApexStage.h"
#include "ApexSurface.h"
#include "ApexWorld.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "HAL/PlatformMisc.h"
#include "HAL/PlatformTime.h"
#include "Misc/CommandLine.h"
#include "Misc/DateTime.h"
#include "Misc/FileHelper.h"
#include "Misc/Parse.h"
#include "Misc/Paths.h"
#include "RenderCore.h"
#include "RenderTimer.h"
#include "RHI.h"
#include "RHIGlobals.h"

RHI_API uint32 RHIGetGPUFrameCycles(uint32 GPUIndex); // заголовок с этой функцией переезжал между версиями движка

using apex::EventKind;
using apex::ui::StageKind;

AApexGameMode::AApexGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	DefaultPawnClass = nullptr;
	PlayerControllerClass = AApexController::StaticClass();
	HUDClass = AApexHUD::StaticClass();
	Loading.Begin(120); // экран загрузки стоит с первого кадра
}

AApexHUD* AApexGameMode::Screen() const
{
	APlayerController* Controller = GetWorld()->GetFirstPlayerController();
	return Controller ? Controller->GetHUD<AApexHUD>() : nullptr;
}

// Первая загрузка: каждый шаг — отдельный кадр, поэтому экран не замирает надолго.
void AApexGameMode::BootGame()
{
	Settings = GetGameInstance()->GetSubsystem<UApexSettings>();
	World = GetWorld()->SpawnActor<AApexWorld>();
	bAutoBench = FParse::Param(FCommandLine::Get(), TEXT("ApexBench"));
	Warm = 0;
	Loading.Begin(120);
	Loading.Add("settings", 1, [this]
	{
		if (++Warm < 4) { return 0; } // дать экрану загрузки появиться до тяжёлых шагов
		FString Quality;
		if (FParse::Value(FCommandLine::Get(), TEXT("ApexQuality="), Quality))
		{
			for (int32 i = 0; i < int32(apex::Quality::Count); ++i)
			{
				if (FString(apex::QualityName(apex::Quality(i))).Replace(TEXT(" "), TEXT("")) == Quality) { Settings->SetProfile(apex::Quality(i)); }
			}
		}
		return 1;
	});
	Loading.Add("ui", 1, [this] { return Screen() && Screen()->HasContent() ? 1 : -1; });
	Loading.Add("terrain", 14, [this] { return World->BuildTerrain(); });
	Loading.Add("roads", 14, [this] { return World->BuildRoads(); });
	Loading.Add("scenery", 40, [this] { return World->Scatter(); });
	Loading.Add("surface", 5, [this] { return World->BuildSurface(); });
	Loading.Add("garage", 6, [this]
	{
		if (!Garage) { Garage = GetWorld()->SpawnActor<AApexStage>(); }
		if (!Garage) { return -1; }
		Garage->Build();
		return 1;
	});
	Loading.Add("car", 10, [this]
	{
		SelectCar(Settings->Profile.current);
		return Player ? 1 : -1;
	});
	Loading.Add("traffic", 5, [this] { ShowTraffic(); return 1; });
	Loading.Add("place", 1, [this] { Warm = 0; GoToStage(StageKind::Menu); return 1; });
	Loading.Add("warm", 3, [this] { return ++Warm > 20 ? 1 : 0; }); // тени, отражения и потоковая подгрузка успевают сойтись
}

AApexCar* AApexGameMode::SpawnCar(const std::string& Id, const apex::OwnedCar& Config)
{
	const apex::CarSpec* Spec = apex::FindCar(Id);
	if (!Spec) { return nullptr; }
	FActorSpawnParameters Params;
	Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
	AApexCar* Car = GetWorld()->SpawnActor<AApexCar>(AApexCar::StaticClass(), FTransform(FVector(0, 0, 50000)), Params);
	if (Car)
	{
		Car->Configure(*Spec, Config, World);
		Car->AddTickPrerequisiteActor(this); // ввод ИИ готов до шага физики
	}
	return Car;
}

void AApexGameMode::SelectCar(const std::string& Id)
{
	const apex::CarSpec* Spec = apex::FindCar(Id);
	if (!Spec) { return; }
	const auto Owned = Settings->Profile.cars.find(Id);
	const apex::OwnedCar Config = Owned != Settings->Profile.cars.end() ? Owned->second : apex::OwnedCar();
	if (!Player)
	{
		Player = SpawnCar(Id, Config);
		if (!Player) { return; }
		if (APlayerController* Controller = GetWorld()->GetFirstPlayerController()) { Controller->Possess(Player); }
		Player->SetPlayerDriven(true);
		Player->SetVolume(Settings->Prefs.car * Settings->Prefs.master);
	}
	else { Player->Configure(*Spec, Config, World); }
	const bool bSame = ShownCar == Id;
	ShownCar = Id;
	Player->Sim.assists = Settings->Assists;
	if (Stage != StageKind::World)
	{
		if (!bSame) { Player->SetEngine(Stage == StageKind::Menu); }
		PlaceOnStage();
	}
}

void AApexGameMode::PlaceOnStage()
{
	if (!Player || !World) { return; }
	if (Stage == StageKind::Garage && Garage) { Player->Place(Garage->CarPose(Player->RideHeight(), Player->AxleOffset())); }
	else { Player->PlaceOnRoad(World->Net.Find("city"), 60, 3.5); }
}

void AApexGameMode::GoToStage(StageKind Next)
{
	if (bReplay) { SetReplay(false); }
	if (Next == StageKind::World) { return; } // в мир выезжают через Begin
	if (Stage == StageKind::World) { RememberPlace(); RoadHour = World->Hour; RoadRain = World->Rain; RoadWetness = World->Wetness; }
	const bool bFromWorld = Stage == StageKind::World || Loading.Status() == apex::LoadQueue::State::Running;
	Stage = Next;
	Kind = EventKind::FreeRoam;
	Results = apex::ui::Results();
	ResultsIn = TimeLeft = -1;
	RaceRoad = -1;
	ClearRivals();
	World->HoursPerSecond = 0;
	if (Next == StageKind::Menu) { World->Hour = 17.9; World->SetWeather(0.55, true); } // закат, дождь, мокрый асфальт
	else { World->Hour = 12; World->SetWeather(0, true); }
	if (!Player) { return; }
	if (bFromWorld) { Settings->Save(); }
	Player->bFrozen = false;
	Player->CloseDoors();
	Player->SetLamps(0);
	Player->Repair();
	Player->Recording.Clear();
	if (bFromWorld && ShownCar != Settings->Profile.current) { SelectCar(Settings->Profile.current); }
	Player->SetEngine(Next == StageKind::Menu);
	PlaceOnStage();
}

void AApexGameMode::RememberPlace()
{
	if (Stage != StageKind::World || Kind != EventKind::FreeRoam || !Player || !World) { return; }
	const FVector P = Player->GetActorLocation() * 0.01;
	const apex::RoadHit Hit = World->Net.Nearest(P.X, P.Y);
	if (Hit.road < 0) { return; }
	Settings->Prefs.lastRoad = World->Net.Roads()[Hit.road].id;
	Settings->Prefs.lastS = Hit.s;
}

void AApexGameMode::ShowTraffic()
{
	const int32 Want = PLATFORM_ANDROID ? FMath::Min(24, int32(Settings->Prefs.traffic)) : int32(Settings->Prefs.traffic);
	if (World && Want != int32(World->Traffic.agents.size())) { World->SetTraffic(Want); }
}

void AApexGameMode::ClearRivals()
{
	for (AApexCar* Car : Rivals) { if (Car) { Car->Destroy(); } }
	Rivals.Reset();
	Drivers.clear();
}

void AApexGameMode::Begin(const apex::EventSetup& Setup, double StartS)
{
	if (!Player || !World) { return; }
	if (bReplay) { SetReplay(false); }
	if (Stage != StageKind::World) { World->Hour = RoadHour; World->Rain = RoadRain; World->Wetness = RoadWetness; World->SetWeather(RoadRain); }
	Last = Setup;
	LastS = StartS;
	Kind = Setup.kind;
	Results = apex::ui::Results();
	ResultsIn = -1;
	Earned = 0;
	bRewarded = false;
	Player->SetEngine(false);
	Warm = 0;
	Loading.Begin(60);
	Loading.Add("car", 4, [this]
	{
		if (++Warm < 4) { return 0; }
		const std::string Id = Kind == EventKind::TestDrive && apex::FindCar(Last.car) ? Last.car : Settings->Profile.current; // на некупленной можно только испытание
		Stage = StageKind::World;
		if (ShownCar != Id) { SelectCar(Id); }
		return ShownCar == Id ? 1 : -1;
	});
	Loading.Add("traffic", 1, [this] { ShowTraffic(); return 1; });
	Loading.Add("place", 2, [this] { return PrepareEvent(); });
	Loading.Add("rivals", 6, [this] { return AddRival(); });
	Loading.Add("ready", 1, [this] { return Line(); });
	Loading.Add("warm", 3, [this] { return ++Warm > 12 ? 1 : 0; });
}

int32 AApexGameMode::PrepareEvent()
{
	ClearRivals();
	Player->Sim.assists = Settings->Assists;
	Player->bFrozen = true;
	Player->CloseDoors();
	Player->Repair();
	RaceRoad = -1;
	RivalCount = 0;
	TimeLeft = Last.seconds > 0 ? Last.seconds : -1;
	const bool bBench = Kind == EventKind::Benchmark;
	World->HoursPerSecond = bBench ? 0 : 24.0 / 1800.0;
	if (bBench) { World->Hour = 16.5; World->SetWeather(0, true); }
	else
	{
		if (Last.hour >= 0) { World->Hour = Last.hour; }
		if (Last.rain >= 0) { World->SetWeather(Last.rain, true); }
	}
	const std::string RoadId = Kind == EventKind::Drag ? std::string("drag") : bBench ? std::string("circuit") : Last.road;
	const int32 Road = World->Net.Find(RoadId);
	if (Road < 0) { return -1; }
	RaceRoad = Road;
	if (Kind == EventKind::Drag) { RivalCount = 1; }
	else if (bBench) { RivalCount = 7; }
	else if (Kind == EventKind::Race) { RivalCount = FMath::Clamp(int32(Last.opponents), 0, 11); }
	// Соперники ближайшие по удельной мощности.
	Pool = apex::Catalog();
	const double Ratio = Player->Sim.car.powerW / Player->Sim.car.mass;
	std::sort(Pool.begin(), Pool.end(), [Ratio](const apex::CarSpec& A, const apex::CarSpec& B) { return FMath::Abs(A.powerW / A.mass - Ratio) < FMath::Abs(B.powerW / B.mass - Ratio); });
	return 1;
}

// По одной машине за кадр: сетки и материалы соперников грузятся с диска.
int32 AApexGameMode::AddRival()
{
	const int32 i = Rivals.Num();
	if (i >= RivalCount) { return 1; }
	const bool bBench = Kind == EventKind::Benchmark;
	const apex::Road& R = World->Net.Roads()[RaceRoad];
	const double Side = R.width * 0.22, GridEnd = R.closed ? 0 : 12 + (RivalCount + 1) * 8;
	FRandomStream Rng(bBench ? 1 + i : int32(FPlatformTime::Cycles()));
	apex::OwnedCar Config;
	const FLinearColor Color = FLinearColor::MakeFromHSV8(uint8(Rng.RandRange(0, 255)), 210, 170);
	Config.color[0] = Color.R; Config.color[1] = Color.G; Config.color[2] = Color.B;
	AApexCar* Car = SpawnCar(Pool[i % FMath::Min<int32>(4, int32(Pool.size()))].id, Config);
	if (!Car) { return -1; }
	Car->bFrozen = true;
	if (Kind == EventKind::Drag) { Car->PlaceOnRoad(RaceRoad, 20, -Side); }
	else { Car->PlaceOnRoad(RaceRoad, R.closed ? R.length - 8 - i * 8 : GridEnd - i * 8, i % 2 ? Side : -Side); }
	Rivals.Add(Car);
	apex::AIDriver Driver;
	Driver.skill = FMath::Clamp(Last.skill + Rng.FRandRange(-0.03, 0.03), 0.7, 1.0);
	Drivers.push_back(Driver);
	World->Line(RaceRoad, Car->Sim.car); // расчёт траектории до старта, не на ходу
	return i + 1 >= RivalCount ? 1 : 0;
}

int32 AApexGameMode::Line()
{
	const apex::Road& R = World->Net.Roads()[RaceRoad];
	const double Side = R.width * 0.22;
	const bool bBench = Kind == EventKind::Benchmark;
	const int32 Count = Rivals.Num();
	Warm = 0;
	Player->SetEngine(true);
	Player->SetLamps(World->Hour < 7 || World->Hour > 18.5 || World->Rain > 0.3 ? 1.f : 0.f);
	switch (Kind)
	{
	case EventKind::Race: case EventKind::Benchmark:
		World->Line(RaceRoad, Player->Sim.car);
		Player->PlaceOnRoad(RaceRoad, R.closed ? R.length - 8 - Count * 8 : 12 + 8.0, Count % 2 ? Side : -Side);
		Race.Setup(R.length, R.closed, bBench ? 1 : Last.laps, Count + 1, bBench ? 1 : 3);
		break;
	case EventKind::Drag:
		World->Line(RaceRoad, Player->Sim.car);
		Player->PlaceOnRoad(RaceRoad, 20, Side);
		DragStart = 20;
		DragRun = apex::DragTimer();
		DragRun.green = FRandomStream(int32(FPlatformTime::Cycles())).FRandRange(3.0, 4.5);
		break;
	case EventKind::Drift:
		Player->Sim.assists.stability = false;
		Player->Sim.assists.tractionControl = false;
		Drift = apex::DriftScorer();
		Player->PlaceOnRoad(RaceRoad, 10, 0);
		break;
	default:
		Player->PlaceOnRoad(RaceRoad, FMath::Clamp(LastS, 5.0, R.length - 5.0), 3.5);
		RaceRoad = -1; // свободная езда к дороге не привязана
		break;
	}
	if (bBench)
	{
		BenchFrames.clear();
		BenchFrames.reserve(60000);
		BenchClock = 0;
		PlayerDriver = apex::AIDriver();
		PlayerDriver.skill = 0.9;
		Player->Sim.assists = apex::Assists();
	}
	Player->Recording.Clear();
	DriveClock = 0;
	return 1;
}

void AApexGameMode::ResetPlayer()
{
	const FVector P = Player->GetActorLocation() * 0.01;
	apex::RoadHit Hit = World->Net.Nearest(P.X, P.Y, RaceRoad);
	if (RaceRoad >= 0 && Kind == EventKind::Race)
	{
		// В гонке возвращаем на последнюю засчитанную точку, а не туда, куда срезал.
		Hit.road = RaceRoad;
		Hit.s = Race.racers.back().lastS;
	}
	if (Hit.road < 0) { Hit.road = World->Net.Find("city"); Hit.s = 60; }
	Player->PlaceOnRoad(Hit.road, Hit.s, 0);
	Player->Repair();
}

void AApexGameMode::DriveByAI(AApexCar* Car, apex::AIDriver& Driver, int32 Road, double DeltaSeconds)
{
	const FVector P = Car->GetActorLocation() * 0.01;
	const apex::RoadHit Where = World->Net.Nearest(P.X, P.Y, Road);
	if (Where.road < 0 || Car->GetActorUpVector().Z < 0.3)
	{
		// Перевернулся или улетел: вернуть на трассу.
		const int32 Index = Rivals.IndexOfByKey(Car);
		const int32 Racer = Index == INDEX_NONE ? Rivals.Num() : Index;
		Car->PlaceOnRoad(Road, Racer < int32(Race.racers.size()) ? Race.racers[Racer].lastS : 20, 0);
		return;
	}
	std::vector<apex::Pose> Others;
	auto Add = [&](const AApexCar* Other)
	{
		if (!Other || Other == Car) { return; }
		const FVector O = Other->GetActorLocation() * 0.01;
		if (FVector::DistSquared2D(O, P) < 80.0 * 80.0) { Others.push_back({O.X, O.Y, 0, Other->SpeedMs(), 0}); }
	};
	Add(Player);
	for (const AApexCar* Rival : Rivals) { Add(Rival); }
	const apex::Pose Self{P.X, P.Y, FMath::DegreesToRadians(Car->GetActorRotation().Yaw), Car->SpeedMs(), Car->DriftAngle()};
	Car->Input = Driver.Drive(DeltaSeconds, World->Net.Roads()[Road], World->Line(Road, Car->Sim.car), Where, Self, Car->Sim, Others, FMath::Lerp(1.0, 0.7, World->Wetness));
}

void AApexGameMode::TickRace(double DeltaSeconds)
{
	Race.Update(DeltaSeconds);
	const bool bFrozen = Race.state == apex::RaceState::Countdown;
	const int32 Mine = Rivals.Num();
	for (int32 i = 0; i <= Rivals.Num(); ++i)
	{
		AApexCar* Car = i < Rivals.Num() ? Rivals[i].Get() : Player.Get();
		if (!Car || i >= int32(Race.racers.size())) { continue; }
		Car->bFrozen = bFrozen;
		if (i < Rivals.Num()) { DriveByAI(Car, Drivers[i], RaceRoad, DeltaSeconds); }
		const FVector P = Car->GetActorLocation() * 0.01;
		const apex::RoadHit Hit = World->Net.Nearest(P.X, P.Y, RaceRoad);
		if (Hit.road >= 0)
		{
			const double Heading = World->Net.Roads()[RaceRoad].At(Hit.s).heading;
			const FVector V = Car->GetVelocity() * 0.01;
			Race.Report(i, Hit.s, V.X * FMath::Cos(Heading) + V.Y * FMath::Sin(Heading));
		}
	}
	if (Kind != EventKind::Race || bRewarded || !Race.racers[Mine].finished) { return; }
	const int32 Place = Race.Position(Mine);
	const int32 Prize = apex::RaceReward(Place, Mine + 1, World->Net.Roads()[RaceRoad].length * Race.laps / 1000, Last.skill / 0.92);
	Results.time = Race.racers[Mine].time;
	Results.best = Race.racers[Mine].best;
	Finish(Place, apex::StarsForPlace(Place, Mine + 1), Prize);
}

void AApexGameMode::TickDrag(double DeltaSeconds)
{
	auto Along = [this](const AApexCar* Car) { const FVector P = Car->GetActorLocation() * 0.01; return World->Net.Nearest(P.X, P.Y, RaceRoad).s; };
	const apex::DragTimer::State Before = DragRun.state;
	DragRun.Update(DeltaSeconds, Along(Player) - DragStart, Player->SpeedMs());
	if (Rivals.Num())
	{
		const bool bGo = DragRun.state != apex::DragTimer::State::Staged;
		Rivals[0]->bFrozen = !bGo;
		if (bGo) { DriveByAI(Rivals[0], Drivers[0], RaceRoad, DeltaSeconds); }
	}
	if (Before == apex::DragTimer::State::Staged && DragRun.state == apex::DragTimer::State::Green && Screen()) { Screen()->Say("say.green", apex::UiSound::Go); }
	if (bRewarded) { return; }
	if (DragRun.state == apex::DragTimer::State::FalseStart) { Results.falseStart = true; Finish(2, 0, 0); }
	else if (DragRun.state == apex::DragTimer::State::Finished)
	{
		const bool bWin = !Rivals.Num() || Along(Rivals[0]) - DragStart < 402.336;
		Results.time = DragRun.t402;
		Results.best = DragRun.reaction;
		Results.trap = DragRun.trapKmh;
		Finish(bWin ? 1 : 2, bWin ? 3 : 0, bWin ? 2500 : 600);
	}
}

void AApexGameMode::TickDrift(double DeltaSeconds)
{
	if (bRewarded) { return; }
	const FVector P = Player->GetActorLocation() * 0.01;
	const apex::RoadHit Hit = World->Net.Nearest(P.X, P.Y);
	const double Before = Drift.total;
	Drift.Update(DeltaSeconds, Player->DriftAngle(), Player->SpeedMs(), Hit.road >= 0 && Hit.distance < World->Net.Roads()[Hit.road].width * 0.5 + 1, Player->ConsumeCrash());
	if (Drift.total > Before)
	{
		const int32 Prize = int32((Drift.total - Before) * 0.5);
		Settings->Profile.money += Prize;
		Settings->Profile.xp += Prize / 10;
		Earned += Prize;
	}
	if (TimeLeft != 0) { return; }
	Results.score = Drift.total;
	Finish(1, Last.target > 0 ? apex::StarsForScore(Drift.total, Last.target) : 0, 0);
}

// Итог заезда: награда, звёзды карьеры, экран результатов через пару секунд.
void AApexGameMode::Finish(int32 Place, int32 Stars, int32 Prize)
{
	bRewarded = true;
	Results.setup = Last;
	Results.place = Place;
	Results.racers = Rivals.Num() + 1;
	Results.prize = Prize + Earned;
	Results.stars = Stars;
	if (Last.career >= 0) { Results.bonus = apex::Award(Settings->Career, Last.career, Stars); }
	Settings->Profile.money += Prize + Results.bonus;
	Settings->Profile.xp += (Prize + Results.bonus) / 10;
	Settings->Save();
	ResultsIn = 2.2;
}

void AApexGameMode::TickBenchmark(double DeltaSeconds)
{
	TickRace(DeltaSeconds);
	DriveByAI(Player, PlayerDriver, RaceRoad, DeltaSeconds);
	BenchClock += DeltaSeconds;
	if (BenchClock > 5) { BenchFrames.push_back(FrameMs); } // первые секунды — прогрев шейдеров и стриминга
	if (!Race.racers.back().finished && BenchClock < 240) { return; }

	const apex::BenchResult Result = apex::Summarize(BenchFrames);
	const FApexVideoMemory Memory = ApexUE::QueryVideoMemory();
	const FString Dir = FPaths::ProjectSavedDir() / TEXT("Benchmarks");
	const FString Stamp = FDateTime::Now().ToString();
	const FIntPoint Size = GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport ? GEngine->GameViewport->Viewport->GetSizeXY() : FIntPoint::ZeroValue;
	FString Csv = TEXT("frame,ms\n");
	for (size_t i = 0; i < BenchFrames.size(); ++i) { Csv += FString::Printf(TEXT("%d,%.3f\n"), int32(i), BenchFrames[i]); }
	FFileHelper::SaveStringToFile(Csv, *(Dir / (Stamp + TEXT("_frames.csv"))));
	const FString Report = FString::Printf(TEXT("{\n  \"gpu\": \"%s\",\n  \"profile\": \"%s\",\n  \"width\": %d,\n  \"height\": %d,\n  \"frames\": %d,\n  \"avg_fps\": %.1f,\n  \"low_1_percent\": %.1f,\n  \"low_0_1_percent\": %.1f,\n  \"max_frame_ms\": %.2f,\n  \"vram_used_mb\": %.0f,\n  \"lap_finished\": %s\n}\n"),
		*GRHIAdapterName, UTF8_TO_TCHAR(apex::QualityName(Settings->LastProfile)), Size.X, Size.Y, Result.frames, Result.avgFps, Result.low1, Result.low01, Result.maxMs, Memory.UsedMb, Race.racers.back().finished ? TEXT("true") : TEXT("false"));
	FFileHelper::SaveStringToFile(Report, *(Dir / (Stamp + TEXT("_summary.json"))));
	UE_LOG(LogApex, Display, TEXT("Benchmark finished: %s"), *Report);
	if (bAutoBench) { FPlatformMisc::RequestExit(false); return; }
	if (Screen()) { Screen()->Leave(StageKind::Menu, apex::ui::Screen::Main, "say.bench", apex::ui::Format(" %.1f / %.1f / %.1f", Result.avgFps, Result.low1, Result.low01)); }
}

void AApexGameMode::MeasureFrame()
{
	const double Now = FPlatformTime::Seconds();
	if (LastStamp > 0) { FrameMs = (Now - LastStamp) * 1000; }
	LastStamp = Now;
	GpuMs = FPlatformTime::ToMilliseconds(RHIGetGPUFrameCycles(0));
	GameMs = FPlatformTime::ToMilliseconds(GGameThreadTime);
	RenderMs = FPlatformTime::ToMilliseconds(GRenderThreadTime);
	if (FrameHistory.Num() >= 240) { FrameHistory.RemoveAt(0); }
	FrameHistory.Add(float(FrameMs));
}

void AApexGameMode::SetReplay(bool bOn)
{
	if (bOn == bReplay || (bOn && Player->Recording.Count() < 30)) { return; }
	bReplay = bOn;
	ReplayTime = Player->Recording.Start();
	if (!bOn)
	{
		Player->EndReplay();
		for (AApexCar* Rival : Rivals) { Rival->EndReplay(); }
	}
}

void AApexGameMode::TickEvent(double Dt)
{
	DriveClock += Dt;
	const bool bCounting = (Kind == EventKind::Race || Kind == EventKind::Benchmark) && Race.state == apex::RaceState::Countdown;
	if (TimeLeft > 0 && !bCounting) { TimeLeft = FMath::Max(0.0, TimeLeft - Dt); }
	switch (Kind)
	{
	case EventKind::Race: TickRace(Dt); break;
	case EventKind::Benchmark: TickBenchmark(Dt); break;
	case EventKind::Drag: TickDrag(Dt); break;
	case EventKind::Drift: TickDrift(Dt); break;
	case EventKind::TestDrive:
		if (TimeLeft == 0 && Screen()) { Screen()->Leave(StageKind::Garage, apex::ui::Screen::Showroom, "say.testover"); }
		break;
	default: break;
	}
	if (ResultsIn > 0) { ResultsIn -= Dt; if (ResultsIn <= 0) { Results.ready = true; } }
}

void AApexGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	MeasureFrame();
	if (!World)
	{
		if (GetWorld()->GetFirstPlayerController()) { BootGame(); }
		return;
	}
	if (Loading.Status() == apex::LoadQueue::State::Running)
	{
		Loading.Step(DeltaSeconds);
		if (Loading.Status() == apex::LoadQueue::State::Failed) { UE_LOG(LogApex, Error, TEXT("Loading stopped at step: %s"), UTF8_TO_TCHAR(Loading.Error().c_str())); }
		if (Loading.Status() != apex::LoadQueue::State::Done) { return; }
		Player->bFrozen = false;
		if (bAutoBench && Stage == StageKind::Menu)
		{
			apex::EventSetup Bench;
			Bench.kind = EventKind::Benchmark;
			if (Screen()) { Screen()->Launch(Bench); }
		}
		return;
	}
	if (!Ready()) { return; }

	if (bReplay)
	{
		ReplayTime += DeltaSeconds;
		if (ReplayTime > Player->Recording.End()) { ReplayTime = Player->Recording.Start(); }
		apex::ReplayFrame Frame;
		if (Player->Recording.Sample(ReplayTime, Frame)) { Player->SetReplayPose(Frame); }
		for (AApexCar* Rival : Rivals) { if (Rival->Recording.Sample(ReplayTime, Frame)) { Rival->SetReplayPose(Frame); } }
		return;
	}

	const double Dt = FMath::Min(DeltaSeconds, 0.1f);
	World->Surface->SetFoliageQuality(Settings->Graphics.foliage);
	World->Obstacles.clear();
	auto AddObstacle = [&](const AApexCar* Car)
	{
		const FVector P = Car->GetActorLocation() * 0.01, V = Car->GetVelocity() * 0.01;
		const apex::RoadHit Hit = World->Net.Nearest(P.X, P.Y);
		if (Hit.road < 0) { return; }
		const double Heading = World->Net.Roads()[Hit.road].At(Hit.s).heading;
		World->Obstacles.push_back({Hit.road, Hit.s, Hit.lateral, V.X * FMath::Cos(Heading) + V.Y * FMath::Sin(Heading)});
	};
	if (Stage != StageKind::World)
	{
		Player->Input = apex::DriverInput();
		Player->Input.handbrake = 1;
		if (Stage == StageKind::Menu) { AddObstacle(Player); }
		return;
	}
	SunkTime = Player->WaterDepth > 0.3 ? SunkTime + Dt : 0;
	if (SunkTime > 2) { SunkTime = 0; Player->WaterDepth = 0; ResetPlayer(); if (Screen()) { Screen()->Say("say.sunk"); } }
	AddObstacle(Player);
	for (const AApexCar* Rival : Rivals) { AddObstacle(Rival); }
	TickEvent(Dt);
}
