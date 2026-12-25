#include "ApexGameMode.h"
#include "ApexCar.h"
#include "ApexCommon.h"
#include "ApexController.h"
#include "ApexHUD.h"
#include "ApexSettings.h"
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

AApexGameMode::AApexGameMode()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;
	DefaultPawnClass = nullptr;
	PlayerControllerClass = AApexController::StaticClass();
	HUDClass = AApexHUD::StaticClass();
}

void AApexGameMode::InitGameWorld()
{
	Settings = GetGameInstance()->GetSubsystem<UApexSettings>();
	World = GetWorld()->SpawnActor<AApexWorld>();
	World->Build();
	World->SetTraffic(PLATFORM_ANDROID ? 24 : 70);
	SelectCar(Settings->Profile.current);
	bAutoBench = FParse::Param(FCommandLine::Get(), TEXT("ApexBench"));
	FString Quality;
	if (FParse::Value(FCommandLine::Get(), TEXT("ApexQuality="), Quality))
	{
		for (int32 i = 0; i < int32(apex::Quality::Count); ++i)
		{
			if (FString(apex::QualityName(apex::Quality(i))).Replace(TEXT(" "), TEXT("")) == Quality) { Settings->SetProfile(apex::Quality(i)); }
		}
	}
	StartMode(bAutoBench ? EApexMode::Benchmark : EApexMode::Menu);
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
	ShownCar = Id;
	const auto Owned = Settings->Profile.cars.find(Id);
	const apex::OwnedCar Config = Owned != Settings->Profile.cars.end() ? Owned->second : apex::OwnedCar();
	if (!Player)
	{
		Player = SpawnCar(Id, Config);
		if (APlayerController* Controller = GetWorld()->GetFirstPlayerController()) { Controller->Possess(Player); }
		Player->SetPlayerDriven(true);
	}
	else { Player->Configure(*Spec, Config, World); }
	Player->Sim.assists = Settings->Assists;
	Player->PlaceOnRoad(World->Net.Find("city"), 60, 3.5);
	if (Owned != Settings->Profile.cars.end()) { Settings->Profile.current = Id; Settings->Save(); }
}

void AApexGameMode::RefreshCar() { SelectCar(ShownCar); }

void AApexGameMode::ClearRivals()
{
	for (AApexCar* Car : Rivals) { if (Car) { Car->Destroy(); } }
	Rivals.Reset();
	Drivers.clear();
}

void AApexGameMode::StartMode(EApexMode NewMode, const FApexRaceSetup& InSetup)
{
	if (bReplay) { SetReplay(false); }
	if (NewMode != EApexMode::Menu && ShownCar != Settings->Profile.current) { SelectCar(Settings->Profile.current); } // нельзя выехать на некупленной
	Mode = NewMode;
	Last = InSetup;
	bRewarded = false;
	Banner.Reset();
	ClearRivals();
	Player->Sim.assists = Settings->Assists;
	Player->bFrozen = false;
	Player->Repair();
	Player->Recording.Clear();
	RaceRoad = -1;

	const FString RoadId = Mode == EApexMode::Drag ? TEXT("drag") : Mode == EApexMode::Benchmark ? TEXT("circuit") : InSetup.Road;
	const int32 Road = World->Net.Find(TCHAR_TO_UTF8(*RoadId));
	if (Mode == EApexMode::Menu || Mode == EApexMode::FreeRoam)
	{
		Player->PlaceOnRoad(World->Net.Find("city"), 60, 3.5);
		return;
	}
	RaceRoad = Road;
	const apex::Road& R = World->Net.Roads()[Road];
	const double Side = R.width * 0.22;

	if (Mode == EApexMode::Drift)
	{
		Player->Sim.assists.stability = false;
		Player->Sim.assists.tractionControl = false;
		Drift = apex::DriftScorer();
		Player->PlaceOnRoad(Road, 10, 0);
		return;
	}

	const int32 Count = Mode == EApexMode::Drag ? 1 : Mode == EApexMode::Benchmark ? 7 : FMath::Clamp(InSetup.Opponents, 0, 11);
	const apex::CarSpec& Mine = Player->Sim.car;
	// Соперники ближайшие по удельной мощности.
	std::vector<apex::CarSpec> Pool = apex::Catalog();
	const double Ratio = Mine.powerW / Mine.mass;
	std::sort(Pool.begin(), Pool.end(), [Ratio](const apex::CarSpec& A, const apex::CarSpec& B) { return FMath::Abs(A.powerW / A.mass - Ratio) < FMath::Abs(B.powerW / B.mass - Ratio); });
	FRandomStream Rng(Mode == EApexMode::Benchmark ? 1 : int32(FPlatformTime::Cycles()));
	const double GridEnd = R.closed ? 0 : 12 + (Count + 1) * 8;
	for (int32 i = 0; i < Count; ++i)
	{
		apex::OwnedCar Config;
		const FLinearColor Color = FLinearColor::MakeFromHSV8(uint8(Rng.RandRange(0, 255)), 210, 170);
		Config.color[0] = Color.R; Config.color[1] = Color.G; Config.color[2] = Color.B;
		AApexCar* Car = SpawnCar(Pool[i % FMath::Min<int32>(4, int32(Pool.size()))].id, Config);
		if (!Car) { continue; }
		Car->bFrozen = true;
		if (Mode == EApexMode::Drag) { Car->PlaceOnRoad(Road, 20, -Side); }
		else { Car->PlaceOnRoad(Road, R.closed ? R.length - 8 - i * 8 : GridEnd - i * 8, i % 2 ? Side : -Side); }
		Rivals.Add(Car);
		apex::AIDriver Driver;
		Driver.skill = FMath::Clamp(InSetup.Skill + Rng.FRandRange(-0.03, 0.03), 0.7, 1.0);
		Drivers.push_back(Driver);
		World->Line(Road, Car->Sim.car); // расчёт траектории до старта, не на ходу
	}
	World->Line(Road, Mine);
	Player->bFrozen = Mode != EApexMode::Drag;
	if (Mode == EApexMode::Drag)
	{
		Player->PlaceOnRoad(Road, 20, Side);
		DragStart = 20;
		DragRun = apex::DragTimer();
		DragRun.green = Rng.FRandRange(3.0, 4.5);
	}
	else
	{
		Player->PlaceOnRoad(Road, R.closed ? R.length - 8 - Count * 8 : GridEnd - Count * 8, Count % 2 ? Side : -Side);
		Race.Setup(R.length, R.closed, Mode == EApexMode::Benchmark ? 1 : InSetup.Laps, Count + 1, Mode == EApexMode::Benchmark ? 1 : 3);
	}
	if (Mode == EApexMode::Benchmark)
	{
		BenchFrames.clear();
		BenchFrames.reserve(60000);
		BenchClock = 0;
		PlayerDriver = apex::AIDriver();
		PlayerDriver.skill = 0.9;
		Player->Sim.assists = apex::Assists();
		World->Hour = 16.5;
	}
}

void AApexGameMode::ResetPlayer()
{
	const FVector P = Player->GetActorLocation() * 0.01;
	apex::RoadHit Hit = World->Net.Nearest(P.X, P.Y, RaceRoad);
	if (RaceRoad >= 0 && Mode != EApexMode::Drift && Mode != EApexMode::Drag)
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
	const bool bWasCountdown = Race.state == apex::RaceState::Countdown;
	Race.Update(DeltaSeconds);
	const bool bFrozen = Race.state == apex::RaceState::Countdown;
	if (bWasCountdown && !bFrozen) { Say(TEXT("СТАРТ!"), 1.2); }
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
	if (Race.racers[Mine].finished && !bRewarded) { FinishRace(); }
}

void AApexGameMode::FinishRace()
{
	bRewarded = true;
	if (Mode == EApexMode::Benchmark) { return; }
	const int32 Place = Race.Position(Rivals.Num());
	const apex::Road& R = World->Net.Roads()[RaceRoad];
	const int32 Prize = apex::RaceReward(Place, Rivals.Num() + 1, R.length * Race.laps / 1000, Last.Skill / 0.92);
	Settings->Profile.money += Prize;
	Settings->Profile.xp += Prize / 10;
	Settings->Save();
	Say(FString::Printf(TEXT("Финиш: %d место, %.2f с, награда %d"), Place, Race.racers[Rivals.Num()].time, Prize), 12);
}

void AApexGameMode::TickBenchmark(double DeltaSeconds)
{
	TickRace(DeltaSeconds);
	DriveByAI(Player, PlayerDriver, RaceRoad, DeltaSeconds);
	BenchClock += DeltaSeconds;
	if (BenchClock > 5) { BenchFrames.push_back(FrameMs); } // первые секунды — прогрев шейдеров и стриминга
	if (!Race.racers.back().finished && BenchClock < 240) { return; }

	BenchResult = apex::Summarize(BenchFrames);
	const FApexVideoMemory Memory = ApexUE::QueryVideoMemory();
	const FString Dir = FPaths::ProjectSavedDir() / TEXT("Benchmarks");
	const FString Stamp = FDateTime::Now().ToString();
	const FIntPoint Size = GEngine && GEngine->GameViewport && GEngine->GameViewport->Viewport ? GEngine->GameViewport->Viewport->GetSizeXY() : FIntPoint::ZeroValue;
	FString Csv = TEXT("frame,ms\n");
	for (size_t i = 0; i < BenchFrames.size(); ++i) { Csv += FString::Printf(TEXT("%d,%.3f\n"), int32(i), BenchFrames[i]); }
	FFileHelper::SaveStringToFile(Csv, *(Dir / (Stamp + TEXT("_frames.csv"))));
	const FString Report = FString::Printf(TEXT("{\n  \"gpu\": \"%s\",\n  \"profile\": \"%s\",\n  \"width\": %d,\n  \"height\": %d,\n  \"frames\": %d,\n  \"avg_fps\": %.1f,\n  \"low_1_percent\": %.1f,\n  \"low_0_1_percent\": %.1f,\n  \"max_frame_ms\": %.2f,\n  \"vram_used_mb\": %.0f,\n  \"lap_finished\": %s\n}\n"),
		*GRHIAdapterName, UTF8_TO_TCHAR(apex::QualityName(Settings->LastProfile)), Size.X, Size.Y, BenchResult.frames, BenchResult.avgFps, BenchResult.low1, BenchResult.low01, BenchResult.maxMs, Memory.UsedMb, Race.racers.back().finished ? TEXT("true") : TEXT("false"));
	FFileHelper::SaveStringToFile(Report, *(Dir / (Stamp + TEXT("_summary.json"))));
	UE_LOG(LogApex, Display, TEXT("Benchmark finished: %s"), *Report);
	if (bAutoBench) { FPlatformMisc::RequestExit(false); return; }
	const FString Text = FString::Printf(TEXT("Бенчмарк: %.1f FPS, 1%% low %.1f, 0.1%% low %.1f. Отчёт: Saved/Benchmarks"), BenchResult.avgFps, BenchResult.low1, BenchResult.low01);
	StartMode(EApexMode::Menu);
	Say(Text, 20);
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

void AApexGameMode::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!World)
	{
		if (GetWorld()->GetFirstPlayerController()) { InitGameWorld(); }
		return;
	}
	MeasureFrame();
	BannerTime -= DeltaSeconds;
	if (BannerTime <= 0) { Banner.Reset(); }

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
	SunkTime = Player->WaterDepth > 0.3 ? SunkTime + Dt : 0;
	if (SunkTime > 2) { SunkTime = 0; Player->WaterDepth = 0; ResetPlayer(); Say(TEXT("Машина утонула — возвращаем на дорогу"), 3); }
	World->Obstacles.clear();
	auto AddObstacle = [&](const AApexCar* Car)
	{
		const FVector P = Car->GetActorLocation() * 0.01, V = Car->GetVelocity() * 0.01;
		const apex::RoadHit Hit = World->Net.Nearest(P.X, P.Y);
		if (Hit.road < 0) { return; }
		const double Heading = World->Net.Roads()[Hit.road].At(Hit.s).heading;
		World->Obstacles.push_back({Hit.road, Hit.s, Hit.lateral, V.X * FMath::Cos(Heading) + V.Y * FMath::Sin(Heading)});
	};
	AddObstacle(Player);
	for (const AApexCar* Rival : Rivals) { AddObstacle(Rival); }

	switch (Mode)
	{
	case EApexMode::Menu:
		Player->Input = apex::DriverInput();
		Player->Input.handbrake = 1;
		break;
	case EApexMode::Race: TickRace(Dt); break;
	case EApexMode::Benchmark: TickBenchmark(Dt); break;
	case EApexMode::Drag:
	{
		const double S = World->Net.Nearest(Player->GetActorLocation().X * 0.01, Player->GetActorLocation().Y * 0.01, RaceRoad).s;
		const apex::DragTimer::State Before = DragRun.state;
		DragRun.Update(Dt, S - DragStart, Player->SpeedMs());
		if (Rivals.Num())
		{
			const bool bGo = DragRun.state != apex::DragTimer::State::Staged;
			Rivals[0]->bFrozen = !bGo;
			if (bGo) { DriveByAI(Rivals[0], Drivers[0], RaceRoad, Dt); }
		}
		if (Before == apex::DragTimer::State::Staged && DragRun.state == apex::DragTimer::State::Green) { Say(TEXT("ЗЕЛЁНЫЙ!"), 1); }
		if (!bRewarded && DragRun.state == apex::DragTimer::State::FalseStart) { bRewarded = true; Say(TEXT("ФАЛЬСТАРТ"), 5); }
		if (!bRewarded && DragRun.state == apex::DragTimer::State::Finished)
		{
			bRewarded = true;
			const double RivalS = Rivals.Num() ? World->Net.Nearest(Rivals[0]->GetActorLocation().X * 0.01, Rivals[0]->GetActorLocation().Y * 0.01, RaceRoad).s - DragStart : 0;
			const bool bWin = RivalS < 402.336;
			const int32 Prize = bWin ? 2500 : 600;
			Settings->Profile.money += Prize;
			Settings->Profile.xp += Prize / 10;
			Settings->Save();
			Say(FString::Printf(TEXT("%s  402 м: %.3f с, %.0f км/ч, реакция %.3f. Награда %d"), bWin ? TEXT("ПОБЕДА!") : TEXT("Поражение."), DragRun.t402, DragRun.trapKmh, DragRun.reaction, Prize), 12);
		}
		break;
	}
	case EApexMode::Drift:
	{
		const FVector P = Player->GetActorLocation() * 0.01;
		const apex::RoadHit Hit = World->Net.Nearest(P.X, P.Y);
		const double Before = Drift.total;
		Drift.Update(Dt, Player->DriftAngle(), Player->SpeedMs(), Hit.road >= 0 && Hit.distance < World->Net.Roads()[Hit.road].width * 0.5 + 1, Player->ConsumeCrash());
		if (Drift.total > Before)
		{
			const int32 Prize = int32((Drift.total - Before) * 0.5);
			Settings->Profile.money += Prize;
			Settings->Profile.xp += Prize / 10;
			Say(FString::Printf(TEXT("Дрифт +%.0f"), Drift.total - Before), 2);
		}
		break;
	}
	default: break;
	}
}
