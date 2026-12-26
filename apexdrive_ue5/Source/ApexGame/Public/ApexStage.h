#pragma once
#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "ApexStage.generated.h"

class URectLightComponent;
class UStaticMeshComponent;

// Гараж для меню, салона и тюнинга. Собран из данных ApexCore/Stage, стоит далеко в стороне от мира.
UCLASS()
class APEXGAME_API AApexStage : public AActor
{
	GENERATED_BODY()
public:
	AApexStage();
	void Build();
	FTransform CarPose(double RideHeight, double AxleOffset) const; // машина в центре площадки

private:
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Parts;
	UPROPERTY() TArray<TObjectPtr<URectLightComponent>> Panels;
};
