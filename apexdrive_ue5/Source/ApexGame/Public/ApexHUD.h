#pragma once
#include "CoreMinimal.h"
#include "GameFramework/HUD.h"
#include "Ui.h"
#include <memory>
#include "ApexHUD.generated.h"

class AApexController;
class ACameraActor;
class UPointLightComponent;
class UApexUIAudio;
class UApexUIWidget;
class FApexBridge;

// Связывает интерфейс из ApexCore (apex::ui::Ui) с игрой: собирает ввод и данные, выполняет действия, ведёт камеру сцены.
UCLASS()
class APEXGAME_API AApexHUD : public AHUD
{
	GENERATED_BODY()
public:
	void Frame(AApexController& Controller); // раз в кадр из контроллера, работает и на паузе
	bool Playing() const;                    // ввод идёт в машину
	bool HasContent() const { return bContent; }
	void OpenPause();
	void Launch(const apex::EventSetup& Setup);
	void Say(const char* Key, apex::UiSound Sound = apex::UiSound::None);
	void Leave(apex::ui::StageKind Stage, apex::ui::Screen To, const char* Key, const std::string& Extra = "");
	void Hit(apex::UiSound Sound);
	void UpdateMix();
	bool HasPicture(const std::string& Name) const;

private:
	void Prepare(AApexController& Controller);
	void ReadInput(AApexController& Controller, float DeltaSeconds, apex::ui::Input& Out);
	void Aim(AApexController& Controller, bool bStage);

	UPROPERTY() TObjectPtr<UApexUIWidget> Widget;
	UPROPERTY() TObjectPtr<UApexUIAudio> Sounds;
	UPROPERTY() TObjectPtr<ACameraActor> StageCamera;
	UPROPERTY() TObjectPtr<UPointLightComponent> Dome; // плафон салона
	std::shared_ptr<FApexBridge> Bridge;
	bool bContent = false, bStageView = false, bMenuPause = false, bMusic = false;
	double Stamp = 0;
	apex::ui::P2 Mouse;
	bool bMouseDown = false;
	int32 HeldX = 0, HeldY = 0;
	float RepeatX = 0, RepeatY = 0;
	float LampLevel = -1;
};
