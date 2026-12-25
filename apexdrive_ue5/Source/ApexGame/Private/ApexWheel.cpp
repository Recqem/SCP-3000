#include "ApexWheel.h"
#include "ApexCommon.h"
#include "HAL/PlatformTime.h"

#if PLATFORM_WINDOWS
#include "Framework/Application/SlateApplication.h"
#include "GenericPlatform/GenericWindow.h"
#include "Widgets/SWindow.h"
#include "Windows/AllowWindowsPlatformTypes.h"
#define DIRECTINPUT_VERSION 0x0800
#include <dinput.h>
#include "Windows/HideWindowsPlatformTypes.h"

struct FApexWheel::FImpl
{
	IDirectInput8W* Input = nullptr;
	IDirectInputDevice8W* Device = nullptr;
	IDirectInputEffect* Effect = nullptr;
	FString Name;
	uint16 Vendor = 0;
	double NextScan = 0;
	uint8 PrevButtons[128] = {};
	bool bPedalsMoved = false;
	long LastForce = MAX_int32;

	void Release()
	{
		if (Effect) { Effect->Stop(); Effect->Release(); Effect = nullptr; }
		if (Device) { Device->Unacquire(); Device->Release(); Device = nullptr; }
		bPedalsMoved = false;
		LastForce = MAX_int32;
	}

	static BOOL CALLBACK OnDevice(LPCDIDEVICEINSTANCEW Instance, LPVOID Context)
	{
		FImpl* Self = static_cast<FImpl*>(Context);
		if (GET_DIDEVICE_TYPE(Instance->dwDevType) != DI8DEVTYPE_DRIVING) { return DIENUM_CONTINUE; }
		if (FAILED(Self->Input->CreateDevice(Instance->guidInstance, &Self->Device, nullptr))) { return DIENUM_CONTINUE; }
		Self->Name = Instance->tszProductName;
		Self->Vendor = uint16(Instance->guidProduct.Data1 & 0xFFFF);
		return DIENUM_STOP;
	}

	void Scan()
	{
		const double Now = FPlatformTime::Seconds();
		if (Now < NextScan) { return; }
		NextScan = Now + 3.0; // руль можно подключить на ходу
		if (!Input && FAILED(DirectInput8Create(GetModuleHandleW(nullptr), DIRECTINPUT_VERSION, IID_IDirectInput8W, reinterpret_cast<void**>(&Input), nullptr))) { return; }
		if (!FSlateApplication::IsInitialized()) { return; }
		const TSharedPtr<SWindow> Window = FSlateApplication::Get().GetActiveTopLevelWindow();
		if (!Window.IsValid() || !Window->GetNativeWindow().IsValid()) { return; }
		const HWND Handle = static_cast<HWND>(Window->GetNativeWindow()->GetOSWindowHandle());

		Input->EnumDevices(DI8DEVCLASS_GAMECTRL, &FImpl::OnDevice, this, DIEDFL_ATTACHEDONLY);
		if (!Device) { return; }
		if (FAILED(Device->SetDataFormat(&c_dfDIJoystick2))) { Release(); return; }
		// FFB требует монопольного доступа.
		if (FAILED(Device->SetCooperativeLevel(Handle, DISCL_EXCLUSIVE | DISCL_FOREGROUND))) { Release(); return; }

		DIPROPDWORD Center = {};
		Center.diph.dwSize = sizeof(Center);
		Center.diph.dwHeaderSize = sizeof(DIPROPHEADER);
		Center.diph.dwHow = DIPH_DEVICE;
		Center.dwData = DIPROPAUTOCENTER_OFF;
		Device->SetProperty(DIPROP_AUTOCENTER, &Center.diph);

		DIPROPRANGE Range = {};
		Range.diph.dwSize = sizeof(Range);
		Range.diph.dwHeaderSize = sizeof(DIPROPHEADER);
		Range.diph.dwHow = DIPH_DEVICE;
		Range.lMin = -32767;
		Range.lMax = 32767;
		Device->SetProperty(DIPROP_RANGE, &Range.diph);
		Device->Acquire();

		DWORD Axes[1] = {DIJOFS_X};
		LONG Direction[1] = {1};
		DICONSTANTFORCE Constant = {0};
		DIEFFECT Desc = {};
		Desc.dwSize = sizeof(DIEFFECT);
		Desc.dwFlags = DIEFF_CARTESIAN | DIEFF_OBJECTOFFSETS;
		Desc.dwDuration = INFINITE;
		Desc.dwGain = DI_FFNOMINALMAX;
		Desc.dwTriggerButton = DIEB_NOTRIGGER;
		Desc.cAxes = 1;
		Desc.rgdwAxes = Axes;
		Desc.rglDirection = Direction;
		Desc.cbTypeSpecificParams = sizeof(Constant);
		Desc.lpvTypeSpecificParams = &Constant;
		if (FAILED(Device->CreateEffect(GUID_ConstantForce, &Desc, &Effect, nullptr))) { Effect = nullptr; }
		UE_LOG(LogApex, Display, TEXT("Wheel connected: %s (vendor %04X), force feedback: %d"), *Name, Vendor, Effect != nullptr);
	}
};

FApexWheel::FApexWheel() : Impl(MakeUnique<FImpl>()) {}
FApexWheel::~FApexWheel()
{
	Impl->Release();
	if (Impl->Input) { Impl->Input->Release(); }
}
bool FApexWheel::IsConnected() const { return Impl->Device != nullptr; }
FString FApexWheel::GetName() const { return Impl->Name; }

bool FApexWheel::Poll(FApexWheelInput& Out)
{
	if (!Impl->Device) { Impl->Scan(); }
	if (!Impl->Device) { return false; }
	DIJOYSTATE2 State = {};
	if (FAILED(Impl->Device->Poll()))
	{
		const HRESULT Acquired = Impl->Device->Acquire();
		if (Acquired == DIERR_UNPLUGGED) { Impl->Release(); return false; }
		if (FAILED(Acquired)) { return true; } // окно не в фокусе: нейтральный ввод
		if (Impl->Effect) { Impl->Effect->Start(1, 0); }
	}
	if (FAILED(Impl->Device->GetDeviceState(sizeof(State), &State))) { return true; }

	// Педали: отпущена = +32767, нажата = -32767. До первого движения некоторые базы отдают 0 — не считаем это нажатием.
	const bool bThrustmaster = Impl->Vendor == 0x044F;
	const long Gas = bThrustmaster ? State.lRz : State.lY, Brake = bThrustmaster ? State.lY : State.lRz;
	Impl->bPedalsMoved |= Gas != 0 || Brake != 0;
	auto Pedal = [&](long V) { return Impl->bPedalsMoved ? FMath::Clamp((32767 - V) / 65534.f, 0.f, 1.f) : 0.f; };
	Out.Steer = State.lX / 32767.f;
	Out.Throttle = Pedal(Gas);
	Out.Brake = Pedal(Brake);
	Out.Clutch = State.rglSlider[0] != 0 ? Pedal(State.rglSlider[0]) : 0.f;

	auto Pressed = [&](int32 Button) { return (State.rgbButtons[Button] & 0x80) && !(Impl->PrevButtons[Button] & 0x80); };
	// Подрулевые лепестки: Logitech 4/5, Thrustmaster 1/0.
	Out.bShiftUp = Pressed(bThrustmaster ? 1 : 4);
	Out.bShiftDown = Pressed(bThrustmaster ? 0 : 5);
	FMemory::Memcpy(Impl->PrevButtons, State.rgbButtons, sizeof(Impl->PrevButtons));
	return true;
}

void FApexWheel::SetForce(float Force)
{
	if (!Impl->Effect) { return; }
	const long Magnitude = long(FMath::Clamp(Force, -1.f, 1.f) * DI_FFNOMINALMAX);
	if (Impl->LastForce != MAX_int32 && FMath::Abs(Magnitude - Impl->LastForce) < 40) { return; } // не забиваем USB
	DICONSTANTFORCE Constant = {Magnitude};
	DIEFFECT Desc = {};
	Desc.dwSize = sizeof(DIEFFECT);
	Desc.cbTypeSpecificParams = sizeof(Constant);
	Desc.lpvTypeSpecificParams = &Constant;
	if (SUCCEEDED(Impl->Effect->SetParameters(&Desc, DIEP_TYPESPECIFICPARAMS | DIEP_START))) { Impl->LastForce = Magnitude; }
}

#else
struct FApexWheel::FImpl {};
FApexWheel::FApexWheel() {}
FApexWheel::~FApexWheel() {}
bool FApexWheel::Poll(FApexWheelInput&) { return false; }
void FApexWheel::SetForce(float) {}
bool FApexWheel::IsConnected() const { return false; }
FString FApexWheel::GetName() const { return FString(); }
#endif
