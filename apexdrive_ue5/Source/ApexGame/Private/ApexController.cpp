#include "ApexController.h"
#include "ApexCar.h"
#include "ApexCommon.h"
#include "ApexGameMode.h"
#include "ApexHUD.h"
#include "ApexWorld.h"
#include "Camera/CameraActor.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "CommonInputSubsystem.h"
#include "CommonInputTypeEnum.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/GameViewportClient.h"
#include "Engine/World.h"
#include "Framework/Application/SlateApplication.h"
#include "GenericPlatform/IInputInterface.h"

AApexController::AApexController()
{
	bShouldPerformFullTickWhenPaused = true;
	bShowMouseCursor = true;
}

void AApexController::EndPlay(const EEndPlayReason::Type Reason)
{
	Wheel.SetForce(0);
	Super::EndPlay(Reason);
}

float AApexController::Value(EApexAction Action) const
{
	float Out = IsInputKeyDown(Settings->GetKey(Action, false)) ? 1.f : 0.f;
	const FKey& Pad = Settings->GetKey(Action, true);
	if (Pad.IsAxis1D())
	{
		const float Axis = GetInputAnalogKeyState(Pad);
		// Стик делится пополам между «влево» и «вправо», курки работают целиком.
		const bool bNegative = Action == EApexAction::SteerLeft;
		const float Half = FMath::Max(0.f, bNegative ? -Axis : Axis);
		const float Dead = Settings->Prefs.deadzone;
		Out = FMath::Max(Out, FMath::Clamp((Half - Dead) / (1 - Dead), 0.f, 1.f));
	}
	else if (IsInputKeyDown(Pad) || (Pad == EKeys::Gamepad_FaceButton_Bottom && PadClick())) { Out = 1.f; }
	return Out;
}

// Common UI на геймпаде подменяет кнопку A щелчком мыши.
bool AApexController::PadClick() const
{
	const UCommonInputSubsystem* Kind = GetLocalPlayer() ? UCommonInputSubsystem::Get(GetLocalPlayer()) : nullptr;
	return Kind && Kind->GetCurrentInputType() == ECommonInputType::Gamepad && IsInputKeyDown(EKeys::LeftMouseButton);
}

bool AApexController::Pressed(EApexAction Action) const
{
	return WasInputKeyJustPressed(Settings->GetKey(Action, false)) || WasInputKeyJustPressed(Settings->GetKey(Action, true));
}

bool AApexController::CaptureKey()
{
	TArray<FKey> All;
	EKeys::GetAllKeys(All);
	for (const FKey& Key : All)
	{
		if (Key == EKeys::AnyKey || Key.IsTouch()) { continue; }
		const bool bAxis = Key.IsAxis1D();
		if (bAxis && !Key.IsGamepadKey()) { continue; } // движение мыши не назначаем
		if (bAxis ? FMath::Abs(GetInputAnalogKeyState(Key)) > 0.6f : WasInputKeyJustPressed(Key))
		{
			Settings->Rebind(EApexAction(Rebinding), Key); // Escape отменяет
			Rebinding = -1;
			return true;
		}
	}
	return false;
}

void AApexController::PlayerTick(float DeltaTime)
{
	Super::PlayerTick(DeltaTime);
	if (!Settings) { Settings = GetGameInstance()->GetSubsystem<UApexSettings>(); }
	AApexGameMode* Game = GetWorld()->GetAuthGameMode<AApexGameMode>();
	AApexHUD* Hud = GetHUD<AApexHUD>();
	if (!Game || !Hud || !Settings) { return; }

	const bool bCapture = Rebinding >= 0;
	Hud->Frame(*this);
	if (bCapture) { CaptureKey(); return; }
	if (bPhoto) { DrivePhoto(DeltaTime); return; }
	if (!Hud->Playing())
	{
		Wheel.SetForce(0);
		if (Game->Driving() && Game->Player && !Game->IsReplay()) { Game->Player->Input = apex::DriverInput(); Game->Player->Input.handbrake = 1; Game->Player->Input.brake = 1; } // экран результатов: машина останавливается
		return;
	}
	if (Pressed(EApexAction::Pause))
	{
		if (Game->IsReplay()) { Game->SetReplay(false); }
		else { Hud->OpenPause(); }
		return;
	}
	if (Pressed(EApexAction::Photo)) { TogglePhoto(); return; }
	if (Pressed(EApexAction::Replay)) { Game->SetReplay(!Game->IsReplay()); }
	if (Pressed(EApexAction::Camera)) { Game->Player->NextCamera(); }
	if (!Game->IsReplay()) { Drive(Game, DeltaTime); }
}

void AApexController::Drive(AApexGameMode* Game, float DeltaTime)
{
	AApexCar* Car = Game->Player;
	if (Pressed(EApexAction::Reset)) { Game->ResetPlayer(); }
	if (Pressed(EApexAction::Headlights)) { Car->ToggleHeadlights(); }
	if (Pressed(EApexAction::Doors)) { Car->ToggleDoors(); }
	Car->bLookBack = Value(EApexAction::LookBack) > 0.5f;
	float MouseX = 0, MouseY = 0;
	GetInputMouseDelta(MouseX, MouseY);
	const float StickLook = GetInputAnalogKeyState(EKeys::Gamepad_RightX) * 120.f;
	if (IsInputKeyDown(EKeys::RightMouseButton)) { Car->LookYaw = FMath::Clamp(Car->LookYaw + MouseX * 3.f, -170.f, 170.f); }
	else { Car->LookYaw = FMath::FInterpTo(Car->LookYaw, FMath::Abs(StickLook) > 15.f ? StickLook : 0.f, DeltaTime, 6.f); }
	if (Game->Kind == apex::EventKind::Benchmark) { return; }

	float Throttle = Value(EApexAction::Throttle), Brake = Value(EApexAction::Brake), Handbrake = Value(EApexAction::Handbrake), Clutch = Value(EApexAction::Clutch);
	float Target = Value(EApexAction::SteerRight) - Value(EApexAction::SteerLeft);
	Touch(Throttle, Brake, Target, Handbrake);

	const float Speed = float(FMath::Abs(Car->SpeedMs()));
	bool bUp = Pressed(EApexAction::ShiftUp), bDown = Pressed(EApexAction::ShiftDown);
	FApexWheelInput Hardware;
	if (Wheel.Poll(Hardware) && Target == 0.f)
	{
		Steer = Hardware.Steer; // без сглаживания и ограничений: точность важнее
	}
	else
	{
		// На скорости полный угол колёс бесполезен: ограничиваем для клавиш и стика.
		const float Limit = FMath::Lerp(1.f, 0.16f, FMath::Clamp(Speed / 55.f, 0.f, 1.f));
		const float Counter = float(Car->DriftAngle()) * 0.6f; // лёгкая помощь контрруления
		const float Goal = FMath::Clamp(Target * Limit + (Speed > 6 ? Counter : 0.f), -1.f, 1.f);
		Steer = FMath::FInterpConstantTo(Steer, Goal, DeltaTime, Target == 0.f ? 3.5f : 2.4f);
	}
	Throttle = FMath::Max(Throttle, Hardware.Throttle);
	Brake = FMath::Max(Brake, Hardware.Brake);
	Clutch = FMath::Max(Clutch, Hardware.Clutch);
	bUp |= Hardware.bShiftUp;
	bDown |= Hardware.bShiftDown;

	apex::DriverInput& In = Car->Input;
	const bool bShiftUp = In.shiftUp || bUp, bShiftDown = In.shiftDown || bDown;
	In = apex::DriverInput();
	In.shiftUp = bShiftUp;
	In.shiftDown = bShiftDown;
	In.steer = Steer;
	In.handbrake = Handbrake;
	In.clutch = Clutch;
	// На автомате тормоз на стоянке включает задний ход.
	In.reverse = Car->Sim.assists.automatic && Brake > 0.1f && Throttle < 0.1f && Car->SpeedMs() < 1.0;
	In.throttle = In.reverse ? Brake : Throttle;
	In.brake = In.reverse ? 0 : Brake;

	Wheel.SetForce(Car->WheelTorque * Settings->FfbStrength * (Settings->bInvertWheelForce ? -1.f : 1.f));
	Rumble(Car);
}

void AApexController::Rumble(const AApexCar* Car)
{
	if (!FSlateApplication::IsInitialized()) { return; }
	IInputInterface* Interface = FSlateApplication::Get().GetInputInterface();
	if (!Interface) { return; }
	double Slip = 0;
	for (const apex::WheelState& W : Car->Sim.wheels) { Slip = FMath::Max(Slip, FMath::Max(FMath::Abs(W.slip) / 0.1, FMath::Abs(W.slipAngle) / 0.14) - 1.0); }
	const float Moving = FMath::Clamp(float(FMath::Abs(Car->SpeedMs())) / 10.f, 0.f, 1.f);
	FForceFeedbackValues Values;
	Values.LeftLarge = Values.RightLarge = (Car->bOffroad ? 0.35f : 0.f) * Moving;
	Values.LeftSmall = Values.RightSmall = FMath::Clamp(float(Slip) * 0.4f, 0.f, 0.6f) * Moving;
	Interface->SetForceFeedbackChannelValues(0, Values);
}

void AApexController::Touch(float& Throttle, float& Brake, float& InSteer, float& Handbrake) const
{
#if PLATFORM_ANDROID
	int32 W = 0, H = 0;
	GetViewportSize(W, H);
	for (int32 i = 0; i < 5; ++i)
	{
		float X = 0, Y = 0;
		bool bDown = false;
		GetInputTouchState(ETouchIndex::Type(i), X, Y, bDown);
		if (!bDown || W <= 0 || H <= 0) { continue; }
		const float U = X / W, V = Y / H;
		if (V < 0.35f) { continue; }                                     // верх экрана — кнопки HUD
		if (U < 0.45f) { InSteer = FMath::Clamp((U - 0.2f) / 0.15f, -1.f, 1.f); } // виртуальный руль слева
		else if (U > 0.82f) { Throttle = 1; }
		else if (U > 0.66f) { Brake = 1; }
		else if (V > 0.7f) { Handbrake = 1; }
	}
#endif
}

void AApexController::SetPathTracing(bool bOn)
{
	bPathTracing = bOn && Settings->Caps.hardwareRayTracing;
	if (UGameViewportClient* Viewport = GetWorld()->GetGameViewport()) { Viewport->EngineShowFlags.SetPathTracing(bPathTracing); }
}

void AApexController::TogglePhoto()
{
	bPhoto = !bPhoto;
	SetPause(bPhoto);
	if (bPhoto)
	{
		if (!PhotoCamera) { PhotoCamera = GetWorld()->SpawnActor<ACameraActor>(); }
		PhotoCamera->SetActorLocationAndRotation(PlayerCameraManager->GetCameraLocation(), PlayerCameraManager->GetCameraRotation());
		UCameraComponent* Lens = PhotoCamera->GetCameraComponent();
		Lens->bConstrainAspectRatio = false;
		Lens->PostProcessSettings.bOverride_DepthOfFieldFstop = true;
		Lens->PostProcessSettings.bOverride_DepthOfFieldFocalDistance = true;
		SetViewTarget(PhotoCamera);
	}
	else
	{
		SetPathTracing(false);
		SetViewTarget(GetPawn());
	}
}

void AApexController::DrivePhoto(float DeltaTime)
{
	if (Pressed(EApexAction::Photo) || WasInputKeyJustPressed(EKeys::Escape)) { TogglePhoto(); return; }
	const float Dt = FMath::Min(DeltaTime, 0.05f);
	auto Axis = [&](const FKey& Plus, const FKey& Minus) { return (IsInputKeyDown(Plus) ? 1.f : 0.f) - (IsInputKeyDown(Minus) ? 1.f : 0.f); };
	float MouseX = 0, MouseY = 0;
	GetInputMouseDelta(MouseX, MouseY);
	FRotator R = PhotoCamera->GetActorRotation();
	const bool bLook = IsInputKeyDown(EKeys::RightMouseButton);
	R.Yaw += (bLook ? MouseX * 2.f : 0.f) + GetInputAnalogKeyState(EKeys::Gamepad_RightX) * 90.f * Dt;
	R.Pitch = FMath::Clamp(R.Pitch + (bLook ? MouseY * 2.f : 0.f) + GetInputAnalogKeyState(EKeys::Gamepad_RightY) * 70.f * Dt, -85.0, 85.0);
	R.Roll += Axis(EKeys::X, EKeys::Z) * 30.f * Dt;
	const FVector Move = R.Vector() * (Axis(EKeys::W, EKeys::S) + GetInputAnalogKeyState(EKeys::Gamepad_LeftY))
		+ FRotationMatrix(R).GetUnitAxis(EAxis::Y) * (Axis(EKeys::D, EKeys::A) + GetInputAnalogKeyState(EKeys::Gamepad_LeftX))
		+ FVector::UpVector * Axis(EKeys::E, EKeys::Q);
	const FVector Next = PhotoCamera->GetActorLocation() + Move * Dt * (IsInputKeyDown(EKeys::LeftShift) ? 1500.f : 400.f);
	PhotoCamera->SetActorLocationAndRotation(Next, R);

	PhotoFov = FMath::Clamp(PhotoFov + Axis(EKeys::MouseScrollDown, EKeys::MouseScrollUp) * 2.f + Axis(EKeys::Down, EKeys::Up) * 30.f * Dt, 12.f, 110.f);
	PhotoAperture = FMath::Clamp(PhotoAperture + Axis(EKeys::Right, EKeys::Left) * 5.f * Dt, 1.2f, 22.f);
	PhotoFocus = FMath::Clamp(PhotoFocus * (1.f + Axis(EKeys::R, EKeys::F) * Dt), 50.f, 50000.f);
	UCameraComponent* Lens = PhotoCamera->GetCameraComponent();
	Lens->SetFieldOfView(PhotoFov);
	Lens->PostProcessSettings.DepthOfFieldFstop = PhotoAperture;
	Lens->PostProcessSettings.DepthOfFieldFocalDistance = PhotoFocus;
	if (WasInputKeyJustPressed(EKeys::T)) { SetPathTracing(!bPathTracing); }
	if (WasInputKeyJustPressed(EKeys::Enter) || WasInputKeyJustPressed(EKeys::Gamepad_FaceButton_Bottom)) { ConsoleCommand(TEXT("HighResShot 3840x2160")); if (AApexHUD* Hud = GetHUD<AApexHUD>()) { Hud->Say("say.shot", apex::UiSound::Select); } }
}
