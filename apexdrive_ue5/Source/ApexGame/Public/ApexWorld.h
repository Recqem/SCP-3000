#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "RoadNetwork.h"
#include "Racing.h"
#include "ApexWorld.generated.h"

class AApexSurface;
class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class UHierarchicalInstancedStaticMeshComponent;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;
class USkyAtmosphereComponent;
class USkyLightComponent;
class UStaticMesh;
class UStaticMeshComponent;
class UVolumetricCloudComponent;

// Процедурный открытый мир 4x4 км, небо, погода и трафик. Не требует ни одного бинарного ассета.
UCLASS()
class APEXGAME_API AApexWorld : public AActor
{
	GENERATED_BODY()
public:
	AApexWorld();
	virtual void Tick(float DeltaSeconds) override;

	void Build();
	void SetTraffic(int32 Count);
	void SetWeather(double InRain) { TargetRain = InRain; }
	FTransform RoadPose(int32 Road, double S, double Lateral, double Height) const;
	double GripAt(const FVector& Location) const { return Net.GripAt(Location.X * 0.01, Location.Y * 0.01, Wetness); }
	const apex::RacingLine& Line(int32 Road, const apex::CarSpec& Car);
	static FString RoadName(const std::string& Id);

	UPROPERTY() TObjectPtr<AApexSurface> Surface;

	apex::RoadNetwork Net;
	apex::TrafficSim Traffic;
	std::vector<apex::TrafficSim::Obstacle> Obstacles; // игрок и соперники, обновляет GameMode
	double Rain = 0, Wetness = 0;
	double Hour = 16.5;
	double HoursPerSecond = 24.0 / 1800.0; // сутки за 30 минут

private:
	void BuildTerrain();
	void BuildRoads();
	void Scatter();
	UHierarchicalInstancedStaticMeshComponent* MakeInstances(const TCHAR* CustomPath, const TCHAR* EngineMesh, UMaterialInstanceDynamic* Material, bool bCollide);

	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Sun;
	UPROPERTY() TObjectPtr<UDirectionalLightComponent> Moon;
	UPROPERTY() TObjectPtr<USkyLightComponent> SkyLight;
	UPROPERTY() TObjectPtr<USkyAtmosphereComponent> Atmosphere;
	UPROPERTY() TObjectPtr<UExponentialHeightFogComponent> Fog;
	UPROPERTY() TObjectPtr<UVolumetricCloudComponent> Clouds;
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> Meshes;
	UPROPERTY() TArray<TObjectPtr<UHierarchicalInstancedStaticMeshComponent>> Instances;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> TrafficCars;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> WetMaterials;

	TMap<int32, std::vector<double>> OffsetCache;
	TMap<FString, apex::RacingLine> LineCache;
	double TargetRain = 0;
	float AppliedWetness = -1;
};
