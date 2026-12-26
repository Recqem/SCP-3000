#include "ApexWorld.h"
#include "ApexCommon.h"
#include "ApexSurface.h"
#include "Scenery.h"
#include "Async/Async.h"
#include "Async/ParallelFor.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
#include "Components/LocalFogVolumeComponent.h"
#include "Components/PostProcessComponent.h"
#include "Components/SkyAtmosphereComponent.h"
#include "Components/SkyLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/VolumetricCloudComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Misc/PackageName.h"
#include "ProceduralMeshComponent.h"

AApexWorld::AApexWorld()
{
	PrimaryActorTick.bCanEverTick = true;
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));

	Sun = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Sun"));
	Sun->SetupAttachment(RootComponent);
	Sun->SetMobility(EComponentMobility::Movable);
	Sun->SetIntensity(90000.f); // люксы; экспозиция в физических единицах
	Sun->SetAtmosphereSunLight(true);
	Sun->LightSourceAngle = 0.54f;
	Sun->ContactShadowLength = 0.03f; // тень в щелях и под травинками, куда не достают карты теней
	Sun->bCastCloudShadows = true;
	Sun->CloudShadowStrength = 0.6f;
	Sun->VolumetricScatteringIntensity = 1.6f; // лучи сквозь кроны
	Moon = CreateDefaultSubobject<UDirectionalLightComponent>(TEXT("Moon"));
	Moon->SetupAttachment(RootComponent);
	Moon->SetMobility(EComponentMobility::Movable);
	Moon->SetIntensity(0.4f);
	Moon->SetLightColor(FLinearColor(0.6f, 0.72f, 1.f));
	Moon->SetAtmosphereSunLight(true);
	Moon->SetAtmosphereSunLightIndex(1);

	Atmosphere = CreateDefaultSubobject<USkyAtmosphereComponent>(TEXT("Atmosphere"));
	Atmosphere->SetupAttachment(RootComponent);
	SkyLight = CreateDefaultSubobject<USkyLightComponent>(TEXT("SkyLight"));
	SkyLight->SetupAttachment(RootComponent);
	SkyLight->SetMobility(EComponentMobility::Movable);
	SkyLight->bRealTimeCapture = true;
	Fog = CreateDefaultSubobject<UExponentialHeightFogComponent>(TEXT("Fog"));
	Fog->SetupAttachment(RootComponent);
	Fog->SetFogDensity(0.006f);
	Clouds = CreateDefaultSubobject<UVolumetricCloudComponent>(TEXT("Clouds"));
	Clouds->SetupAttachment(RootComponent);
	Mist = CreateDefaultSubobject<ULocalFogVolumeComponent>(TEXT("Mist"));
	Mist->SetupAttachment(RootComponent);
	Look = CreateDefaultSubobject<UPostProcessComponent>(TEXT("Look"));
	Look->SetupAttachment(RootComponent);
	Look->bUnbound = true;
	SetLook(Look->Settings);
}

// Снимок, а не фильтр: слабые смаз и свечение, почти нейтральный цвет, тёплый свет даёт само солнце.
void AApexWorld::SetLook(FPostProcessSettings& P)
{
	P.bOverride_AutoExposureMinBrightness = true;
	P.AutoExposureMinBrightness = -1.f;  // EV100: ночью темно, а не серо
	P.bOverride_AutoExposureMaxBrightness = true;
	P.AutoExposureMaxBrightness = 15.f;
	P.bOverride_AutoExposureSpeedUp = true;
	P.AutoExposureSpeedUp = 2.5f;
	P.bOverride_AutoExposureSpeedDown = true;
	P.AutoExposureSpeedDown = 1.2f;
	P.bOverride_MotionBlurAmount = true;
	P.MotionBlurAmount = 0.28f;          // выдержка примерно 1/100 с при 30 к/с
	P.bOverride_MotionBlurMax = true;
	P.MotionBlurMax = 3.f;               // % ширины кадра
	P.bOverride_MotionBlurTargetFPS = true;
	P.MotionBlurTargetFPS = 60;          // сила не зависит от частоты кадров
	P.bOverride_BloomIntensity = true;
	P.BloomIntensity = 0.35f;
	P.bOverride_LensFlareIntensity = true;
	P.LensFlareIntensity = 0.15f;
	P.bOverride_VignetteIntensity = true;
	P.VignetteIntensity = 0.18f;
	P.bOverride_SceneFringeIntensity = true;
	P.SceneFringeIntensity = 0.f;
	P.bOverride_ColorSaturation = true;
	P.ColorSaturation = FVector4(1.0, 1.0, 1.0, 0.96); // осень яркая сама по себе
	P.bOverride_ColorContrast = true;
	P.ColorContrast = FVector4(1.0, 1.0, 1.0, 1.04);
	P.bOverride_AmbientOcclusionIntensity = true;
	P.AmbientOcclusionIntensity = 0.6f;
	P.bOverride_LumenSceneDetail = true;
	P.LumenSceneDetail = 2.f;
	P.bOverride_LumenFinalGatherQuality = true;
	P.LumenFinalGatherQuality = 1.5f;
	P.bOverride_LumenReflectionQuality = true;
	P.LumenReflectionQuality = 1.5f;
	P.bOverride_LumenSkylightLeaking = true;
	P.LumenSkylightLeaking = 0.02f;
}

FString AApexWorld::RoadName(const std::string& Id)
{
	static const TMap<FString, FString> Names = {{TEXT("ring"), TEXT("Хайвей")}, {TEXT("circuit"), TEXT("Трасса Apex Ring")}, {TEXT("city"), TEXT("Центр города")},
		{TEXT("drag"), TEXT("Драг-полоса")}, {TEXT("touge"), TEXT("Серпантин")}};
	const FString Key = UTF8_TO_TCHAR(Id.c_str());
	const FString* Found = Names.Find(Key);
	return Found ? *Found : Key;
}

// Состояние сборки между кадрами: счёт идёт в фоне, объекты движка создаёт игровой поток порциями.
struct AApexWorld::FBuild
{
	bool bStarted = false;
	int32 At = 0;
	TArray<double> Height;
	TArray<FLinearColor> Blend; // не Layers: так называется поле AActor
	std::vector<apex::GroundMesh> Ground;
	TArray<TPair<int32, TArray<FTransform>>> Groups;
	int32 Missing = 0, Total = 0;
};

void AApexWorld::EndPlay(const EEndPlayReason::Type Reason)
{
	if (Job.IsValid()) { Job.Wait(); } // фоновый счёт читает Net
	Super::EndPlay(Reason);
}

int32 AApexWorld::BuildSurface()
{
	if (!Surface) { Surface = GetWorld()->SpawnActor<AApexSurface>(); if (!Surface) { return -1; } Surface->Init(this); }
	return 1;
}

void AApexWorld::SetSky()
{
	Fog->SetVolumetricFog(true);
	Fog->SetVolumetricFogScatteringDistribution(0.55f); // дымка светится против солнца
	Fog->SetVolumetricFogDistance(12000.f);
	Fog->SetFogHeightFalloff(0.12f);
	// Водяной туман над озером: плоский местный объём, утром гуще.
	Mist->SetWorldLocation(FVector(Net.kLakeX, Net.kLakeY, Net.LakeLevel()) * 100.0);
	Mist->SetWorldScale3D(FVector(Net.kLakeRadius * 1.15, Net.kLakeRadius * 1.15, 14.0));
	if (UMaterialInterface* Cloud = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst")))
	{
		Clouds->SetMaterial(Cloud);
	}
}

int32 AApexWorld::BuildTerrain()
{
	static constexpr int32 Tiles = 20, Quads = 25;
	static constexpr double Cell = apex::RoadNetwork::kHalfSize * 2 / (Tiles * Quads); // 8 м
	// Высоты считаем один раз с запасом в одну ячейку: общие нормали без швов между плитками.
	static constexpr int32 Side = Tiles * Quads + 3;
	auto Coord = [](int32 i) { return -apex::RoadNetwork::kHalfSize + (i - 1) * Cell; };
	if (!Work) { Work = std::make_shared<FBuild>(); }
	FBuild* Data = Work.get();
	if (!Data->bStarted)
	{
		Data->bStarted = true;
		SetSky();
		GroundMaterial = ApexUE::MakeMaterial(this, TEXT("M_ApexGround"), FLinearColor(0.055f, 0.095f, 0.025f), 0.95f);
		WetMaterials.Add(GroundMaterial);
		Data->Height.SetNumUninitialized(Side * Side);
		Data->Blend.SetNumUninitialized(Side * Side);
		Job = Async(EAsyncExecution::ThreadPool, [this, Data, Coord]
		{
			ParallelFor(Side, [&](int32 Y)
			{
				for (int32 X = 0; X < Side; ++X)
				{
					Data->Height[Y * Side + X] = Net.TerrainHeight(Coord(X), Coord(Y));
					const std::array<double, 4> L = apex::GroundLayers(Net, Coord(X), Coord(Y));
					Data->Blend[Y * Side + X] = FLinearColor(float(L[0]), float(L[1]), float(L[2]), float(L[3]));
				}
			});
		});
		return 0;
	}
	if (!Job.IsReady()) { return 0; }
	const TArray<double>& Height = Data->Height;
	const TArray<FLinearColor>& Blend = Data->Blend;
	const int32 TY = Data->At++; // ряд плиток за кадр
	for (int32 TX = 0; TX < Tiles; ++TX)
	{
		TArray<FVector> V, N;
		TArray<FVector2D> UV;
		TArray<FLinearColor> Colors;
		TArray<int32> Tri;
		for (int32 y = 0; y <= Quads; ++y)
		{
			for (int32 x = 0; x <= Quads; ++x)
			{
				const int32 X = TX * Quads + x + 1, Y = TY * Quads + y + 1;
				V.Add(FVector(Coord(X), Coord(Y), Height[Y * Side + X]) * 100.0);
				N.Add(FVector(Height[Y * Side + X - 1] - Height[Y * Side + X + 1], Height[(Y - 1) * Side + X] - Height[(Y + 1) * Side + X], 2 * Cell).GetSafeNormal());
				UV.Add(FVector2D(Coord(X), Coord(Y))); // метры: размер плитки задаёт материал
				Colors.Add(Blend[Y * Side + X]);
			}
		}
		for (int32 y = 0; y < Quads; ++y)
		{
			for (int32 x = 0; x < Quads; ++x)
			{
				const int32 A = y * (Quads + 1) + x, B = A + 1, C = A + Quads + 1, D = C + 1;
				Tri.Append({A, C, B, B, C, D}); // лицом вверх в левой системе UE
			}
		}
		UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this);
		Mesh->SetupAttachment(RootComponent);
		Mesh->SetCollisionProfileName(TEXT("BlockAll"));
		Mesh->RegisterComponent();
		Mesh->CreateMeshSection_LinearColor(0, V, Tri, N, UV, Colors, TArray<FProcMeshTangent>(), true);
		Mesh->SetMaterial(0, GroundMaterial);
		Meshes.Add(Mesh);
	}
	if (Data->At < Tiles) { return 0; }
	Work.reset();
	return 1;
}

void AApexWorld::AddGround(const apex::GroundMesh& Data, UMaterialInstanceDynamic* Material, bool bRoad)
{
	const int32 Num = int32(Data.vertices.size());
	if (Data.triangles.empty()) { return; }
	TArray<FVector> V, N;
	TArray<FVector2D> UV;
	TArray<FLinearColor> Colors;
	TArray<FProcMeshTangent> Tangents;
	for (int32 i = 0; i < Num; ++i)
	{
		V.Add(ApexUE::ToCm(Data.vertices[i]));
		N.Add(FVector(Data.normals[i].x, Data.normals[i].y, Data.normals[i].z));
		UV.Add(FVector2D(Data.uv[i][0], Data.uv[i][1]));
		Colors.Add(FLinearColor(float(Data.color[i][0]), float(Data.color[i][1]), float(Data.color[i][2]), float(Data.color[i][3])));
	}
	if (bRoad) // развёртка идёт вдоль дороги: касательная — поперёк, вторая ось зеркальная
	{
		const int32 Columns = 9;
		for (int32 i = 0; i < Num; ++i) { Tangents.Add(FProcMeshTangent((V[i / Columns * Columns + Columns - 1] - V[i / Columns * Columns]).GetSafeNormal(), true)); }
	}
	TArray<int32> Triangles;
	Triangles.Append(Data.triangles.data(), int32(Data.triangles.size()));
	UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this);
	Mesh->SetupAttachment(RootComponent);
	Mesh->SetCollisionProfileName(TEXT("BlockAll"));
	Mesh->RegisterComponent();
	Mesh->CreateMeshSection_LinearColor(0, V, Triangles, N, UV, Colors, Tangents, true);
	Mesh->SetMaterial(0, Material);
	Meshes.Add(Mesh);
}

int32 AApexWorld::BuildRoads()
{
	const int32 Num = int32(Net.Roads().size());
	if (!Work) { Work = std::make_shared<FBuild>(); }
	FBuild* Data = Work.get();
	if (!Data->bStarted)
	{
		Data->bStarted = true;
		RoadMaterial = ApexUE::MakeMaterial(this, TEXT("M_ApexRoad"), FLinearColor(0.028f, 0.028f, 0.030f), 0.82f);
		WetMaterials.Add(RoadMaterial);
		Rails = MakeInstances(TEXT("/Game/Env/SM_Rail_0"), TEXT("/Engine/BasicShapes/Cube.Cube"), FLinearColor(0.45f, 0.46f, 0.48f), true, 0);
		if (!Rails) { return -1; }
		Data->Ground.resize(size_t(Num) * 3); // полотно и две обочины
		Job = Async(EAsyncExecution::ThreadPool, [this, Data, Num]
		{
			ParallelFor(Num * 3, [&](int32 i) { Data->Ground[i] = i % 3 == 0 ? apex::BuildRoadMesh(Net, i / 3) : apex::BuildVergeMesh(Net, i / 3, i % 3 == 1 ? -1 : 1); });
		});
		return 0;
	}
	if (!Job.IsReady()) { return 0; }
	const int32 i = Data->At++;
	if (i < Num * 3) { AddGround(Data->Ground[i], i % 3 == 0 ? RoadMaterial : GroundMaterial, i % 3 == 0); return 0; }
	AddRails(i - Num * 3);
	if (Data->At < Num * 4) { return 0; }
	Work.reset();
	return 1;
}

// Отбойники на внешней стороне поворотов, кроме мест съездов.
void AApexWorld::AddRails(int32 r)
{
	const int32 Num = int32(Net.Roads().size());
	const bool bRealRail = FPackageName::DoesPackageExist(TEXT("/Game/Env/SM_Rail_0"));
	const apex::Road& Road = Net.Roads()[r];
	const int32 Spans = int32(Road.samples.size()) - (Road.closed ? 0 : 1);
	const double Half = Road.width * 0.5;
	TArray<FTransform> Rail;
	for (int32 i = 0; i < Spans; i += 2)
	{
		const apex::RoadSample& P = Road.samples[i];
		if (FMath::Abs(P.curvature) < 0.004) { continue; }
		const double L = (P.curvature > 0 ? -1 : 1) * (Half + 2.2);
		const double X = P.x - FMath::Sin(P.heading) * L, Y = P.y + FMath::Cos(P.heading) * L;
		bool bJunction = false;
		for (int32 o = 0; o < Num && !bJunction; ++o)
		{
			const apex::RoadHit Hit = Net.Nearest(X, Y, o);
			bJunction = Hit.road >= 0 && Hit.distance < Net.Roads()[o].width * 0.5 + (o == r ? 1.5 : 2.0);
		}
		if (bJunction) { continue; }
		const double Length = Road.step * 2.1; // модель длиной 4 м, запасной куб — 1 м
		Rail.Add(FTransform(FRotator(0, FMath::RadiansToDegrees(P.heading), 0), FVector(X, Y, Net.TerrainHeight(X, Y) + (bRealRail ? 0.0 : 0.45)) * 100.0, bRealRail ? FVector(Length / 4, P.curvature > 0 ? 1 : -1, 1) : FVector(Length, 0.12, 0.7)));
	}
	Rails->AddInstances(Rail, false, true);
}

UHierarchicalInstancedStaticMeshComponent* AApexWorld::MakeInstances(const FString& CustomPath, const TCHAR* EngineMesh, const FLinearColor& Color, bool bCollide, double CullMeters)
{
	UStaticMesh* Mesh = nullptr;
	if (FPackageName::DoesPackageExist(CustomPath))
	{
		Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s.%s"), *CustomPath, *FPackageName::GetShortName(CustomPath)));
	}
	const bool bFallback = !Mesh;
	if (bFallback)
	{
		if (!EngineMesh) { return nullptr; } // мелочь без замены: заготовок вместо папоротника не ставим
		Mesh = LoadObject<UStaticMesh>(nullptr, EngineMesh);
	}
	UHierarchicalInstancedStaticMeshComponent* Out = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
	Out->SetupAttachment(RootComponent);
	Out->SetCollisionProfileName(bCollide ? TEXT("BlockAll") : TEXT("NoCollision"));
	if (bFallback) { Out->SetMaterial(0, ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), Color, 0.9f)); }
	Out->SetStaticMesh(Mesh);
	if (CullMeters > 0) { Out->SetCullDistances(int32(CullMeters * 75), int32(CullMeters * 100)); }
	Out->WorldPositionOffsetDisableDistance = 15000; // дальше 150 м ветер не виден, а стоит дорого
	Out->RegisterComponent();
	Instances.Add(Out);
	return Out;
}

int32 AApexWorld::Scatter()
{
	if (!Work) { Work = std::make_shared<FBuild>(); }
	FBuild* Data = Work.get();
	if (!Data->bStarted)
	{
		Data->bStarted = true;
		Job = Async(EAsyncExecution::ThreadPool, [this, Data]
		{
			TMap<int32, TArray<FTransform>> Sorted;
			const std::vector<apex::SceneryItem> Items = apex::BuildScenery(Net);
			for (const apex::SceneryItem& I : Items)
			{
				const bool bRun = I.prop == apex::Prop::Wall || I.prop == apex::Prop::Fence; // у оград масштаб только вдоль
				const FVector Scale = bRun ? FVector(I.scale, 1, 1) : FVector(I.scale, I.scale, I.scale * I.height);
				Sorted.FindOrAdd(int32(I.prop) * 16 + I.variant).Add(FTransform(FRotator(FMath::RadiansToDegrees(I.pitch), FMath::RadiansToDegrees(I.yaw), 0), FVector(I.x, I.y, I.z) * 100.0, Scale));
			}
			for (TPair<int32, TArray<FTransform>>& Group : Sorted) { Data->Groups.Add(TPair<int32, TArray<FTransform>>(Group.Key, MoveTemp(Group.Value))); }
			Data->Total = int32(Items.size());
		});
		return 0;
	}
	if (!Job.IsReady()) { return 0; }
	if (Data->At < Data->Groups.Num()) // один вид предметов за кадр
	{
		TPair<int32, TArray<FTransform>>& Group = Data->Groups[Data->At++];
		AddProps(Group.Key, Group.Value);
		return 0;
	}
	UE_LOG(LogApex, Display, TEXT("World: %d objects in %d groups"), Data->Total, Data->Groups.Num());
	if (Data->Missing > 0) { UE_LOG(LogApex, Warning, TEXT("%d environment models are not imported, see SourceArt/README.md"), Data->Missing); }
	const bool bAny = Data->Total > 0;
	Work.reset();
	return bAny ? 1 : -1;
}

void AApexWorld::AddProps(int32 Key, TArray<FTransform>& Places)
{
	struct FLookup { const TCHAR* Shape; FLinearColor Color; FVector Size; bool bCollide; double Cull; }; // Size — запасная фигура, м
	static const TCHAR* Cube = TEXT("/Engine/BasicShapes/Cube.Cube");
	static const TCHAR* Cylinder = TEXT("/Engine/BasicShapes/Cylinder.Cylinder");
	static const TCHAR* Cone = TEXT("/Engine/BasicShapes/Cone.Cone");
	const FLinearColor Bark(0.07f, 0.045f, 0.03f), Leaf(0.30f, 0.12f, 0.02f), Masonry(0.32f, 0.28f, 0.21f);
	const FLookup Table[apex::kProps] = {
		{Cylinder, Bark, FVector(0.4, 0.4, 4), true, 0}, {nullptr, Leaf, FVector(1), false, 700}, {nullptr, Leaf, FVector(1), false, 450}, {nullptr, Leaf, FVector(1), false, 140}, {nullptr, Leaf, FVector(1), false, 95},
		{Cube, Masonry, FVector(2, 2, 1.4), true, 0}, {nullptr, Masonry, FVector(1), false, 260}, {nullptr, Bark, FVector(1), true, 500},
		{Cube, Masonry, FVector(6, 12, 6), true, 0}, {Cube, Masonry, FVector(4, 0.6, 1.2), true, 900}, {Cube, Bark, FVector(4, 0.1, 1.2), true, 600}, {nullptr, Leaf, FVector(1), false, 120}, {Cube, Masonry, FVector(22, 22, 24), true, 0}};

	const apex::Prop Prop = apex::Prop(Key / 16);
	const FLookup& Entry = Table[Key / 16];
	const FString Path = FString::Printf(TEXT("/Game/Env/SM_%s_%d"), UTF8_TO_TCHAR(apex::PropName(Prop)), Key % 16);
	const bool bReal = FPackageName::DoesPackageExist(Path);
	Work->Missing += !bReal;
	UHierarchicalInstancedStaticMeshComponent* Out = MakeInstances(Path, Entry.Shape, Entry.Color, Entry.bCollide, Entry.Cull);
	if (!Out) { return; }
	if (!bReal)
	{
		if (Prop == apex::Prop::Tree)
		{
			TArray<FTransform> Crowns;
			for (const FTransform& T : Places) { Crowns.Add(FTransform(T.GetRotation(), T.GetLocation() + FVector(0, 0, 700) * T.GetScale3D(), FVector(6, 6, 10) * T.GetScale3D())); }
			MakeInstances(Path, Cone, Leaf, false, 0)->AddInstances(Crowns, false, true);
		}
		for (FTransform& T : Places) // у фигур движка центр посередине
		{
			T.SetLocation(T.GetLocation() + FVector(0, 0, Entry.Size.Z * 50));
			T.SetScale3D(T.GetScale3D() * Entry.Size);
		}
	}
	Out->AddInstances(Places, false, true);
}

FTransform AApexWorld::RoadPose(int32 Road, double S, double Lateral, double Height) const
{
	const apex::RoadSample P = Net.Roads()[Road].At(S);
	const double X = P.x - FMath::Sin(P.heading) * Lateral, Y = P.y + FMath::Cos(P.heading) * Lateral;
	const double Cs = FMath::Cos(P.heading), Sn = FMath::Sin(P.heading);
	const double Slope = Net.BaseHeight(X + Cs, Y + Sn) - Net.BaseHeight(X - Cs, Y - Sn);
	return FTransform(FRotator(FMath::RadiansToDegrees(FMath::Atan2(Slope, 2.0)), FMath::RadiansToDegrees(P.heading), 0), FVector(X, Y, Net.BaseHeight(X, Y) + Height) * 100.0);
}

const apex::RacingLine& AApexWorld::Line(int32 Road, const apex::CarSpec& Car)
{
	const FString Key = FString::Printf(TEXT("%d_%.3f_%.0f"), Road, Car.grip, Car.powerW / Car.mass);
	if (const apex::RacingLine* Found = LineCache.Find(Key)) { return *Found; }
	const std::vector<double>* Cached = OffsetCache.Find(Road);
	const double Accel = FMath::Clamp(Car.powerW / Car.mass / 40.0, 2.5, 8.0);
	apex::RacingLine Built = apex::BuildRacingLine(Net.Roads()[Road], Car.grip * 0.92, Accel, 8.0, 80, Cached);
	if (!Cached) { OffsetCache.Add(Road, Built.offset); }
	return LineCache.Add(Key, MoveTemp(Built));
}

void AApexWorld::SetTraffic(int32 Count)
{
	for (UStaticMeshComponent* Car : TrafficCars) { Car->DestroyComponent(); }
	TrafficCars.Reset();
	std::vector<int> Roads;
	for (const char* Id : {"ring", "city", "link_n", "link_c", "link_e", "link_s"}) { Roads.push_back(Net.Find(Id)); }
	Traffic.Populate(Net, Roads, Count, 7);

	TArray<UStaticMesh*> Models; // машины целиком, начало координат на дороге
	for (const TCHAR* Id : {TEXT("m5f90"), TEXT("rs6c8"), TEXT("e63s")})
	{
		const FString Name = FString::Printf(TEXT("SM_Traffic_%s"), Id), Path = TEXT("/Game/Env/") + Name;
		if (FPackageName::DoesPackageExist(Path)) { Models.Add(LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s.%s"), *Path, *Name))); }
	}
	TrafficLift = Models.Num() > 0 ? 0.0 : 0.72;
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	static const FLinearColor Colors[] = {FLinearColor(0.6f, 0.6f, 0.62f), FLinearColor(0.02f, 0.02f, 0.025f), FLinearColor(0.35f, 0.03f, 0.03f), FLinearColor(0.04f, 0.09f, 0.3f), FLinearColor(0.8f, 0.8f, 0.78f)};
	for (int32 i = 0; i < int32(Traffic.agents.size()); ++i)
	{
		UStaticMeshComponent* Car = NewObject<UStaticMeshComponent>(this);
		Car->SetMobility(EComponentMobility::Movable);
		Car->SetupAttachment(RootComponent);
		UStaticMesh* Model = Models.Num() > 0 ? Models[i % Models.Num()] : nullptr;
		Car->SetStaticMesh(Model ? Model : Cube);
		if (Model)
		{
			UMaterialInstanceDynamic* Paint = ApexUE::MakeMaterial(this, TEXT("M_ApexPaint"), Colors[i % UE_ARRAY_COUNT(Colors)], 0.28f, 0.5f);
			WetMaterials.Add(Paint);
			Car->SetMaterial(FMath::Max(0, Car->GetMaterialIndex(TEXT("Paint"))), Paint);
		}
		else
		{
			Car->SetMaterial(0, ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), Colors[i % UE_ARRAY_COUNT(Colors)], 0.3f, 0.3f));
			Car->SetRelativeScale3D(FVector(4.4, 1.8, 1.25));
		}
		Car->SetCollisionProfileName(TEXT("BlockAllDynamic"));
		Car->RegisterComponent();
		TrafficCars.Add(Car);
	}
}

void AApexWorld::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	Traffic.Update(FMath::Min(DeltaSeconds, 0.1f), Net, Obstacles);
	for (int32 i = 0; i < TrafficCars.Num(); ++i)
	{
		const apex::TrafficSim::Agent& A = Traffic.agents[i];
		FTransform Pose = RoadPose(A.road, A.s, A.lateral, TrafficLift + (TrafficLift > 0 ? 0.0 : apex::RoadLift(A.road)));
		if (A.dir < 0) { Pose.SetRotation(Pose.GetRotation() * FQuat(FVector::UpVector, UE_PI)); }
		TrafficCars[i]->SetWorldLocationAndRotation(Pose.GetLocation(), Pose.GetRotation());
	}

	Hour = FMath::Fmod(Hour + DeltaSeconds * HoursPerSecond, 24.0);
	Rain = FMath::FInterpConstantTo(Rain, TargetRain, DeltaSeconds, 0.05);
	Wetness = FMath::Clamp(Wetness + DeltaSeconds * (Rain > 0.05 ? Rain * 0.03 : -0.006), 0.0, 1.0);
	const double Elevation = (Hour - 6.0) / 12.0 * 180.0; // 0° — рассвет, 90° — полдень
	Sun->SetWorldRotation(FRotator(-Elevation, 35, 0));
	Moon->SetWorldRotation(FRotator(-Elevation - 180, 50, 0));
	const float Day = float(FMath::Clamp(FMath::Sin(FMath::DegreesToRadians(Elevation)) * 5 + 0.3, 0.0, 1.0));
	Sun->SetIntensity(90000.f * Day * float(1 - 0.85 * Rain));
	Sun->SetVisibility(Day > 0.f);
	Moon->SetVisibility(Day < 0.5f);
	// Утром и вечером дымка гуще, днём воздух прозрачный.
	const double Low = 1 - FMath::Clamp(FMath::Abs(Elevation - 90) < 90 ? FMath::Sin(FMath::DegreesToRadians(Elevation)) * 1.8 : 0.0, 0.0, 1.0);
	Fog->SetFogDensity(float(0.004 + 0.008 * Low + 0.03 * Rain));
	Mist->SetHeightFogExtinction(float(0.6 + 3.0 * Low + 1.5 * Rain));
	Mist->SetRadialFogExtinction(float(0.15 + 0.5 * Low));
	if (FMath::Abs(float(Wetness) - AppliedWetness) > 0.01f)
	{
		AppliedWetness = float(Wetness);
		for (UMaterialInstanceDynamic* Mid : WetMaterials) { Mid->SetScalarParameterValue(TEXT("Wetness"), AppliedWetness); }
	}
}
