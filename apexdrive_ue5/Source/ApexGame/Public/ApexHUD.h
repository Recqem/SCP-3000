#pragma once
#include "CoreMinimal.h"
#include "ApexSettings.h"
#include "GameFramework/HUD.h"
#include "ApexHUD.generated.h"

class AApexController;
class AApexGameMode;

enum class EApexPage : uint8 { None, Main, Race, Garage, Tuning, Suspension, Paint, Graphics, Controls, Keys, Pause };

// Приборы и все меню рисуются кодом: ассеты UMG не нужны.
UCLASS()
class APEXGAME_API AApexHUD : public AHUD
{
	GENERATED_BODY()
public:
	virtual void DrawHUD() override;
	bool IsMenuOpen() const { return Page != EApexPage::None; }
	void OpenPause();
	void HandleInput(AApexController& Input);

private:
	struct FItem
	{
		FString Label, Value;
		TFunction<void()> Activate;
		TFunction<void(int32)> Change; // -1 / +1
	};
	void Open(EApexPage Next);
	void Back();
	TArray<FItem> BuildPage(FString& Title);
	void DrawMenu();
	void DrawRace();
	void DrawPerformance();
	void DrawMinimap(float X, float Y, float Size);
	void Text(const FString& Value, float X, float Y, float Size, const FLinearColor& Color = FLinearColor::White, bool bCentre = false);
	AApexGameMode* Game() const;
	UApexSettings* Settings() const;

	EApexPage Page = EApexPage::Main;
	int32 Selected = 0;
	bool bShowPerformance = true;
	float Scale = 1;
	TArray<FBox2D> Rects;
	int32 RoadChoice = 0, Laps = 3, Opponents = 5, Difficulty = 1;
	FApexVideoMemory Memory;
	double MemoryStamp = 0;
};
