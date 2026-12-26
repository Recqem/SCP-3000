#pragma once
#include "Async/Future.h"
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RoadNetwork.h"
#include "Racing.h"
#include <memory>
#include "ApexWorld.generated.h"

class AApexSurface;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UHierarchicalInstancedStaticMeshComponent;
class ULocalFogVolumeComponent;
class UMaterialInstanceDynamic;
class UPostProcessComponent;
class UProceduralMeshComponent;
class USkyAtmosphereComponent;
class USkyLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UVolumetricCloudComponent;
struct FPostProcessSettings;
namespace apex { struct GroundMesh; }

// Процедурный открытый мир 4x4 км, небо, погода и трафик. Модели берёт из /Game/Env, без них ставит простые фигуры.
UCLASS()
class APEXGAME_API AApexWorld : public AActor
{
	GENERATED_BODY()
public:
	AApexWorld();
	virtual void Tick(float DeltaSeconds) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	// Шаги загрузки: 1 — готово, 0 — позвать в следующем кадре, -1 — ошибка.
	int32 BuildTerrain();
	int32 BuildRoads();
	int32 Scatter();
	int32 BuildSurface();
	void SetTraffic(int32 Count);
	void SetWeather(double InRain, bool bNow = false) { TargetRain = InRain; if (bNow) { Rain = InRain; Wetness = InRain > 0.05 ? 0.9 : 0.0; } }
	FTransform RoadPose(int32 Road, double S, double Lateral, double Height) const;
	double GripAt(const FVector& Location) const { return Net.GripAt(Location.X * 0.01, Location.Y * 0.01, Wetness); }
	const apex::RacingLine& Line(int32 Road, const apex::CarSpec& Car);
	static FString RoadName(const std::string& Id);

	UPROPERTY() TObjectPtr<AApexSurface> Surface;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> RoadMaterial; // сюда же пишется рябь на лужах

	apex::RoadNetwork Net;
	apex::TrafficSim Traffic;
	std::vector<apex::TrafficSim::Obstacle> Obstacles; // игрок и соперники, обновляет GameMode
	double Rain = 0, Wetness = 0;
	double Hour = 16.5;
	double HoursPerSecond = 24.0 / 1800.0; // сутки за 30 минут

private:
	struct FBuild; // данные между кадрами загрузки
	void SetSky();
	void AddRails(int32 Road);
	void AddProps(int32 Key, TArray<FTransform>& Places);
	static void SetLook(FPostProcessSettings& P);
	void AddGround(const apex::GroundMesh& Data, UMaterialInstanceDynamic* Material, bool bRoad);
	// nullptr, если модели нет и заменить её нечем
	UHierarchicalInstancedStaticMeshComponent* MakeInstances(const FString& CustomPath, const TCHAR* EngineMesh, const FLinearColor& Color, bool bCollide, double CullMeters);

	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Sun;
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Moon;
	UPROPERTY() TObjectPtr<USkyLightComponent> SkyLight;
	UPROPERTY() TObjectPtr<USkyAtmosphereComponent> Atmosphere;
	UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Fog;
	UPROPERTY() TObjectPtr<UVolumetricCloudComponent> Clouds;
	UPROPERTY() TObjectPtr<ULocalFogVolumeComponent> Mist;
	UPROPERTY() TObjectPtr<UPostProcessComponent> Look;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> GroundMaterial;
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> Meshes;
	UPROPERTY() TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> Instances;
	UPROPERTY() TObjectPtr<UHierarchicalInstancedStaticMeshComponent> Rails;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> TrafficCars;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> WetMaterials;

	std::shared_ptr<FBuild> Work;
	TFuture<void> Job; // тяжёлый счёт в пуле потоков, чтобы экран загрузки не замирал
	TMap<int32, std::vector<double>> OffsetCache;
	TMap<FString, apex::RacingLine> LineCache;
	double TargetRain = 0, TrafficLift = 0;
	float AppliedWetness = -1;
};
