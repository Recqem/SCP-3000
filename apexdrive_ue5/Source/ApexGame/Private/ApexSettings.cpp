#include "ApexSettings.h"
#include "ApexCommon.h"
#include "CarRig.h"
#include "Engine/Engine.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "RHI.h"
#include "RHIGlobals.h"

#if PLATFORM_WINDOWS
#include "Windows/AllowWindowsPlatformTypes.h"
#include <dxgi1_4.h>
#include "Windows/HideWindowsPlatformTypes.h"
#endif

static const TCHAR* GSlot = TEXT("ApexDrive");

FApexVideoMemory ApexUE::QueryVideoMemory()
{
	FApexVideoMemory Out;
#if PLATFORM_WINDOWS
	// DXGI отдаёт реальный расход процесса. Адаптер с наибольшим расходом — тот, на котором рисует игра.
	static TArray<IDXGIAdapter3*> Adapters;
	static bool bInit = false;
	if (!bInit)
	{
		bInit = true;
		IDXGIFactory1* Factory = nullptr;
		if (SUCCEEDED(CreateDXGIFactory1(__uuidof(IDXGIFactory1), reinterpret_cast<void**>(&Factory))))
		{
			IDXGIAdapter1* Adapter = nullptr;
			for (UINT i = 0; Factory->EnumAdapters1(i, &Adapter) == S_OK; ++i)
			{
				IDXGIAdapter3* Adapter3 = nullptr;
				if (SUCCEEDED(Adapter->QueryInterface(__uuidof(IDXGIAdapter3), reinterpret_cast<void**>(&Adapter3)))) { Adapters.Add(Adapter3); }
				Adapter->Release();
			}
			Factory->Release();
		}
	}
	for (IDXGIAdapter3* Adapter : Adapters)
	{
		DXGI_QUERY_VIDEO_MEMORY_INFO Info = {};
		DXGI_ADAPTER_DESC Desc = {};
		if (SUCCEEDED(Adapter->QueryVideoMemoryInfo(0, DXGI_MEMORY_SEGMENT_GROUP_LOCAL, &Info)) && SUCCEEDED(Adapter->GetDesc(&Desc)))
		{
			const double Used = Info.CurrentUsage / 1048576.0;
			if (!Out.bValid || Used > Out.UsedMb)
			{
				Out.UsedMb = Used;
				Out.BudgetMb = Info.Budget / 1048576.0;
				Out.DedicatedMb = Desc.DedicatedVideoMemory / 1048576.0;
				Out.bValid = true;
			}
		}
	}
#endif
	return Out;
}

static IConsoleVariable* FindFirst(std::initializer_list<const TCHAR*> Names)
{
	for (const TCHAR* Name : Names)
	{
		if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Name)) { return Var; }
	}
	return nullptr;
}

// Имена переменных менялись между версиями плагинов, поэтому проверяем несколько. Плагины не вшиты в сборку:
// без них игра собирается и работает на TSR.
static IConsoleVariable* DlssVar() { return FindFirst({TEXT("r.NGX.DLSS.Enable")}); }
static IConsoleVariable* DlssGVar() { return FindFirst({TEXT("r.Streamline.DLSSG.Enable")}); }
static IConsoleVariable* FsrVar() { return FindFirst({TEXT("r.FidelityFX.FSR.Enabled"), TEXT("r.FidelityFX.FSR4.Enabled"), TEXT("r.FidelityFX.FSR3.Enabled")}); }
static IConsoleVariable* FsrFgVar() { return FindFirst({TEXT("r.FidelityFX.FI.Enabled")}); }
static IConsoleVariable* XessVar() { return FindFirst({TEXT("r.XeSS.Enabled")}); }
static IConsoleVariable* XessFgVar() { return FindFirst({TEXT("r.XeFG.Enabled")}); }

void UApexSettings::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);
	ResetKeys();
	DetectCaps();
#if PLATFORM_ANDROID
	const apex::Quality Default = apex::Quality::Low;
#else
	const apex::Quality Default = Caps.vramMb >= 11000 ? apex::Quality::Ultra : Caps.vramMb >= 7000 ? apex::Quality::High : apex::Quality::Medium;
#endif
	Graphics = apex::MakeProfile(Default);
	LastProfile = Default;
	Load();
	ApplyGraphics();
}

void UApexSettings::DetectCaps()
{
	Caps = apex::GpuCaps();
	Caps.hardwareRayTracing = GRHISupportsRayTracing;
	Caps.hdrDisplay = GRHISupportsHDROutput;
	Caps.dlss = DlssVar() != nullptr;
	Caps.dlssFrameGen = DlssGVar() != nullptr;
	Caps.fsr = FsrVar() != nullptr;
	Caps.fsrFrameGen = FsrFgVar() != nullptr;
	Caps.xess = XessVar() != nullptr;
	Caps.xessFrameGen = XessFgVar() != nullptr;
	const FApexVideoMemory Memory = ApexUE::QueryVideoMemory();
	Caps.vramMb = Memory.bValid ? int32(Memory.DedicatedMb) : 4096;
	UE_LOG(LogApex, Display, TEXT("GPU %s: VRAM %d MB, RT %d, HDR %d, DLSS %d/%d, FSR %d/%d, XeSS %d/%d"), *GRHIAdapterName, Caps.vramMb,
		Caps.hardwareRayTracing, Caps.hdrDisplay, Caps.dlss, Caps.dlssFrameGen, Caps.fsr, Caps.fsrFrameGen, Caps.xess, Caps.xessFrameGen);
}

void UApexSettings::SetProfile(apex::Quality Quality)
{
	apex::GraphicsSettings Next = apex::MakeProfile(Quality);
	// Вывод на экран и апскейлер — личный выбор, профиль их не трогает.
	Next.upscaler = Graphics.upscaler;
	Next.frameGeneration = Graphics.frameGeneration;
	Next.vsync = Graphics.vsync;
	Next.hdr = Graphics.hdr;
	Next.hdrNits = Graphics.hdrNits;
	Next.fpsLimit = Graphics.fpsLimit;
	Graphics = Next;
	LastProfile = Quality;
	ApplyGraphics();
}

void UApexSettings::ApplyGraphics()
{
	std::vector<std::string> Keys8;
	Graphics = apex::Validate(Graphics, Caps, &Keys8);
	Notes = Keys8;
#if PLATFORM_ANDROID
	// Мобильный рендер настраивается в Config/Android; Lumen, Nanite и трассировка там не используются.
	for (const TCHAR* Group : {TEXT("sg.ViewDistanceQuality"), TEXT("sg.ShadowQuality"), TEXT("sg.TextureQuality"), TEXT("sg.EffectsQuality"), TEXT("sg.PostProcessQuality"), TEXT("sg.FoliageQuality")})
	{
		if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(Group)) { Var->Set(FMath::Min(Graphics.effects, 3), ECVF_SetByCode); }
	}
#else
	MissingCVars.Reset();
	for (const auto& Pair : apex::ToCVars(Graphics))
	{
		const FString Name = UTF8_TO_TCHAR(Pair.first.c_str());
		if (IConsoleVariable* Var = IConsoleManager::Get().FindConsoleVariable(*Name))
		{
			Var->Set(UTF8_TO_TCHAR(Pair.second.c_str()), ECVF_SetByCode);
		}
		else
		{
			MissingCVars.Add(Name);
			UE_LOG(LogApex, Warning, TEXT("CVar not found in this engine version: %s"), *Name);
		}
	}
	ApplyUpscaler();
	if (UGameUserSettings* User = GEngine ? GEngine->GetGameUserSettings() : nullptr)
	{
		User->EnableHDRDisplayOutput(Graphics.hdr, Graphics.hdrNits);
	}
#endif
	if (GEngine) { GEngine->SetMaxFPS(Graphics.fpsLimit); }
}

void UApexSettings::ApplyUpscaler()
{
	auto Toggle = [](IConsoleVariable* Var, bool bOn) { if (Var) { Var->Set(bOn ? 1 : 0, ECVF_SetByCode); } };
	const apex::Upscaler Active = Graphics.upscaler;
	Toggle(DlssVar(), Active == apex::Upscaler::DLSS);
	Toggle(FsrVar(), Active == apex::Upscaler::FSR);
	Toggle(XessVar(), Active == apex::Upscaler::XeSS);
	Toggle(DlssGVar(), Active == apex::Upscaler::DLSS && Graphics.frameGeneration);
	Toggle(FsrFgVar(), Active == apex::Upscaler::FSR && Graphics.frameGeneration);
	Toggle(XessFgVar(), Active == apex::Upscaler::XeSS && Graphics.frameGeneration);

	const int32 Mode = int32(Graphics.upscaleMode); // Native, Quality, Balanced, Performance, UltraPerformance
	if (IConsoleVariable* Var = FindFirst({TEXT("r.FidelityFX.FSR.QualityMode"), TEXT("r.FidelityFX.FSR4.QualityMode"), TEXT("r.FidelityFX.FSR3.QualityMode")})) { Var->Set(Mode, ECVF_SetByCode); }
	if (IConsoleVariable* Var = FindFirst({TEXT("r.XeSS.Quality")}))
	{
		static const int32 XessModes[] = {6, 3, 2, 1, 0};
		Var->Set(XessModes[Mode], ECVF_SetByCode);
	}
}

void UApexSettings::ResetKeys()
{
	Keys = {
		EKeys::W, EKeys::Gamepad_RightTriggerAxis,
		EKeys::S, EKeys::Gamepad_LeftTriggerAxis,
		EKeys::A, EKeys::Gamepad_LeftX,            // ось: отрицательная половина
		EKeys::D, EKeys::Gamepad_LeftX,
		EKeys::SpaceBar, EKeys::Gamepad_FaceButton_Bottom,
		EKeys::LeftShift, EKeys::Gamepad_LeftShoulder,
		EKeys::E, EKeys::Gamepad_FaceButton_Right,
		EKeys::Q, EKeys::Gamepad_FaceButton_Left,
		EKeys::C, EKeys::Gamepad_RightShoulder,
		EKeys::B, EKeys::Gamepad_RightThumbstick,
		EKeys::R, EKeys::Gamepad_FaceButton_Top,
		EKeys::L, EKeys::Gamepad_DPad_Up,
		EKeys::P, EKeys::Gamepad_DPad_Right,
		EKeys::T, EKeys::Gamepad_DPad_Left,
		EKeys::Escape, EKeys::Gamepad_Special_Right,
		EKeys::O, EKeys::Gamepad_DPad_Down };
	check(Keys.Num() == int32(EApexAction::Count) * 2);
}

bool UApexSettings::Rebind(EApexAction Action, const FKey& Key)
{
	if (!Key.IsValid() || Key == EKeys::Escape) { return false; }
	const int32 Slot = int32(Action) * 2 + (Key.IsGamepadKey() ? 1 : 0);
	// Занятая клавиша меняется местами с прежней: действие не остаётся без кнопки.
	const int32 Other = Keys.IndexOfByKey(Key);
	if (Other != INDEX_NONE && Other != Slot) { Keys[Other] = Keys[Slot]; }
	Keys[Slot] = Key;
	Save();
	return true;
}

static_assert(int32(EApexAction::Count) == 16, "строки action.0..15 в Content/UI/Text и список в ApexCore/Ui");

void UApexSettings::Save() const
{
	UApexSave* Data = Cast<UApexSave>(UGameplayStatics::CreateSaveGameObject(UApexSave::StaticClass()));
	if (!Data) { return; }
	Data->Money = Profile.money;
	Data->Xp = Profile.xp;
	Data->Current = UTF8_TO_TCHAR(Profile.current.c_str());
	for (const auto& Pair : Profile.cars)
	{
		const apex::OwnedCar& Car = Pair.second;
		const apex::Tuning& T = Car.tuning;
		FApexSavedCar& Out = Data->Cars.AddDefaulted_GetRef();
		Out.Id = UTF8_TO_TCHAR(Pair.first.c_str());
		Out.Parts = {T.engine, T.tires, T.brakes, T.weight, T.gearbox, T.aero};
		Out.Setup = {T.finalDriveScale, T.brakeBias, T.camberGrip, T.springs, T.dampers, T.rideHeight, T.antiRollFront, T.antiRollRear};
		Out.Paint = FLinearColor(Car.color[0], Car.color[1], Car.color[2]);
		Out.Metallic = Car.metallic;
		Out.Roughness = Car.roughness;
		Out.Livery = Car.livery;
		Out.Wheels = UTF8_TO_TCHAR(Car.wheels.c_str());
	}
	const apex::GraphicsSettings& G = Graphics;
	Data->Graphics = {G.textures, G.shadows, G.reflections, G.foliage, G.viewDistance, G.effects, G.globalIllumination, G.rayTracing,
		int32(G.upscaler), int32(G.upscaleMode), G.frameGeneration, G.vsync, G.hdr, G.hdrNits, G.fpsLimit, int32(LastProfile)};
	Data->Keys = Keys;
	Data->Assists = {Assists.automatic, Assists.abs, Assists.tractionControl, Assists.autoClutch, Assists.stability};
	Data->FfbStrength = FfbStrength;
	Data->bInvertWheelForce = bInvertWheelForce;
	const apex::ui::Prefs& P = Prefs;
	Data->Sliders = {P.master, P.music, P.car, P.effects, P.uiScale, P.deadzone};
	Data->Switches = {P.english, P.mph, P.hud, P.minimap, P.performance, P.motion, P.glass, P.started};
	Data->Traffic = P.traffic;
	Data->LoadingArt = P.loadingArt;
	Data->LastRoad = UTF8_TO_TCHAR(P.lastRoad.c_str());
	Data->LastS = P.lastS;
	for (int Stars : Career.stars) { Data->CareerStars.Add(Stars); }
	if (!UGameplayStatics::SaveGameToSlot(Data, GSlot, 0)) { UE_LOG(LogApex, Error, TEXT("Failed to write save game")); }
}

bool UApexSettings::Load()
{
	if (!UGameplayStatics::DoesSaveGameExist(GSlot, 0)) { return false; }
	const UApexSave* Data = Cast<UApexSave>(UGameplayStatics::LoadGameFromSlot(GSlot, 0));
	if (!Data || Data->Version != 1) { UE_LOG(LogApex, Warning, TEXT("Save game is unreadable, defaults are used")); return false; }

	apex::Profile Loaded;
	Loaded.money = FMath::Max(0, Data->Money);
	Loaded.xp = FMath::Max(0, Data->Xp);
	for (const FApexSavedCar& Saved : Data->Cars)
	{
		const std::string Id = TCHAR_TO_UTF8(*Saved.Id);
		if (!apex::FindCar(Id)) { continue; } // машину убрали из каталога
		apex::OwnedCar Car;
		if (Saved.Parts.Num() == 6 && Saved.Setup.Num() >= 3)
		{
			apex::Tuning& T = Car.tuning;
			T.engine = Saved.Parts[0]; T.tires = Saved.Parts[1]; T.brakes = Saved.Parts[2];
			T.weight = Saved.Parts[3]; T.gearbox = Saved.Parts[4]; T.aero = Saved.Parts[5];
			T.finalDriveScale = Saved.Setup[0]; T.brakeBias = Saved.Setup[1]; T.camberGrip = Saved.Setup[2];
			if (Saved.Setup.Num() == 8) // в старых сохранениях подвески нет
			{
				T.springs = Saved.Setup[3]; T.dampers = Saved.Setup[4]; T.rideHeight = Saved.Setup[5]; T.antiRollFront = Saved.Setup[6]; T.antiRollRear = Saved.Setup[7];
			}
		}
		Car.color[0] = Saved.Paint.R; Car.color[1] = Saved.Paint.G; Car.color[2] = Saved.Paint.B;
		Car.metallic = Saved.Metallic; Car.roughness = Saved.Roughness; Car.livery = Saved.Livery;
		const std::string Set = TCHAR_TO_UTF8(*Saved.Wheels);
		if (apex::FindRig(Set)) { Car.wheels = Set; }
		Loaded.cars[Id] = Car;
	}
	const std::string Current = TCHAR_TO_UTF8(*Data->Current);
	Loaded.current = Loaded.cars.count(Current) ? Current : std::string("vulpe");
	Profile = Loaded;

	const TArray<int32>& S = Data->Graphics;
	if (S.Num() == 16)
	{
		apex::GraphicsSettings G;
		G.textures = S[0]; G.shadows = S[1]; G.reflections = S[2]; G.foliage = S[3]; G.viewDistance = S[4]; G.effects = S[5]; G.globalIllumination = S[6]; G.rayTracing = S[7];
		G.upscaler = apex::Upscaler(FMath::Clamp(S[8], 0, int32(apex::Upscaler::Count) - 1));
		G.upscaleMode = apex::UpscaleMode(FMath::Clamp(S[9], 0, int32(apex::UpscaleMode::Count) - 1));
		G.frameGeneration = S[10] != 0; G.vsync = S[11] != 0; G.hdr = S[12] != 0; G.hdrNits = S[13]; G.fpsLimit = S[14];
		LastProfile = apex::Quality(FMath::Clamp(S[15], 0, int32(apex::Quality::Count) - 1));
		Graphics = G;
	}
	for (int32 i = 0; i < FMath::Min(Data->Keys.Num(), Keys.Num()); ++i) { Keys[i] = Data->Keys[i]; } // новые действия дописываются в конец
	if (Data->Assists.Num() == 5)
	{
		Assists.automatic = Data->Assists[0];
		Assists.abs = Data->Assists[1];
		Assists.tractionControl = Data->Assists[2];
		Assists.autoClutch = Data->Assists[3];
		Assists.stability = Data->Assists[4];
	}
	FfbStrength = FMath::Clamp(Data->FfbStrength, 0.f, 1.f);
	bInvertWheelForce = Data->bInvertWheelForce;
	apex::ui::Prefs& P = Prefs;
	if (Data->Sliders.Num() == 6)
	{
		P.master = FMath::Clamp(Data->Sliders[0], 0.f, 1.f); P.music = FMath::Clamp(Data->Sliders[1], 0.f, 1.f); P.car = FMath::Clamp(Data->Sliders[2], 0.f, 1.f);
		P.effects = FMath::Clamp(Data->Sliders[3], 0.f, 1.f); P.uiScale = FMath::Clamp(Data->Sliders[4], 0.7f, 1.4f); P.deadzone = FMath::Clamp(Data->Sliders[5], 0.f, 0.5f);
	}
	if (Data->Switches.Num() == 8)
	{
		P.english = Data->Switches[0]; P.mph = Data->Switches[1]; P.hud = Data->Switches[2]; P.minimap = Data->Switches[3];
		P.performance = Data->Switches[4]; P.motion = Data->Switches[5]; P.glass = Data->Switches[6]; P.started = Data->Switches[7];
	}
	else { P.started = Profile.xp > 0; } // сохранение прошлой версии
	P.traffic = FMath::Clamp(Data->Traffic, 0, 120);
	P.loadingArt = FMath::Max(0, Data->LoadingArt);
	if (!Data->LastRoad.IsEmpty()) { P.lastRoad = TCHAR_TO_UTF8(*Data->LastRoad); P.lastS = Data->LastS; }
	Career.stars.clear();
	for (int32 Stars : Data->CareerStars) { Career.stars.push_back(FMath::Clamp(Stars, 0, 3)); }
	return true;
}
