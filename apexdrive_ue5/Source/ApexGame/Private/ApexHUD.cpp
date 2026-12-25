#include "ApexHUD.h"
#include "CarRig.h"
#include "ApexCar.h"
#include "ApexCommon.h"
#include "ApexController.h"
#include "ApexGameMode.h"
#include "ApexWorld.h"
#include "CanvasItem.h"
#include "Engine/Canvas.h"
#include "Engine/Engine.h"
#include "Engine/GameInstance.h"
#include "Engine/World.h"
#include "GameFramework/GameUserSettings.h"
#include "HAL/PlatformTime.h"
#include "Kismet/KismetSystemLibrary.h"
#include "Styling/CoreStyle.h"

static const FLinearColor GAccent(1.f, 0.28f, 0.04f);
static const FLinearColor GDim(0.62f, 0.66f, 0.72f);
static const TCHAR* GRoads[] = {TEXT("circuit"), TEXT("city"), TEXT("ring"), TEXT("touge")};
static const TCHAR* GSkillNames[] = {TEXT("Новичок"), TEXT("Любитель"), TEXT("Профи")};
static const double GSkill[] = {0.80, 0.90, 0.98};

AApexGameMode* AApexHUD::Game() const { return GetWorld()->GetAuthGameMode<AApexGameMode>(); }
UApexSettings* AApexHUD::Settings() const { return GetGameInstance()->GetSubsystem<UApexSettings>(); }

void AApexHUD::Text(const FString& Value, float X, float Y, float Size, const FLinearColor& Color, bool bCentre)
{
	const FSlateFontInfo Font = FCoreStyle::GetDefaultFontStyle("Bold", FMath::Max(6, FMath::RoundToInt(Size * Scale)));
	FCanvasTextItem Item(FVector2D(X, Y), FText::FromString(Value), Font, Color);
	Item.bCentreX = bCentre;
	Item.EnableShadow(FLinearColor(0, 0, 0, 0.75f));
	Canvas->DrawItem(Item);
}

void AApexHUD::Open(EApexPage Next) { Page = Next; Selected = 0; }

void AApexHUD::OpenPause()
{
	Open(EApexPage::Pause);
	PlayerOwner->SetPause(true);
}

void AApexHUD::Back()
{
	switch (Page)
	{
	case EApexPage::Main: break;
	case EApexPage::Pause: Open(EApexPage::None); PlayerOwner->SetPause(false); break;
	case EApexPage::Tuning: case EApexPage::Suspension: case EApexPage::Paint: Open(EApexPage::Garage); break;
	case EApexPage::Keys: Open(EApexPage::Controls); break;
	case EApexPage::Garage:
		Game()->SelectCar(Settings()->Profile.current); // осмотренная, но не купленная машина возвращается в салон
		Open(EApexPage::Main);
		break;
	default: Open(Game()->Mode == EApexMode::Menu ? EApexPage::Main : EApexPage::Pause); break;
	}
}

TArray<AApexHUD::FItem> AApexHUD::BuildPage(FString& Title)
{
	TArray<FItem> Items;
	UApexSettings* S = Settings();
	AApexGameMode* G = Game();
	auto Button = [&](const FString& Label, TFunction<void()> Do, const FString& Value = FString()) { Items.Add({Label, Value, MoveTemp(Do), nullptr}); };
	auto Slider = [&](const FString& Label, const FString& Value, TFunction<void(int32)> Do) { Items.Add({Label, Value, nullptr, MoveTemp(Do)}); };
	auto Flag = [&](const FString& Label, bool& Ref, TFunction<void()> After)
	{
		bool* Ptr = &Ref;
		Slider(Label, Ref ? TEXT("Вкл") : TEXT("Выкл"), [Ptr, After](int32) { *Ptr = !*Ptr; After(); });
	};
	auto Start = [this, G](EApexMode Mode, FApexRaceSetup Setup) { Open(EApexPage::None); G->StartMode(Mode, Setup); };

	switch (Page)
	{
	case EApexPage::Main:
		Title = TEXT("APEX DRIVE");
		Button(TEXT("Свободная езда"), [Start] { Start(EApexMode::FreeRoam, FApexRaceSetup()); });
		Button(TEXT("Гонка"), [this] { Open(EApexPage::Race); });
		Button(TEXT("Драг-рейсинг"), [Start] { Start(EApexMode::Drag, FApexRaceSetup()); });
		Button(TEXT("Дрифт"), [Start] { FApexRaceSetup R; R.Road = TEXT("touge"); Start(EApexMode::Drift, R); });
		Button(TEXT("Автосалон и гараж"), [this] { Open(EApexPage::Garage); });
		Button(TEXT("Графика"), [this] { Open(EApexPage::Graphics); });
		Button(TEXT("Управление"), [this] { Open(EApexPage::Controls); });
		Button(TEXT("Бенчмарк"), [Start] { Start(EApexMode::Benchmark, FApexRaceSetup()); });
		Button(TEXT("Выход"), [this] { UKismetSystemLibrary::QuitGame(this, PlayerOwner, EQuitPreference::Quit, false); });
		break;

	case EApexPage::Race:
		Title = TEXT("ГОНКА");
		Slider(TEXT("Трасса"), AApexWorld::RoadName(TCHAR_TO_UTF8(GRoads[RoadChoice])), [this](int32 D) { RoadChoice = (RoadChoice + D + 4) % 4; });
		Slider(TEXT("Круги"), RoadChoice == 3 ? TEXT("спринт") : FString::FromInt(Laps), [this](int32 D) { Laps = FMath::Clamp(Laps + D, 1, 20); });
		Slider(TEXT("Соперники"), FString::FromInt(Opponents), [this](int32 D) { Opponents = FMath::Clamp(Opponents + D, 0, 11); });
		Slider(TEXT("Сложность"), GSkillNames[Difficulty], [this](int32 D) { Difficulty = FMath::Clamp(Difficulty + D, 0, 2); });
		Slider(TEXT("Погода"), G->World->Rain > 0.3 ? TEXT("Дождь") : TEXT("Ясно"), [G](int32) { const bool b = G->World->Rain > 0.3; G->World->Rain = b ? 0 : 0.8; G->World->SetWeather(b ? 0 : 0.8); G->World->Wetness = b ? 0 : 1; });
		Slider(TEXT("Время"), FString::Printf(TEXT("%02d:00"), int32(G->World->Hour)), [G](int32 D) { G->World->Hour = (int32(G->World->Hour) + D + 24) % 24; });
		Button(TEXT("СТАРТ"), [this, Start] { FApexRaceSetup R; R.Road = GRoads[RoadChoice]; R.Laps = Laps; R.Opponents = Opponents; R.Skill = GSkill[Difficulty]; Start(EApexMode::Race, R); });
		break;

	case EApexPage::Garage:
	{
		const apex::CarSpec* Car = apex::FindCar(G->ShownCar);
		const bool bOwned = S->Profile.cars.count(G->ShownCar) > 0;
		Title = FString::Printf(TEXT("ГАРАЖ   %d кр.   ур. %d"), S->Profile.money, S->Profile.Level());
		Slider(TEXT("Машина"), UTF8_TO_TCHAR(Car->name.c_str()), [G, Car](int32 D)
		{
			const auto& All = apex::Catalog();
			const int32 Num = int32(All.size());
			for (int32 i = 0; i < Num; ++i) { if (All[i].id == Car->id) { G->SelectCar(All[(i + D + Num) % Num].id); break; } }
		});
		Items.Add({FString::Printf(TEXT("%.0f л.с.   %.0f Н·м   %.0f кг   %s"), Car->powerW / 735.5, Car->torqueNm, Car->mass,
			Car->drive == apex::DriveType::AWD ? TEXT("полный") : Car->drive == apex::DriveType::RWD ? TEXT("задний") : TEXT("передний")), FString(), nullptr, nullptr});
		Button(TEXT("Двери, капот, багажник"), [G] { G->Player->ToggleDoors(); });
		Button(TEXT("Камера"), [G] { G->Player->NextCamera(); });
		if (bOwned)
		{
			Button(TEXT("Тюнинг"), [this] { Open(EApexPage::Tuning); });
			Button(TEXT("Подвеска"), [this] { Open(EApexPage::Suspension); });
			Button(TEXT("Покраска и винилы"), [this] { Open(EApexPage::Paint); });
			// Диски берутся с детальных моделей; первая позиция — заводские.
			const std::string Now = S->CurrentCar().wheels;
			const apex::CarSpec* Donor = apex::FindCar(Now);
			Slider(TEXT("Диски"), Donor ? FString::Printf(TEXT("от %s"), UTF8_TO_TCHAR(Donor->name.c_str())) : FString::Printf(TEXT("заводские (смена %d кр.)"), apex::kWheelPrice), [S, G, Now](int32 D)
			{
				std::vector<std::string> Sets = {std::string()};
				for (const apex::CarRig& Rig : apex::Rigs()) { if (Rig.id != S->Profile.current) { Sets.push_back(Rig.id); } }
				const int32 Num = int32(Sets.size());
				int32 At = 0;
				for (int32 i = 0; i < Num; ++i) { if (Sets[i] == Now) { At = i; } }
				if (apex::FitWheels(S->Profile, Sets[(At + D + Num) % Num])) { G->RefreshCar(); }
			});
		}
		else
		{
			Button(TEXT("Купить"), [S, G] { if (apex::BuyCar(S->Profile, G->ShownCar)) { G->RefreshCar(); } }, FString::Printf(TEXT("%d кр.%s"), Car->price, S->Profile.money < Car->price ? TEXT("  не хватает") : TEXT("")));
		}
		break;
	}

	case EApexPage::Tuning:
	{
		Title = FString::Printf(TEXT("ТЮНИНГ   %d кр."), S->Profile.money);
		const apex::CarSpec* Car = apex::FindCar(S->Profile.current);
		apex::Tuning& T = S->CurrentCar().tuning;
		auto Part = [&](const TCHAR* Label, int apex::Tuning::*Member)
		{
			const int32 Level = T.*Member;
			Button(Label, [S, G, Member] { if (apex::Upgrade(S->Profile, Member)) { G->RefreshCar(); } },
				Level >= 3 ? FString(TEXT("максимум")) : FString::Printf(TEXT("ур. %d, следующий %d кр."), Level, apex::UpgradePrice(*Car, Level + 1)));
		};
		Part(TEXT("Двигатель"), &apex::Tuning::engine);
		Part(TEXT("Шины"), &apex::Tuning::tires);
		Part(TEXT("Тормоза"), &apex::Tuning::brakes);
		Part(TEXT("Облегчение"), &apex::Tuning::weight);
		Part(TEXT("Коробка"), &apex::Tuning::gearbox);
		Part(TEXT("Аэродинамика"), &apex::Tuning::aero);
		Slider(TEXT("Главная передача"), FString::Printf(TEXT("%.2f"), T.finalDriveScale), [S, G](int32 D) { double& V = S->CurrentCar().tuning.finalDriveScale; V = FMath::Clamp(V + D * 0.02, 0.8, 1.2); G->RefreshCar(); });
		Slider(TEXT("Тормозной баланс (перед)"), FString::Printf(TEXT("%.0f%%"), T.brakeBias * 100), [S, G](int32 D) { double& V = S->CurrentCar().tuning.brakeBias; V = FMath::Clamp(V + D * 0.01, 0.4, 0.8); G->RefreshCar(); });
		Slider(TEXT("Баланс сцепления"), FString::Printf(TEXT("%+.0f%%"), T.camberGrip * 100), [S, G](int32 D) { double& V = S->CurrentCar().tuning.camberGrip; V = FMath::Clamp(V + D * 0.01, -0.03, 0.03); G->RefreshCar(); });
		break;
	}

	case EApexPage::Suspension:
	{
		Title = TEXT("ПОДВЕСКА");
		const apex::Tuning& T = S->CurrentCar().tuning;
		auto Percent = [&](const TCHAR* Label, double apex::Tuning::*Member, double Low, double High)
		{
			Slider(Label, FString::Printf(TEXT("%.0f%%"), T.*Member * 100), [S, G, Member, Low, High](int32 D) { double& V = S->CurrentCar().tuning.*Member; V = FMath::Clamp(V + D * 0.05, Low, High); G->RefreshCar(); });
		};
		Percent(TEXT("Пружины"), &apex::Tuning::springs, 0.7, 1.6);
		Percent(TEXT("Амортизаторы"), &apex::Tuning::dampers, 0.6, 1.6);
		Percent(TEXT("Стабилизатор спереди"), &apex::Tuning::antiRollFront, 0.4, 1.8);
		Percent(TEXT("Стабилизатор сзади"), &apex::Tuning::antiRollRear, 0.4, 1.8);
		Slider(TEXT("Клиренс"), FString::Printf(TEXT("%+.0f мм"), T.rideHeight * 1000), [S, G](int32 D) { double& V = S->CurrentCar().tuning.rideHeight; V = FMath::Clamp(V + D * 0.005, -0.04, 0.03); G->RefreshCar(); });
		break;
	}

	case EApexPage::Paint:
	{
		Title = TEXT("ПОКРАСКА");
		apex::OwnedCar& Car = S->CurrentCar();
		auto Refresh = [S, G] { G->Player->ApplyPaint(S->CurrentCar()); S->Save(); };
		static const TCHAR* Names[] = {TEXT("Красный"), TEXT("Зелёный"), TEXT("Синий")};
		for (int32 i = 0; i < 3; ++i)
		{
			Slider(Names[i], FString::Printf(TEXT("%.0f%%"), Car.color[i] * 100), [S, i, Refresh](int32 D) { float& V = S->CurrentCar().color[i]; V = FMath::Clamp(V + D * 0.05f, 0.f, 1.f); Refresh(); });
		}
		Slider(TEXT("Металлик"), FString::Printf(TEXT("%.0f%%"), Car.metallic * 100), [S, Refresh](int32 D) { float& V = S->CurrentCar().metallic; V = FMath::Clamp(V + D * 0.1f, 0.f, 1.f); Refresh(); });
		Slider(TEXT("Матовость"), FString::Printf(TEXT("%.0f%%"), Car.roughness * 100), [S, Refresh](int32 D) { float& V = S->CurrentCar().roughness; V = FMath::Clamp(V + D * 0.05f, 0.05f, 0.9f); Refresh(); });
		static const TCHAR* Liveries[] = {TEXT("Нет"), TEXT("Полосы"), TEXT("Диагональ"), TEXT("Двухцветная")};
		Slider(TEXT("Винил"), Liveries[FMath::Clamp(Car.livery, 0, 3)], [S, Refresh](int32 D) { int& V = S->CurrentCar().livery; V = (V + D + 4) % 4; Refresh(); });
		break;
	}

	case EApexPage::Graphics:
	{
		Title = TEXT("ГРАФИКА");
		apex::GraphicsSettings& Q = S->Graphics;
		auto Done = [S] { S->ApplyGraphics(); S->Save(); };
		Slider(TEXT("Профиль"), UTF8_TO_TCHAR(apex::QualityName(S->LastProfile)), [S](int32 D) { S->SetProfile(apex::Quality((int32(S->LastProfile) + D + 7) % 7)); S->Save(); });
		static const TCHAR* Levels[] = {TEXT("Очень низко"), TEXT("Низко"), TEXT("Средне"), TEXT("Высоко"), TEXT("Ультра"), TEXT("Экстрим")};
		auto Level = [&](const TCHAR* Label, int& Ref) { int* Ptr = &Ref; Slider(Label, Levels[FMath::Clamp(Ref, 0, 5)], [Ptr, Done](int32 D) { *Ptr = FMath::Clamp(*Ptr + D, 0, 5); Done(); }); };
		Level(TEXT("Текстуры"), Q.textures);
		Level(TEXT("Тени"), Q.shadows);
		Level(TEXT("Отражения"), Q.reflections);
		Level(TEXT("Глобальное освещение"), Q.globalIllumination);
		Level(TEXT("Растительность"), Q.foliage);
		Level(TEXT("Дальность прорисовки"), Q.viewDistance);
		Level(TEXT("Эффекты"), Q.effects);
		static const TCHAR* Rays[] = {TEXT("Выкл"), TEXT("Отражения и GI"), TEXT("+ тени"), TEXT("Максимум")};
		Slider(TEXT("Трассировка лучей"), Rays[Q.rayTracing], [S, Done](int32 D) { S->Graphics.rayTracing = FMath::Clamp(S->Graphics.rayTracing + D, 0, 3); Done(); });
		static const TCHAR* Upscalers[] = {TEXT("TSR"), TEXT("NVIDIA DLSS"), TEXT("AMD FSR"), TEXT("Intel XeSS")};
		Slider(TEXT("Апскейлер"), Upscalers[int32(Q.upscaler)], [S, Done](int32 D)
		{
			const bool Have[] = {true, S->Caps.dlss, S->Caps.fsr, S->Caps.xess};
			int32 Next = int32(S->Graphics.upscaler);
			do { Next = (Next + D + 4) % 4; } while (!Have[Next]); // показываем только установленные
			S->Graphics.upscaler = apex::Upscaler(Next);
			Done();
		});
		static const TCHAR* Modes[] = {TEXT("Нативное"), TEXT("Качество"), TEXT("Баланс"), TEXT("Производительность"), TEXT("Макс. производительность")};
		Slider(TEXT("Режим масштабирования"), Modes[int32(Q.upscaleMode)], [S, Done](int32 D) { S->Graphics.upscaleMode = apex::UpscaleMode(FMath::Clamp(int32(S->Graphics.upscaleMode) + D, 0, 4)); Done(); });
		Flag(TEXT("Генерация кадров"), Q.frameGeneration, Done);
		Flag(TEXT("HDR"), Q.hdr, Done);
		Slider(TEXT("Яркость HDR"), FString::Printf(TEXT("%d нит"), Q.hdrNits), [S, Done](int32 D) { S->Graphics.hdrNits += D * 100; Done(); });
		Flag(TEXT("Вертикальная синхронизация"), Q.vsync, Done);
		static const int32 Limits[] = {0, 30, 60, 90, 120, 144, 165, 240};
		int32 Index = 0;
		for (int32 i = 0; i < 8; ++i) { if (Limits[i] == Q.fpsLimit) { Index = i; } }
		Slider(TEXT("Лимит FPS"), Q.fpsLimit ? FString::FromInt(Q.fpsLimit) : FString(TEXT("без ограничений")), [S, Done, Index](int32 D) { S->Graphics.fpsLimit = Limits[(Index + D + 8) % 8]; Done(); });
		if (UGameUserSettings* User = GEngine->GetGameUserSettings())
		{
			static TArray<FIntPoint> Sizes;
			if (!Sizes.Num()) UKismetSystemLibrary::GetSupportedFullscreenResolutions(Sizes); // включая 21:9 и 32:9, если их даёт монитор
			const FIntPoint Now = User->GetScreenResolution();
			Slider(TEXT("Разрешение"), FString::Printf(TEXT("%d x %d"), Now.X, Now.Y), [User, Now](int32 D)
			{
				if (!Sizes.Num()) { return; }
				const int32 At = FMath::Max(0, Sizes.IndexOfByKey(Now));
				User->SetScreenResolution(Sizes[(At + D + Sizes.Num()) % Sizes.Num()]);
				User->ApplyResolutionSettings(false);
				User->SaveSettings();
			});
			const EWindowMode::Type Window = User->GetFullscreenMode();
			Slider(TEXT("Экран"), Window == EWindowMode::Fullscreen ? TEXT("Полный") : Window == EWindowMode::WindowedFullscreen ? TEXT("Без рамки") : TEXT("Окно"), [User, Window](int32 D)
			{
				User->SetFullscreenMode(EWindowMode::Type((int32(Window) + D + 3) % 3));
				User->ApplyResolutionSettings(false);
				User->SaveSettings();
			});
		}
		Flag(TEXT("Монитор производительности"), bShowPerformance, [] {});
		break;
	}

	case EApexPage::Controls:
	{
		Title = TEXT("УПРАВЛЕНИЕ");
		auto Done = [S, G] { G->Player->Sim.assists = S->Assists; S->Save(); };
		const AApexController* Controller = Cast<AApexController>(PlayerOwner);
		Items.Add({Controller && Controller->Wheel.IsConnected() ? FString::Printf(TEXT("Руль: %s"), *Controller->Wheel.GetName()) : FString(TEXT("Руль: не подключён")), FString(), nullptr, nullptr});
		Button(TEXT("Назначение клавиш"), [this] { Open(EApexPage::Keys); });
		Slider(TEXT("Коробка"), S->Assists.automatic ? TEXT("Автомат") : TEXT("Ручная"), [S, Done](int32) { S->Assists.automatic = !S->Assists.automatic; Done(); });
		Slider(TEXT("Сцепление"), S->Assists.autoClutch ? TEXT("Автоматическое") : TEXT("Педаль"), [S, Done](int32) { S->Assists.autoClutch = !S->Assists.autoClutch; Done(); });
		Flag(TEXT("ABS"), S->Assists.abs, Done);
		Flag(TEXT("Антипробуксовка"), S->Assists.tractionControl, Done);
		Flag(TEXT("Стабилизация"), S->Assists.stability, Done);
		Slider(TEXT("Сила отдачи руля"), FString::Printf(TEXT("%.0f%%"), S->FfbStrength * 100), [S, Done](int32 D) { S->FfbStrength = FMath::Clamp(S->FfbStrength + D * 0.1f, 0.f, 1.f); Done(); });
		Flag(TEXT("Инвертировать отдачу"), S->bInvertWheelForce, Done);
		break;
	}

	case EApexPage::Keys:
		Title = TEXT("КЛАВИШИ");
		for (int32 i = 0; i < int32(EApexAction::Count); ++i)
		{
			const EApexAction Action = EApexAction(i);
			Button(UApexSettings::ActionName(Action), [this, Action] { if (AApexController* C = Cast<AApexController>(PlayerOwner)) { C->BeginRebind(Action); } },
				S->GetKey(Action, false).GetDisplayName().ToString() + TEXT("  /  ") + S->GetKey(Action, true).GetDisplayName().ToString());
		}
		Button(TEXT("Сбросить"), [S] { S->ResetKeys(); S->Save(); });
		break;

	case EApexPage::Pause:
		Title = TEXT("ПАУЗА");
		Button(TEXT("Продолжить"), [this] { Back(); });
		Button(TEXT("Заново"), [this, G] { Back(); G->Restart(); });
		Button(TEXT("Графика"), [this] { Open(EApexPage::Graphics); });
		Button(TEXT("Управление"), [this] { Open(EApexPage::Controls); });
		Button(TEXT("В главное меню"), [this, G] { PlayerOwner->SetPause(false); G->StartMode(EApexMode::Menu); Open(EApexPage::Main); });
		break;
	default: break;
	}
	if (Page != EApexPage::Main && Page != EApexPage::Pause) { Button(TEXT("Назад"), [this] { Back(); }); }
	return Items;
}

void AApexHUD::HandleInput(AApexController& Input)
{
	if (!Game() || !Game()->World) { return; }
	auto Any = [&](std::initializer_list<FKey> Keys) { for (const FKey& K : Keys) { if (Input.WasInputKeyJustPressed(K)) { return true; } } return false; };
	FString Title;
	const TArray<FItem> Items = BuildPage(Title);
	if (!Items.Num()) { return; }
	Selected = FMath::Clamp(Selected, 0, Items.Num() - 1);
	if (Any({EKeys::Escape, EKeys::Gamepad_FaceButton_Right})) { Back(); return; }
	const int32 Move = (Any({EKeys::Down, EKeys::S, EKeys::Gamepad_DPad_Down}) ? 1 : 0) - (Any({EKeys::Up, EKeys::W, EKeys::Gamepad_DPad_Up}) ? 1 : 0);
	Selected = (Selected + Move + Items.Num()) % Items.Num();
	int32 Change = (Any({EKeys::Right, EKeys::D, EKeys::Gamepad_DPad_Right}) ? 1 : 0) - (Any({EKeys::Left, EKeys::A, EKeys::Gamepad_DPad_Left}) ? 1 : 0);
	bool bActivate = Any({EKeys::Enter, EKeys::Gamepad_FaceButton_Bottom});

	float X = 0, Y = 0;
	bool bPointer = Input.GetMousePosition(X, Y);
	bool bClick = Input.WasInputKeyJustPressed(EKeys::LeftMouseButton);
#if PLATFORM_ANDROID
	bool bTouch = false;
	Input.GetInputTouchState(ETouchIndex::Touch1, X, Y, bTouch);
	bPointer = bTouch;
	bClick = Input.WasInputKeyJustPressed(EKeys::TouchKeys[0]);
#endif
	if (bPointer && bClick)
	{
		for (int32 i = 0; i < Rects.Num() && i < Items.Num(); ++i)
		{
			if (!Rects[i].IsInside(FVector2D(X, Y))) { continue; }
			Selected = i;
			bActivate = Items[i].Activate != nullptr;
			Change = X > Rects[i].GetCenter().X ? 1 : -1; // левая половина строки — меньше, правая — больше
		}
	}
	const FItem Item = Items[Selected]; // копия: действие может перестроить страницу
	if (Item.Change && (Change || bActivate)) { Item.Change(Change ? Change : 1); }
	else if (Item.Activate && bActivate) { Item.Activate(); }
}

void AApexHUD::DrawMenu()
{
	FString Title;
	const TArray<FItem> Items = BuildPage(Title);
	const float W = 760 * Scale, X = 70 * Scale;
	const float Row = FMath::Min(46 * Scale, (Canvas->SizeY - 190 * Scale) / FMath::Max(1, Items.Num()));
	float Y = 130 * Scale;
	DrawRect(FLinearColor(0.01f, 0.012f, 0.018f, 0.72f), 0, 0, W + X * 1.6f, Canvas->SizeY);
	Text(Title, X, 52 * Scale, 30, GAccent);
	Rects.Reset();
	for (int32 i = 0; i < Items.Num(); ++i)
	{
		const bool bActive = i == Selected;
		if (bActive) { DrawRect(FLinearColor(1.f, 0.28f, 0.04f, 0.28f), X - 14 * Scale, Y, W, Row - 4 * Scale); }
		const float Size = FMath::Min(17.f, Row / Scale * 0.42f);
		Text(Items[i].Label, X, Y + Row * 0.14f, Size, Items[i].Activate || Items[i].Change ? FLinearColor::White : GDim);
		const FString Value = Items[i].Change ? FString::Printf(TEXT("<  %s  >"), *Items[i].Value) : Items[i].Value;
		if (!Value.IsEmpty()) { Text(Value, X + W * 0.72f, Y + Row * 0.14f, Size, bActive ? GAccent : GDim, true); }
		Rects.Add(FBox2D(FVector2D(X - 14 * Scale, Y), FVector2D(X - 14 * Scale + W, Y + Row - 4 * Scale)));
		Y += Row;
	}
	const AApexController* Controller = Cast<AApexController>(PlayerOwner);
	if (Controller && Controller->IsRebinding()) { Text(TEXT("Нажмите клавишу или кнопку геймпада. Escape — отмена"), Canvas->SizeX * 0.5f, Canvas->SizeY * 0.5f, 24, GAccent, true); }
	if (Page == EApexPage::Graphics)
	{
		float NoteY = 130 * Scale;
		for (const FString& Note : Settings()->Notes) { Text(Note, X + W + 60 * Scale, NoteY, 14, FLinearColor(1.f, 0.8f, 0.3f)); NoteY += 28 * Scale; }
	}
}

void AApexHUD::DrawMinimap(float X, float Y, float Size)
{
	AApexGameMode* G = Game();
	DrawRect(FLinearColor(0, 0, 0, 0.45f), X, Y, Size, Size);
	const FVector P = G->Player->GetActorLocation() * 0.01;
	const float Yaw = FMath::DegreesToRadians(float(G->Player->GetActorRotation().Yaw));
	const float Range = 320.f, Half = Size * 0.5f;
	auto Project = [&](double Wx, double Wy, FVector2D& Out)
	{
		const float Dx = float(Wx - P.X), Dy = float(Wy - P.Y);
		const float Fwd = Dx * FMath::Cos(Yaw) + Dy * FMath::Sin(Yaw), Right = -Dx * FMath::Sin(Yaw) + Dy * FMath::Cos(Yaw);
		Out = FVector2D(X + Half + Right / Range * Half, Y + Half - Fwd / Range * Half);
		return FMath::Abs(Fwd) < Range && FMath::Abs(Right) < Range;
	};
	for (int32 r = 0; r < int32(G->World->Net.Roads().size()); ++r)
	{
		const apex::Road& Road = G->World->Net.Roads()[r];
		const int32 Num = int32(Road.samples.size());
		for (int32 i = 0; i + 8 < Num; i += 8)
		{
			FVector2D A, B;
			if (Project(Road.samples[i].x, Road.samples[i].y, A) && Project(Road.samples[i + 8].x, Road.samples[i + 8].y, B))
			{
				DrawLine(A.X, A.Y, B.X, B.Y, r == G->RaceRoad ? GAccent : FLinearColor(0.7f, 0.7f, 0.75f), 2.5f * Scale);
			}
		}
	}
	FVector2D Dot;
	for (const AApexCar* Rival : G->Rivals)
	{
		if (Project(Rival->GetActorLocation().X * 0.01, Rival->GetActorLocation().Y * 0.01, Dot)) { DrawRect(FLinearColor(0.2f, 0.6f, 1.f), Dot.X - 3 * Scale, Dot.Y - 3 * Scale, 6 * Scale, 6 * Scale); }
	}
	DrawRect(FLinearColor::White, X + Half - 4 * Scale, Y + Half - 4 * Scale, 8 * Scale, 8 * Scale);
}

void AApexHUD::DrawRace()
{
	AApexGameMode* G = Game();
	const AApexCar* Car = G->Player;
	const float W = Canvas->SizeX, H = Canvas->SizeY;
	// На ультрашироких приборы остаются в пределах центральных 16:9, в поле зрения.
	const float Margin = FMath::Max(0.f, (W - H * 16.f / 9.f) * 0.5f) * 0.7f + 50 * Scale;

	const float Right = W - Margin, Rpm = float(Car->Sim.Rpm()), Red = float(Car->Sim.car.redlineRpm);
	Text(FString::Printf(TEXT("%d"), FMath::RoundToInt(float(FMath::Abs(Car->SpeedMs()) * 3.6))), Right - 150 * Scale, H - 175 * Scale, 58, FLinearColor::White, true);
	Text(TEXT("км/ч"), Right - 150 * Scale, H - 88 * Scale, 14, GDim, true);
	Text(Car->Sim.gear < 0 ? FString(TEXT("R")) : Car->Sim.gear == 0 ? FString(TEXT("N")) : FString::FromInt(Car->Sim.gear), Right - 300 * Scale, H - 160 * Scale, 44, Rpm > Red * 0.94f ? FLinearColor::Red : GAccent, true);
	const float BarW = 330 * Scale;
	DrawRect(FLinearColor(0, 0, 0, 0.5f), Right - BarW, H - 55 * Scale, BarW, 12 * Scale);
	DrawRect(Rpm > Red * 0.94f ? FLinearColor::Red : FLinearColor::White, Right - BarW, H - 55 * Scale, BarW * FMath::Clamp(Rpm / Red, 0.f, 1.f), 12 * Scale);
	if (Car->Sim.stalled) { Text(TEXT("ДВИГАТЕЛЬ ЗАГЛОХ — выжмите сцепление"), W * 0.5f, H * 0.62f, 20, FLinearColor::Red, true); }
	if (Car->Damage.total > 0.02) { Text(FString::Printf(TEXT("Повреждения %.0f%%"), Car->Damage.total * 100), Right - 150 * Scale, H - 215 * Scale, 14, FLinearColor(1.f, 0.6f, 0.2f), true); }
	DrawMinimap(Margin, H - 260 * Scale, 210 * Scale);

	if (G->Mode == EApexMode::Race)
	{
		const int32 Mine = G->Rivals.Num();
		const auto& Me = G->Race.racers[Mine];
		Text(FString::Printf(TEXT("%d / %d"), G->Race.Position(Mine), Mine + 1), Margin, 40 * Scale, 36);
		Text(FString::Printf(TEXT("Круг %d / %d"), FMath::Min(Me.laps + 1, G->Race.laps), G->Race.laps), Margin, 100 * Scale, 18, GDim);
		Text(FString::Printf(TEXT("%.2f"), G->Race.clock), W * 0.5f, 36 * Scale, 26, FLinearColor::White, true);
		if (Me.best > 0) { Text(FString::Printf(TEXT("Лучший круг %.2f"), Me.best), Margin, 130 * Scale, 16, GDim); }
		if (Me.wrongWay) { Text(TEXT("НЕПРАВИЛЬНОЕ НАПРАВЛЕНИЕ"), W * 0.5f, H * 0.28f, 28, FLinearColor::Red, true); }
		if (G->Race.state == apex::RaceState::Countdown) { Text(FString::FromInt(FMath::CeilToInt(float(G->Race.countdown))), W * 0.5f, H * 0.3f, 90, GAccent, true); }
	}
	else if (G->Mode == EApexMode::Drag)
	{
		const bool bStaged = G->DragRun.state == apex::DragTimer::State::Staged;
		Text(bStaged ? TEXT("ЖДИТЕ ЗЕЛЁНЫЙ") : *FString::Printf(TEXT("%.3f"), G->DragRun.t402 > 0 ? G->DragRun.t402 : G->DragRun.clock), W * 0.5f, 50 * Scale, 34, bStaged ? FLinearColor::Red : FLinearColor::Green, true);
	}
	else if (G->Mode == EApexMode::Drift)
	{
		Text(FString::Printf(TEXT("%.0f"), G->Drift.total), W * 0.5f, 40 * Scale, 34, FLinearColor::White, true);
		if (G->Drift.current > 0) { Text(FString::Printf(TEXT("+%.0f  x%.1f   %.0f°"), G->Drift.current, G->Drift.multiplier, FMath::RadiansToDegrees(FMath::Abs(Car->DriftAngle()))), W * 0.5f, 100 * Scale, 24, GAccent, true); }
	}
}

void AApexHUD::DrawPerformance()
{
	const AApexGameMode* G = Game();
	const double Now = FPlatformTime::Seconds();
	if (Now - MemoryStamp > 0.5) { MemoryStamp = Now; Memory = ApexUE::QueryVideoMemory(); }
	std::vector<double> Recent(G->FrameHistory.GetData(), G->FrameHistory.GetData() + G->FrameHistory.Num());
	const apex::BenchResult R = apex::Summarize(Recent);
	const float X = Canvas->SizeX - 330 * Scale, Y = 24 * Scale, W = 300 * Scale;
	DrawRect(FLinearColor(0, 0, 0, 0.55f), X - 12 * Scale, Y - 8 * Scale, W + 24 * Scale, 196 * Scale);
	Text(FString::Printf(TEXT("%.0f FPS   1%% low %.0f"), R.avgFps, R.low1), X, Y, 16, FLinearColor::Green);
	Text(FString::Printf(TEXT("Кадр %.2f мс   GPU %.2f мс"), G->FrameMs, G->GpuMs), X, Y + 28 * Scale, 12);
	Text(FString::Printf(TEXT("Игра %.2f мс   Рендер %.2f мс"), G->GameMs, G->RenderMs), X, Y + 50 * Scale, 12);
	Text(Memory.bValid ? FString::Printf(TEXT("VRAM %.0f / %.0f МБ"), Memory.UsedMb, Memory.BudgetMb) : FString(TEXT("VRAM: нет данных")), X, Y + 72 * Scale, 12, Memory.bValid && Memory.UsedMb > Memory.BudgetMb * 0.95 ? FLinearColor::Red : FLinearColor::White);
	const float Base = Y + 180 * Scale, Height = 80 * Scale, Step = W / 240;
	for (int32 i = 0; i < G->FrameHistory.Num(); ++i)
	{
		const float Ms = G->FrameHistory[i], Bar = FMath::Min(Ms / 40.f, 1.f) * Height;
		DrawRect(Ms < 17 ? FLinearColor::Green : Ms < 34 ? FLinearColor::Yellow : FLinearColor::Red, X + i * Step, Base - Bar, FMath::Max(1.f, Step), Bar);
	}
}

void AApexHUD::DrawHUD()
{
	Super::DrawHUD();
	if (!Canvas) { return; }
	Scale = Canvas->SizeY / 1080.f;
	AApexGameMode* G = Game();
	if (!G || !G->Player || !G->World) { Text(TEXT("Загрузка мира..."), Canvas->SizeX * 0.5f, Canvas->SizeY * 0.5f, 28, FLinearColor::White, true); return; }
	if (G->Mode != EApexMode::Menu && Page == EApexPage::Main) { Page = EApexPage::None; }
	if (G->Mode == EApexMode::Menu && Page == EApexPage::None) { Open(EApexPage::Main); }

	const AApexController* Controller = Cast<AApexController>(PlayerOwner);
	if (Controller && Controller->bPhoto)
	{
		Text(FString::Printf(TEXT("ФОТОРЕЖИМ   WASD/QE полёт, ПКМ обзор, колесо FOV, стрелки диафрагма, R/F фокус, Enter снимок 4K, T Path Tracing: %s"),
			!Settings()->Caps.hardwareRayTracing ? TEXT("не поддерживается") : Controller->bPathTracing ? TEXT("вкл") : TEXT("выкл")), 40 * Scale, Canvas->SizeY - 50 * Scale, 13, GDim);
		return;
	}
	if (G->IsReplay()) { Text(FString::Printf(TEXT("ПОВТОР  %.1f / %.1f с"), G->ReplayTime - G->Player->Recording.Start(), G->Player->Recording.End() - G->Player->Recording.Start()), 60 * Scale, 40 * Scale, 24, GAccent); }
	else if (Page == EApexPage::None) { DrawRace(); }
	if (Page != EApexPage::None) { DrawMenu(); }
	if (!G->Banner.IsEmpty()) { Text(G->Banner, Canvas->SizeX * 0.5f, Canvas->SizeY * 0.2f, 26, GAccent, true); }
	if (bShowPerformance) { DrawPerformance(); }
}
