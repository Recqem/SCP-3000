#pragma once
// Минимальные объявления используемых API Unreal Engine — ТОЛЬКО для проверки синтаксиса clang -fsyntax-only.
// Написаны вручную по публичной документации. Успешная проверка НЕ означает, что проект собирается в UE.
#include <atomic>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <functional>
#include <initializer_list>
#include <map>
#include <memory>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>
typedef int32_t int32; typedef uint32_t uint32; typedef uint8_t uint8; typedef uint16_t uint16; typedef int64_t int64; typedef uint64_t uint64;
typedef wchar_t TCHAR; typedef char ANSICHAR; typedef std::nullptr_t TYPE_OF_NULLPTR;
#define TEXT(x) L##x
#define APEXGAME_API
#define RHI_API
#ifndef PLATFORM_WINDOWS
#define PLATFORM_WINDOWS 0
#endif
#ifndef PLATFORM_ANDROID
#define PLATFORM_ANDROID 0
#endif
#define INDEX_NONE -1
#define MAX_int32 2147483647
#define UE_PI 3.1415926f
#define UE_TWO_PI 6.2831853f
#define UE_ARRAY_COUNT(a) (sizeof(a) / sizeof((a)[0]))
#define check(x) ((void)(x))
#define UCLASS(...)
#define USTRUCT(...)
#define UENUM(...)
#define UPROPERTY(...)
#define UFUNCTION(...)
#define STUB_CAT2(a, b) a##b
#define GENERATED_BODY() public: static UClass* StaticClass();
#define IMPLEMENT_MODULE(a, b)
#define IMPLEMENT_PRIMARY_GAME_MODULE(a, b, c)
struct FStubLog {};
#define DECLARE_LOG_CATEGORY_EXTERN(n, a, b) extern FStubLog n
#define DEFINE_LOG_CATEGORY(n) FStubLog n
#define UE_LOG(cat, verb, fmt, ...) do { (void)cat; (void)FString::Printf(fmt, ##__VA_ARGS__); } while (0)
#define SCENE_QUERY_STAT(x) FName(TEXT(#x))
template <class T> T&& MoveTemp(T& v) { return static_cast<T&&>(v); }
template <class T> using TFunction = std::function<T>;
template <class T> struct TObjectPtr { T* P = nullptr; TObjectPtr() = default; TObjectPtr(T* p) : P(p) {} TObjectPtr(std::nullptr_t) {} template <class U, std::enable_if_t<std::is_convertible_v<U*, T*>, int> = 0> TObjectPtr(const TObjectPtr<U>& o) : P(o.P) {} operator T*() const { return P; } T* operator->() const { return P; } T* Get() const { return P; } explicit operator bool() const { return P; } bool operator!() const { return !P; } };
template <class T> using TUniquePtr = std::unique_ptr<T>;
template <class T> struct TSharedRef { std::shared_ptr<T> P; T* operator->() const { return P.get(); } T& Get() const { return *P; } };
template <class T> struct TSharedPtr { std::shared_ptr<T> P; TSharedPtr() = default; template <class U> TSharedPtr(const TSharedRef<U>& r) : P(r.P) {} bool IsValid() const { return bool(P); } T* operator->() const { return P.get(); } T* Get() const { return P.get(); } };
template <class T, class... A> TSharedRef<T> MakeShared(A&&... a) { return {std::make_shared<T>(std::forward<A>(a)...)}; }
template <class T> std::unique_ptr<T> MakeUnique() { return std::make_unique<T>(); }
enum { INDEX_STUB };
template <class T> struct TArray
{ void SetNum(int32) {} bool IsValidIndex(int32) const { return true; }
	std::vector<std::conditional_t<std::is_same_v<T, bool>, uint8, T>> d; using E = typename decltype(d)::value_type;
	int32 Add(T&&) { return 0; } T& operator*() = delete;
	TArray() = default; TArray(std::initializer_list<T> l) { for (auto& x : l) d.push_back(x); }
	int32 Num() const { return 0; } int32 Add(const T&) { return 0; } bool IsEmpty() const { return true; } T& AddDefaulted_GetRef() { static T t; return t; }
	void Append(const T*, int32) {} void Append(std::initializer_list<T>) {} void Append(const TArray&) {} void Reserve(int32) {} void Reset() {} void SetNumUninitialized(int32) {} void RemoveAt(int32) {}
	template <class K> int32 IndexOfByKey(const K& k) const { for (auto& x : d) if (x == k) return 0; return -1; }
	E& operator[](int32 i) { return d[i]; } const E& operator[](int32 i) const { return d[i]; } const E* GetData() const { return d.data(); }
	auto begin() { return d.begin(); } auto end() { return d.end(); } auto begin() const { return d.begin(); } auto end() const { return d.end(); }
};
struct FString
{
	FString() {} FString(const TCHAR*) {} FString(const char*) {}
	const TCHAR* operator*() const { return L""; } int32 Len() const { return 0; } bool IsEmpty() const { return true; } void Reset() {}
	FString Replace(const TCHAR*, const TCHAR*) const { return *this; }
	FString operator+(const FString&) const { return *this; } FString& operator+=(const FString&) { return *this; } FString operator/(const FString&) const { return *this; }
	friend FString operator+(const TCHAR*, const FString& b) { return b; }
	bool operator==(const FString&) const { return false; } bool operator<(const FString&) const { return false; }
	static FString FromInt(int32) { return {}; }
	template <class... A> static FString Printf(const TCHAR*, A... a) { static_assert(((std::is_arithmetic_v<A> || std::is_pointer_v<A>) && ...), "Printf принимает только POD"); return {}; }
};
struct FStubConv { const TCHAR* p; operator const TCHAR*() const { return p; } }; 
inline const TCHAR* UTF8_TO_TCHAR(const char*) { return L""; } inline const char* TCHAR_TO_UTF8(const TCHAR*) { return ""; }
struct FName { FName(const TCHAR* = L"") {} FName(const char*) {} }; static const FName NAME_None;
struct FText { static FText FromString(const FString&) { return {}; } FString ToString() const { return {}; } };
template <class K, class V> struct TPair { K Key; V Value; TPair() = default; TPair(const K& k, V&& v) : Key(k), Value(std::move(v)) {} TPair(const K& k, const V& v) : Key(k), Value(v) {} };
template <class K, class V> struct TMap { int32 Num() const { return 0; } TPair<K, V>* begin() { return nullptr; } TPair<K, V>* end() { return nullptr; } TMap() = default; TMap(std::initializer_list<std::pair<K, V>>) {} V* Find(const K&) { return nullptr; } const V* Find(const K&) const { return nullptr; } V& Add(const K&, const V&) { static V v; return v; } V& FindOrAdd(const K&) { static V v; return v; } V FindRef(const K&) const { return {}; } bool Contains(const K&) const { return true; } void Reset() {} };
struct FMath
{
	static double Square(double v) { return v * v; }
	// как в движке: типы одинаковые или смесь float и double; int с double не собирается
	template <class... A> static constexpr bool Mix = (std::is_floating_point_v<A> && ...);
	template <class T> static T Clamp(const T v, const T, const T) { return v; } template <class T, class U, class V, std::enable_if_t<Mix<T, U, V> && !(std::is_same_v<T, U> && std::is_same_v<U, V>), int> = 0> static double Clamp(T v, U, V) { return v; }
	template <class T> static T Max(const T a, const T) { return a; } template <class T> static T Min(const T a, const T) { return a; }
	template <class T, class U, std::enable_if_t<Mix<T, U> && !std::is_same_v<T, U>, int> = 0> static double Max(T a, U) { return a; } template <class T, class U, std::enable_if_t<Mix<T, U> && !std::is_same_v<T, U>, int> = 0> static double Min(T a, U) { return a; }
	template <class T> static T Abs(T a) { return a; } template <class T, class U> static T Lerp(T a, T, U) { return a; }
#define F1(n) static float n(float a) { return a; } static double n(double a) { return a; }
	F1(Sin) F1(Cos) F1(Tan) F1(Tanh) F1(Frac) F1(RadiansToDegrees) F1(DegreesToRadians)
	static double Atan2(double a, double) { return a; } static double Fmod(double a, double) { return a; }
	static int32 RoundToInt(float) { return 0; } static int32 CeilToInt(float) { return 0; } static int32 RoundToInt(double) { return 0; }
	template <class A, class B, class C, class D> static auto FInterpTo(A a, B b, C, D) { return a + b; } template <class A, class B, class C, class D> static auto FInterpConstantTo(A a, B b, C, D) { return a + b; }
};
struct FMemory { static void Memcpy(void*, const void*, size_t) {} };
struct FQuat; struct FRotator;
struct FVector2D { double X = 0, Y = 0; FVector2D() {} FVector2D(double x, double y) : X(x), Y(y) {} double Size() const { return X; } FVector2D operator/(double) const { return *this; } };
struct FVector { double SizeSquared() const { return 0; } double X = 0, Y = 0, Z = 0; FVector() {} explicit FVector(double) {} FVector(double x, double y, double z) : X(x), Y(y), Z(z) {} static const FVector ZeroVector, UpVector, YAxisVector;
	FVector operator*(double) const { return *this; } FVector operator*(const FVector&) const { return *this; } FVector operator+(const FVector&) const { return *this; } FVector operator-(const FVector&) const { return *this; } FVector operator-() const { return *this; } FVector operator/(double) const { return *this; }
	double Size() const { return 0; } FVector GetSafeNormal() const { return *this; } FRotator Rotation() const; static double DistSquared2D(const FVector&, const FVector&) { return 0; } };
struct FRotator { double Pitch = 0, Yaw = 0, Roll = 0; FRotator() {} FRotator(double, double, double) {} FQuat Quaternion() const; FVector Vector() const { return {}; } static const FRotator ZeroRotator; };
struct FQuat { double X, Y, Z, W; FQuat(double, double, double, double) {} FQuat(const FVector&, double) {} FQuat operator*(const FQuat&) const { return *this; } };
namespace EAxis { enum Type { X, Y, Z }; }
struct FRotationMatrix { explicit FRotationMatrix(const FRotator&) {} FVector GetUnitAxis(EAxis::Type) const { return {}; } };
struct FTransform { FRotator Rotator() const { return {}; } FTransform() {} explicit FTransform(const FVector&) {} FTransform(const FRotator&, const FVector&, const FVector& = FVector(1, 1, 1)) {} FTransform(const FQuat&, const FVector&, const FVector& = FVector(1, 1, 1)) {} FVector TransformPositionNoScale(const FVector& v) const { return v; } FVector InverseTransformPositionNoScale(const FVector& v) const { return v; } FVector TransformVectorNoScale(const FVector& v) const { return v; } FVector InverseTransformVectorNoScale(const FVector& v) const { return v; } FVector GetUnitAxis(EAxis::Type) const { return {}; } FQuat GetRotation() const { return FQuat(0, 0, 0, 1); } void SetRotation(const FQuat&) {} FVector GetLocation() const { return {}; } void SetLocation(const FVector&) {} FVector GetScale3D() const { return {}; } void SetScale3D(const FVector&) {} };
struct FVector4 { double X, Y, Z, W; FVector4(double, double, double, double) {} }; struct FVector4f { float X = 0, Y = 0, Z = 0, W = 0; FVector4f() {} FVector4f(float, float, float, float) {} };
struct FLinearColor { float R = 0, G = 0, B = 0, A = 1; FLinearColor() {} FLinearColor(float r, float g, float b, float a = 1) : R(r), G(g), B(b), A(a) {} static const FLinearColor White, Red, Green, Yellow; static FLinearColor MakeFromHSV8(uint8, uint8, uint8) { return {}; } static FLinearColor FromSRGBColor(const struct FColor&) { return {}; } struct FColor ToFColor(const bool) const; };
struct FIntPoint { int32 X = 0, Y = 0; static const FIntPoint ZeroValue; bool operator==(const FIntPoint&) const { return true; } };
struct FVector2f { float X = 0, Y = 0; FVector2f() {} FVector2f(float x, float y) : X(x), Y(y) {} };
struct FColor { uint8 R = 0, G = 0, B = 0, A = 255; FColor() {} FColor(uint8 r, uint8 g, uint8 b, uint8 a = 255) : R(r), G(g), B(b), A(a) {} };
inline FColor FLinearColor::ToFColor(const bool) const { return {}; }
template <class T> struct TAutoConsoleVariable { TAutoConsoleVariable(const TCHAR*, const T&, const TCHAR*, uint32 = 0) {} T GetValueOnGameThread() const { return T(); } };
struct FBox2D { FBox2D(const FVector2D&, const FVector2D&) {} bool IsInside(const FVector2D&) const { return true; } FVector2D GetCenter() const { return {}; } };
struct FRandomStream { explicit FRandomStream(int32) {} float FRandRange(float a, float) const { return a; } int32 RandRange(int32 a, int32) const { return a; } };
template <class F> void ParallelFor(int32, F&& f) { f(0); }
template <class T> struct TFuture { TFuture() = default; TFuture(TFuture&&) = default; TFuture& operator=(TFuture&&) = default; TFuture(const TFuture&) = delete; bool IsValid() const { return true; } bool IsReady() const { return true; } void Wait() const {} };
enum class EAsyncExecution { ThreadPool }; template <class F> auto Async(EAsyncExecution, F&& f) -> TFuture<decltype(f())> { f(); return {}; }
// --- UObject / компоненты
struct APawn;
struct UClass {}; struct UObject { uint32 GetUniqueID() const { return 0; } }; struct UWorld; struct UGameInstance; struct AActor; struct APlayerController; struct AHUD;
template <class T, class F> T* Cast(F* f) { return (T*)f; } template <class T, class F> T* Cast(const TObjectPtr<F>& f) { return (T*)f.P; }
template <class T> T* LoadObject(UObject*, const TCHAR*) { return nullptr; } template <class T> T* NewObject(UObject*) { return nullptr; }
namespace ConstructorHelpers { template <class T> struct FObjectFinder { T* Object = nullptr; explicit FObjectFinder(const TCHAR*) {} }; }
struct FPackageName { static bool DoesPackageExist(const FString&) { return false; } static FString GetShortName(const FString& s) { return s; } };
struct UTexture : UObject {}; struct UTexture2D : UTexture { int32 GetSizeX() const { return 1; } int32 GetSizeY() const { return 1; } }; struct UTextureRenderTarget2D : UTexture {}; struct FCriticalSection {}; struct FScopeLock { explicit FScopeLock(FCriticalSection*) {} ~FScopeLock() {} }; struct UMaterialInterface : UObject {}; struct UMaterialInstanceDynamic : UMaterialInterface { static UMaterialInstanceDynamic* Create(UMaterialInterface*, UObject*) { return nullptr; } void SetVectorParameterValue(FName, FLinearColor) {} void SetScalarParameterValue(FName, float) {} void SetTextureParameterValue(FName, UTexture*) {} };
struct UStaticMesh : UObject {};
enum class ETeleportType : uint8 { None, TeleportPhysics, ResetPhysics }; enum ETickingGroup { TG_PrePhysics, TG_PostUpdateWork }; namespace ECollisionEnabled { enum Type { NoCollision }; } enum ECollisionChannel { ECC_Visibility, ECC_Camera }; namespace EComponentMobility { enum Type { Movable }; } enum class ELightUnits : uint8 { Candelas, Lumens };
struct FTickFunction { bool bCanEverTick; ETickingGroup TickGroup; };
struct FHitResult { double Distance; FVector ImpactPoint, ImpactNormal; };
struct FCollisionQueryParams { FCollisionQueryParams(FName, bool, const AActor*) {} };
struct USceneComponent : UObject { FVector RelativeLocation, RelativeScale3D, ComponentVelocity; FRotator RelativeRotation; int32 Mobility, Bounds; UObject* AttachParent; TArray<UObject*> AttachChildren; FTransform ComponentToWorld; TArray<FName> ComponentTags; AActor* GetOwner() const { return nullptr; } FVector GetRelativeLocation() const { return {}; } void SetupAttachment(USceneComponent*) {} void SetRelativeLocation(FVector) {} void SetRelativeRotation(FRotator) {} void SetRelativeLocationAndRotation(FVector, FRotator) {} void SetRelativeLocationAndRotation(FVector, const FQuat&) {} void SetWorldLocationAndRotation(FVector, const FQuat&) {} void SetWorldLocation(FVector) {} void SetWorldRotation(FRotator) {} void SetWorldScale3D(FVector) {} void SetRelativeScale3D(FVector) {} void SetVisibility(bool, bool = false) {} bool IsVisible() const { return true; } const FTransform& GetComponentTransform() const; void SetMobility(EComponentMobility::Type) {} void RegisterComponent() {} void DestroyComponent(bool = false) {} };
struct UPrimitiveComponent; struct FStubHit { template <class C, class F> void AddDynamic(C*, F) {} };
struct FBodyInstance { bool bUseCCD; };
struct UPrimitiveComponent : USceneComponent { void SetCastShadow(bool) {} FStubHit OnComponentHit; FBodyInstance BodyInstance; void SetCollisionProfileName(FName, bool = true) {} void SetCollisionEnabled(ECollisionEnabled::Type) {} void SetSimulatePhysics(bool) {} void SetNotifyRigidBodyCollision(bool) {} void SetLinearDamping(float) {} void SetAngularDamping(float) {} void SetMassOverrideInKg(FName, float, bool = true) {} void SetPhysicsLinearVelocity(FVector, bool = false) {} void SetPhysicsAngularVelocityInRadians(FVector, bool = false) {} FVector GetPhysicsLinearVelocity() { return {}; } FVector GetPhysicsAngularVelocityInRadians() const { return {}; } void AddForce(FVector) {} void AddTorqueInRadians(FVector) {} void SetMaterial(int32, UMaterialInterface*) {} int32 GetMaterialIndex(FName) const { return 0; } UMaterialInterface* GetMaterial(int32) const { return nullptr; } };
struct UBoxComponent : UPrimitiveComponent { void SetBoxExtent(FVector, bool = true) {} };
struct UStaticMeshComponent : UPrimitiveComponent { int32 WorldPositionOffsetDisableDistance; UStaticMesh* GetStaticMesh() const { return nullptr; } void EmptyOverrideMaterials() {} bool SetStaticMesh(UStaticMesh*) { return true; } };
struct UHierarchicalInstancedStaticMeshComponent : UStaticMeshComponent { void SetCullDistances(int32, int32) {} TArray<int32> AddInstances(const TArray<FTransform>&, bool, bool = false) { return {}; } };
struct FProcMeshTangent { FProcMeshTangent() {} FProcMeshTangent(FVector, bool) {} };
struct UProceduralMeshComponent : UPrimitiveComponent { int32 GetNumSections() const { return 0; } void ClearAllMeshSections() {} void CreateMeshSection_LinearColor(int32, const TArray<FVector>&, const TArray<int32>&, const TArray<FVector>&, const TArray<FVector2D>&, const TArray<FLinearColor>&, const TArray<FProcMeshTangent>&, bool) {} void UpdateMeshSection_LinearColor(int32, const TArray<FVector>&, const TArray<FVector>&, const TArray<FVector2D>&, const TArray<FLinearColor>&, const TArray<FProcMeshTangent>&) {} };
struct ULightComponent : USceneComponent { float ContactShadowLength, VolumetricScatteringIntensity; void SetIntensity(float) {} void SetLightColor(FLinearColor) {} void SetCastShadows(bool) {} };
struct URectLightComponent : ULightComponent { float SourceWidth, SourceHeight; void SetIntensityUnits(ELightUnits) {} void SetAttenuationRadius(float) {} void SetSourceWidth(float) {} void SetSourceHeight(float) {} };
struct UPointLightComponent : ULightComponent { void SetIntensityUnits(ELightUnits) {} void SetAttenuationRadius(float) {} };
struct USpotLightComponent : ULightComponent { void SetIntensityUnits(ELightUnits) {} void SetAttenuationRadius(float) {} void SetInnerConeAngle(float) {} void SetOuterConeAngle(float) {} };
struct UDirectionalLightComponent : ULightComponent { float LightSourceAngle, CloudShadowStrength; bool bCastCloudShadows; void SetAtmosphereSunLight(bool) {} void SetAtmosphereSunLightIndex(int32) {} };
struct USkyLightComponent : USceneComponent { bool bRealTimeCapture; }; struct USkyAtmosphereComponent : USceneComponent {}; struct UExponentialHeightFogComponent : USceneComponent { void SetFogDensity(float) {} void SetVolumetricFog(bool) {} void SetVolumetricFogScatteringDistribution(float) {} void SetVolumetricFogDistance(float) {} void SetFogHeightFalloff(float) {} }; struct ULocalFogVolumeComponent : USceneComponent { void SetHeightFogExtinction(float) {} void SetRadialFogExtinction(float) {} }; struct UVolumetricCloudComponent : USceneComponent { void SetMaterial(UMaterialInterface*) {} };
struct USpringArmComponent : USceneComponent { bool bEnableCameraRotationLag, bInheritRoll, bInheritPitch, bDoCollisionTest; float CameraRotationLagSpeed, TargetArmLength; ECollisionChannel ProbeChannel; };
struct FPostProcessSettings { bool bOverride_AutoExposureMinBrightness, bOverride_AutoExposureMaxBrightness, bOverride_AutoExposureSpeedUp, bOverride_AutoExposureSpeedDown, bOverride_MotionBlurAmount, bOverride_MotionBlurMax, bOverride_BloomIntensity, bOverride_LensFlareIntensity, bOverride_VignetteIntensity, bOverride_SceneFringeIntensity, bOverride_AmbientOcclusionIntensity, bOverride_LumenSceneDetail, bOverride_LumenFinalGatherQuality, bOverride_LumenReflectionQuality, bOverride_LumenSkylightLeaking, bOverride_MotionBlurTargetFPS, bOverride_ColorSaturation, bOverride_ColorContrast; float AutoExposureMinBrightness, AutoExposureMaxBrightness, AutoExposureSpeedUp, AutoExposureSpeedDown, MotionBlurAmount, MotionBlurMax, BloomIntensity, LensFlareIntensity, VignetteIntensity, SceneFringeIntensity, AmbientOcclusionIntensity, LumenSceneDetail, LumenFinalGatherQuality, LumenReflectionQuality, LumenSkylightLeaking; int32 MotionBlurTargetFPS; FVector4 ColorSaturation{1, 1, 1, 1}, ColorContrast{1, 1, 1, 1}; bool bOverride_DepthOfFieldFstop, bOverride_DepthOfFieldFocalDistance; float DepthOfFieldFstop, DepthOfFieldFocalDistance; };
struct UPostProcessComponent : USceneComponent { bool bUnbound; FPostProcessSettings Settings; };
struct UNiagaraSystem : UObject {}; struct UNiagaraComponent : USceneComponent { void SetVariableFloat(FName, float) {} }; namespace EAttachLocation { enum Type { KeepRelativeOffset }; }
struct UNiagaraFunctionLibrary { static UNiagaraComponent* SpawnSystemAttached(UNiagaraSystem*, USceneComponent*, FName, FVector, FRotator, EAttachLocation::Type, bool) { return nullptr; } };
enum class ESceneCaptureSource : uint8 { SCS_FinalColorLDR }; using enum ESceneCaptureSource; enum ETextureRenderTargetFormat { RTF_RGBA8 };
struct USceneCaptureComponent2D : USceneComponent { bool bCaptureEveryFrame, bCaptureOnMovement; ESceneCaptureSource CaptureSource; TObjectPtr<UTextureRenderTarget2D> TextureTarget; float FOVAngle; void CaptureScene() {} void HideActorComponents(AActor*, bool = false) {} };
struct UKismetRenderingLibrary { static UTextureRenderTarget2D* CreateRenderTarget2D(UObject*, int32 = 256, int32 = 256, ETextureRenderTargetFormat = RTF_RGBA8) { return nullptr; } };
struct UCameraComponent : USceneComponent { bool bConstrainAspectRatio; float FieldOfView; FPostProcessSettings PostProcessSettings; void SetFieldOfView(float) {} };
struct USynthComponent : USceneComponent { UObject *Synth, *SoundSubmix, *AttenuationSettings; int32 NumChannels; bool bIsUISound, bAllowSpatialization; void SetVolumeMultiplier(float) {} void Start() {} void Stop() {} bool IsPlaying() const { return true; } virtual bool Init(int32&) { return true; } virtual int32 OnGenerateAudio(float*, int32) { return 0; } virtual ~USynthComponent() {} };
namespace EEndPlayReason { enum Type { Quit }; }
// Поля движка с «обычными» именами: локальная переменная с таким именем в UE — ошибка сборки (C4458).
struct AActor : UObject { TArray<FName> Layers, Tags; TArray<AActor*> Children; AActor* Owner; APawn* Instigator; float CustomTimeDilation, InitialLifeSpan, CreationTime, NetPriority; int32 InputPriority, Role, RemoteRole; UObject* InputComponent; FTickFunction PrimaryActorTick; TObjectPtr<USceneComponent> RootComponent; virtual ~AActor() {} virtual void Tick(float) {} virtual void EndPlay(const EEndPlayReason::Type) {} template <class T> T* CreateDefaultSubobject(FName) { return nullptr; } bool SetRootComponent(USceneComponent*) { return true; } UWorld* GetWorld() const { return nullptr; } UGameInstance* GetGameInstance() const { return nullptr; } bool SetActorTransform(const FTransform&, bool = false, FHitResult* = nullptr, ETeleportType = ETeleportType::None) { return true; } bool SetActorLocationAndRotation(FVector, const FQuat&, bool = false, FHitResult* = nullptr, ETeleportType = ETeleportType::None) { return true; } bool SetActorLocationAndRotation(FVector, FRotator) { return true; } FVector GetActorLocation() const { return {}; } FRotator GetActorRotation() const { return {}; } FVector GetActorUpVector() const { return {}; } virtual FVector GetVelocity() const { return {}; } bool Destroy() { return true; } void AddTickPrerequisiteActor(AActor*) {} };
struct APawn : AActor { AActor *Controller, *PlayerState, *LastHitBy; float BaseEyeHeight; }; struct ACameraActor : AActor { UCameraComponent* GetCameraComponent() const { return nullptr; } };
enum class ESpawnActorCollisionHandlingMethod : uint8 { AlwaysSpawn }; struct FActorSpawnParameters { ESpawnActorCollisionHandlingMethod SpawnCollisionHandlingOverride; };
struct FEngineShowFlags { void SetPathTracing(bool) {} }; struct FViewport { FIntPoint GetSizeXY() const { return {}; } }; struct UGameViewportClient : UObject { FEngineShowFlags EngineShowFlags; FViewport* Viewport; };
struct UWorld : UObject { bool LineTraceSingleByChannel(FHitResult&, const FVector&, const FVector&, ECollisionChannel, const FCollisionQueryParams&) const { return true; } double GetTimeSeconds() const { return 0; } template <class T> T* SpawnActor() { return nullptr; } template <class T> T* SpawnActor(UClass*, const FTransform&, const FActorSpawnParameters&) { return nullptr; } APlayerController* GetFirstPlayerController() const { return nullptr; } template <class T> T* GetAuthGameMode() const { return nullptr; } UGameViewportClient* GetGameViewport() const { return nullptr; } };
struct ULocalPlayer : UObject {};
struct UGameInstance : UObject { template <class T> T* GetSubsystem() const { return nullptr; } };
struct FSubsystemCollectionBase {}; struct UGameInstanceSubsystem : UObject { typedef UGameInstanceSubsystem Super; virtual ~UGameInstanceSubsystem() {} virtual void Initialize(FSubsystemCollectionBase&) {} };
struct USaveGame : UObject {}; struct UGameplayStatics { static USaveGame* CreateSaveGameObject(UClass*) { return nullptr; } static bool SaveGameToSlot(USaveGame*, const FString&, int32) { return true; } static bool DoesSaveGameExist(const FString&, int32) { return true; } static USaveGame* LoadGameFromSlot(const FString&, int32) { return nullptr; } };
struct AGameModeBase : AActor { typedef AGameModeBase Super; FString OptionsString; UObject *GameSession, *GameState; UClass *DefaultPawnClass, *PlayerControllerClass, *HUDClass; };
struct FKey { FKey() {} FKey(const char*) {} bool IsValid() const { return true; } bool IsGamepadKey() const { return true; } bool IsAxis1D() const { return true; } bool IsTouch() const { return true; } FText GetDisplayName(bool = true) const { return {}; } bool operator==(const FKey&) const { return true; } };
struct EKeys { static const FKey O, W, S, A, D, E, Q, C, B, R, L, P, T, X, Z, F, Escape, BackSpace, Enter, SpaceBar, LeftShift, Up, Down, Left, Right, AnyKey, LeftMouseButton, RightMouseButton, MouseScrollUp, MouseScrollDown, Gamepad_RightTriggerAxis, Gamepad_LeftTriggerAxis, Gamepad_LeftX, Gamepad_LeftY, Gamepad_RightX, Gamepad_RightY, Gamepad_FaceButton_Bottom, Gamepad_FaceButton_Right, Gamepad_FaceButton_Left, Gamepad_FaceButton_Top, Gamepad_LeftShoulder, Gamepad_RightShoulder, Gamepad_RightThumbstick, Gamepad_DPad_Up, Gamepad_DPad_Down, Gamepad_DPad_Left, Gamepad_DPad_Right, Gamepad_Special_Right; static const FKey TouchKeys[11]; static void GetAllKeys(TArray<FKey>&) {} };
namespace ETouchIndex { enum Type { Touch1 }; }
struct APlayerCameraManager : AActor { FVector GetCameraLocation() const { return {}; } FRotator GetCameraRotation() const { return {}; } };
struct APlayerController : AActor { UObject *Player, *Pawn, *Character, *PlayerState, *PlayerInput, *CheatManager, *MyHUD; FRotator ControlRotation; FName StateName; float ForceFeedbackScale; TArray<AActor*> HiddenActors; typedef APlayerController Super; bool bShouldPerformFullTickWhenPaused, bShowMouseCursor; TObjectPtr<APlayerCameraManager> PlayerCameraManager; virtual void PlayerTick(float) {} void Possess(APawn*) {} APawn* GetPawn() const { return nullptr; } ULocalPlayer* GetLocalPlayer() const { return nullptr; } bool SetPause(bool) { return true; } bool IsInputKeyDown(FKey) const { return true; } bool WasInputKeyJustPressed(FKey) const { return true; } float GetInputAnalogKeyState(FKey) const { return 0; } void GetInputMouseDelta(float&, float&) const {} bool GetMousePosition(float&, float&) const { return true; } void GetInputTouchState(ETouchIndex::Type, float&, float&, bool&) const {} void GetViewportSize(int32&, int32&) const {} template <class T> T* GetHUD() const { return nullptr; } void SetViewTarget(AActor*) {} FString ConsoleCommand(const FString&, bool = true) { return {}; } };
struct FCompositeFont { FCompositeFont() {} }; enum class EFontHinting : uint8 { Default }; enum class EFontLoadingPolicy : uint8 { LazyLoad, Stream, Inline };
struct FStandaloneCompositeFont : FCompositeFont { FStandaloneCompositeFont(const FName&, const FString&, const EFontHinting, const EFontLoadingPolicy) {} };
struct FSlateFontInfo { FSlateFontInfo() {} FSlateFontInfo(TSharedPtr<const FCompositeFont>, const float, const FName& = NAME_None) {} };
struct FSlateBrush { FVector2D ImageSize; void SetResourceObject(UObject*) {} };
struct FCoreStyle { static FCoreStyle& Get(); const FSlateBrush* GetBrush(const FName) const { return nullptr; } static FSlateFontInfo GetDefaultFontStyle(const FName, const float) { return {}; } };
struct FCanvasTextItem { bool bCentreX; FCanvasTextItem(const FVector2D&, const FText&, const FSlateFontInfo&, const FLinearColor&) {} void EnableShadow(const FLinearColor&) {} }; struct UCanvas : UObject { int32 SizeX, SizeY; void DrawItem(FCanvasTextItem&) {} };
struct AHUD : AActor { float RenderDelta, LastHUDRenderTime; TArray<FName> DebugDisplay; UObject* DebugCanvas; typedef AHUD Super; TObjectPtr<APlayerController> PlayerOwner; TObjectPtr<UCanvas> Canvas; virtual void DrawHUD() {} void DrawRect(FLinearColor, float, float, float, float) {} void DrawLine(float, float, float, float, FLinearColor, float = 0) {} };
// --- Slate и UMG: только то, что зовёт ApexUIWidget
struct FSlateFontMeasure { FVector2D Measure(const FString&, const FSlateFontInfo&, float = 1.f) const { return {}; } };
struct FSlateResourceHandle {}; struct FSlateRenderer { FSlateResourceHandle GetResourceHandle(const FSlateBrush&) { return {}; } TSharedRef<FSlateFontMeasure> GetFontMeasureService() const { return {}; } };
struct FSlateRenderTransform { FVector2f TransformPoint(const FVector2f& p) const { return p; } }; inline FVector2f TransformPoint(const FSlateRenderTransform&, const FVector2f& p) { return p; }
struct FSlateLayoutTransform { explicit FSlateLayoutTransform(const FVector2f&) {} }; struct FPaintGeometry {};
struct FGeometry { FVector2f GetLocalSize() const { return {}; } const FSlateRenderTransform& GetAccumulatedRenderTransform() const { static FSlateRenderTransform t; return t; } FPaintGeometry ToPaintGeometry(const FVector2f&, const FSlateLayoutTransform&) const { return {}; } };
struct FPaintArgs {}; struct FSlateRect {}; struct FWidgetStyle {}; struct FSlateWindowElementList {}; struct SWidget {}; typedef uint32 SlateIndex; struct ISlateUpdatableInstanceBuffer; enum class ESlateDrawEffect : uint8 { None };
struct FSlateVertex { float TexCoords[4]; FVector2f MaterialTexCoords, Position; FColor Color, SecondaryColor; uint16 PixelSize[2]; };
struct FSlateDrawElement { static void MakeCustomVerts(FSlateWindowElementList&, uint32, const FSlateResourceHandle&, const TArray<FSlateVertex>&, const TArray<SlateIndex>&, ISlateUpdatableInstanceBuffer*, uint32, uint32, ESlateDrawEffect = ESlateDrawEffect::None) {} static void MakeText(FSlateWindowElementList&, uint32, const FPaintGeometry&, const FString&, const FSlateFontInfo&, ESlateDrawEffect, const FLinearColor&) {} };
enum class ESlateVisibility : uint8 { Visible, Collapsed, Hidden, HitTestInvisible }; struct UPanelSlot : UObject {}; struct UCanvasPanelSlot : UPanelSlot { void SetPosition(FVector2D) {} void SetSize(FVector2D) {} };
struct UWidget : UObject { TObjectPtr<UPanelSlot> Slot; UObject *Navigation, *ToolTipWidget; void SetVisibility(ESlateVisibility) {} protected: virtual TSharedRef<SWidget> RebuildWidget() { return {}; } public: virtual ~UWidget() {} };
struct UCanvasPanel : UWidget { static UClass* StaticClass(); UCanvasPanelSlot* AddChildToCanvas(UWidget*) { return nullptr; } }; struct UBackgroundBlur : UWidget { static UClass* StaticClass(); void SetBlurStrength(float) {} };
struct UWidgetTree : UObject { TObjectPtr<UWidget> RootWidget; template <class T> T* ConstructWidget(UClass*) { return nullptr; } };
struct UUserWidget : UWidget { TObjectPtr<UWidgetTree> WidgetTree; int32 Priority; void AddToViewport(int32 = 0) {} protected: virtual TSharedRef<SWidget> RebuildWidget() override { return {}; } virtual int32 NativePaint(const FPaintArgs&, const FGeometry&, const FSlateRect&, FSlateWindowElementList&, int32, const FWidgetStyle&, bool) const { return 0; } };
struct UCommonUserWidget : UUserWidget { typedef UCommonUserWidget Super; }; template <class T> T* CreateWidget(APlayerController*, UClass*) { return nullptr; }
struct UWidgetLayoutLibrary { static FVector2D GetViewportSize(const UObject*) { return {}; } static float GetViewportScale(const UObject*) { return 1; } };
enum class ECommonInputType : uint8 { MouseAndKeyboard, Gamepad, Touch }; struct UCommonInputSubsystem : UObject { static UCommonInputSubsystem* Get(const ULocalPlayer*) { return nullptr; } ECommonInputType GetCurrentInputType() const { return ECommonInputType::Gamepad; } };
struct FImageUtils { static UTexture2D* ImportFileAsTexture2D(const FString&) { return nullptr; } }; struct IFileManager { static IFileManager& Get(); void FindFiles(TArray<FString>&, const TCHAR*, bool, bool) const {} };
namespace EWindowMode { enum Type { Fullscreen, WindowedFullscreen, Windowed }; }
struct UGameUserSettings : UObject { void EnableHDRDisplayOutput(bool, int32 = 1000) {} FIntPoint GetScreenResolution() const { return {}; } void SetScreenResolution(FIntPoint) {} void ApplyResolutionSettings(bool) {} void SaveSettings() {} EWindowMode::Type GetFullscreenMode() const { return EWindowMode::Windowed; } void SetFullscreenMode(EWindowMode::Type) {} };
struct UEngine : UObject { TObjectPtr<UGameViewportClient> GameViewport; UGameUserSettings* GetGameUserSettings() { return nullptr; } void SetMaxFPS(float) {} }; extern UEngine* GEngine;
namespace EQuitPreference { enum Type { Quit }; } struct UKismetSystemLibrary { static void QuitGame(const UObject*, APlayerController*, EQuitPreference::Type, bool) {} static bool GetSupportedFullscreenResolutions(TArray<FIntPoint>&) { return true; } };
enum EConsoleVariableFlags { ECVF_SetByCode }; struct IConsoleVariable { void Set(const TCHAR*, EConsoleVariableFlags) {} void Set(int32, EConsoleVariableFlags) {} }; struct IConsoleManager { static IConsoleManager& Get(); IConsoleVariable* FindConsoleVariable(const TCHAR*) { return nullptr; } };
extern bool GRHISupportsRayTracing, GRHISupportsHDROutput; extern FString GRHIAdapterName; extern uint32 GGameThreadTime, GRenderThreadTime;
struct FPlatformTime { static double Seconds() { return 0; } static uint32 Cycles() { return 0; } static double ToMilliseconds(uint32) { return 0; } }; struct FPlatformMisc { static void RequestExit(bool) {} };
struct FCommandLine { static const TCHAR* Get() { return L""; } }; struct FParse { static bool Param(const TCHAR*, const TCHAR*) { return true; } static bool Value(const TCHAR*, const TCHAR*, FString&) { return true; } };
struct FPaths { static FString ProjectSavedDir() { return {}; } static FString ProjectContentDir() { return {}; } static bool FileExists(const FString&) { return true; } static FString GetBaseFilename(const FString& s) { return s; } }; struct FDateTime { static FDateTime Now() { return {}; } FString ToString() const { return {}; } }; struct FFileHelper { static bool LoadFileToString(FString&, const TCHAR*) { return true; } static bool SaveStringToFile(const FString&, const TCHAR*) { return true; } };
struct FForceFeedbackValues { float LeftLarge, LeftSmall, RightLarge, RightSmall; }; struct IInputInterface { void SetForceFeedbackChannelValues(int32, const FForceFeedbackValues&) {} }; struct FGenericWindow { void* GetOSWindowHandle() const { return nullptr; } }; struct TStubWindow { FGenericWindow w; bool IsValid() const { return true; } FGenericWindow* operator->() { return &w; } };
struct SWindow { TStubWindow GetNativeWindow() const { return {}; } }; struct FSlateApplication { FSlateRenderer* GetRenderer() const { return nullptr; } TSharedPtr<SWindow> GetActiveTopLevelWindow() const { return {}; } static bool IsInitialized() { return true; } static FSlateApplication& Get(); IInputInterface* GetInputInterface() const { return nullptr; } };
