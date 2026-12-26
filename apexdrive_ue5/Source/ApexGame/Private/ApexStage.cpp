#include "ApexStage.h"
#include "ApexCommon.h"
#include "Components/RectLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Stage.h"

static const FVector GStageAt(650000.0, 0.0, 150000.0); // за краем карты и выше тумана

AApexStage::AApexStage()
{
	PrimaryActorTick.bCanEverTick = false;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

FTransform AApexStage::CarPose(double RideHeight, double AxleOffset) const
{
	return FTransform(FRotator::ZeroRotator, GStageAt + FVector(-AxleOffset, 0, RideHeight + 0.05) * 100.0);
}

void AApexStage::Build()
{
	if (Parts.Num() > 0) { return; }
	SetActorLocationAndRotation(GStageAt, FRotator::ZeroRotator);
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	UStaticMesh* Cylinder = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	for (const apex::StagePart& P : apex::GarageParts())
	{
		UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(this);
		Part->SetMobility(EComponentMobility::Movable);
		Part->SetupAttachment(RootComponent);
		Part->SetStaticMesh(P.shape == apex::StagePart::Shape::Cylinder ? Cylinder : Cube); // обе фигуры движка — 1 м, центр посередине
		Part->SetRelativeLocationAndRotation(ApexUE::ToCm(P.pos), FRotator(P.pitch, P.yaw, 0));
		Part->SetRelativeScale3D(FVector(P.size.x, P.size.y, P.size.z));
		const FLinearColor Color(P.color[0], P.color[1], P.color[2]);
		UMaterialInstanceDynamic* Material = ApexUE::MakeMaterial(this, P.glow > 0 ? TEXT("M_ApexGlow") : TEXT("M_ApexSurface"), Color, P.roughness, P.metallic);
		if (P.glow > 0) { Material->SetScalarParameterValue(TEXT("Glow"), P.glow * 150.f); } // кд/м²: экспозиция физическая
		Part->SetMaterial(0, Material);
		Part->SetCollisionProfileName(TEXT("BlockAll"));
		if (P.glow > 0) { Part->SetCastShadow(false); }
		Part->RegisterComponent();
		Parts.Add(Part);
	}
	for (const apex::StageLamp& L : apex::GarageLamps())
	{
		URectLightComponent* Panel = NewObject<URectLightComponent>(this);
		Panel->SetMobility(EComponentMobility::Movable);
		Panel->SetupAttachment(RootComponent);
		// Свет идёт вдоль оси X: потолочные вниз, боковые к машине.
		const FVector At = ApexUE::ToCm(L.pos);
		Panel->SetRelativeLocationAndRotation(At, L.down ? FRotator(-90, 0, 0) : (FVector(0, 0, 70) - At).Rotation());
		Panel->SetIntensityUnits(ELightUnits::Lumens);
		Panel->SetIntensity(float(L.lumens));
		Panel->SetSourceWidth(float((L.down ? L.height : L.width) * 100.0));
		Panel->SetSourceHeight(float((L.down ? L.width : L.height) * 100.0));
		Panel->SetAttenuationRadius(2000.f);
		Panel->SetLightColor(FLinearColor(L.color[0], L.color[1], L.color[2]));
		Panel->SetCastShadows(true);
		Panel->RegisterComponent();
		Panels.Add(Panel);
	}
}
