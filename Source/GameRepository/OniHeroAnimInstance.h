// Terrain-aware locomotion for the Oni hero. Values are consumed by ABP_OniHeroTerrain.
#pragma once

#include "Animation/AnimInstance.h"
#include "OniHeroAnimInstance.generated.h"

UCLASS()
class GAMEREPOSITORY_API UOniHeroAnimInstance : public UAnimInstance
{
	GENERATED_BODY()

public:
	virtual void NativeInitializeAnimation() override;
	virtual void NativeUpdateAnimation(float DeltaSeconds) override;

	UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
	int32 MotionState = 0; // 0 idle, 1 run, 2 jump

	UPROPERTY(BlueprintReadOnly, Category = "Locomotion")
	float Speed = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	float PelvisOffset = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	float LeftFootAlpha = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	float RightFootAlpha = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	FVector LeftFootEffector = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	FVector RightFootEffector = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	FVector LeftKneeTarget = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	FVector RightKneeTarget = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	FRotator LeftFootRotation = FRotator::ZeroRotator;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK")
	FRotator RightFootRotation = FRotator::ZeroRotator;

	UPROPERTY(BlueprintReadOnly, Category = "Environment IK")
	float LeftHandAlpha = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Environment IK")
	float RightHandAlpha = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Environment IK")
	FVector LeftHandEffector = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Environment IK")
	FVector RightHandEffector = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Environment IK")
	FVector LeftElbowTarget = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Environment IK")
	FVector RightElbowTarget = FVector::ZeroVector;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK|Debug")
	float DebugLeftGroundZ = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK|Debug")
	float DebugRightGroundZ = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK|Debug")
	float DebugLeftEffectorZ = 0.0f;

	UPROPERTY(BlueprintReadOnly, Category = "Terrain IK|Debug")
	float DebugRightEffectorZ = 0.0f;

private:
	bool bPoseInitialized = false;
	float LeftRestSoleOffset = 10.0f;
	float RightRestSoleOffset = 10.0f;
	FQuat LeftSlopeCorrection = FQuat::Identity;
	FQuat RightSlopeCorrection = FQuat::Identity;
};
