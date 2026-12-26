#pragma once
#include "Async/Future.h"
#include "CarState.h"
#include "CoreMinimal.h"
#include "GameFramework/GameModeBase.h"
#include "Racing.h"
#include "Ui.h"
#include "ApexGameMode.generated.h"

class AApexCar;
class AApexHUD;
class AApexStage;
class AApexWorld;
class UApexSettings;

// Мир, заезды и сцены меню. Всё долгое идёт через LoadQueue: шаг за кадр, экран загрузки показывает настоящий прогресс.
UCLASS()
class APEXGAME_API AApexGameMode : public AGameModeBase
{
	GENERATED_BODY()
public:
	AApexGameMode();
	virtual void Tick(float DeltaSeconds) override;

	void Begin(const apex::EventSetup& Setup, double StartS = 60); // загрузить и начать заезд
	void Restart() { Begin(Last, LastS); }
	void GoToStage(apex::ui::StageKind Next); // закончить заезд и поставить машину в меню или в гараж
	void SelectCar(const std::string& Id);    // показать машину, даже если она ещё не куплена
	void ResetPlayer();
	void RememberPlace();                     // где продолжить свободную езду
	void ShowTraffic();                       // поток машин по настройкам
	void SetReplay(bool bOn);
	bool IsReplay() const { return bReplay; }
	bool Ready() const { return Player && World && Loading.Status() != apex::LoadQueue::State::Running && Loading.Status() != apex::LoadQueue::State::Failed; }
	bool Driving() const { return Ready() && Stage == apex::ui::StageKind::World; }

	UPROPERTY() TObjectPtr<AApexCar> Player;
	UPROPERTY() TObjectPtr<AApexWorld> World;
	UPROPERTY() TObjectPtr<AApexStage> Garage;
	UPROPERTY() TArray<TObjectPtr<AApexCar>> Rivals;

	apex::LoadQueue Loading;
	apex::ui::StageKind Stage = apex::ui::StageKind::Menu;
	apex::EventKind Kind = apex::EventKind::FreeRoam;
	apex::ui::Results Results;
	apex::RaceTracker Race;
	apex::DragTimer DragRun;
	apex::DriftScorer Drift;
	double TimeLeft = -1;    // дрифт и тест-драйв на время
	double DriveClock = 0;
	double Target() const { return Last.target; }
	std::string ShownCar;
	double FrameMs = 0, GpuMs = 0, GameMs = 0, RenderMs = 0;
	TArray<float> FrameHistory; // последние 240 кадров
	int32 RaceRoad = -1;
	double ReplayTime = 0;

private:
	void BootGame();
	void PlaceOnStage();
	int32 PrepareEvent();
	int32 AddRival();
	int32 Line(); // места на старте, время суток, погода
	AApexHUD* Screen() const;
	AApexCar* SpawnCar(const std::string& Id, const apex::OwnedCar& Config);
	void ClearRivals();
	void DriveByAI(AApexCar* Car, apex::AIDriver& Driver, int32 Road, double DeltaSeconds);
	void TickEvent(double DeltaSeconds);
	void TickRace(double DeltaSeconds);
	void TickDrag(double DeltaSeconds);
	void TickDrift(double DeltaSeconds);
	void TickBenchmark(double DeltaSeconds);
	void Finish(int32 Place, int32 Stars, int32 Prize);
	void MeasureFrame();

	UPROPERTY() TObjectPtr<UApexSettings> Settings;
	std::vector<apex::AIDriver> Drivers;
	std::vector<apex::CarSpec> Pool;
	apex::AIDriver PlayerDriver;
	apex::EventSetup Last;
	double LastS = 60;
	int32 RivalCount = 0, Warm = 0;
	double RoadHour = 16.5, RoadRain = 0, RoadWetness = 0; // погода в мире, пока открыто меню
	std::vector<double> BenchFrames;
	double LastStamp = 0, BenchClock = 0;
	double DragStart = 0;
	double SunkTime = 0;
	double ResultsIn = -1;
	int32 Earned = 0;
	bool bRewarded = false;
	bool bReplay = false;
	bool bAutoBench = false;
};
