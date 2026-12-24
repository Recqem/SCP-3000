#pragma once
#include "CoreMinimal.h"
#include "CarState.h"
#include "GameFramework/GameModeBase.h"
#include "Racing.h"
#include "ApexGameMode.generated.h"

class AApexCar;
class AApexWorld;
class UApexSettings;

UENUM()
enum class EApexMode : uint8 { Menu, FreeRoam, Race, Drag, Drift, Benchmark };

struct FApexRaceSetup
{
	FString Road = TEXT("circuit");
	int32 Laps = 3;
	int32 Opponents = 5;
	double Skill = 0.92;
};

UCLASS()
class APEXGAME_API AApexGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	AApexGameMode();
	virtual void Tick(float DeltaSeconds) override;

	void StartMode(EApexMode NewMode, const FApexRaceSetup& InSetup = FApexRaceSetup());
	void Restart() { StartMode(Mode, Last); }
	void SelectCar(const std::string& Id); // показать машину, даже если она ещё не куплена
	void RefreshCar();                     // после тюнинга, покраски, покупки
	void ResetPlayer();
	void SetReplay(bool bOn);
	bool IsReplay() const { return bReplay; }

	UPROPERTY() TObjectPtr<AApexCar> Player;
	UPROPERTY() TObjectPtr<AApexWorld> World;
	UPROPERTY() TArray<TObjectPtr<AApexCar>> Rivals;

	EApexMode Mode = EApexMode::Menu;
	apex::RaceTracker Race;
	apex::DragTimer DragRun;
	apex::DriftScorer Drift;
	FString Banner;
	double BannerTime = 0;
	std::string ShownCar;
	apex::BenchResult BenchResult;
	double FrameMs = 0, GpuMs = 0, GameMs = 0, RenderMs = 0;
	TArray<float> FrameHistory; // последние 240 кадров
	int32 RaceRoad = -1;
	double ReplayTime = 0;

private:
	void InitGameWorld();
	AApexCar* SpawnCar(const std::string& Id, const apex::OwnedCar& Config);
	void ClearRivals();
	void DriveByAI(AApexCar* Car, apex::AIDriver& Driver, int32 Road, double DeltaSeconds);
	void TickRace(double DeltaSeconds);
	void TickBenchmark(double DeltaSeconds);
	void FinishRace();
	void Say(const FString& Text, double Seconds = 4) { Banner = Text; BannerTime = Seconds; }
	void MeasureFrame();

	UPROPERTY() TObjectPtr<UApexSettings> Settings;
	std::vector<apex::AIDriver> Drivers;
	apex::AIDriver PlayerDriver;
	FApexRaceSetup Last;
	std::vector<double> BenchFrames;
	double LastStamp = 0, BenchClock = 0;
	double DragStart = 0;
	double SunkTime = 0;
	bool bRewarded = false;
	bool bReplay = false;
	bool bAutoBench = false;
};
