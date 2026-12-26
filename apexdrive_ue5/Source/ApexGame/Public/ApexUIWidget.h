#pragma once
#include "CommonUserWidget.h"
#include "Components/SynthComponent.h"
#include "CoreMinimal.h"
#include "HAL/CriticalSection.h"
#include "UiAudio.h"
#include "UiDraw.h"
#include <map>
#include <memory>
#include "ApexUIWidget.generated.h"

class UBackgroundBlur;
class UCanvasPanel;
class UTexture2D;
struct FApexFonts;
struct FSlateFontInfo;

// Полноэкранный виджет: выводит список рисования из ApexCore через Slate. Экраны и логика — в ApexCore/Ui, здесь только вывод.
UCLASS()
class APEXGAME_API UApexUIWidget : public UCommonUserWidget
{
	GENERATED_BODY()
public:
	bool LoadContent();              // шрифты и картинки; false — нет файлов, тогда шрифт движка
	void Show(const apex::ui::DrawList& Next); // кадр готов
	float Measure(apex::ui::Font Font, float Size, const std::string& Text);
	bool HasPicture(const std::string& Name) const { return Files.Contains(FString(UTF8_TO_TCHAR(Name.c_str()))); }
	static FString ContentDir();

protected:
	virtual TSharedRef<SWidget> RebuildWidget() override;
	virtual int32 NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const override;

private:
	FSlateFontInfo MakeFont(apex::ui::Font Font, float Points) const;
	UTexture2D* Picture(const std::string& Name); // грузит не больше одной картинки за кадр

	UPROPERTY() TObjectPtr<UCanvasPanel> Root;
	UPROPERTY() TArray<TObjectPtr<UBackgroundBlur>> Glass; // матовое стекло под панелями
	UPROPERTY() TMap<FString, TObjectPtr<UTexture2D>> Pictures;
	UPROPERTY() TObjectPtr<UTexture2D> White;
	TMap<FString, FString> Files;                    // "car/m5f90" -> путь
	std::shared_ptr<FApexFonts> Fonts;
	std::map<std::string, float> Widths[3];          // ширина строк при кегле 100
	apex::ui::DrawList List;
	bool bLoadedThisFrame = false;
};

// Звуки кнопок и музыка меню: синтез в ядре (UiAudio).
UCLASS()
class APEXGAME_API UApexUIAudio : public USynthComponent
{
	GENERATED_BODY()
public:
	void Hit(apex::UiSound Sound);
	void SetMix(float Effects, float Music, bool bMusic);
protected:
	virtual bool Init(int32& SampleRate) override;
	virtual int32 OnGenerateAudio(float* OutAudio, int32 NumSamples) override;
private:
	FCriticalSection Lock;
	apex::UiSynth Mixer;
};
