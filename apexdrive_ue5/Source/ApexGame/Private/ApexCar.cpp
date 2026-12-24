#include "ApexCar.h"
#include "ApexCommon.h"
#include "ApexSurface.h"
#include "ApexWorld.h"
#include "Camera/CameraComponent.h"
#include "Components/BoxComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/SpringArmComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"
#include "ProceduralMeshComponent.h"
#include "UObject/ConstructorHelpers.h"

bool UApexEngineAudio::Init(int32& SampleRate)
{
	NumChannels = 1;
	Rate = float(SampleRate);
	return true;
}

void UApexEngineAudio::SetEngine(float Rpm, float Throttle, int32 Cylinders)
{
	TargetRpm = Rpm;
	TargetThrottle = Throttle;
	CylinderCount = Cylinders;
}

int32 UApexEngineAudio::OnGenerateAudio(float* OutAudio, int32 NumSamples)
{
	const float Rpm = TargetRpm, Throttle = TargetThrottle;
	const int32 Count = CylinderCount;
	for (int32 i = 0; i < NumSamples; ++i)
	{
		SmoothRpm += (Rpm - SmoothRpm) * 0.0008f;
		SmoothThrottle += (Throttle - SmoothThrottle) * 0.0006f;
		Phase = FMath::Frac(Phase + SmoothRpm / 120.0 / Rate); // один цикл = 2 оборота
		const float Cycle = float(Phase) * UE_TWO_PI;
		const float Fire = Cycle * Count;
		float V = 0.50f * FMath::Sin(Fire) + 0.28f * FMath::Sin(Fire * 0.5f + 0.6f) + 0.20f * FMath::Sin(Fire * 2.f + 1.1f) + 0.10f * FMath::Sin(Fire * 3.f) + 0.12f * FMath::Sin(Cycle * 2.f);
		Seed = Seed * 1664525u + 1013904223u;
		NoiseState += ((Seed >> 16) / 32768.f - 1.f - NoiseState) * 0.12f;
		V += NoiseState * (0.15f + 0.45f * SmoothThrottle);
		const float Drive = 1.2f + 2.2f * SmoothThrottle;
		OutAudio[i] = FMath::Tanh(V * Drive) * (0.10f + 0.16f * SmoothThrottle);
	}
	return NumSamples;
}

AApexCar::AApexCar()
{
	PrimaryActorTick.bCanEverTick = true;
	PrimaryActorTick.TickGroup = TG_PrePhysics;

	Box = CreateDefaultSubobject<UBoxComponent>(TEXT("Box"));
	Box->SetCollisionProfileName(TEXT("PhysicsActor"));
	Box->SetSimulatePhysics(true);
	Box->SetNotifyRigidBodyCollision(true);
	Box->SetLinearDamping(0.f);
	Box->SetAngularDamping(0.05f);
	Box->BodyInstance.bUseCCD = true;
	Box->OnComponentHit.AddDynamic(this, &AApexCar::OnHit);
	SetRootComponent(Box);

	Body = CreateDefaultSubobject<UProceduralMeshComponent>(TEXT("Body"));
	Body->SetupAttachment(Box);
	Body->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	CustomBody = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("CustomBody"));
	CustomBody->SetupAttachment(Box);
	CustomBody->SetCollisionEnabled(ECollisionEnabled::NoCollision);

	static ConstructorHelpers::FObjectFinder<UStaticMesh> Cylinder(TEXT("/Engine/BasicShapes/Cylinder.Cylinder"));
	for (int32 i = 0; i < 4; ++i)
	{
		UStaticMeshComponent* Wheel = CreateDefaultSubobject<UStaticMeshComponent>(*FString::Printf(TEXT("Wheel%d"), i));
		Wheel->SetupAttachment(Box);
		Wheel->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Wheel->SetStaticMesh(Cylinder.Object);
		Wheels.Add(Wheel);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		USpotLightComponent* Lamp = CreateDefaultSubobject<USpotLightComponent>(*FString::Printf(TEXT("Lamp%d"), i));
		Lamp->SetupAttachment(Box);
		Lamp->SetIntensityUnits(ELightUnits::Candelas);
		Lamp->SetIntensity(18000.f);
		Lamp->SetAttenuationRadius(9000.f);
		Lamp->SetInnerConeAngle(12.f);
		Lamp->SetOuterConeAngle(32.f);
		Lamp->SetVisibility(false);
		Lamps.Add(Lamp);
	}
	Arm = CreateDefaultSubobject<USpringArmComponent>(TEXT("Arm"));
	Arm->SetupAttachment(Box);
	Arm->bEnableCameraRotationLag = true;
	Arm->CameraRotationLagSpeed = 7.f;
	Arm->bInheritRoll = false;
	Arm->ProbeChannel = ECC_Camera;
	Camera = CreateDefaultSubobject<UCameraComponent>(TEXT("Camera"));
	Camera->SetupAttachment(Arm);
	Camera->bConstrainAspectRatio = false; // 21:9 и 32:9 без чёрных полос

	Audio = CreateDefaultSubobject<UApexEngineAudio>(TEXT("EngineAudio"));
	Audio->SetupAttachment(Box);
}

void AApexCar::Configure(const apex::CarSpec& Spec, const apex::OwnedCar& Setup, AApexWorld* InWorld)
{
	World = InWorld;
	const apex::Assists Keep = Sim.assists;
	Sim = apex::VehicleSim(Spec, Setup.tuning);
	Sim.assists = Keep;
	const apex::CarSpec& Car = Sim.car;
	Cylinders = Car.powerW > 380e3 ? 8 : Car.powerW > 200e3 ? 6 : 4;

	// Центр бокса = центр масс физической модели, поэтому силы ядра прикладываются без поправок.
	const double HalfHeight = Car.cgHeight - 0.17;
	Box->SetBoxExtent(FVector(Car.length * 0.5, Car.width * 0.5, HalfHeight) * 100.0);
	Box->SetMassOverrideInKg(NAME_None, float(Car.mass), true);

	const double Mid = Car.wheelbase * (0.5 - Car.frontWeight);
	Body->SetRelativeLocation(FVector(Mid * 100, 0, 0));
	CustomBody->SetRelativeLocation(FVector(Mid * 100, 0, -Car.cgHeight * 100));
	Pristine = apex::BuildBody(Car);
	Mesh = Pristine;
	if (!Paint) { Paint = ApexUE::MakeMaterial(this, TEXT("M_ApexPaint"), FLinearColor::Red); }
	if (!Rubber) { Rubber = ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), FLinearColor(0.012f, 0.012f, 0.012f), 0.85f); }
	UploadBody(true);

	// Готовая модель (Nanite, до 8K текстур) заменяет заготовку, если лежит по соглашению из Content/README.md.
	const FString Id = UTF8_TO_TCHAR(Car.id.c_str());
	const FString Package = FString::Printf(TEXT("/Game/Cars/%s/SM_%s_Body"), *Id, *Id);
	UStaticMesh* Imported = FPackageName::DoesPackageExist(Package) ? LoadObject<UStaticMesh>(nullptr, *FString::Printf(TEXT("%s.SM_%s_Body"), *Package, *Id)) : nullptr;
	CustomBody->SetStaticMesh(Imported);
	Body->SetVisibility(Imported == nullptr);

	for (int32 i = 0; i < 4; ++i)
	{
		const double D = Car.wheelRadius * 2;
		Wheels[i]->SetWorldScale3D(FVector(D, D, 0.27)); // цилиндр движка: 1x1x1 м
		Wheels[i]->SetMaterial(0, Rubber);
	}
	for (int32 i = 0; i < 2; ++i)
	{
		Lamps[i]->SetRelativeLocationAndRotation(FVector((Mid + Car.length * 0.49) * 100, (i ? 1 : -1) * Car.width * 34, (0.62 - Car.cgHeight) * 100), FRotator(-3, 0, 0));
	}
	Damage.Repair();
	Dirt = apex::DirtModel();
	ApplyPaint(Setup);
	CameraMode = 2;
	NextCamera();
}

void AApexCar::ApplyPaint(const apex::OwnedCar& Setup)
{
	if (!Paint) { return; }
	Paint->SetVectorParameterValue(TEXT("Color"), FLinearColor(Setup.color[0], Setup.color[1], Setup.color[2]));
	Paint->SetScalarParameterValue(TEXT("Metallic"), Setup.metallic);
	Paint->SetScalarParameterValue(TEXT("Roughness"), Setup.roughness);
	Paint->SetScalarParameterValue(TEXT("Livery"), float(Setup.livery));
	// У импортированной модели слот краски называется Paint, остальные слоты свои.
	const int32 Slot = CustomBody->GetMaterialIndex(TEXT("Paint"));
	if (Slot != INDEX_NONE) { CustomBody->SetMaterial(Slot, Paint); }
}

void AApexCar::UploadBody(bool bCreate)
{
	TArray<FVector> Vertices, Normals;
	TArray<FVector2D> UV;
	const int32 Num = int32(Mesh.vertices.size());
	Vertices.Reserve(Num); Normals.Reserve(Num); UV.Reserve(Num);
	for (int32 i = 0; i < Num; ++i)
	{
		Vertices.Add(ApexUE::ToCm(Mesh.vertices[i]));
		const apex::Vec3& N = Mesh.normals[i];
		Normals.Add(FVector(N.x, N.y, N.z));
		UV.Add(FVector2D(Pristine.vertices[i].x / Sim.car.length + 0.5, Pristine.vertices[i].y / Sim.car.width + 0.5));
	}
	if (bCreate)
	{
		TArray<int32> Triangles;
		Triangles.Append(Mesh.triangles.data(), int32(Mesh.triangles.size()));
		Body->ClearAllMeshSections();
		Body->CreateMeshSection_LinearColor(0, Vertices, Triangles, Normals, UV, TArray<FLinearColor>(), TArray<FProcMeshTangent>(), false);
		Body->SetMaterial(0, Paint);
	}
	else
	{
		Body->UpdateMeshSection_LinearColor(0, Vertices, Normals, UV, TArray<FLinearColor>(), TArray<FProcMeshTangent>());
	}
}

void AApexCar::PlaceOnRoad(int32 Road, double S, double Lateral)
{
	if (!World) { return; }
	const FTransform Pose = World->RoadPose(Road, S, Lateral, Sim.RestRideHeight() + 0.05);
	SetActorTransform(Pose, false, nullptr, ETeleportType::ResetPhysics);
	Box->SetPhysicsLinearVelocity(FVector::ZeroVector);
	Box->SetPhysicsAngularVelocityInRadians(FVector::ZeroVector);
	Sim.Reset();
	LocalVelocity = apex::Vec3();
}

void AApexCar::Repair()
{
	Damage.Repair();
	Mesh = Pristine;
	UploadBody(false);
}

void AApexCar::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (bReplaying || !World || DeltaSeconds <= 0.f) { return; }
	const double Dt = FMath::Min(DeltaSeconds, 0.1f);
	const FTransform T = Box->GetComponentTransform();

	std::array<apex::WheelContact, 4> Contacts;
	std::array<FHitResult, 4> Ground;
	FCollisionQueryParams Query(SCENE_QUERY_STAT(ApexWheel), false, this);
	const double Ray = Sim.RayLength() * 100;
	int32 Off = 0;
	for (int32 i = 0; i < 4; ++i)
	{
		const FVector Start = T.TransformPositionNoScale(ApexUE::ToCm(Sim.WheelMount(i)));
		FHitResult& Hit = Ground[i];
		if (GetWorld()->LineTraceSingleByChannel(Hit, Start, Start - T.GetUnitAxis(EAxis::Z) * Ray, ECC_Visibility, Query))
		{
			apex::WheelContact& C = Contacts[i];
			C.hit = true;
			C.distance = Hit.Distance * 0.01;
			const FVector N = T.InverseTransformVectorNoScale(Hit.ImpactNormal);
			C.normal = {N.X, N.Y, N.Z};
			C.surfaceGrip = World->GripAt(Hit.ImpactPoint);
			const bool bGrass = C.surfaceGrip < 0.6;
			C.rolling = bGrass ? 0.06 : 0.013;
			Off += bGrass;
		}
	}
	bOffroad = Off >= 3;

	apex::BodyState State;
	const FVector V = T.InverseTransformVectorNoScale(Box->GetPhysicsLinearVelocity());
	const FVector W = T.InverseTransformVectorNoScale(Box->GetPhysicsAngularVelocityInRadians());
	const FVector Up = T.InverseTransformVectorNoScale(FVector::UpVector);
	State.velocity = LocalVelocity = ApexUE::ToM(V);
	State.angularVelocity = {W.X, W.Y, W.Z};
	State.up = {Up.X, Up.Y, Up.Z};

	apex::DriverInput Used = Input;
	if (bFrozen) { Used.handbrake = 1; Used.brake = 1; }
	Sim.enginePower = Damage.EnginePower();
	const apex::SimOutput Out = Sim.Step(Dt, Used, State, Contacts);
	Input.shiftUp = Input.shiftDown = false;
	WheelTorque = float(Out.wheelTorque);
	Box->AddForce(T.TransformVectorNoScale(FVector(Out.force.x, Out.force.y, Out.force.z) * 100.0));              // Н -> кг·см/с²
	Box->AddTorqueInRadians(T.TransformVectorNoScale(FVector(Out.torque.x, Out.torque.y, Out.torque.z) * 10000.0)); // Н·м -> кг·см²/с²

	// Следы: на асфальте резина при скольжении, на траве — примятая колея.
	const double Now = GetWorld()->GetTimeSeconds();
	for (int32 i = 0; i < 4 && World->Surface; ++i)
	{
		const apex::WheelState& Wheel = Sim.wheels[i];
		const apex::Vec3 Point = ApexUE::ToM(Ground[i].ImpactPoint);
		const bool bGrass = Contacts[i].surfaceGrip < 0.6;
		double Intensity = 0;
		if (Contacts[i].hit && Wheel.grounded)
		{
			if (bGrass) { World->Surface->Grass.Press(Point.x, Point.y, FMath::DegreesToRadians(T.Rotator().Yaw), Now); }
			else if (V.Size() > 200.0)
			{
				Intensity = (FMath::Max(FMath::Abs(Wheel.slip) / 0.1, FMath::Abs(Wheel.slipAngle) / 0.14) - 1.15) * 0.8 * (1 - 0.7 * World->Wetness);
			}
		}
		const FVector N = Ground[i].ImpactNormal;
		World->Surface->Skids.Add(int32(GetUniqueID() % 100000) * 4 + i, Point, {N.X, N.Y, N.Z}, 0.25, Intensity);
	}

	WaterDepth = World->Net.WaterDepth(T.GetLocation().X * 0.01, T.GetLocation().Y * 0.01, T.GetLocation().Z * 0.01);
	if (WaterDepth > 0)
	{
		const double Share = FMath::Min(WaterDepth, 1.0);
		Box->AddForce(Box->GetPhysicsLinearVelocity() * (-1.8 * Share * Sim.car.mass)); // вязкое сопротивление воды
	}

	Dirt.Update(Dt, FMath::Abs(LocalVelocity.x), bOffroad, World->Rain);
	const FQuat Q = T.GetRotation();
	Recording.Record({GetWorld()->GetTimeSeconds(), ApexUE::ToM(T.GetLocation()), {Q.X, Q.Y, Q.Z, Q.W}, float(Used.steer), float(Used.throttle), float(Used.brake)});
	UpdateVisuals(DeltaSeconds);
}

void AApexCar::UpdateVisuals(float DeltaSeconds)
{
	for (int32 i = 0; i < 4; ++i)
	{
		const apex::WheelState& W = Sim.wheels[i];
		const apex::Vec3 Mount = Sim.WheelMount(i);
		const double Drop = apex::VehicleSim::kSuspTravel - W.compression;
		const double Steer = i < 2 ? FMath::RadiansToDegrees(Sim.SteerAngle()) : 0.0;
		const FQuat Spin(FVector::YAxisVector, W.spinAngle);
		const FQuat Lay = FRotator(0, 0, 90).Quaternion(); // ось цилиндра вдоль Y
		Wheels[i]->SetRelativeLocationAndRotation(FVector(Mount.x, Mount.y, Mount.z - Drop) * 100.0, FRotator(0, Steer, 0).Quaternion() * Spin * Lay);
	}
	if (Paint)
	{
		Paint->SetScalarParameterValue(TEXT("Dirt"), float(Dirt.dirt));
		Paint->SetScalarParameterValue(TEXT("Wetness"), float(Dirt.wet));
		Paint->SetScalarParameterValue(TEXT("Damage"), float(Damage.total));
	}
	if (Audio->IsPlaying()) { Audio->SetEngine(float(Sim.Rpm()), float(Input.throttle), Cylinders); }
	const float Speed = float(FMath::Abs(LocalVelocity.x));
	if (CameraMode == 0)
	{
		Arm->SetRelativeRotation(FRotator(-9.f, bLookBack ? 180.f : LookYaw, 0.f));
		Camera->SetFieldOfView(FMath::FInterpTo(Camera->FieldOfView, 78.f + FMath::Min(Speed * 0.22f, 18.f), DeltaSeconds, 3.f));
	}
	else { Arm->SetRelativeRotation(FRotator(0.f, bLookBack ? 180.f : LookYaw, 0.f)); }
}

void AApexCar::NextCamera()
{
	CameraMode = (CameraMode + 1) % 3; // погоня, капот, бампер
	const bool bChase = CameraMode == 0;
	Arm->bDoCollisionTest = bChase;
	Arm->bEnableCameraRotationLag = bChase;
	Arm->bInheritPitch = !bChase;
	Arm->TargetArmLength = bChase ? 560.f : 0.f;
	const double Front = Sim.car.length * 50;
	Arm->SetRelativeLocation(bChase ? FVector(0, 0, 90) : CameraMode == 1 ? FVector(Front * 0.35, 0, 62) : FVector(Front + 12, 0, 8));
	Camera->SetFieldOfView(bChase ? 78.f : 88.f);
}

void AApexCar::ToggleHeadlights()
{
	for (USpotLightComponent* Lamp : Lamps) { Lamp->SetVisibility(!Lamp->IsVisible()); }
}

void AApexCar::SetPlayerDriven(bool bPlayer)
{
	if (bPlayer) { Audio->Start(); } else { Audio->Stop(); }
	for (USpotLightComponent* Lamp : Lamps) { Lamp->SetCastShadows(bPlayer); }
}

void AApexCar::OnHit(UPrimitiveComponent*, AActor*, UPrimitiveComponent*, FVector NormalImpulse, const FHitResult& Hit)
{
	const double DeltaV = NormalImpulse.Size() / Sim.car.mass * 0.01; // кг·см/с -> м/с
	const double Now = GetWorld()->GetTimeSeconds();
	if (DeltaV < 1.5 || Now - LastDent < 0.1) { return; }
	const FVector Local = Body->GetComponentTransform().InverseTransformPositionNoScale(Hit.ImpactPoint);
	if (Local.Z < -Sim.car.cgHeight * 100 + 25) { return; } // касание днищем
	LastDent = Now;
	bCrashed = DeltaV > 3;
	const FVector Inward = (-Local * FVector(1, 1, 0.3)).GetSafeNormal();
	if (Damage.Impact(Mesh, Pristine, ApexUE::ToM(Local), {Inward.X, Inward.Y, Inward.Z}, DeltaV) > 0) { UploadBody(false); }
}

void AApexCar::SetReplayPose(const apex::ReplayFrame& F)
{
	if (!bReplaying) { bReplaying = true; Box->SetSimulatePhysics(false); }
	SetActorLocationAndRotation(ApexUE::ToCm(F.pos), FQuat(F.q[0], F.q[1], F.q[2], F.q[3]), false, nullptr, ETeleportType::TeleportPhysics);
}

void AApexCar::EndReplay()
{
	if (!bReplaying) { return; }
	bReplaying = false;
	apex::ReplayFrame Last;
	if (Recording.Sample(Recording.End(), Last))
	{
		SetActorLocationAndRotation(ApexUE::ToCm(Last.pos), FQuat(Last.q[0], Last.q[1], Last.q[2], Last.q[3]), false, nullptr, ETeleportType::TeleportPhysics);
	}
	Recording.Clear();
	Box->SetSimulatePhysics(true);
}
