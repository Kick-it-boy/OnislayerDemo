#include "OniHeroAnimInstance.h"

#include "Animation/AnimNode_AssetPlayerBase.h"
#include "Components/SkeletalMeshComponent.h"
#include "Engine/EngineTypes.h"
#include "Engine/SkeletalMesh.h"
#include "Engine/World.h"
#include "GameFramework/Character.h"
#include "GameFramework/CharacterMovementComponent.h"
#include "GameFramework/Pawn.h"
#include "Misc/CommandLine.h"
#include "Misc/Parse.h"

namespace
{
	FTransform GetReferenceComponentTransform(const USkeletalMeshComponent* Mesh, int32 BoneIndex)
	{
		FTransform Result = FTransform::Identity;
		while (Mesh && BoneIndex != INDEX_NONE && BoneIndex >= 0)
		{
			Result = Result * Mesh->GetRefPoseTransform(BoneIndex);
			BoneIndex = Mesh->GetSkeletalMeshAsset()->GetRefSkeleton().GetParentIndex(BoneIndex);
		}
		return Result;
	}

	float SmoothAlpha(float Current, float Target, float DeltaSeconds, float Speed)
	{
		return FMath::FInterpTo(Current, Target, DeltaSeconds, Speed);
	}
}

void UOniHeroAnimInstance::NativeInitializeAnimation()
{
	Super::NativeInitializeAnimation();
	bPoseInitialized = false;
	PelvisOffset = 0.0f;
	LeftFootAlpha = RightFootAlpha = 0.0f;
	LeftHandAlpha = RightHandAlpha = 0.0f;
	LeftSlopeCorrection = RightSlopeCorrection = FQuat::Identity;
}

void UOniHeroAnimInstance::NativeUpdateAnimation(float DeltaSeconds)
{
	Super::NativeUpdateAnimation(DeltaSeconds);

	APawn* Pawn = TryGetPawnOwner();
	USkeletalMeshComponent* Mesh = GetSkelMeshComponent();
	if (!Pawn || !Mesh || !Mesh->GetWorld() || DeltaSeconds <= 0.0f)
	{
		return;
	}

	const ACharacter* Character = Cast<ACharacter>(Pawn);
	const UCharacterMovementComponent* CharacterMovement = Character ? Character->GetCharacterMovement() : nullptr;
	const bool bFalling = CharacterMovement && CharacterMovement->IsFalling();
	const bool bOnFlatGround = CharacterMovement
		&& CharacterMovement->CurrentFloor.bBlockingHit
		&& CharacterMovement->CurrentFloor.HitResult.ImpactNormal.Z >= 0.999f;
	Speed = Pawn->GetVelocity().Size2D();
	MotionState = bFalling ? 2 : (Speed > 5.0f ? 1 : 0);

	// Locomotion and full-body combat clips already contain their own foot planting.
	// NativeUpdateAnimation runs before the current pose is evaluated, so sampling
	// Mesh bone transforms here would otherwise reuse last frame's IK output as the
	// next target. Flat floors and moving/combat poses use the authored animation
	// directly. Reserve terrain foot IK for stationary uneven-ground contact until
	// a pre-IK animation pose is sampled explicitly.
	const bool bUseTerrainFootIK = !bFalling && !bOnFlatGround && Speed <= 5.0f && GetCurrentActiveMontage() == nullptr;
	if (!bUseTerrainFootIK)
	{
		bPoseInitialized = false;
		LeftSlopeCorrection = RightSlopeCorrection = FQuat::Identity;
	}

	// Diagnostic-only isolation: preserve locomotion and montage slots, but bypass
	// every procedural terrain/wall correction for -HeroAuditNoIK.
	if (FParse::Param(FCommandLine::Get(), TEXT("HeroAuditNoIK")))
	{
		PelvisOffset = 0.0f;
		LeftFootAlpha = RightFootAlpha = 0.0f;
		LeftHandAlpha = RightHandAlpha = 0.0f;
		return;
	}

	const FTransform& ComponentTransform = Mesh->GetComponentTransform();
	const FTransform InverseComponent = ComponentTransform.Inverse();
	const auto BoneComponent = [Mesh, &InverseComponent](FName BoneName)
	{
		return InverseComponent.TransformPosition(Mesh->GetBoneTransform(Mesh->GetBoneIndex(BoneName)).GetLocation());
	};
	const auto BoneWorld = [Mesh](FName BoneName)
	{
		return Mesh->GetBoneTransform(Mesh->GetBoneIndex(BoneName)).GetLocation();
	};

	const FVector LeftFootWorld = BoneWorld(TEXT("foot_l"));
	const FVector RightFootWorld = BoneWorld(TEXT("foot_r"));
	const FVector LeftFootComponent = BoneComponent(TEXT("foot_l"));
	const FVector RightFootComponent = BoneComponent(TEXT("foot_r"));
	const FVector LeftHandComponent = BoneComponent(TEXT("hand_l"));
	const FVector RightHandComponent = BoneComponent(TEXT("hand_r"));
	const FVector LeftElbowComponent = BoneComponent(TEXT("lowerarm_l"));
	const FVector RightElbowComponent = BoneComponent(TEXT("lowerarm_r"));

	if (!bPoseInitialized)
	{
		LeftRestSoleOffset = FMath::Max(2.0f, GetReferenceComponentTransform(Mesh, Mesh->GetBoneIndex(TEXT("foot_l"))).GetLocation().Z);
		RightRestSoleOffset = FMath::Max(2.0f, GetReferenceComponentTransform(Mesh, Mesh->GetBoneIndex(TEXT("foot_r"))).GetLocation().Z);
		LeftFootEffector = LeftFootComponent;
		RightFootEffector = RightFootComponent;
		LeftHandEffector = LeftHandComponent;
		RightHandEffector = RightHandComponent;
		LeftFootRotation = InverseComponent.TransformRotation(Mesh->GetBoneTransform(Mesh->GetBoneIndex(TEXT("foot_l"))).GetRotation()).Rotator();
		RightFootRotation = InverseComponent.TransformRotation(Mesh->GetBoneTransform(Mesh->GetBoneIndex(TEXT("foot_r"))).GetRotation()).Rotator();
		bPoseInitialized = true;
	}

	const float MeshGroundZ = Mesh->GetComponentLocation().Z;
	FCollisionQueryParams QueryParams(TEXT("OniHeroTerrainIK"), false, Pawn);
	QueryParams.bReturnPhysicalMaterial = false;

	// Use the source clip's phase for a small, bounded step lift. Reading the
	// previous IK-posed foot height here would feed last frame's correction back
	// into the next target and stretch the leg farther on every frame.
	float RunPhase = 0.0f;
	for (const FAnimNode_AssetPlayerBase* Player : GetInstanceAssetPlayers(TEXT("AnimGraph")))
	{
		if (Player && Player->GetAnimAsset() && Player->GetAnimAsset()->GetFName() == TEXT("A_Hero_Run"))
		{
			const float ClipLength = Player->GetCurrentAssetLength();
			if (ClipLength > KINDA_SMALL_NUMBER)
			{
				RunPhase = FMath::Frac(Player->GetCurrentAssetTime() / ClipLength);
			}
			break;
		}
	}
	const float GaitStrength = !bFalling ? FMath::Clamp(Speed / 400.0f, 0.0f, 1.0f) : 0.0f;
	const float LeftStepLift = 12.0f * GaitStrength * FMath::Max(0.0f, FMath::Sin(RunPhase * 2.0f * PI));
	const float RightStepLift = 12.0f * GaitStrength * FMath::Max(0.0f, FMath::Sin((RunPhase + 0.5f) * 2.0f * PI));

	struct FFootSample
	{
		FVector Effector = FVector::ZeroVector;
		FRotator Rotation = FRotator::ZeroRotator;
		FQuat SlopeCorrection = FQuat::Identity;
		float GroundZ = 0.0f;
		float GroundOffset = 0.0f;
		bool bHit = false;
	};

	auto SampleFoot = [&](FName BoneName, const FVector& FootWorld, const FVector& FootComponent, float SoleOffset,
		float StepLift, const FQuat& PreviousSlopeCorrection)
	{
		FFootSample Sample;
		Sample.Effector = FootComponent;
		const FQuat CurrentRotation = InverseComponent.TransformRotation(Mesh->GetBoneTransform(Mesh->GetBoneIndex(BoneName)).GetRotation());
		const FQuat AnimationRotation = PreviousSlopeCorrection.Inverse() * CurrentRotation;
		Sample.Rotation = AnimationRotation.Rotator();
		Sample.GroundZ = MeshGroundZ;

		FHitResult Hit;
		const FVector TraceStart(FootWorld.X, FootWorld.Y, MeshGroundZ + 55.0f);
		const FVector TraceEnd(FootWorld.X, FootWorld.Y, MeshGroundZ - 45.0f);
		Sample.bHit = bUseTerrainFootIK && Mesh->GetWorld()->LineTraceSingleByChannel(Hit, TraceStart, TraceEnd, ECC_Visibility, QueryParams)
			&& Hit.ImpactNormal.Z >= 0.45f;
		if (Sample.bHit)
		{
			Sample.GroundZ = Hit.ImpactPoint.Z;
			Sample.GroundOffset = FMath::Clamp(Hit.ImpactPoint.Z - MeshGroundZ, -30.0f, 30.0f);
			const float DesiredWorldZ = Hit.ImpactPoint.Z + SoleOffset + FMath::Clamp(StepLift, 0.0f, 12.0f);
			const float HeightCorrection = FMath::Clamp(DesiredWorldZ - FootWorld.Z, -30.0f, 30.0f);
			Sample.Effector = InverseComponent.TransformPosition(FVector(FootWorld.X, FootWorld.Y, FootWorld.Z + HeightCorrection));

			const FVector ComponentNormal = InverseComponent.TransformVectorNoScale(Hit.ImpactNormal).GetSafeNormal();
			const FQuat FullSlopeCorrection = FQuat::FindBetweenNormals(FVector::UpVector, ComponentNormal);
			const float SlopeAngle = FMath::Abs(FullSlopeCorrection.GetAngle());
			const float SlopeWeight = SlopeAngle > KINDA_SMALL_NUMBER
				? FMath::Min(1.0f, FMath::DegreesToRadians(35.0f) / SlopeAngle)
				: 0.0f;
			Sample.SlopeCorrection = FQuat::Slerp(FQuat::Identity, FullSlopeCorrection, SlopeWeight);
			Sample.Rotation = (Sample.SlopeCorrection * AnimationRotation).Rotator();
		}
		return Sample;
	};

	const FFootSample Left = SampleFoot(TEXT("foot_l"), LeftFootWorld, LeftFootComponent, LeftRestSoleOffset, LeftStepLift, LeftSlopeCorrection);
	const FFootSample Right = SampleFoot(TEXT("foot_r"), RightFootWorld, RightFootComponent, RightRestSoleOffset, RightStepLift, RightSlopeCorrection);
	LeftSlopeCorrection = Left.SlopeCorrection;
	RightSlopeCorrection = Right.SlopeCorrection;
	DebugLeftGroundZ = Left.GroundZ;
	DebugRightGroundZ = Right.GroundZ;

	// The lower contact determines pelvis compensation. This depends only on
	// collision heights, not on the previously corrected skeletal pose.
	float DesiredPelvisOffset = 0.0f;
	if (Left.bHit)
	{
		DesiredPelvisOffset = FMath::Min(DesiredPelvisOffset, Left.GroundOffset);
	}
	if (Right.bHit)
	{
		DesiredPelvisOffset = FMath::Min(DesiredPelvisOffset, Right.GroundOffset);
	}
	DesiredPelvisOffset = FMath::Clamp(DesiredPelvisOffset, -32.0f, 0.0f);
	PelvisOffset = bUseTerrainFootIK
		? FMath::FInterpTo(PelvisOffset, DesiredPelvisOffset, DeltaSeconds, 14.0f)
		: 0.0f;

	FVector LeftTarget = Left.Effector;
	FVector RightTarget = Right.Effector;
	LeftTarget.Z -= PelvisOffset;
	RightTarget.Z -= PelvisOffset;
	const float PositionBlend = FMath::Clamp(1.0f - FMath::Exp(-DeltaSeconds * 20.0f), 0.0f, 1.0f);
	const float RotationBlend = FMath::Clamp(1.0f - FMath::Exp(-DeltaSeconds * 18.0f), 0.0f, 1.0f);
	LeftFootEffector = FMath::Lerp(LeftFootEffector, LeftTarget, PositionBlend);
	RightFootEffector = FMath::Lerp(RightFootEffector, RightTarget, PositionBlend);
	LeftFootRotation = FQuat::Slerp(LeftFootRotation.Quaternion(), Left.Rotation.Quaternion(), RotationBlend).Rotator();
	RightFootRotation = FQuat::Slerp(RightFootRotation.Quaternion(), Right.Rotation.Quaternion(), RotationBlend).Rotator();
	LeftFootAlpha = bUseTerrainFootIK ? SmoothAlpha(LeftFootAlpha, Left.bHit ? 1.0f : 0.0f, DeltaSeconds, 12.0f) : 0.0f;
	RightFootAlpha = bUseTerrainFootIK ? SmoothAlpha(RightFootAlpha, Right.bHit ? 1.0f : 0.0f, DeltaSeconds, 12.0f) : 0.0f;
	DebugLeftEffectorZ = LeftFootEffector.Z;
	DebugRightEffectorZ = RightFootEffector.Z;

	const FVector RightComponent = InverseComponent.TransformVectorNoScale(Pawn->GetActorRightVector()).GetSafeNormal();
	// Preserve the animation's knee plane. A fixed 30 cm forward pole biases the
	// legs into a deep crouch even when the effector already matches the floor.
	// Only the pelvis compensation is added; foot contacts remain independent.
	LeftKneeTarget = BoneComponent(TEXT("calf_l")) + FVector(0.0, 0.0, PelvisOffset);
	RightKneeTarget = BoneComponent(TEXT("calf_r")) + FVector(0.0, 0.0, PelvisOffset);

	// Hands remain animation-driven except for a restrained near-wall support pose.
	const bool bAllowHandContact = !bFalling && Speed < 180.0f && GetCurrentActiveMontage() == nullptr;
	auto SampleHand = [&](FName BoneName, const FVector& HandComponent, const FVector& ElbowComponent,
		FVector& Effector, FVector& ElbowTarget, float& Alpha, float Side)
	{
		const FVector HandWorld = BoneWorld(BoneName);
		FHitResult Hit;
		const bool bHit = bAllowHandContact && Mesh->GetWorld()->LineTraceSingleByChannel(
			Hit, HandWorld, HandWorld + Pawn->GetActorForwardVector() * 45.0f, ECC_Visibility, QueryParams)
			&& FMath::Abs(Hit.ImpactNormal.Z) < 0.45f;

		FVector Target = HandComponent;
		if (bHit)
		{
			FVector DesiredWorld = Hit.ImpactPoint - Hit.ImpactNormal * 4.0f;
			FVector DesiredComponent = InverseComponent.TransformPosition(DesiredWorld);
			const FVector Delta = DesiredComponent - HandComponent;
			DesiredComponent = HandComponent + Delta.GetClampedToMaxSize(32.0f);
			DesiredComponent.Z -= PelvisOffset;
			Target = DesiredComponent;
		}
		Effector = FMath::Lerp(Effector, Target, PositionBlend);
		ElbowTarget = ElbowComponent + RightComponent * (Side * 18.0f) - FVector(0.0, 0.0, 12.0);
		Alpha = SmoothAlpha(Alpha, bHit ? 0.75f : 0.0f, DeltaSeconds, 8.0f);
	};
	SampleHand(TEXT("hand_l"), LeftHandComponent, LeftElbowComponent, LeftHandEffector, LeftElbowTarget, LeftHandAlpha, -1.0f);
	SampleHand(TEXT("hand_r"), RightHandComponent, RightElbowComponent, RightHandEffector, RightElbowTarget, RightHandAlpha, 1.0f);
}
