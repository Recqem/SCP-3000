#pragma once
#include "CarRig.h"
#include "CarState.h"
#include "Components/SceneComponent.h"
#include "CoreMinimal.h"
#include "VehicleSim.h"
#include "ApexCarModel.generated.h"

class UMaterialInstanceDynamic;
class USceneCaptureComponent2D;
class UStaticMesh;
class UStaticMeshComponent;
class UTextureRenderTarget2D;

// Детальная модель: кузов, двери, капот, багажник, руль, педали, колёса, суппорты, приборы и зеркала.
// Сетки лежат в /Game/Cars/<id>/SM_<id>_<Узел>, прозрачные части — отдельно, SM_<id>_<Узел>_Glass.
// Начало координат компонента — на земле посередине базы.
UCLASS()
class APEXGAME_API UApexCarModel : public USceneComponent
{
	GENERATED_BODY()
public:
	// WheelSet — чьи диски ставить; пусто — свои.
	void Load(const apex::CarSpec& Car, const std::string& WheelSet, UMaterialInstanceDynamic* Paint);
	void Pose(const apex::VehicleSim& Sim, float Throttle, float Brake, float DeltaSeconds);
	void SetLook(const apex::DirtModel& Dirt, float Rain);
	void SetHeadlights(float Level); // 0..1
	void ToggleDoors() { bOpen = !bOpen; }
	void CloseDoors() { bOpen = false; }
	bool DoorsOpen() const { return bOpen; }
	void DrawMirrors(); // одно зеркало за кадр; звать только при виде из салона

	bool HasBody() const { return bBody; }
	bool HasWheels() const { return bWheels; }
	bool HasCockpit() const { return bBody && Rig != nullptr; }
	FVector Eye() const { return Rig ? FVector(Rig->eye.x, Rig->eye.y, Rig->eye.z) * 100.0 : FVector::ZeroVector; }

private:
	enum { BodyPiece = 0, FirstPart = 1, FirstWheel = FirstPart + apex::kCarParts, FirstCaliper = FirstWheel + 4, NumPieces = FirstCaliper + 4 };
	UStaticMeshComponent* Piece(int32 Index, bool bGlass);
	void Fill(int32 Index, const FString& Id, const FString& Node, UMaterialInstanceDynamic* Paint, bool bGlass);
	void Glow(const TCHAR* Slot, float Value);
	void Place(int32 Index, const FVector& Location, const FQuat& Rotation, double Scale = 1);
	void BuildMirrors();

	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Solid; // по NumPieces
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Clear;
	UPROPERTY() TMap<FName, TObjectPtr<UMaterialInstanceDynamic>> Slots;   // один материал на слот всей машины
	UPROPERTY() TArray<TObjectPtr<USceneCaptureComponent2D>> Mirrors;      // левое, правое, салонное
	UPROPERTY() TArray<TObjectPtr<UTextureRenderTarget2D>> Pictures;
	UPROPERTY() TArray<TObjectPtr<UMaterialInstanceDynamic>> MirrorGlass;

	const apex::CarRig* Rig = nullptr;
	std::string Loaded, LoadedWheels;
	bool bBody = false, bWheels = false, bOpen = false;
	float Lights = 0;
	float Opened = 0;
	double WheelScale = 1;
	int32 NextMirror = 0;
};
