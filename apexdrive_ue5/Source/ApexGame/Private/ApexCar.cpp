#include "ApexCar.h"
#include "ApexCarModel.h"
#include "ApexCommon.h"
#include "ApexSurface.h"
#include "ApexWorld.h"
#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/BoxComponent.h"
#include "Components/SpotLightComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/World.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Misc/PackageName.h"
#include "Misc/ScopeLock.h"
#include "NiagaraComponent.h"
#include "NiagaraFunctionLibrary.h"
#include "NiagaraSystem.h"
#include "ProceduralMeshComponent.h"
#include "Scenery.h"
#include "UObject/ConstructorHelpers.h"

bool UApexEngineAudio::Init(int32& SampleRate)
{
	NumChannels = 1;
	Rate = double(SampleRate);
	FScopeLock Hold(&Lock);
	Sound.Setup(Spec, Rate);
	return true;
}

void UApexEngineAudio::Setup(const apex::CarSpec& Car)
{
	if (CarId == Car.id) { return; } // правка настроек не глушит мотор
	CarId = Car.id;
	FScopeLock Hold(&Lock);
	Spec = apex::SoundFor(Car);
	Sound.Setup(Spec, Rate);
	Sound.ColdStart();
}

void UApexEngineAudio::Crank()
{
	FScopeLock Hold(&Lock);
	Sound.Setup(Spec, Rate);
	Sound.ColdStart();
}

void UApexEngineAudio::Listen(const apex::SoundInput& Input)
{
	FScopeLock Hold(&Lock);
	Next = Input;
}

int32 UApexEngineAudio::OnGenerateAudio(float* OutAudio, int32 NumSamples)
{
	FScopeLock Hold(&Lock); // игровой поток держит замок только на копирование структуры
	Sound.Render(Next, OutAudio, NumSamples);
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

	Model = CreateDefaultSubobject<UApexCarModel>(TEXT("Model"));
	Model->SetupAttachment(Box);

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
	Audio->Setup(Car);

	// Центр бокса = центр масс физической модели, поэтому силы ядра прикладываются без поправок.
	const double HalfHeight = Car.cgHeight - 0.17;
	Box->SetBoxExtent(FVector(Car.length * 0.5, Car.width * 0.5, HalfHeight) * 100.0);
	Box->SetMassOverrideInKg(NAME_None, float(Car.mass), true);

	const double Mid = Car.wheelbase * (0.5 - Car.frontWeight);
	Body->SetRelativeLocation(FVector(Mid * 100, 0, 0));
	// Занижение опускает центр масс вместе с кузовом, колёса остаются на земле.
	Model->SetRelativeLocation(FVector(Mid * 100, 0, -Spec.cgHeight * 100));
	Pristine = apex::BuildBody(Car);
	Mesh = Pristine;
	if (!Paint) { Paint = ApexUE::MakeMaterial(this, TEXT("M_ApexPaint"), FLinearColor::Red); }
	if (!Rubber) { Rubber = ApexUE::MakeMaterial(this, TEXT("M_ApexSurface"), FLinearColor(0.012f, 0.012f, 0.012f), 0.85f); }
	UploadBody(true);

	// Готовая модель заменяет заготовку, если лежит по соглашению из Content/README.md.
	Model->Load(Car, Setup.wheels, Paint);
	Body->SetVisibility(!Model->HasBody());
	Paint->SetScalarParameterValue(TEXT("Imported"), Model->HasBody() ? 1.f : 0.f);

	// Система Niagara заменяет встроенные брызги, если её сделали в редакторе (Content/README.md).
	if (SprayFx.Num() == 0 && FPackageName::DoesPackageExist(TEXT("/Game/FX/NS_Spray")))
	{
		UNiagaraSystem* System = LoadObject<UNiagaraSystem>(nullptr, TEXT("/Game/FX/NS_Spray.NS_Spray"));
		for (int32 i = 0; i < 4 && System; ++i)
		{
			UNiagaraComponent* Fx = UNiagaraFunctionLibrary::SpawnSystemAttached(System, Box, NAME_None, FVector::ZeroVector, FRotator::ZeroRotator, EAttachLocation::KeepRelativeOffset, false);
			if (Fx) { SprayFx.Add(Fx); }
		}
	}
	for (int32 i = 0; i < 4; ++i)
	{
		const double D = Car.wheelRadius * 2;
		Wheels[i]->SetWorldScale3D(FVector(D, D, 0.27)); // цилиндр движка: 1x1x1 м
		Wheels[i]->SetMaterial(0, Rubber);
		Wheels[i]->SetVisibility(!Model->HasWheels());
	}
	for (int32 i = 0; i < 2; ++i)
	{
		Lamps[i]->SetRelativeLocationAndRotation(FVector((Mid + Car.length * 0.49) * 100, (i ? 1 : -1) * Car.width * 34, (0.62 - Car.cgHeight) * 100), FRotator(-3, 0, 0));
	}
	Damage.Repair();
	Dirt = apex::DirtModel();
	ApplyPaint(Setup);
	SetCamera(0);
}

void AApexCar::ApplyPaint(const apex::OwnedCar& Setup)
{
	if (!Paint) { return; }
	Paint->SetVectorParameterValue(TEXT("Color"), FLinearColor(Setup.color[0], Setup.color[1], Setup.color[2]));
	Paint->SetScalarParameterValue(TEXT("Metallic"), Setup.metallic);
	Paint->SetScalarParameterValue(TEXT("Roughness"), Setup.roughness);
	Paint->SetScalarParameterValue(TEXT("Livery"), float(Setup.livery));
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
	Place(World->RoadPose(Road, S, Lateral, Sim.RestRideHeight() + 0.05));
}

void AApexCar::Place(const FTransform& Pose)
{
	SetActorTransform(Pose, false, nullptr, ETeleportType::ResetPhysics);
	Box->SetPhysicsLinearVelocity(FVector::ZeroVector);
	Box->SetPhysicsAngularVelocityInRadians(FVector::ZeroVector);
	Sim.Reset();
	LocalVelocity = apex::Vec3();
}

FTransform AApexCar::GroundFrame() const { return Model->GetComponentTransform(); }

FVector AApexCar::DriverEye() const { return Model->HasCockpit() ? Model->Eye() : FVector(0, -Sim.car.width * 22, Sim.car.height * 78); }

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
		if (Contacts[i].hit && Wheel.grounded) { ThrowUp(i, Point, ApexUE::ToM(Box->GetPhysicsLinearVelocity()), bGrass, Dt); }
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

// Вода с мокрой дороги и из озера, пыль с сухой обочины, опавшие листья под деревьями.
void AApexCar::ThrowUp(int32 Wheel, const apex::Vec3& Contact, const apex::Vec3& Velocity, bool bGrass, double Dt)
{
	const APlayerController* Viewer = GetWorld()->GetFirstPlayerController();
	if (!Viewer || !Viewer->PlayerCameraManager || (Viewer->PlayerCameraManager->GetCameraLocation() - GetActorLocation()).SizeSquared() > FMath::Square(12000.0)) { return; }
	const double Speed = apex::Length2D(Velocity.x, Velocity.y);
	const double Spin = FMath::Clamp(FMath::Abs(Sim.wheels[Wheel].slip) * 2, 0.0, 1.0);
	const int32 Source = int32(GetUniqueID() % 100000) * 4 + Wheel;
	apex::Vec3 Point = Contact;
	const double Depth = World->Net.WaterDepth(Point.x, Point.y, Point.z);
	const bool bLake = Depth > 0.02;
	if (bLake) { Point.z += Depth; } // брызги летят с поверхности воды
	const double Water = bLake ? 1.0 : World->Wetness * FMath::Clamp((Speed - 5) / 28, 0.0, 1.0);
	apex::SprayField& Spray = World->Surface->Spray;
	if (SprayFx.IsValidIndex(Wheel)) // эффект художника вместо встроенного
	{
		SprayFx[Wheel]->SetWorldLocation(ApexUE::ToCm(Point));
		SprayFx[Wheel]->SetVariableFloat(TEXT("User.Amount"), float(Water));
		SprayFx[Wheel]->SetVariableFloat(TEXT("User.Speed"), float(Speed));
	}
	else { Spray.Emit(apex::SprayField::Water, Source, Point, Velocity, Water, Dt); }
	const double Dry = 1 - World->Wetness;
	if (bGrass && !bLake) { Spray.Emit(apex::SprayField::Dust, Source, Point, Velocity, Dry * FMath::Clamp(Speed / 25 + Spin, 0.0, 1.0), Dt); }
	if (!apex::InCity(Point.x, Point.y)) { Spray.Emit(apex::SprayField::Leaf, Source, Point, Velocity, (bGrass ? 1.0 : 0.35) * (0.3 + 0.7 * Dry) * apex::ForestDensity(Point.x, Point.y) * FMath::Clamp((Speed - 6) / 20, 0.0, 1.0), Dt); }
	if (Wheel >= 2 && (bLake || World->Wetness > 0.35) && Speed > 1) { World->Surface->Ripple(Point, bLake ? 1.0 : 0.5); }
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
	Model->Pose(Sim, float(Input.throttle), float(Input.brake), DeltaSeconds);
	Model->SetLook(Dirt, World ? float(World->Rain) : 0.f);
	if (Audio->IsPlaying())
	{
		apex::SoundInput Heard;
		Heard.rpm = Sim.Rpm();
		Heard.throttle = Input.throttle;
		Heard.speed = FMath::Abs(LocalVelocity.x);
		for (const apex::WheelState& W : Sim.wheels)
		{
			if (W.grounded && Heard.speed > 2) { Heard.slip = FMath::Max(Heard.slip, FMath::Clamp(FMath::Max(FMath::Abs(W.slip) / 0.1, FMath::Abs(W.slipAngle) / 0.14) - 0.9, 0.0, 1.0)); }
		}
		Heard.rough = bOffroad ? 1 : 0;
		Heard.wet = World ? World->Wetness : 0;
		Heard.cabin = CameraMode == 3 ? 1 : 0;
		Audio->Listen(Heard);
	}
	if (CameraMode == 3) { Model->DrawMirrors(); }
	const float Speed = float(FMath::Abs(LocalVelocity.x));
	if (CameraMode == 0)
	{
		Arm->SetRelativeRotation(FRotator(-9.f, bLookBack ? 180.f : LookYaw, 0.f));
		Camera->SetFieldOfView(FMath::FInterpTo(Camera->FieldOfView, 78.f + FMath::Min(Speed * 0.22f, 18.f), DeltaSeconds, 3.f));
	}
	else { Arm->SetRelativeRotation(FRotator(0.f, bLookBack ? 180.f : LookYaw, 0.f)); }
}

void AApexCar::NextCamera() { SetCamera((CameraMode + 1) % (Model->HasCockpit() ? 4 : 3)); }

void AApexCar::SetCamera(int32 Mode)
{
	CameraMode = Mode; // погоня, капот, бампер, место водителя
	const bool bChase = CameraMode == 0, bCockpit = CameraMode == 3;
	Arm->bDoCollisionTest = bChase;
	Arm->bEnableCameraRotationLag = bChase;
	Arm->bInheritPitch = !bChase;
	Arm->bInheritRoll = bCockpit;
	Arm->TargetArmLength = bChase ? 560.f : 0.f;
	const double Front = Sim.car.length * 50;
	Arm->SetRelativeLocation(bCockpit ? Model->GetRelativeLocation() + Model->Eye() : bChase ? FVector(0, 0, 90) : CameraMode == 1 ? FVector(Front * 0.35, 0, 62) : FVector(Front + 12, 0, 8));
	Camera->SetFieldOfView(bChase || bCockpit ? 78.f : 88.f);
}

void AApexCar::SetLamps(float Level)
{
	LampLevel = Level;
	for (USpotLightComponent* Lamp : Lamps) { Lamp->SetVisibility(Level > 0.02f); Lamp->SetIntensity(18000.f * Level); }
	Model->SetHeadlights(Level);
}

void AApexCar::SetEngine(bool bOn)
{
	if (bOn == bEngine) { return; }
	bEngine = bOn;
	if (bOn) { Audio->Crank(); Audio->Start(); } else { Audio->Stop(); }
}

void AApexCar::SetVolume(float Volume) { Audio->SetVolumeMultiplier(FMath::Max(0.001f, Volume)); }

void AApexCar::CloseDoors() { Model->CloseDoors(); }

bool AApexCar::DoorsOpen() const { return Model->DoorsOpen(); }

void AApexCar::ToggleDoors()
{
	if (FMath::Abs(LocalVelocity.x) < 1) { Model->ToggleDoors(); }
}

void AApexCar::SetPlayerDriven(bool bPlayer)
{
	SetEngine(bPlayer);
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
