#pragma once
#include "CoreMinimal.h"
#include "CarState.h"
#include "Components/SynthComponent.h"
#include "Engine/HitResult.h"
#include "EngineSound.h"
#include "GameFramework/Pawn.h"
#include "HAL/CriticalSection.h"
#include "VehicleSim.h"
#include "ApexCar.generated.h"

class UNiagaraComponent;
class AApexWorld;
class UApexCarModel;
class UBoxComponent;
class UCameraComponent;
class UMaterialInstanceDynamic;
class UPrimitiveComponent;
class UProceduralMeshComponent;
class USpotLightComponent;
class USpringArmComponent;
class UStaticMeshComponent;

// Звук мотора, турбины и шин. Синтез — в ядре (EngineSound), здесь только мост к звуковому потоку.
UCLASS()
class APEXGAME_API UApexEngineAudio : public USynthComponent
{
	GENERATED_BODY()
public:
	void Setup(const apex::CarSpec& Car); // новая машина: холодный запуск
	void Listen(const apex::SoundInput& Input);
protected:
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;
private:
	FCriticalSection Lock;
	apex::EngineSound Sound;
	apex::SoundSpec Spec;
	apex::SoundInput Next;
	double Rate = 48000;
	std::string CarId;
};

UCLASS()
class APEXGAME_API AApexCar : public APawn
{
	GENERATED_BODY()
public:
	AApexCar();
	virtual void Tick(float DeltaSeconds) override;

	void Configure(const apex::CarSpec& Spec, const apex::OwnedCar& Setup, AApexWorld* InWorld);
	void ApplyPaint(const apex::OwnedCar& Setup);
	void PlaceOnRoad(int32 Road, double S, double Lateral);
	void Repair();
	void SetReplayPose(const apex::ReplayFrame& Frame);
	void EndReplay();
	void NextCamera();
	void ToggleHeadlights();
	void ToggleDoors(); // двери, капот и багажник, только на месте
	void SetPlayerDriven(bool bPlayer);

	double SpeedMs() const { return LocalVelocity.x; }
	double DriftAngle() const { return FMath::Abs(LocalVelocity.x) > 3 ? FMath::Atan2(LocalVelocity.y, FMath::Abs(LocalVelocity.x)) : 0.0; }
	bool ConsumeCrash() { const bool b = bCrashed; bCrashed = false; return b; }

	apex::DriverInput Input;
	apex::VehicleSim Sim;
	apex::DamageModel Damage;
	apex::DirtModel Dirt;
	apex::ReplayTrack Recording;
	double WaterDepth = 0; // насколько центр масс ушёл под воду, м
	float WheelTorque = 0;
	float LookYaw = 0;
	bool bLookBack = false;
	bool bOffroad = false;
	bool bFrozen = false; // отсчёт перед стартом

private:
	UFUNCTION()
	void OnHit(UPrimitiveComponent* HitComponent, AActor* Other, UPrimitiveComponent* OtherComp, FVector NormalImpulse, const FHitResult& Hit);
	void UploadBody(bool bCreate);
	void UpdateVisuals(float DeltaSeconds);
	void SetCamera(int32 Mode);
	void ThrowUp(int32 Wheel, const apex::Vec3& Contact, const apex::Vec3& Velocity, bool bGrass, double Dt);

	UPROPERTY() TObjectPtr<UBoxComponent> Box;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Body;
	UPROPERTY() TObjectPtr<UApexCarModel> Model;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY() TArray<TObjectPtr<USpotLightComponent>> Lamps;
	UPROPERTY() TObjectPtr<USpringArmComponent> Arm;
	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UApexEngineAudio> Audio;
	UPROPERTY() TArray<TObjectPtr<UNiagaraComponent>> SprayFx;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Paint;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Rubber;
	UPROPERTY() TObjectPtr<AApexWorld> World;

	apex::BodyMesh Pristine, Mesh;
	apex::Vec3 LocalVelocity;
	int32 CameraMode = 0;
	bool bCrashed = false;
	bool bReplaying = false;
	double LastDent = -1;
};
