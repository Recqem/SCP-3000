#include "ApexCarModel.h"
#include "ApexCommon.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/TextureRenderTarget2D.h"
#include "GameFramework/Actor.h"
#include "Kismet/KismetRenderingLibrary.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"

static const TCHAR* GCorner[] = {TEXT("FL"), TEXT("FR"), TEXT("RL"), TEXT("RR")};
static const TCHAR* GLive[] = {TEXT("TailLamp"), TEXT("HeadLamp"), TEXT("DRL"), TEXT("Ambient"), TEXT("Cluster"), TEXT("Screen"), TEXT("Glass"), TEXT("GlassDark"), TEXT("LightGlass"), TEXT("LightRed")};

static UStaticMesh* FindMesh(const FString& Id, const FString& Node)
{
	const FString Name = FString::Printf(TEXT("SM_%s_%s"), *Id, *Node);
	const FString Package = FString::Printf(TEXT("/Game/Cars/%s/%s"), *Id, *Name);
	return FPackageName::DoesPackageExist(Package) ? LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s.%s"), *Package, *Name)) : nullptr;
}

UStaticMeshComponent* UApexCarModel::Piece(int32 Index, bool bGlass)
{
	TArray<TObjectPtr<UStaticMeshComponent>>& List = bGlass ? Clear : Solid;
	if (List.Num() < NumPieces) { List.SetNum(NumPieces); }
	if (!List[Index])
	{
		UStaticMeshComponent* Created = NewObject<UStaticMeshComponent>(GetOwner());
		Created->SetMobility(EComponentMobility::Movable);
		Created->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Created->SetupAttachment(this);
		Created->SetCastShadow(!bGlass);
		Created->RegisterComponent();
		List[Index] = Created;
	}
	return List[Index];
}

void UApexCarModel::Fill(int32 Index, const FString& Id, const FString& Node, UMaterialInstanceDynamic* Paint, bool bGlass)
{
	UStaticMesh* Mesh = Id.IsEmpty() ? nullptr : FindMesh(Id, bGlass ? Node + TEXT("_Glass") : Node);
	const TArray<TObjectPtr<UStaticMeshComponent>>& List = bGlass ? Clear : Solid;
	if (!Mesh && (List.Num() < NumPieces || !List[Index])) { return; }
	UStaticMeshComponent* Part = Piece(Index, bGlass);
	Part->EmptyOverrideMaterials();
	Part->SetStaticMesh(Mesh);
	if (!Mesh) { return; }
	const int32 PaintSlot = Part->GetMaterialIndex(TEXT("Paint"));
	if (PaintSlot != INDEX_NONE) { Part->SetMaterial(PaintSlot, Paint); }
	for (const TCHAR* Name : GLive)
	{
		const int32 Slot = Part->GetMaterialIndex(Name);
		if (Slot == INDEX_NONE) { continue; }
		TObjectPtr<UMaterialInstanceDynamic>& Shared = Slots.FindOrAdd(Name);
		if (!Shared) { Shared = UMaterialInstanceDynamic::Create(Part->GetMaterial(Slot), this); }
		Part->SetMaterial(Slot, Shared);
	}
}

void UApexCarModel::Load(const apex::CarSpec& Car, const std::string& WheelSet, UMaterialInstanceDynamic* Paint)
{
	const std::string Set = WheelSet.empty() ? Car.id : WheelSet;
	if (Loaded != Car.id)
	{
		Loaded = Car.id;
		Slots.Reset();
		LoadedWheels.clear();
		Rig = apex::FindRig(Car.id);
		const FString Id = UTF8_TO_TCHAR(Car.id.c_str());
		Fill(BodyPiece, Id, TEXT("Body"), Paint, false);
		Fill(BodyPiece, Id, TEXT("Body"), Paint, true);
		bBody = Solid.Num() == NumPieces && Solid[BodyPiece] && Solid[BodyPiece]->GetStaticMesh();
		for (int32 i = 0; i < apex::kCarParts; ++i)
		{
			const FString Node = UTF8_TO_TCHAR(apex::PartName(apex::CarPart(i)));
			for (const bool bGlass : {false, true}) { Fill(FirstPart + i, Rig ? Id : FString(), Node, Paint, bGlass); }
		}
		Opened = 0;
		bOpen = false;
		if (UMaterialInstanceDynamic* Cluster = Slots.FindRef(TEXT("Cluster")))
		{
			Cluster->SetScalarParameterValue(TEXT("Style"), Rig ? float(Rig->cluster) : 0.f);
			Cluster->SetScalarParameterValue(TEXT("Redline"), float(Car.redlineRpm));
			Cluster->SetScalarParameterValue(TEXT("MaxSpeed"), 330.f);
		}
		for (USceneCaptureComponent2D* Capture : Mirrors) { if (Capture) { Capture->DestroyComponent(); } }
		Mirrors.Reset();
		MirrorGlass.Reset();
		SetHeadlights(Lights);
	}
	if (LoadedWheels != Set)
	{
		LoadedWheels = Set;
		const FString Id = UTF8_TO_TCHAR(Set.c_str());
		for (int32 i = 0; i < 4; ++i)
		{
			Fill(FirstWheel + i, Id, FString(TEXT("Wheel_")) + GCorner[i], Paint, false);
			Fill(FirstCaliper + i, Id, FString(TEXT("Caliper_")) + GCorner[i], Paint, false);
		}
		bWheels = Solid.Num() == NumPieces && Solid[FirstWheel] && Solid[FirstWheel]->GetStaticMesh();
		// Диски с другой машины подгоняются под радиус шины этой.
		const apex::CarSpec* Donor = apex::FindCar(Set);
		WheelScale = Donor ? Car.wheelRadius / Donor->wheelRadius : 1.0;
	}
}

void UApexCarModel::Place(int32 Index, const FVector& Location, const FQuat& Rotation, double Scale)
{
	for (const TArray<TObjectPtr<UStaticMeshComponent>>* List : {&Solid, &Clear})
	{
		if (List->Num() < NumPieces || !(*List)[Index]) { continue; }
		(*List)[Index]->SetRelativeLocationAndRotation(Location, Rotation);
		(*List)[Index]->SetRelativeScale3D(FVector(Scale, Scale, Scale));
	}
}

void UApexCarModel::Pose(const apex::VehicleSim& Sim, float Throttle, float Brake, float DeltaSeconds)
{
	if (bWheels)
	{
		const FVector Origin = GetRelativeLocation(); // колёса считаются от центра масс, узлы — от земли
		const double Steer = FMath::RadiansToDegrees(Sim.SteerAngle());
		for (int32 i = 0; i < 4; ++i)
		{
			const apex::WheelState& W = Sim.wheels[i];
			const apex::Vec3 Mount = Sim.WheelMount(i);
			const FVector At = FVector(Mount.x, Mount.y, Mount.z - (apex::VehicleSim::kSuspTravel - W.compression)) * 100.0 - Origin;
			const FQuat Turn = FRotator(0, i < 2 ? Steer : 0.0, 0).Quaternion();
			Place(FirstWheel + i, At, Turn * FQuat(FVector::YAxisVector, W.spinAngle), WheelScale);
			Place(FirstCaliper + i, At, Turn, WheelScale); // суппорт поворачивает, но не вращается
		}
	}
	if (!bBody || !Rig) { return; }
	if (FMath::Abs(Sim.wheels[2].omega) > 6) { bOpen = false; } // на ходу двери закрываются
	Opened = FMath::FInterpConstantTo(Opened, bOpen ? 1.f : 0.f, DeltaSeconds, 1.1f);
	const double Swing = apex::SmoothStep(0, 1, Opened);
	for (int32 i = 0; i < apex::kCarParts; ++i)
	{
		const apex::CarPart Part = apex::CarPart(i);
		const double Amount = Part == apex::CarPart::SteeringWheel ? Sim.SteerAngle() / Sim.car.maxSteer : Part == apex::CarPart::Throttle ? Throttle : Part == apex::CarPart::Brake ? Brake : Swing;
		const apex::AxisAngle Turn = apex::PartPose(*Rig, Part, Amount);
		const apex::Vec3& P = Rig->pivot[i];
		Place(FirstPart + i, FVector(P.x, P.y, P.z) * 100.0, FQuat(FVector(Turn.axis.x, Turn.axis.y, Turn.axis.z), Turn.angle));
	}
	Glow(TEXT("TailLamp"), Brake > 0.02f ? 6.f : 0.15f + 1.25f * Lights);
	if (UMaterialInstanceDynamic* Cluster = Slots.FindRef(TEXT("Cluster")))
	{
		Cluster->SetScalarParameterValue(TEXT("Speed"), float(FMath::Abs(Sim.wheels[2].omega * Sim.car.wheelRadius) * 3.6)); // спидометр меряет колесо
		Cluster->SetScalarParameterValue(TEXT("Rpm"), float(Sim.Rpm()));
		Cluster->SetScalarParameterValue(TEXT("Gear"), float(Sim.gear));
	}
}

void UApexCarModel::Glow(const TCHAR* Slot, float Value)
{
	if (UMaterialInstanceDynamic* Material = Slots.FindRef(Slot)) { Material->SetScalarParameterValue(TEXT("Glow"), Value); }
}

void UApexCarModel::SetHeadlights(float Level)
{
	Lights = Level;
	const bool bOn = Level > 0.5f;
	Glow(TEXT("HeadLamp"), 0.05f + 14.f * Level);
	Glow(TEXT("DRL"), bOn ? 3.f : 7.f);
	Glow(TEXT("Ambient"), bOn ? 2.5f : 0.8f);
	Glow(TEXT("Cluster"), bOn ? 1.f : 3.f); // днём экраны ярче, ночью не слепят
	Glow(TEXT("Screen"), bOn ? 0.8f : 2.5f);
}

void UApexCarModel::SetLook(const apex::DirtModel& Dirt, float Rain)
{
	for (const TCHAR* Name : {TEXT("Glass"), TEXT("GlassDark"), TEXT("LightGlass"), TEXT("LightRed")})
	{
		if (UMaterialInstanceDynamic* Material = Slots.FindRef(Name))
		{
			Material->SetScalarParameterValue(TEXT("Wetness"), FMath::Max(float(Dirt.wet) * 0.5f, Rain));
			Material->SetScalarParameterValue(TEXT("Dirt"), float(Dirt.dirt) * 0.6f);
		}
	}
}

void UApexCarModel::BuildMirrors()
{
	const apex::Vec3& Side = Rig->mirror;
	const apex::Vec3& Inner = Rig->innerMirror;
	const FVector At[] = {FVector(Side.x - 0.10, Side.y, Side.z), FVector(Side.x - 0.10, -Side.y, Side.z), FVector(Inner.x - 0.04, 0, Inner.z)};
	const double Yaw[] = {-171.0, 171.0, 180.0};
	const int32 Owner[] = {FirstPart + int32(apex::CarPart::DoorFL), FirstPart + int32(apex::CarPart::DoorFR), int32(BodyPiece)};
	Pictures.SetNum(3);
	for (int32 i = 0; i < 3; ++i)
	{
		if (!Pictures[i]) { Pictures[i] = UKismetRenderingLibrary::CreateRenderTarget2D(this, i == 2 ? 768 : 512, i == 2 ? 192 : 320, RTF_RGBA8); }
		USceneCaptureComponent2D* Capture = NewObject<USceneCaptureComponent2D>(GetOwner());
		Capture->SetupAttachment(this);
		Capture->bCaptureEveryFrame = false;
		Capture->bCaptureOnMovement = false;
		Capture->CaptureSource = ESceneCaptureSource::SCS_FinalColorLDR;
		Capture->TextureTarget = Pictures[i];
		Capture->FOVAngle = i == 2 ? 38.f : 48.f;
		Capture->RegisterComponent();
		Capture->SetRelativeLocationAndRotation(At[i] * 100.0, FRotator(-1.5, Yaw[i], 0));
		if (i == 2) { Capture->HideActorComponents(GetOwner()); } // салон и заднее стекло не загораживают обзор
		Mirrors.Add(Capture);

		UStaticMeshComponent* Holder = Solid[Owner[i]];
		const int32 Slot = Holder ? Holder->GetMaterialIndex(TEXT("Mirror")) : INDEX_NONE;
		if (Slot == INDEX_NONE) { continue; }
		UMaterialInstanceDynamic* Material = ApexUE::MakeMaterial(this, TEXT("M_ApexMirror"), FLinearColor::White, 0.05f);
		Material->SetTextureParameterValue(TEXT("Reflection"), Pictures[i]);
		Holder->SetMaterial(Slot, Material);
		MirrorGlass.Add(Material);
	}
}

void UApexCarModel::DrawMirrors()
{
	if (!HasCockpit()) { return; }
	if (!Mirrors.Num()) { BuildMirrors(); }
	NextMirror = (NextMirror + 1) % Mirrors.Num();
	Mirrors[NextMirror]->CaptureScene();
}
