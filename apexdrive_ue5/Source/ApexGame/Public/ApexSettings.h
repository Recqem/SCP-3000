#pragma once
#include "CoreMinimal.h"
#include "CarState.h"
#include "GameFramework/SaveGame.h"
#include "GraphicsProfiles.h"
#include "InputCoreTypes.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Ui.h"
#include "VehicleSim.h"
#include "ApexSettings.generated.h"

UENUM()
enum class EApexAction : uint8
{
	Throttle, Brake, SteerLeft, SteerRight, Handbrake, Clutch, ShiftUp, ShiftDown, Camera, LookBack, Reset, Headlights,
	Photo, Replay, Pause, Doors, Count
};

USTRUCT()
struct FApexSavedCar
{
	GENERATED_BODY()
	UPROPERTY() FString Id;
	UPROPERTY() TArray<int32> Parts;      // engine, tires, brakes, weight, gearbox, aero
	UPROPERTY() TArray<double> Setup;     // finalDriveScale, brakeBias, camberGrip, затем подвеска: springs, dampers, rideHeight, antiRollFront, antiRollRear
	UPROPERTY() FLinearColor Paint = FLinearColor::Red;
	UPROPERTY() float Metallic = 0.35f;
	UPROPERTY() float Roughness = 0.42f;
	UPROPERTY() int32 Livery = 0;
	UPROPERTY() FString Wheels;           // чьи диски, пусто — свои
};

UCLASS()
class APEXGAME_API UApexSave : public USaveGame
{
	GENERATED_BODY()
public:
	UPROPERTY() int32 Version = 1;
	UPROPERTY() int32 Money = 0;
	UPROPERTY() int32 Xp = 0;
	UPROPERTY() FString Current;
	UPROPERTY() TArray<FApexSavedCar> Cars;
	UPROPERTY() TArray<int32> Graphics;
	UPROPERTY() TArray<FKey> Keys;        // по 2 на действие
	UPROPERTY() TArray<bool> Assists;
	UPROPERTY() float FfbStrength = 0.7f;
	UPROPERTY() bool bInvertWheelForce = false;
	UPROPERTY() TArray<float> Sliders;    // громкости (4), размер HUD, мёртвая зона
	UPROPERTY() TArray<bool> Switches;    // english, mph, hud, minimap, performance, motion, glass, started
	UPROPERTY() int32 Traffic = 70;
	UPROPERTY() int32 LoadingArt = 0;
	UPROPERTY() FString LastRoad;
	UPROPERTY() double LastS = 60;
	UPROPERTY() TArray<int32> CareerStars;
};

// Профиль игрока, графика, управление. Живёт весь сеанс.
UCLASS()
class APEXGAME_API UApexSettings : public UGameInstanceSubsystem
{
	GENERATED_BODY()
public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	void Save() const;
	void ApplyGraphics();
	void SetProfile(apex::Quality Quality);
	void DetectCaps();
	void ResetKeys();
	bool Rebind(EApexAction Action, const FKey& Key); // клавиатура и геймпад — отдельные слоты
	const FKey& GetKey(EApexAction Action, bool bGamepad) const { return Keys[int32(Action) * 2 + (bGamepad ? 1 : 0)]; }
	apex::OwnedCar& CurrentCar() { return Profile.cars[Profile.current]; }

	apex::Profile Profile;
	apex::CareerState Career;
	apex::ui::Prefs Prefs;
	apex::GraphicsSettings Graphics;
	apex::GpuCaps Caps;
	apex::Quality LastProfile = apex::Quality::High;
	apex::Assists Assists;
	TArray<FKey> Keys;
	float FfbStrength = 0.7f;
	bool bInvertWheelForce = false;
	std::vector<std::string> Notes; // что было урезано и почему, ключи для текста
	TArray<FString> MissingCVars; // переменные, которых нет в этой версии движка

private:
	bool Load();
	void ApplyUpscaler();
};

struct FApexVideoMemory { double UsedMb = 0, BudgetMb = 0, DedicatedMb = 0; bool bValid = false; };
namespace ApexUE { FApexVideoMemory QueryVideoMemory(); }
