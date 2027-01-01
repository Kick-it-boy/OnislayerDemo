// OniHunter hero character implementation.
#include "OniHeroCharacter.h"
#include "OniHeroAnimInstance.h"
#include "Camera/CameraComponent.h"
#include "Components/CapsuleComponent.h"
#include "Components/SkeletalMeshComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Components/InputComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/SkeletalMeshSocket.h"
#include "Animation/AnimSequence.h"
#include "Animation/AnimInstance.h"
#include "Animation/AnimMontage.h"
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
	static ConstructorHelpers::FClassFinder<UAnimInstance> TerrainAnimAuto(TEXT("/Game/hero/CombatPreview/ABP_OniHeroCombatPreview.ABP_OniHeroCombatPreview_C"));
	if (TerrainAnimAuto.Succeeded()) { TerrainAnimClass = TerrainAnimAuto.Class; }
	static ConstructorHelpers::FObjectFinder<UStaticMesh> DrawnKatanaAuto(TEXT("/Game/hero/CombatPreview/SM_HeroKatana_Drawn.SM_HeroKatana_Drawn"));
	if (DrawnKatanaAuto.Succeeded()) { DrawnKatanaMesh = DrawnKatanaAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UAnimMontage> LightAAuto(TEXT("/Game/hero/CombatPreview/Montages/AM_Combat_SingleA.AM_Combat_SingleA"));
	static ConstructorHelpers::FObjectFinder<UAnimMontage> LightBAuto(TEXT("/Game/hero/CombatPreview/Montages/AM_Combat_SingleB.AM_Combat_SingleB"));
	static ConstructorHelpers::FObjectFinder<UAnimMontage> LightCAuto(TEXT("/Game/hero/CombatPreview/Montages/AM_Combat_SingleC.AM_Combat_SingleC"));
	LightAttackMontages = { LightAAuto.Object, LightBAuto.Object, LightCAuto.Object };
	static ConstructorHelpers::FObjectFinder<UAnimMontage> HeavyAuto(TEXT("/Game/hero/CombatPreview/Montages/AM_Combat_HeavyCombo.AM_Combat_HeavyCombo"));
	if (HeavyAuto.Succeeded()) { HeavyComboMontage = HeavyAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UAnimMontage> DashAuto(TEXT("/Game/hero/CombatPreview/Montages/AM_Combat_Dash.AM_Combat_Dash"));
	if (DashAuto.Succeeded()) { DashAttackMontage = DashAuto.Object; }
	static ConstructorHelpers::FObjectFinder<UAnimSequence> AuditAttackAuto(TEXT("/Game/hero/CombatPreview/Animations/SKM_Quaternius_UAL2Armature_Sword_Regular_Combo.SKM_Quaternius_UAL2Armature_Sword_Regular_Combo"));
	if (AuditAttackAuto.Succeeded()) { AuditAttackAnimation = AuditAttackAuto.Object; }

	// Skinned body attached below the capsule center so feet sit on the ground.
	BodyMesh = CreateDefaultSubobject<USkeletalMeshComponent>(TEXT("BodyMesh"));
	BodyMesh->SetupAttachment(GetCapsuleComponent());
	BodyMesh->SetRelativeLocation(FVector(0.0f, 0.0f, -92.0f));
	// Blender/FBX source faces -Y; align the character's front with Unreal +X.
	BodyMesh->SetRelativeRotation(FRotator(0.0f, -90.0f, 0.0f));
	BodyMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	BodyMesh->SetCollisionProfileName(FName("NoCollision"));
	BodyMesh->SetOwnerNoSee(true);   // first-person: owner sees no body

	DrawnSword = CreateDefaultSubobject<UStaticMeshComponent>(TEXT("DrawnSword"));
	DrawnSword->SetupAttachment(BodyMesh, TEXT("SwordDrawSocket"));
	// FBX unit compensation leaves the hand bone at scale 100. The extracted
	// static mesh is already in centimetres and must not inherit that scale.
	DrawnSword->SetAbsolute(false, false, true);
	DrawnSword->SetWorldScale3D(FVector::OneVector);
	DrawnSword->SetStaticMesh(DrawnKatanaMesh);
	DrawnSword->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	DrawnSword->SetGenerateOverlapEvents(false);
	DrawnSword->SetRelativeLocation(FVector::ZeroVector);
	// The hand's -Y axis runs from the wrist toward the fingers. The extracted
	// blade points along mesh -Y, so -90 degrees about X aligns it with hand +Z,
	// perpendicular to the fingers rather than sideways through the forearm.
	DrawnSword->SetRelativeRotation(FRotator(-90.0f, 0.0f, 0.0f));
	DrawnSword->SetVisibility(false);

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

void AOniHeroCharacter::SetupPlayerInputComponent(UInputComponent* PlayerInputComponent)
{
	Super::SetupPlayerInputComponent(PlayerInputComponent);
	PlayerInputComponent->BindKey(EKeys::LeftMouseButton, IE_Pressed, this, &AOniHeroCharacter::PlayLightCombo);
	PlayerInputComponent->BindKey(EKeys::RightMouseButton, IE_Pressed, this, &AOniHeroCharacter::PlayHeavyCombo);
	PlayerInputComponent->BindKey(EKeys::Q, IE_Pressed, this, &AOniHeroCharacter::PlayDashAttack);
}

void AOniHeroCharacter::PlayLightCombo()
{
	if (IsLightAttackActive())
	{
		// Buffer one continuation instead of restarting the current swing. Repeated
		// clicks during one swing cannot stack an unbounded sequence of attacks.
		bLightAttackQueued = true;
		UE_LOG(LogTemp, Log, TEXT("TEL HERO_COMBAT Event=LightQueued Active=%s Next=%d"),
			*ActiveLightAttackMontage->GetName(), NextLightAttackIndex);
		return;
	}
	StartNextLightAttack();
}

bool AOniHeroCharacter::IsLightAttackActive() const
{
	return ActiveLightAttackMontage && GetWorld()
		&& GetWorld()->GetTimeSeconds() < LightAttackEndTimeSeconds;
}

void AOniHeroCharacter::StartNextLightAttack()
{
	if (!LightAttackMontages.IsValidIndex(NextLightAttackIndex))
	{
		ResetLightCombo();
	}
	if (!LightAttackMontages.IsValidIndex(NextLightAttackIndex))
	{
		return;
	}

	const int32 AttackIndex = NextLightAttackIndex;
	UAnimMontage* Montage = LightAttackMontages[AttackIndex];
	if (!Montage)
	{
		ResetLightCombo();
		return;
	}

	ActiveLightAttackMontage = Montage;
	NextLightAttackIndex = (AttackIndex + 1) % LightAttackMontages.Num();
	PlayCombatMontage(Montage);

	UAnimInstance* Anim = BodyMesh ? BodyMesh->GetAnimInstance() : nullptr;
	if (!Anim || !Anim->Montage_IsActive(Montage))
	{
		ResetLightCombo();
		return;
	}
	LightAttackEndTimeSeconds = GetWorld()
		? GetWorld()->GetTimeSeconds() + Montage->GetPlayLength()
		: 0.0f;
}

void AOniHeroCharacter::ResetLightCombo()
{
	ActiveLightAttackMontage = nullptr;
	NextLightAttackIndex = 0;
	LightAttackEndTimeSeconds = 0.0f;
	bLightAttackQueued = false;
}

void AOniHeroCharacter::PlayHeavyCombo()
{
	ResetLightCombo();
	PlayCombatMontage(HeavyComboMontage);
}

void AOniHeroCharacter::PlayDashAttack()
{
	ResetLightCombo();
	PlayCombatMontage(DashAttackMontage);
}

void AOniHeroCharacter::PlayCombatMontage(UAnimMontage* Montage)
{
	if (!Montage || !BodyMesh)
	{
		return;
	}
	if (FParse::Param(FCommandLine::Get(), TEXT("HeroAuditRawAttack")) && AuditAttackAnimation)
	{
		BodyMesh->PlayAnimation(AuditAttackAnimation, false);
		SetCombatSwordDrawn(true);
		UE_LOG(LogTemp, Log, TEXT("TEL HERO_AUDIT Mode=RawAttack Clip=%s"), *AuditAttackAnimation->GetName());
		return;
	}
	UAnimInstance* Anim = BodyMesh->GetAnimInstance();
	if (!Anim)
	{
		return;
	}
	// Montage_Play stops montages in the same group using this montage's BlendIn
	// settings. Calling Montage_Stop manually beforehand double-interrupted the slot.
	const float Duration = Anim->Montage_Play(Montage, 1.0f);
	SetCombatSwordDrawn(Duration > 0.0f);
	UE_LOG(LogTemp, Log, TEXT("TEL HERO_COMBAT Event=Play Montage=%s Duration=%.3f Drawn=%d"),
		*Montage->GetName(), Duration, bCombatSwordDrawn ? 1 : 0);
}

void AOniHeroCharacter::SetCombatSwordDrawn(bool bDrawn)
{
	if (!BodyMesh || !DrawnSword || bCombatSwordDrawn == bDrawn)
	{
		return;
	}
	bCombatSwordDrawn = bDrawn;
	DrawnSword->SetVisibility(bDrawn, false);
	if (bDrawn)
	{
		BodyMesh->HideBoneByName(TEXT("weapon_sword"), PBO_Term);
	}
	else
	{
		BodyMesh->UnHideBoneByName(TEXT("weapon_sword"));
	}
	UE_LOG(LogTemp, Log, TEXT("TEL HERO_COMBAT Event=%s"), bDrawn ? TEXT("Draw") : TEXT("Sheath"));
}

void AOniHeroCharacter::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);

	UAnimInstance* Anim = BodyMesh ? BodyMesh->GetAnimInstance() : nullptr;
	const bool bRawAttackAudit = FParse::Param(FCommandLine::Get(), TEXT("HeroAuditRawAttack"));
	// UE ends montage activity when blend-out starts. Keep the combo window open
	// for the clip's full play length so recovery clicks continue instead of resetting to A.
	if (!bRawAttackAudit && ActiveLightAttackMontage && !IsLightAttackActive())
	{
		ActiveLightAttackMontage = nullptr;
		if (bLightAttackQueued)
		{
			bLightAttackQueued = false;
			UE_LOG(LogTemp, Log, TEXT("TEL HERO_COMBAT Event=LightContinue Next=%d"), NextLightAttackIndex);
			StartNextLightAttack();
		}
		else
		{
			ResetLightCombo();
		}
	}

	if (bCombatSwordDrawn && !bRawAttackAudit)
	{
		const bool bPlaying = Anim && (IsLightAttackActive()
			|| (HeavyComboMontage && Anim->Montage_IsPlaying(HeavyComboMontage))
			|| (DashAttackMontage && Anim->Montage_IsPlaying(DashAttackMontage)));
		if (!bPlaying)
		{
			SetCombatSwordDrawn(false);
		}
	}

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
			if (bCombatSwordDrawn && DrawnSword)
			{
				const USpringArmComponent* Boom = FindComponentByClass<USpringArmComponent>();
				const FTransform InverseMesh = BodyMesh->GetComponentTransform().Inverse();
				const FVector Root = InverseMesh.TransformPosition(BodyMesh->GetBoneTransform(0).GetLocation());
				const FVector Hand = InverseMesh.TransformPosition(BodyMesh->GetBoneTransform(BodyMesh->GetBoneIndex(TEXT("hand_r"))).GetLocation());
				const FVector Sword = InverseMesh.TransformPosition(DrawnSword->GetComponentLocation());
				const FVector LeftFoot = InverseMesh.TransformPosition(BodyMesh->GetBoneTransform(BodyMesh->GetBoneIndex(TEXT("foot_l"))).GetLocation());
				const FVector RightFoot = InverseMesh.TransformPosition(BodyMesh->GetBoneTransform(BodyMesh->GetBoneIndex(TEXT("foot_r"))).GetLocation());
				const UAnimMontage* ActiveMontage = Anim ? Anim->GetCurrentActiveMontage() : nullptr;
				UE_LOG(LogTemp, Log, TEXT("TEL HERO_COMBAT_POSE Montage=%s Speed=%.1f GripDistance=%.1f LF=(%.1f,%.1f,%.1f) RF=(%.1f,%.1f,%.1f) Hand=(%.1f,%.1f,%.1f) Sword=(%.1f,%.1f,%.1f)"),
					ActiveMontage ? *ActiveMontage->GetName() : TEXT("None"), GetVelocity().Size2D(),
					FVector::Dist(Hand, Sword),
					LeftFoot.X, LeftFoot.Y, LeftFoot.Z, RightFoot.X, RightFoot.Y, RightFoot.Z,
					Hand.X, Hand.Y, Hand.Z, Sword.X, Sword.Y, Sword.Z);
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
		// Socket translations inherit the hand bone's scale 100: 0.05 local = 5 cm.
		EnsureWeaponSocket(TEXT("SwordDrawSocket"), TEXT("hand_r"), FVector(0.0, -0.05, 0.0));

		BodyMesh->SetSkeletalMesh(HeroBody);
		BodyMesh->SetOwnerNoSee(false);
		if (TerrainAnimClass && !FParse::Param(FCommandLine::Get(), TEXT("HeroAuditRawLocomotion")))
		{
			BodyMesh->SetAnimInstanceClass(TerrainAnimClass);
			bUsingTerrainAnim = BodyMesh->GetAnimInstance() != nullptr;
		}
		UE_LOG(LogTemp, Log, TEXT("TEL HERO_AUDIT RawLocomotion=%d NoIK=%d RawAttack=%d"),
			FParse::Param(FCommandLine::Get(), TEXT("HeroAuditRawLocomotion")) ? 1 : 0,
			FParse::Param(FCommandLine::Get(), TEXT("HeroAuditNoIK")) ? 1 : 0,
			FParse::Param(FCommandLine::Get(), TEXT("HeroAuditRawAttack")) ? 1 : 0);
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