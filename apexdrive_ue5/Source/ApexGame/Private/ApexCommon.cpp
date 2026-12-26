#include "ApexCommon.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"

UMaterialInstanceDynamic* ApexUE::MakeMaterial(UObject* Outer, const TCHAR* Name, const FLinearColor& Color, float Roughness, float Metallic)
{
	const FString Package = FString::Printf(TEXT("/Game/Materials/%s"), Name);
	UMaterialInterface* Base = nullptr;
	if (FPackageName::DoesPackageExist(Package))
	{
		Base = LoadObject<UMaterialInterface>(nullptr, *FString::Printf(TEXT("%s.%s"), *Package, Name));
	}
	if (!Base)
	{
		Base = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"));
	}
	UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Base, Outer);
	if (Mid)
	{
		Mid->SetVectorParameterValue(TEXT("Color"), Color);
		Mid->SetScalarParameterValue(TEXT("Roughness"), Roughness);
		Mid->SetScalarParameterValue(TEXT("Metallic"), Metallic);
	}
	return Mid;
}
