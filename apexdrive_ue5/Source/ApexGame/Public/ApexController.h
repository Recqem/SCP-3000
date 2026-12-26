#pragma once
#include "CoreMinimal.h"
#include "ApexSettings.h"
#include "ApexWheel.h"
#include "GameFramework/PlayerController.h"
#include "ApexController.generated.h"

class ACameraActor;
class AApexGameMode;

UCLASS()
class APEXGAME_API AApexController : public APlayerController
{
	GENERATED_BODY()
public:
	AApexController();
	virtual void PlayerTick(float DeltaTime) override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

	void TogglePhoto();
	void BeginRebind(EApexAction Action) { Rebinding = int32(Action); }
	bool IsRebinding() const { return Rebinding >= 0; }
	int32 RebindingAction() const { return Rebinding; }

	FApexWheel Wheel;
	bool bPhoto = false;
	bool bPathTracing = false;

private:
	float Value(EApexAction Action) const;  // 0..1
	bool Pressed(EApexAction Action) const;
	bool PadClick() const;
	void Drive(AApexGameMode* Game, float DeltaTime);
	void DrivePhoto(float DeltaTime);
	void SetPathTracing(bool bOn);
	bool CaptureKey();
	void Touch(float& Throttle, float& Brake, float& Steer, float& Handbrake) const;
	void Rumble(const class AApexCar* Car);

	UPROPERTY() TObjectPtr<UApexSettings> Settings;
	UPROPERTY() TObjectPtr<ACameraActor> PhotoCamera;
	float Steer = 0;
	int32 Rebinding = -1;
	float PhotoFov = 60;
	float PhotoFocus = 600;
	float PhotoAperture = 2.8f;
};
