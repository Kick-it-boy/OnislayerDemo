// OniHunter hero character implementation.
#include "OniHeroCharacter.h"
#include "OniHeroAnimInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Animation/AnimSequence.h"
#include "Engine/Engine.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/PlayerController.h"
#include "GameFramework/SpringArmComponent.h"
#include "EnhancedInputSubsystems.h"
#include "InputMappingContext.h"
#include "UObject/ConstructorHelpers.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"
#include "Math/RotationMatrix.h"

AOniHeroCharacter::AOniHeroCharacter()
{
	// Capsule sized to the hero blockout (~1.85 m tall).
	GetCapsuleComponent()->SetCapsuleSize(34.0f, 92.0f);
	GetCharacterMovement()->MaxWalkSpeed = 400.0f;
	// Responsive third-person action movement: ~1.06 m jump apex, brisk fall,
	// and enough step height for ordinary stairs without capsule teleporting.
	GetCharacterMovement()->JumpZVelocity = 520.0f;
	GetCharacterMovement()->GravityScale = 1.3f;
	GetCharacterMovement()->MaxStepHeight = 45.0f;
	GetCharacterMovement()->SetWalkableFloorAngle(50.0f);
	GetCharacterMovement()->BrakingDecelerationFalling = 1500.0f;
	GetCharacterMovement()->AirControl = 0.5f;
	bUseControllerRotationYaw = false;
	GetCharacterMovement()->bOrientRotationToMovement = true;
	GetCharacterMovement()->RotationRate = FRotator(0.0f, 720.0f, 0.0f);

	// Input actions: reuse the template project's Enhanced Input assets (WASD + look + jump).
	static ConstructorHelpers::FObjectFinder<UInputAction> MoveAuto(TEXT("/Game/Input/Actions/IA_Move.IA_Move"));
	if (MoveAuto.Succeeded()) { MoveAction = MoveAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UInputAction> LookAuto(TEXT("/Game/Input/Actions/IA_Look.IA_Look"));
	if (LookAuto.Succeeded()) { LookAction = LookAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UInputAction> MouseLookAuto(TEXT("/Game/Input/Actions/IA_MouseLook.IA_MouseLook"));
	if (MouseLookAuto.Succeeded()) { MouseLookAction = MouseLookAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UInputAction> JumpAuto(TEXT("/Game/Input/Actions/IA_Jump.IA_Jump"));
	if (JumpAuto.Succeeded()) { JumpAction = JumpAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UInputMappingContext> IMCAuto(TEXT("/Game/Input/IMC_Default.IMC_Default"));
	if (IMCAuto.Succeeded()) { DefaultIMC = IMCAuto.Object; }

	// Native skinned hero and in-place clips. Movement and jumping remain capsule-driven.
	static ConstructorHelpers::FObjectFinder<USkeletalMesh> BodyAuto(TEXT("/Game/hero/KatanaClear_v23/SK_HeroBody_KatanaClear_v23.SK_HeroBody_KatanaClear_v23"));
	if (BodyAuto.Succeeded()) { HeroBody = BodyAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UAnimSequence> IdleAuto(TEXT("/Game/hero/KatanaClear_v23/Animations/A_Hero_Idle_Breath.A_Hero_Idle_Breath"));
	if (IdleAuto.Succeeded()) { IdleAnimation = IdleAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UAnimSequence> RunAuto(TEXT("/Game/hero/KatanaClear_v23/Animations/A_Hero_Run.A_Hero_Run"));
	if (RunAuto.Succeeded()) { RunAnimation = RunAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UAnimSequence> JumpAnimAuto(TEXT("/Game/hero/KatanaClear_v23/Animations/A_Hero_Jump.A_Hero_Jump"));
	if (JumpAnimAuto.Succeeded()) { JumpAnimation = JumpAnimAuto.Object; }
	static ConstructorHelpers::FClassFinder<UAnimInstance> TerrainAnimAuto(TEXT("/Game/hero/KatanaClear_v23/ABP_OniHeroTerrain.ABP_OniHeroTerrain_C"));
	if (TerrainAnimAuto.Succeeded()) { TerrainAnimClass = TerrainAnimAuto.Class; }

	// Skinned body attached below the capsule center so feet sit on the ground.
	BodyMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("BodyMesh"));
	BodyMesh->SetupAttachment(GetCapsuleComponent());
	BodyMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -92.0f));
	// Blender/FBX source faces -Y; align the character's front with Unreal +X.
	BodyMesh->SetRelativeRotation(FRotator(0.0f, -90.0f, 0.0f));
	BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BodyMesh->SetCollisionProfileName(FName("NoCollision"));
	BodyMesh->SetOwnerNoSee(true);   // first-person: owner sees no body

	// Reuse the template camera as a collision-aware third-person camera.
	// The spring arm retracts before courtyard walls instead of leaving the hero occluded.
	USpringArmComponent* CameraBoom = CreateDefaultSubobject<USpringArmComponent>(TEXT("HeroCameraBoom"));
	CameraBoom->SetupAttachment(GetCapsuleComponent());
	CameraBoom->SetRelativeLocation(FVector(0.0f, 0.0f, 70.0f));
	CameraBoom->TargetArmLength = 350.0f;
	CameraBoom->ProbeSize = 12.0f;
	CameraBoom->bDoCollisionTest = true;
	CameraBoom->bUsePawnControlRotation = true;

	UCameraComponent* ViewCamera = GetFirstPersonCameraComponent();
	ViewCamera->SetupAttachment(CameraBoom, USpringArmComponent::SocketName);
	ViewCamera->SetRelativeLocation(FVector::ZeroVector);
	ViewCamera->SetRelativeRotation(FRotator::ZeroRotator);
	ViewCamera->bUsePawnControlRotation = false;
	ViewCamera->bEnableFirstPersonFieldOfView = false;
	ViewCamera->bEnableFirstPersonScale = false;
	ViewCamera->SetFieldOfView(90.0f);
}

void AOniHeroCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	// Keep the player's planar bounds inside the courtyard walls (interior +/-450 X,
	// -850..+850 Y; capsule radius 34 -> clamp 416 / 816).
	const FVector L = GetActorLocation();
	const double CX = FMath::Clamp<double>(static_cast<double>(L.X), -416.0, 416.0);
	const double CY = FMath::Clamp<double>(static_cast<double>(L.Y), -816.0, 816.0);
	if (L.X != CX || L.Y != CY)
	{
		SetActorLocation(FVector(CX, CY, L.Z), true, nullptr);
	}

	EHeroMotionState DesiredState = EHeroMotionState::Idle;
	UAnimSequence* DesiredAnimation = IdleAnimation;
	if (GetCharacterMovement()->IsFalling())
	{
		DesiredState = EHeroMotionState::Jump;
		DesiredAnimation = JumpAnimation;
	}
	else if (GetVelocity().SizeSquared2D() > FMath::Square(5.0f))
	{
		DesiredState = EHeroMotionState::Run;
		DesiredAnimation = RunAnimation;
	}
	if (BodyMesh && DesiredAnimation && DesiredState != MotionState)
	{
		if (!bUsingTerrainAnim)
		{
			BodyMesh->PlayAnimation(DesiredAnimation, DesiredState != EHeroMotionState::Jump);
		}
		MotionState = DesiredState;
	}

	if (FParse::Param(FCommandLine::Get(), TEXT("DojoTelemetry")))
	{
		DojoTelemetryTime += DeltaSeconds;
		if (DojoTelemetryTime >= 0.1f)
		{
			DojoTelemetryTime = 0.0f;
			const FVector P = GetActorLocation();
			UE_LOG(LogTemp, Log, TEXT("TEL HERO_POS X=%.2f Y=%.2f Z=%.2f"), P.X, P.Y, P.Z);
			const TCHAR* MotionName = MotionState == EHeroMotionState::Jump ? TEXT("Jump") : (MotionState == EHeroMotionState::Run ? TEXT("Run") : TEXT("Idle"));
			UE_LOG(LogTemp, Log, TEXT("TEL HERO_ANIM State=%s Speed=%.2f VZ=%.2f Falling=%d"), MotionName, GetVelocity().Size2D(), GetVelocity().Z, GetCharacterMovement()->IsFalling() ? 1 : 0);
			if (const UOniHeroAnimInstance* TerrainAnim = BodyMesh ? Cast<UOniHeroAnimInstance>(BodyMesh->GetAnimInstance()) : nullptr)
			{
				UE_LOG(LogTemp, Log, TEXT("TEL HERO_IK Pelvis=%.2f LEffector=%.2f REffector=%.2f LGround=%.2f RGround=%.2f LAlpha=%.2f RAlpha=%.2f LHand=%.2f RHand=%.2f"),
					TerrainAnim->PelvisOffset, TerrainAnim->DebugLeftEffectorZ, TerrainAnim->DebugRightEffectorZ,
					TerrainAnim->DebugLeftGroundZ, TerrainAnim->DebugRightGroundZ, TerrainAnim->LeftFootAlpha, TerrainAnim->RightFootAlpha,
					TerrainAnim->LeftHandAlpha, TerrainAnim->RightHandAlpha);
			}
			if (!DojoBoundaryReported && GetWorld())
			{
				DojoBoundaryReported = true;
				const TCHAR* Names[] = { TEXT("East"), TEXT("West"), TEXT("North"), TEXT("South") };
				const FVector Directions[] = { FVector::UnitX(), -FVector::UnitX(), FVector::UnitY(), -FVector::UnitY() };
				for (int32 i = 0; i < 4; ++i)
				{
					FHitResult Hit;
					FCollisionQueryParams Params;
					Params.AddIgnoredActor(this);
					const bool bHit = GetWorld()->LineTraceSingleByChannel(Hit, P, P + Directions[i] * 2000.0, ECC_Visibility, Params);
					UE_LOG(LogTemp, Log, TEXT("TEL WALL_HIT Dir=%s Hit=%d X=%.2f Y=%.2f Z=%.2f"), Names[i], bHit ? 1 : 0, Hit.ImpactPoint.X, Hit.ImpactPoint.Y, Hit.ImpactPoint.Z);
				}
			}
		}
	}
}

void AOniHeroCharacter::DoMove(float Right, float Forward)
{
	if (!GetController())
	{
		return;
	}

	// The mesh rotates toward velocity. Read the controller's yaw instead of the
	// actor axes so turning cannot rotate the input vector and create a feedback loop.
	const FRotator YawRotation(0.0f, GetControlRotation().Yaw, 0.0f);
	const FVector ForwardDirection = FRotationMatrix(YawRotation).GetUnitAxis(EAxis::X);
	const FVector RightDirection = FRotationMatrix(YawRotation).GetUnitAxis(EAxis::Y);
	AddMovementInput(ForwardDirection, Forward);
	AddMovementInput(RightDirection, Right);
}

void AOniHeroCharacter::BeginPlay()
{
	Super::BeginPlay();

	if (HeroBody && BodyMesh)
	{
		// Runtime sockets avoid the UE 5.9 Python read-only SocketName limitation.
		// Sheathed meshes already follow weapon_scabbard/weapon_sword through skinning;
		// future combat code can attach the sword to SwordDrawSocket when drawing it.
		auto EnsureWeaponSocket = [this](FName SocketName, FName BoneName, const FVector& RelativeLocation)
		{
			if (HeroBody->FindSocket(SocketName))
			{
				return;
			}
			USkeletalMeshSocket* Socket = NewObject<USkeletalMeshSocket>(HeroBody, SocketName);
			Socket->SocketName = SocketName;
			Socket->BoneName = BoneName;
			Socket->RelativeLocation = RelativeLocation;
			HeroBody->AddSocket(Socket);
		};
		EnsureWeaponSocket(TEXT("SheathCarrySocket"), TEXT("weapon_scabbard"), FVector::ZeroVector);
		EnsureWeaponSocket(TEXT("SwordDrawSocket"), TEXT("hand_r"), FVector(0.0, 10.0, 0.0));

		BodyMesh->SetSkeletalMesh(HeroBody);
		BodyMesh->SetOwnerNoSee(false);
		if (TerrainAnimClass)
		{
			BodyMesh->SetAnimInstanceClass(TerrainAnimClass);
			bUsingTerrainAnim = BodyMesh->GetAnimInstance() != nullptr;
		}
		UE_LOG(LogTemp, Log, TEXT("HERO_KATANA_CLEAR_V23 Mesh=%s CarrySocket=%d DrawSocket=%d ScabbardBone=%d SwordBone=%d TerrainIK=%d"),
			*HeroBody->GetName(), BodyMesh->DoesSocketExist(TEXT("SheathCarrySocket")), BodyMesh->DoesSocketExist(TEXT("SwordDrawSocket")),
			BodyMesh->GetBoneIndex(TEXT("weapon_scabbard")), BodyMesh->GetBoneIndex(TEXT("weapon_sword")), bUsingTerrainAnim ? 1 : 0);
		UE_LOG(LogTemp, Log, TEXT("HERO_MOVEMENT_CONFIG WalkSpeed=%.2f JumpZVelocity=%.2f GravityScale=%.2f StepHeight=%.2f FloorAngle=%.2f AirControl=%.2f"),
			GetCharacterMovement()->MaxWalkSpeed, GetCharacterMovement()->JumpZVelocity, GetCharacterMovement()->GravityScale,
			GetCharacterMovement()->MaxStepHeight, GetCharacterMovement()->GetWalkableFloorAngle(), GetCharacterMovement()->AirControl);
		if (IdleAnimation && !bUsingTerrainAnim)
		{
			BodyMesh->PlayAnimation(IdleAnimation, true);
			MotionState = EHeroMotionState::Idle;
		}
	}
	else
	{
		UE_LOG(LogTemp, Warning, TEXT("AOniHeroCharacter: HeroBody not set (/Game/hero/KatanaClear_v23/SK_HeroBody_KatanaClear_v23 missing)."));
	}

	if (DefaultIMC)
	{
		if (APlayerController* PC = Cast<APlayerController>(GetController()))
		{
			if (ULocalPlayer* LP = PC->GetLocalPlayer())
			{
				if (UEnhancedInputLocalPlayerSubsystem* Sub = LP->GetSubsystem<UEnhancedInputLocalPlayerSubsystem>())
				{
					Sub->AddMappingContext(DefaultIMC, 0);
				}
			}
		}
	}
}