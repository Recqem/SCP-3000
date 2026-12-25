#include "ApexSurface.h"
#include "ApexCommon.h"
#include "ApexWorld.h"
#include "Camera/PlayerCameraManager.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "ProceduralMeshComponent.h"

AApexSurface::AApexSurface()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PostUpdateWork; // после машин и камеры
	SetRootComponent(CreateDefaultSubobject<USceneComponent>(TEXT("Root")));
}

UProceduralMeshComponent* AApexSurface::MakeMesh()
{
	UProceduralMeshComponent* Mesh = NewObject<UProceduralMeshComponent>(this);
	Mesh->SetupAttachment(RootComponent);
	Mesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Mesh->SetCastShadow(false);
	Mesh->RegisterComponent();
	return Mesh;
}

void AApexSurface::Upload(UProceduralMeshComponent* Mesh, const apex::SurfaceMesh& Data, UMaterialInstanceDynamic* Material, bool bUpdate)
{
	const int32 Num = int32(Data.vertices.size());
	if (Num == 0) { Mesh->ClearAllMeshSections(); return; }
	TArray<FVector> Vertices, Normals;
	TArray<FLinearColor> Colors;
	Vertices.Reserve(Num); Normals.Reserve(Num); Colors.Reserve(Num);
	for (int32 i = 0; i < Num; ++i)
	{
		Vertices.Add(ApexUE::ToCm(Data.vertices[i]));
		Normals.Add(FVector(Data.normals[i].x, Data.normals[i].y, Data.normals[i].z));
		Colors.Add(FLinearColor(1, 1, 1, float(Data.alpha[i])));
	}
	if (bUpdate)
	{
		Mesh->UpdateMeshSection_LinearColor(0, Vertices, Normals, TArray<FVector2D>(), Colors, TArray<FProcMeshTangent>());
		return;
	}
	TArray<int32> Triangles;
	Triangles.Append(Data.triangles.data(), int32(Data.triangles.size()));
	Mesh->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, TArray<FVector2D>(), Colors, TArray<FProcMeshTangent>(), false);
	Mesh->SetMaterial(0, Material);
}

void AApexSurface::Init(AApexWorld* InWorld)
{
	World = InWorld;
	GrassMaterial = ApexUE::MakeMaterial(this, TEXT("M_ApexGrass"), FLinearColor(0.07f, 0.13f, 0.025f), 0.8f);
	SkidMaterial = ApexUE::MakeMaterial(this, TEXT("M_ApexSkid"), FLinearColor(0.006f, 0.006f, 0.007f), 0.75f);
	RainMaterial = ApexUE::MakeMaterial(this, TEXT("M_ApexRain"), FLinearColor(0.75f, 0.82f, 0.9f), 0.1f);
	RainMesh = MakeMesh();
	SprayMaterials = {ApexUE::MakeMaterial(this, TEXT("M_ApexSpray"), FLinearColor(0.72f, 0.76f, 0.80f), 0.6f), ApexUE::MakeMaterial(this, TEXT("M_ApexDust"), FLinearColor(0.30f, 0.24f, 0.17f), 1.f), ApexUE::MakeMaterial(this, TEXT("M_ApexFallenLeaf"), FLinearColor(0.42f, 0.16f, 0.03f), 0.7f)};
	for (int32 i = 0; i < apex::SprayField::Kinds; ++i) { SprayMeshes.Add(MakeMesh()); }
	BuildWater();
}

void AApexSurface::BuildWater()
{
	constexpr int32 Segments = 96;
	const apex::RoadNetwork& Net = World->Net;
	apex::SurfaceMesh Disc;
	const double Level = Net.LakeLevel();
	Disc.vertices.push_back({Net.kLakeX, Net.kLakeY, Level});
	for (int32 i = 0; i < Segments; ++i)
	{
		const double A = 2 * apex::kPi * i / Segments;
		Disc.vertices.push_back({Net.kLakeX + FMath::Cos(A) * Net.kLakeRadius, Net.kLakeY + FMath::Sin(A) * Net.kLakeRadius, Level});
		for (int32 Index : {0, (i + 1) % Segments + 1, i + 1}) { Disc.triangles.push_back(Index); }
	}
	Disc.normals.assign(Disc.vertices.size(), {0, 0, 1});
	Disc.alpha.assign(Disc.vertices.size(), 1);
	WaterMesh = MakeMesh();
	WaterMaterial = ApexUE::MakeMaterial(this, TEXT("M_ApexWater"), FLinearColor(0.008f, 0.035f, 0.045f), 0.04f);
	Upload(WaterMesh, Disc, WaterMaterial, false);
}

void AApexSurface::SetFoliageQuality(int32 Level)
{
#if PLATFORM_ANDROID
	Level = 0;
#endif
	static const int32 Radii[] = {0, 2, 3, 4, 5, 6}; // плитки по 16 м
	static const double Densities[] = {0, 0.25, 0.45, 0.7, 0.9, 1};
	const int32 Index = FMath::Clamp(Level, 0, 5);
	if (Radii[Index] == Radius && Densities[Index] == Density) { return; }
	Radius = Radii[Index];
	Density = Densities[Index];
	for (const FTile& Tile : Tiles) { GrassMeshes[Tile.Slot]->ClearAllMeshSections(); FreeSlots.push_back(Tile.Slot); }
	Tiles.clear();
	Pending.clear();
}

void AApexSurface::TickGrass(const FVector& Camera, double Now)
{
	if (Radius == 0) { return; }
	const apex::GrassField::Key Center = apex::GrassField::TileOf(Camera.X * 0.01, Camera.Y * 0.01);
	auto Distance2 = [&Center](const apex::GrassField::Key& K) { return (K.x - Center.x) * (K.x - Center.x) + (K.y - Center.y) * (K.y - Center.y); };
	// Гистерезис в одну плитку: на границе ничего не мигает.
	for (size_t i = 0; i < Tiles.size();)
	{
		if (Distance2(Tiles[i].Key) <= (Radius + 1) * (Radius + 1)) { ++i; continue; }
		GrassMeshes[Tiles[i].Slot]->ClearAllMeshSections();
		FreeSlots.push_back(Tiles[i].Slot);
		Tiles[i] = Tiles.back();
		Tiles.pop_back();
	}
	auto FindTile = [this](const apex::GrassField::Key& K) { for (const FTile& T : Tiles) { if (T.Key == K) { return T.Slot; } } return int32(INDEX_NONE); };

	for (const apex::GrassField::Key& K : Grass.TakeDirty())
	{
		if (std::find(Pending.begin(), Pending.end(), K) == Pending.end()) { Pending.push_back(K); }
	}
	// Не больше трёх плиток за кадр; ближние первыми.
	int32 Budget = 3;
	while (Budget > 0 && !Pending.empty())
	{
		const apex::GrassField::Key K = Pending.front();
		Pending.erase(Pending.begin());
		const int32 Slot = FindTile(K);
		if (Slot == INDEX_NONE) { continue; } // построится с вмятинами, когда попадёт в радиус
		Upload(GrassMeshes[Slot], Grass.BuildTile(World->Net, K, Density, Now), GrassMaterial, GrassMeshes[Slot]->GetNumSections() > 0);
		--Budget;
	}
	for (; Budget > 0; --Budget)
	{
		apex::GrassField::Key Best{0, 0};
		int32 BestDistance = MAX_int32;
		for (int32 y = -Radius; y <= Radius; ++y)
		{
			for (int32 x = -Radius; x <= Radius; ++x)
			{
				const apex::GrassField::Key K{Center.x + x, Center.y + y};
				const int32 D = x * x + y * y;
				if (D <= Radius * Radius && D < BestDistance && FindTile(K) == INDEX_NONE) { Best = K; BestDistance = D; }
			}
		}
		if (BestDistance == MAX_int32) { break; }
		int32 Slot = 0;
		if (FreeSlots.empty()) { Slot = GrassMeshes.Add(MakeMesh()); }
		else { Slot = FreeSlots.back(); FreeSlots.pop_back(); }
		Upload(GrassMeshes[Slot], Grass.BuildTile(World->Net, Best, Density, Now), GrassMaterial, false);
		Tiles.push_back({Best, Slot});
	}
	// Примятая трава понемногу поднимается: обновляем плитки по кругу.
	if (Now > NextRefresh && !Tiles.empty() && Grass.Marks() > 0)
	{
		NextRefresh = Now + 0.25;
		RefreshIndex = (RefreshIndex + 1) % int32(Tiles.size());
		if (RefreshIndex == 0) { Grass.Forget(Now); }
		Pending.push_back(Tiles[RefreshIndex].Key);
	}
}

void AApexSurface::TickSkids()
{
	for (apex::SkidMarks::Chunk& Chunk : Skids.chunks)
	{
		if (!Chunk.dirty) { continue; }
		Chunk.dirty = false;
		// Слот переиспользуется по кругу: ядро хранит не больше kMaxChunks последних кусков.
		const int32 Slot = int32(Chunk.id % apex::SkidMarks::kMaxChunks);
		while (SkidMeshes.Num() <= Slot) { SkidMeshes.Add(MakeMesh()); }
		Upload(SkidMeshes[Slot], Chunk.mesh, SkidMaterial, false);
	}
}

void AApexSurface::TickSpray(const FVector& Camera, float DeltaSeconds)
{
	Spray.Step(DeltaSeconds);
	for (int32 i = 0; i < apex::SprayField::Kinds; ++i) { Upload(SprayMeshes[i], Spray.Build(apex::SprayField::Kind(i), ApexUE::ToM(Camera)), SprayMaterials[i], false); }
}

void AApexSurface::Ripple(const apex::Vec3& Point, double Strength)
{
	const FVector4f& Last = Rings[(NextRing + 3) % 4];
	if (Last.Z > 0.f && Last.W < 0.18f) { return; } // четырёх колец хватает, если пускать их не чаще
	Rings[NextRing] = FVector4f(float(Point.x * 100), float(Point.y * 100), float(FMath::Clamp(Strength, 0.0, 1.0)), 0.f);
	NextRing = (NextRing + 1) % 4;
}

void AApexSurface::TickRipples(float DeltaSeconds)
{
	static const FName Names[] = {TEXT("R0"), TEXT("R1"), TEXT("R2"), TEXT("R3")};
	for (int32 i = 0; i < 4; ++i)
	{
		Rings[i].W += DeltaSeconds;
		const FLinearColor Value(Rings[i].X, Rings[i].Y, Rings[i].W < 2.5f ? Rings[i].Z : 0.f, Rings[i].W);
		WaterMaterial->SetVectorParameterValue(Names[i], Value);
		World->RoadMaterial->SetVectorParameterValue(Names[i], Value);
	}
	World->RoadMaterial->SetScalarParameterValue(TEXT("Rain"), float(World->Rain));
}

void AApexSurface::TickRain(const FVector& Camera, double Now, float DeltaSeconds)
{
	WaterMaterial->SetScalarParameterValue(TEXT("Rain"), float(World->Rain)); // в дождь волны круче и видны капли
	const bool bShow = World->Rain > 0.05;
	const FVector Velocity = (Camera - LastCamera) / FMath::Max(DeltaSeconds, 0.001f);
	LastCamera = Camera;
	if (!bShow)
	{
		if (bRainVisible) { RainMesh->ClearAllMeshSections(); bRainVisible = false; }
		return;
	}
	bRainVisible = true;
	// Рывок камеры (смена вида, телепорт) не должен растянуть капли.
	const FVector Smooth = Velocity.Size() > 15000.0 ? FVector::ZeroVector : Velocity;
	Upload(RainMesh, apex::BuildRain(Now, ApexUE::ToM(Camera), ApexUE::ToM(Smooth), World->Rain, PLATFORM_ANDROID ? 250 : 1500), RainMaterial, false);
}

void AApexSurface::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	const APlayerController* Controller = GetWorld()->GetFirstPlayerController();
	if (!World || !Controller || !Controller->PlayerCameraManager) { return; }
	const FVector Camera = Controller->PlayerCameraManager->GetCameraLocation();
	const double Now = GetWorld()->GetTimeSeconds();
	TickGrass(Camera, Now);
	TickSkids();
	TickSpray(Camera, DeltaSeconds);
	TickRipples(DeltaSeconds);
	TickRain(Camera, Now, DeltaSeconds);
}
