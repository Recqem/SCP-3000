#pragma once
#include "CoreMinimal.h"

struct FApexWheelInput
{
	float Steer = 0, Throttle = 0, Brake = 0, Clutch = 0; // руль -1..1, педали 0..1
	bool bShiftUp = false, bShiftDown = false;             // фронт нажатия
};

// Игровой руль через DirectInput 8: Logitech, Thrustmaster и другие с обычной DirectInput-раскладкой.
// На остальных платформах — пустышка.
class FApexWheel
{
public:
	FApexWheel();
	~FApexWheel();
	bool Poll(FApexWheelInput& Out);          // false — руль не подключён
	void SetForce(float Force);               // -1..1
	bool IsConnected() const;
	FString GetName() const;

private:
	struct FImpl;
	TUniquePtr<FImpl> Impl;
};
