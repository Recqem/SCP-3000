#include "ApexUIWidget.h"
#include "ApexCommon.h"
#include "Blueprint/WidgetLayoutLibrary.h"
#include "Blueprint/WidgetTree.h"
#include "Components/BackgroundBlur.h"
#include "Components/CanvasPanel.h"
#include "Components/CanvasPanelSlot.h"
#include "Engine/Texture2D.h"
#include "Fonts/CompositeFont.h"
#include "Fonts/FontMeasure.h"
#include "Fonts/SlateFontInfo.h"
#include "Framework/Application/SlateApplication.h"
#include "HAL/FileManager.h"
#include "HAL/IConsoleManager.h"
#include "ImageUtils.h"
#include "Misc/Paths.h"
#include "Misc/ScopeLock.h"
#include "Rendering/DrawElements.h"
#include "Rendering/RenderingCommon.h"
#include "Rendering/SlateRenderer.h"
#include "Styling/CoreStyle.h"
#include "Styling/SlateBrush.h"

namespace ui = apex::ui;

// В движке не проверено, в каком пространстве Slate ждёт байты цвета вершин. Если панели темнее или светлее макета, переключите в консоли.
static TAutoConsoleVariable<int32> CVarUiLinear(TEXT("apex.UiLinearVertexColor"), 1, TEXT("1: linear bytes in Slate vertices, 0: sRGB bytes"));

struct FApexFonts { TSharedPtr<const FCompositeFont> Face[3]; };

FString UApexUIWidget::ContentDir() { return FPaths::ProjectContentDir() / TEXT("UI"); }

bool UApexUIWidget::LoadContent()
{
	static const TCHAR* Names[] = {TEXT("Exo2-Medium.ttf"), TEXT("Exo2-Bold.ttf"), TEXT("Exo2-ExtraBoldItalic.ttf")};
	bool bAll = true;
	Fonts = std::make_shared<FApexFonts>();
	for (int32 i = 0; i < 3; ++i)
	{
		const FString Path = ContentDir() / TEXT("Fonts") / Names[i];
		if (!FPaths::FileExists(Path)) { bAll = false; UE_LOG(LogApex, Error, TEXT("UI font is missing: %s"), *Path); continue; }
		Fonts->Face[i] = MakeShared<FStandaloneCompositeFont>(NAME_None, Path, EFontHinting::Default, EFontLoadingPolicy::LazyLoad);
	}
	for (std::map<std::string, float>& Cache : Widths) { Cache.clear(); }
	Files.Reset();
	auto Scan = [this](const TCHAR* Folder, const TCHAR* Prefix)
	{
		TArray<FString> Found;
		IFileManager::Get().FindFiles(Found, *(ContentDir() / Folder / TEXT("*.*")), true, false);
		for (const FString& File : Found) { Files.Add(FString(Prefix) + FPaths::GetBaseFilename(File), ContentDir() / Folder / File); }
	};
	Scan(TEXT("Load"), TEXT("load/"));
	Scan(TEXT("Cars"), TEXT("car/"));
	White = LoadObject<UTexture2D>(nullptr, TEXT("/Engine/EngineResources/WhiteSquareTexture.WhiteSquareTexture"));
	return bAll;
}

TSharedRef<SWidget> UApexUIWidget::RebuildWidget()
{
	if (WidgetTree && !WidgetTree->RootWidget)
	{
		Root = WidgetTree->ConstructWidget<UCanvasPanel>(UCanvasPanel::StaticClass());
		WidgetTree->RootWidget = Root;
	}
	return Super::RebuildWidget();
}

FSlateFontInfo UApexUIWidget::MakeFont(ui::Font Font, float Points) const
{
	const int32 Index = int32(Font);
	if (Fonts && Fonts->Face[Index].IsValid()) { return FSlateFontInfo(Fonts->Face[Index], Points); }
	return FCoreStyle::GetDefaultFontStyle(Index == 0 ? "Regular" : "Bold", Points); // файлов нет: экран ошибки всё равно читается
}

float UApexUIWidget::Measure(ui::Font Font, float Size, const std::string& Text)
{
	std::map<std::string, float>& Cache = Widths[int32(Font)];
	const auto Known = Cache.find(Text);
	if (Known != Cache.end()) { return Known->second * Size / 100.f; }
	if (Cache.size() > 4000) { Cache.clear(); } // цифры секундомера каждый кадр новые
	const TSharedRef<FSlateFontMeasure> Ruler = FSlateApplication::Get().GetRenderer()->GetFontMeasureService();
	const float Width = float(Ruler->Measure(FString(UTF8_TO_TCHAR(Text.c_str())), MakeFont(Font, 75.f)).X); // 75 пунктов = 100 точек
	Cache[Text] = Width;
	return Width * Size / 100.f;
}

UTexture2D* UApexUIWidget::Picture(const std::string& Name)
{
	const FString Key = UTF8_TO_TCHAR(Name.c_str());
	if (const TObjectPtr<UTexture2D>* Known = Pictures.Find(Key)) { return *Known; }
	const FString* Path = Files.Find(Key);
	if (!Path || bLoadedThisFrame) { return nullptr; }
	bLoadedThisFrame = true;
	UTexture2D* Texture = FImageUtils::ImportFileAsTexture2D(*Path);
	if (!Texture) { UE_LOG(LogApex, Warning, TEXT("UI picture cannot be read: %s"), **Path); }
	Pictures.Add(Key, Texture); // и неудачу запоминаем, чтобы не читать файл каждый кадр
	return Texture;
}

void UApexUIWidget::Show(const ui::DrawList& Next)
{
	List = Next;
	bLoadedThisFrame = false;
	for (const ui::DrawCmd& Command : List.commands) { if (Command.kind == ui::DrawCmd::Kind::Image) { Picture(Command.text); } }
	if (!Root) { return; }
	// Стекло — отдельные виджеты под рисунком: UBackgroundBlur размывает сцену, а не текст поверх неё.
	const float Height = float(UWidgetLayoutLibrary::GetViewportSize(this).Y) / FMath::Max(0.01f, UWidgetLayoutLibrary::GetViewportScale(this));
	const float Unit = Height / 1080.f;
	int32 Used = 0;
	for (const ui::DrawCmd& Command : List.commands)
	{
		if (Command.kind != ui::DrawCmd::Kind::Blur) { continue; }
		if (Used >= Glass.Num())
		{
			UBackgroundBlur* Pane = WidgetTree->ConstructWidget<UBackgroundBlur>(UBackgroundBlur::StaticClass());
			Pane->SetVisibility(ESlateVisibility::HitTestInvisible);
			Root->AddChildToCanvas(Pane);
			Glass.Add(Pane);
		}
		UBackgroundBlur* Pane = Glass[Used++];
		Pane->SetVisibility(ESlateVisibility::HitTestInvisible);
		Pane->SetBlurStrength(Command.size * 18.f);
		if (UCanvasPanelSlot* Place = Cast<UCanvasPanelSlot>(Pane->Slot))
		{
			Place->SetPosition(FVector2D(Command.rect.x * Unit, Command.rect.y * Unit));
			Place->SetSize(FVector2D(Command.rect.w * Unit, Command.rect.h * Unit));
		}
	}
	for (int32 i = Used; i < Glass.Num(); ++i) { Glass[i]->SetVisibility(ESlateVisibility::Collapsed); }
}

static FColor ToByte(const ui::Color& C)
{
	auto Byte = [](float Part) { return uint8(FMath::Clamp(Part, 0.f, 1.f) * 255.f + 0.5f); };
	return FColor(Byte(C.r), Byte(C.g), Byte(C.b), Byte(C.a));
}

static FColor ToVertex(const ui::Color& C)
{
	const FColor Bytes = ToByte(C);
	return CVarUiLinear.GetValueOnGameThread() ? FLinearColor::FromSRGBColor(Bytes).ToFColor(false) : Bytes;
}

int32 UApexUIWidget::NativePaint(const FPaintArgs& Args, const FGeometry& AllottedGeometry, const FSlateRect& MyCullingRect, FSlateWindowElementList& OutDrawElements, int32 LayerId, const FWidgetStyle& InWidgetStyle, bool bParentEnabled) const
{
	int32 Layer = Super::NativePaint(Args, AllottedGeometry, MyCullingRect, OutDrawElements, LayerId, InWidgetStyle, bParentEnabled);
	const float Unit = float(AllottedGeometry.GetLocalSize().Y) / 1080.f; // единица интерфейса — 1/1080 высоты
	if (Unit <= 0.f) { return Layer; }
	const FSlateRenderTransform& ToWindow = AllottedGeometry.GetAccumulatedRenderTransform();
	FSlateRenderer* Renderer = FSlateApplication::Get().GetRenderer();
	auto Handle = [Renderer](UTexture2D* Texture)
	{
		if (!Texture) { return Renderer->GetResourceHandle(*FCoreStyle::Get().GetBrush("WhiteBrush")); }
		FSlateBrush Brush;
		Brush.SetResourceObject(Texture);
		Brush.ImageSize = FVector2D(Texture->GetSizeX(), Texture->GetSizeY());
		return Renderer->GetResourceHandle(Brush);
	};
	auto Point = [&](float X, float Y, float U, float V, const FColor& Color)
	{
		const FVector2f At = FVector2f(TransformPoint(ToWindow, FVector2f(X * Unit, Y * Unit)));
		FSlateVertex Out;
		Out.Position = At;
		Out.TexCoords[0] = U; Out.TexCoords[1] = V; Out.TexCoords[2] = 1.f; Out.TexCoords[3] = 1.f;
		Out.MaterialTexCoords = FVector2f(U, V);
		Out.Color = Color;
		Out.SecondaryColor = FColor(0, 0, 0, 0);
		Out.PixelSize[0] = 0; Out.PixelSize[1] = 0;
		return Out;
	};

	const FSlateResourceHandle Plain = Handle(White);
	TArray<FSlateVertex> Vertices;
	TArray<SlateIndex> Indexes;
	for (const ui::DrawCmd& Command : List.commands)
	{
		if (Command.kind == ui::DrawCmd::Kind::Mesh)
		{
			// В списке вершины общие на весь экран, Slate ждёт по набору на вызов.
			Vertices.Reset();
			Indexes.Reset();
			int32 Low = MAX_int32, High = -1;
			for (int32 i = Command.first; i < Command.first + Command.count; ++i) { Low = FMath::Min(Low, int32(List.indices[i])); High = FMath::Max(High, int32(List.indices[i])); }
			if (High < Low) { continue; }
			Vertices.Reserve(High - Low + 1);
			for (int32 i = Low; i <= High; ++i) { const ui::Vertex& V = List.vertices[i]; Vertices.Add(Point(V.x, V.y, 0.5f, 0.5f, ToVertex(V.color))); }
			Indexes.Reserve(Command.count);
			for (int32 i = Command.first; i < Command.first + Command.count; ++i) { Indexes.Add(SlateIndex(List.indices[i] - Low)); }
			FSlateDrawElement::MakeCustomVerts(OutDrawElements, ++Layer, Plain, Vertices, Indexes, nullptr, 0, 0);
		}
		else if (Command.kind == ui::DrawCmd::Kind::Image)
		{
			const TObjectPtr<UTexture2D>* Texture = Pictures.Find(FString(UTF8_TO_TCHAR(Command.text.c_str())));
			if (!Texture || !*Texture) { continue; } // догрузится в следующих кадрах
			const ui::Rect& R = Command.rect;
			const ui::Rect& T = Command.uv;
			const FColor Tint = ToVertex(Command.color);
			Vertices = {Point(R.x, R.y, T.x, T.y, Tint), Point(R.Right(), R.y, T.Right(), T.y, Tint), Point(R.Right(), R.Bottom(), T.Right(), T.Bottom(), Tint), Point(R.x, R.Bottom(), T.x, T.Bottom(), Tint)};
			Indexes = {0, 1, 2, 0, 2, 3};
			FSlateDrawElement::MakeCustomVerts(OutDrawElements, ++Layer, Handle(*Texture), Vertices, Indexes, nullptr, 0, 0);
		}
		else if (Command.kind == ui::DrawCmd::Kind::Text)
		{
			const float Points = FMath::Max(1.f, float(FMath::RoundToInt(Command.size * Unit * 0.75f * 2.f)) * 0.5f); // шаг в полпункта: анимация не засоряет атлас шрифтов
			const float Top = (Command.rect.y - (ui::kFontAscent - ui::kFontCap * 0.5f) * Command.size) * Unit;
			const FString Line = UTF8_TO_TCHAR(Command.text.c_str());
			const FPaintGeometry Place = AllottedGeometry.ToPaintGeometry(FVector2f(4000.f * Unit, Command.size * 1.6f * Unit), FSlateLayoutTransform(FVector2f(Command.rect.x * Unit, Top)));
			FSlateDrawElement::MakeText(OutDrawElements, ++Layer, Place, Line, MakeFont(Command.font, Points), ESlateDrawEffect::None, FLinearColor::FromSRGBColor(ToByte(Command.color)));
		}
	}
	return Layer;
}

bool UApexUIAudio::Init(int32& SampleRate)
{
	NumChannels = 1;
	FScopeLock Hold(&Lock);
	Mixer.Setup(double(SampleRate));
	return true;
}

void UApexUIAudio::Hit(apex::UiSound Sound)
{
	FScopeLock Hold(&Lock);
	Mixer.Play(Sound);
}

void UApexUIAudio::SetMix(float Effects, float Music, bool bMusic)
{
	FScopeLock Hold(&Lock);
	Mixer.Volumes(Effects, Music);
	Mixer.Music(bMusic);
}

int32 UApexUIAudio::OnGenerateAudio(float* OutAudio, int32 NumSamples)
{
	FScopeLock Hold(&Lock);
	Mixer.Render(OutAudio, NumSamples);
	return NumSamples;
}
