#pragma once
#include "CoreMinimal.h"
#include "CarState.h"
#include "Components/SynthComponent.h"
#include "GameFramework/Pawn.h"
#include "VehicleSim.h"
#include <atomic>
#include "ApexCar.generated.h"

class AApexWorld;
class UBoxComponent;
class UCameraComponent;
class UMaterialInstanceDynamic;
class UPrimitiveComponent;
class UProceduralMeshComponent;
class USpotLightComponent;
class USpringArmComponent;
class UStaticMeshComponent;

// Синтез звука мотора: гармоники порядка вспышек + шум впуска. Без внешних семплов.
UCLASS()
class APEXGAME_API UApexEngineAudio : public USynthComponent
{
	GENERATED_BODY()
public:
	void SetEngine(float Rpm, float Throttle, int32 Cylinders);
protected:
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;
private:
	std::atomic<float> TargetRpm{800.f}, TargetThrottle{0.f};
	std::atomic<int32> CylinderCount{6};
	float SmoothRpm = 800.f, SmoothThrottle = 0.f, NoiseState = 0.f, Rate = 48000.f;
	double Phase = 0;
	uint32 Seed = 12345;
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

	UPROPERTY() TObjectPtr<UBoxComponent> Box;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> Body;
	UPROPERTY() TObjectPtr<UStaticMeshComponent> CustomBody;
	UPROPERTY() TArray<TObjectPtr<UStaticMeshComponent>> Wheels;
	UPROPERTY() TArray<TObjectPtr<USpotLightComponent>> Lamps;
	UPROPERTY() TObjectPtr<USpringArmComponent> Arm;
	UPROPERTY() TObjectPtr<UCameraComponent> Camera;
	UPROPERTY() TObjectPtr<UApexEngineAudio> Audio;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Paint;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Rubber;
	UPROPERTY() TObjectPtr<AApexWorld> World;

	apex::BodyMesh Pristine, Mesh;
	apex::Vec3 LocalVelocity;
	int32 CameraMode = 0;
	int32 Cylinders = 6;
	bool bCrashed = false;
	bool bReplaying = false;
	double LastDent = -1;
};
