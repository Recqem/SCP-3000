#pragma once
#include "CoreMinimal.h"
#include "ApexMath.h"

APEXGAME_API DECLARE_LOG_CATEGORY_EXTERN(LogApex, Log, All);

class UMaterialInterface;
class UMaterialInstanceDynamic;

// Ядро считает в метрах, движок — в сантиметрах. Оси совпадают.
namespace ApexUE
{
	inline FVector ToCm(const apex::Vec3& V) { return FVector(V.x, V.y, V.z) * 100.0; }
	inline apex::Vec3 ToM(const FVector& V) { return {V.X * 0.01, V.Y * 0.01, V.Z * 0.01}; }

	// Материал из Content/Materials или серый запасной из движка, если контент ещё не создан.
	UMaterialInstanceDynamic* MakeMaterial(UObject* Outer, const TCHAR* Name, const FLinearColor& Color, float Roughness = 0.8f, float Metallic = 0.f);
}
