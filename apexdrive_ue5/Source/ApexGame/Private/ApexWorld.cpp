#include "ApexWorld.h"
#include "ApexCommon.h"
#include "ApexSurface.h"
#include "Async/ParallelFor.h"
#include "Components/DirectionalLightComponent.h"
#include "Components/ExponentialHeightFogComponent.h"
#include "Components/HierarchicalInstancedStaticMeshComponent.h"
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
}

FString AApexWorld::RoadName(const std::string& Id)
{
	static const TMap<FString, FString> Names = {{TEXT("ring"), TEXT("Хайвей")}, {TEXT("circuit"), TEXT("Трасса Apex Ring")}, {TEXT("city"), TEXT("Центр города")},
		{TEXT("drag"), TEXT("Драг-полоса")}, {TEXT("touge"), TEXT("Серпантин")}};
	const FString Key = UTF8_TO_TCHAR(Id.c_str());
	const FString* Found = Names.Find(Key);
	return Found ? *Found : Key;
}

void AApexWorld::Build()
{
	Fog->SetVolumetricFog(true);
	if (UMaterialInterface* Cloud = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/EngineSky/VolumetricClouds/m_SimpleVolumetricCloud_Inst.m_SimpleVolumetricCloud_Inst")))
	{
		Clouds->SetMaterial(Cloud);
	}
	BuildTerrain();
	BuildRoads();
	Scatter();
	Surface = GetWorld()->SpawnActor<AApexSurface>();
	Surface->Init(this);
}

void AApexWorld::BuildTerrain()
{
	constexpr int32 Tiles = 20, Quads = 25;
	constexpr double Cell = apex::RoadNetwork::kHalfSize * 2 / (Tiles * Quads); // 8 м
	UMaterialInstanceDynamic* Ground = ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), FLinearColor(0.055f, 0.095f, 0.025f), 0.95f);
	WetMaterials.Add(Ground);
	// Высоты считаем один раз с запасом в одну ячейку: общие нормали без швов между плитками.
	constexpr int32 Side = Tiles * Quads + 3;
	TArray<double> Height;
	Height.SetNumUninitialized(Side * Side);
	auto Coord = [](int32 i) { return -apex::RoadNetwork::kHalfSize + (i - 1) * Cell; };
	ParallelFor(Side, [&](int32 Y) { for (int32 X = 0; X < Side; ++X) { Height[Y * Side + X] = Net.TerrainHeight(Coord(X), Coord(Y)); } });

	for (int32 TY = 0; TY < Tiles; ++TY)
	{
		for (int32 TX = 0; TX < Tiles; ++TX)
		{
			TArray<FVector> V, N;
			TArray<FVector2D> UV;
			TArray<int32> Tri;
			for (int32 y = 0; y <= Quads; ++y)
			{
				for (int32 x = 0; x <= Quads; ++x)
				{
					const int32 X = TX * Quads + x + 1, Y = TY * Quads + y + 1;
					V.Add(FVector(Coord(X), Coord(Y), Height[Y * Side + X]) * 100.0);
					N.Add(FVector(Height[Y * Side + X - 1] - Height[Y * Side + X + 1], Height[(Y - 1) * Side + X] - Height[(Y + 1) * Side + X], 2 * Cell).GetSafeNormal());
					UV.Add(FVector2D(Coord(X), Coord(Y)) / 4.0);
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
			Mesh->CreateMeshSection_LinearColor(0, V, Tri, N, UV, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), true);
			Mesh->SetMaterial(0, Ground);
			Meshes.Add(Mesh);
		}
	}
}

void AApexWorld::BuildRoads()
{
	UMaterialInstanceDynamic* Asphalt = ApexUE::MakeMaterial(this, TEXT("M_ApexRoad"), FLinearColor(0.028f, 0.028f, 0.030f), 0.82f);
	UMaterialInstanceDynamic* Lines = ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), FLinearColor(0.75f, 0.75f, 0.70f), 0.6f);
	UMaterialInstanceDynamic* Steel = ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), FLinearColor(0.45f, 0.46f, 0.48f), 0.4f, 0.9f);
	WetMaterials.Add(Asphalt);
	UHierarchicalInstancedStaticMeshComponent* Rails = MakeInstances(TEXT("/Game/Env/SM_Rail"), TEXT("/Engine/BasicShapes/Cube.Cube"), Steel, true);

	for (int32 r = 0; r < int32(Net.Roads().size()); ++r)
	{
		const apex::Road& Road = Net.Roads()[r];
		const int32 Num = int32(Road.samples.size()), Spans = Road.closed ? Num : Num - 1;
		UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this);
		Mesh->SetupAttachment(RootComponent);
		Mesh->SetCollisionProfileName(TEXT("BlockAll"));
		Mesh->RegisterComponent();
		Meshes.Add(Mesh);
		// Полоса [L0..L1] вдоль дороги; bDashed — прерывистая осевая 3+6 м.
		auto Strip = [&](int32 Section, double L0, double L1, double Lift, bool bDashed, UMaterialInstanceDynamic* Material, bool bCollide)
		{
			TArray<FVector> V, N;
			TArray<FVector2D> UV;
			TArray<int32> Tri;
			for (int32 i = 0; i <= Spans; ++i)
			{
				const apex::RoadSample& P = Road.samples[i % Num];
				const double Sn = FMath::Sin(P.heading), Cs = FMath::Cos(P.heading);
				for (double L : {L0, L1})
				{
					const double X = P.x - Sn * L, Y = P.y + Cs * L;
					V.Add(FVector(X, Y, Net.BaseHeight(X, Y) + Lift) * 100.0);
					N.Add(FVector::UpVector);
					UV.Add(FVector2D(L, i * Road.step) / 4.0);
				}
				if (i < Spans && (!bDashed || FMath::Fmod(i * Road.step, 9.0) < 3.0))
				{
					const int32 A = i * 2; // A слева, A+1 справа
					Tri.Append({A, A + 1, A + 2, A + 2, A + 1, A + 3});
				}
			}
			Mesh->CreateMeshSection_LinearColor(Section, V, Tri, N, UV, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), bCollide);
			Mesh->SetMaterial(Section, Material);
		};
		const double Half = Road.width * 0.5, Lift = 0.04 + r * 0.004; // слои не мерцают на перекрёстках
		Strip(0, -Half, Half, Lift, false, Asphalt, true);
		Strip(1, -0.08, 0.08, Lift + 0.05, true, Lines, false);
		Strip(2, -Half + 0.3, -Half + 0.45, Lift + 0.05, false, Lines, false);
		Strip(3, Half - 0.45, Half - 0.3, Lift + 0.05, false, Lines, false);

		// Отбойники на внешней стороне поворотов, кроме мест съездов.
		TArray<FTransform> Rail;
		for (int32 i = 0; i < Spans; i += 2)
		{
			const apex::RoadSample& P = Road.samples[i];
			if (FMath::Abs(P.curvature) < 0.004) { continue; }
			const double L = (P.curvature > 0 ? -1 : 1) * (Half + 2.2);
			const double X = P.x - FMath::Sin(P.heading) * L, Y = P.y + FMath::Cos(P.heading) * L;
			bool bJunction = false;
			for (int32 o = 0; o < int32(Net.Roads().size()) && !bJunction; ++o)
			{
				const apex::RoadHit Hit = Net.Nearest(X, Y, o);
				bJunction = Hit.road >= 0 && Hit.distance < Net.Roads()[o].width * 0.5 + (o == r ? 1.5 : 2.0);
			}
			if (bJunction) { continue; }
			Rail.Add(FTransform(FRotator(0, FMath::RadiansToDegrees(P.heading), 0), FVector(X, Y, Net.TerrainHeight(X, Y) + 0.45) * 100.0, FVector(Road.step * 2.1, 0.12, 0.7)));
		}
		Rails->AddInstances(Rail, false, true);
	}
}

UHierarchicalInstancedStaticMeshComponent* AApexWorld::MakeInstances(const TCHAR* CustomPath, const TCHAR* EngineMesh, UMaterialInstanceDynamic* Material, bool bCollide)
{
	UHierarchicalInstancedStaticMeshComponent* Out = NewObject<UHierarchicalInstancedStaticMeshComponent>(this);
	Out->SetupAttachment(RootComponent);
	Out->SetCollisionProfileName(bCollide ? TEXT("BlockAll") : TEXT("NoCollision"));
	UStaticMesh* Mesh = nullptr;
	if (FPackageName::DoesPackageExist(CustomPath))
	{
		Mesh = LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s.%s"), CustomPath, *FPackageName::GetShortName(CustomPath)));
	}
	if (!Mesh)
	{
		Mesh = LoadObject<UStaticMesh>(nullptr, EngineMesh);
		Out->SetMaterial(0, Material);
	}
	Out->SetStaticMesh(Mesh);
	Out->SetCullDistances(80000, 120000);
	Out->RegisterComponent();
	Instances.Add(Out);
	return Out;
}

void AApexWorld::Scatter()
{
	UHierarchicalInstancedStaticMeshComponent* Trunks = MakeInstances(TEXT("/Game/Env/SM_Tree"), TEXT("/Engine/BasicShapes/Cylinder.Cylinder"),
		ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), FLinearColor(0.07f, 0.045f, 0.03f), 0.95f), true);
	const bool bRealTrees = FPackageName::DoesPackageExist(TEXT("/Game/Env/SM_Tree"));
	UHierarchicalInstancedStaticMeshComponent* Crowns = MakeInstances(TEXT("/Game/Env/SM_Crown"), TEXT("/Engine/BasicShapes/Cone.Cone"),
		ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), FLinearColor(0.02f, 0.06f, 0.015f), 0.9f), false);
	UHierarchicalInstancedStaticMeshComponent* Buildings = MakeInstances(TEXT("/Game/Env/SM_Building"), TEXT("/Engine/BasicShapes/Cube.Cube"),
		ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), FLinearColor(0.32f, 0.31f, 0.30f), 0.55f), true);

	FRandomStream Rng(2026);
	TArray<FTransform> TreeT, CrownT, BuildT;
	auto Clearance = [&](double X, double Y)
	{
		const apex::RoadHit Hit = Net.Nearest(X, Y);
		return Hit.road < 0 ? apex::RoadNetwork::kSearch : Hit.distance - Net.Roads()[Hit.road].width * 0.5;
	};
	// Город: кварталы вокруг городской петли.
	for (double X = -1130; X < -80; X += 46)
	{
		for (double Y = -860; Y < -20; Y += 46)
		{
			const double W = Rng.FRandRange(18, 30), D = Rng.FRandRange(18, 30);
			if (Clearance(X, Y) < FMath::Max(W, D) * 0.71 + 5) { continue; }
			const double Dist = FVector2D(X + 600, Y + 420).Size();
			const double H = FMath::Lerp(75.0, 9.0, FMath::Clamp(Dist / 520, 0.0, 1.0)) * Rng.FRandRange(0.6, 1.3);
			BuildT.Add(FTransform(FRotator::ZeroRotator, FVector(X, Y, Net.TerrainHeight(X, Y) + H * 0.5 - 6) * 100.0, FVector(W, D, H + 12)));
		}
	}
	for (int32 i = 0; i < 26000; ++i)
	{
		const double X = Rng.FRandRange(-1950, 1950), Y = Rng.FRandRange(-1950, 1950);
		const bool bCity = X > -1160 && X < -50 && Y > -890 && Y < 0;
		const double Forest = FMath::Sin(X / 190) * FMath::Cos(Y / 230) + 0.35 * FMath::Sin((X - Y) / 90); // рощи и поляны
		if (bCity || Forest < Rng.FRandRange(-0.3, 0.7) || Clearance(X, Y) < 9) { continue; }
		const double S = Rng.FRandRange(0.7, 1.5), Z = Net.TerrainHeight(X, Y);
		if (FVector2D(X - Net.kLakeX, Y - Net.kLakeY).Size() < Net.kLakeRadius + 6) { continue; }
		const FRotator Yaw(0, Rng.FRandRange(0, 360), 0);
		if (bRealTrees) { TreeT.Add(FTransform(Yaw, FVector(X, Y, Z) * 100.0, FVector(S))); continue; }
		TreeT.Add(FTransform(Yaw, FVector(X, Y, Z + 1.5 * S) * 100.0, FVector(0.32 * S, 0.32 * S, 4 * S)));
		CrownT.Add(FTransform(Yaw, FVector(X, Y, Z + 6.2 * S) * 100.0, FVector(3.4 * S, 3.4 * S, 7.5 * S)));
	}
	Buildings->AddInstances(BuildT, false, true);
	Trunks->AddInstances(TreeT, false, true);
	Crowns->AddInstances(CrownT, false, true);
	UE_LOG(LogApex, Display, TEXT("World: %d buildings, %d trees"), BuildT.Num(), TreeT.Num());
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

	static const TCHAR* Custom = TEXT("/Game/Cars/traffic/SM_traffic_Body");
	UStaticMesh* Imported = FPackageName::DoesPackageExist(Custom) ? LoadObject<UStaticMesh>(nullptr, TEXT("/Game/Cars/traffic/SM_traffic_Body.SM_traffic_Body")) : nullptr;
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	static const FLinearColor Colors[] = {FLinearColor(0.6f, 0.6f, 0.62f), FLinearColor(0.02f, 0.02f, 0.025f), FLinearColor(0.35f, 0.03f, 0.03f), FLinearColor(0.04f, 0.09f, 0.3f), FLinearColor(0.8f, 0.8f, 0.78f)};
	for (int32 i = 0; i < int32(Traffic.agents.size()); ++i)
	{
		UStaticMeshComponent* Car = NewObject<UStaticMeshComponent>(this);
		Car->SetMobility(EComponentMobility::Movable);
		Car->SetupAttachment(RootComponent);
		Car->SetStaticMesh(Imported ? Imported : Cube);
		if (!Imported)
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
		FTransform Pose = RoadPose(A.road, A.s, A.lateral, 0.72);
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
	Fog->SetFogDensity(float(0.006 + 0.03 * Rain));
	if (FMath::Abs(float(Wetness) - AppliedWetness) > 0.01f)
	{
		AppliedWetness = float(Wetness);
		for (UMaterialInstanceDynamic* Mid : WetMaterials) { Mid->SetScalarParameterValue(TEXT("Wetness"), AppliedWetness); }
	}
}
