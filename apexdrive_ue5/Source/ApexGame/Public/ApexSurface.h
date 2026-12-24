#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "Surface.h"
#include "ApexSurface.generated.h"

class AApexWorld;
class UMaterialInstanceDynamic;
class UProceduralMeshComponent;

// Трава, следы шин, капли дождя и вода. Геометрию считает ApexCore, здесь только загрузка в движок.
UCLASS()
class APEXGAME_API AApexSurface : public AActor
{
	GENERATED_BODY()
public:
	AApexSurface();
	virtual void Tick(float DeltaSeconds) override;
	void Init(AApexWorld* InWorld);
	void SetFoliageQuality(int32 Level); // 0..5, 0 — без травы

	apex::GrassField Grass;
	apex::SkidMarks Skids;

private:
	UProceduralMeshComponent* MakeMesh();
	static void Upload(UProceduralMeshComponent* Mesh, const apex::SurfaceMesh& Data, UMaterialInstanceDynamic* Material, bool bUpdate);
	void BuildWater();
	void TickGrass(const FVector& Camera, double Now);
	void TickSkids();
	void TickRain(const FVector& Camera, double Now, float DeltaSeconds);

	struct FTile { apex::GrassField::Key Key; int32 Slot; };
	UPROPERTY() TObjectPtr<AApexWorld> World;
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> GrassMeshes; // пул
	UPROPERTY() TArray<TObjectPtr<UProceduralMeshComponent>> SkidMeshes;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> RainMesh;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> WaterMesh;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> GrassMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> SkidMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> RainMaterial;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> WaterMaterial;

	std::vector<FTile> Tiles;
	std::vector<int32> FreeSlots;
	std::vector<apex::GrassField::Key> Pending; // примятые плитки ждут перестройки
	int32 Radius = 0;
	double Density = 0;
	double NextRefresh = 0;
	int32 RefreshIndex = 0;
	FVector LastCamera = FVector::ZeroVector;
	bool bRainVisible = false;
};
